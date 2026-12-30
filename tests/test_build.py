"""Tests of build.py on the fixture in tests/fixture, a small checkout written for them.

Run: python -m unittest discover tests
"""

import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixture"


class Checkout:
    """A copy of the fixture in a temporary folder, to change and build."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.path = self.root / "checkout"
        shutil.copytree(FIXTURE, self.path)
        self.out = self.root / "out"
        self.site = None

    def write(self, rel, text):
        p = self.path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def append(self, rel, text):
        """Add text at the end of a file; returns the line number of the text's first line."""
        p = self.path / rel
        old = p.read_text(encoding="utf-8")
        if not old.endswith("\n"):
            old += "\n"
        p.write_text(old + text, encoding="utf-8")
        return old.count("\n") + 1

    def build(self):
        self.site = build.Site(self.path)
        self.site.build(self.out, search=False)
        return self.site

    def page(self, addr):
        return (self.out / addr / "index.html").read_text(encoding="utf-8")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "-C", str(self.path),
                        *args], check=True, capture_output=True)

    def close(self):
        self.tmp.cleanup()


class Built(unittest.TestCase):
    """Tests that read one build of the unchanged fixture."""

    @classmethod
    def setUpClass(cls):
        cls.c = Checkout()
        cls.site = cls.c.build()

    @classmethod
    def tearDownClass(cls):
        cls.c.close()

    def page(self, addr):
        return self.c.page(addr)


# ---------------------------------------------------------------------------------------------------------
# site-build

class Addresses(unittest.TestCase):
    def test_each_kind_of_document_has_its_address(self):
        docs = {d.src: d.addr for d in build.find_documents(FIXTURE)}
        self.assertEqual(docs["docs/QUICKSTART.md"], "start/")
        self.assertEqual(docs["docs/MANUAL.md"], "docs/manual/")
        self.assertEqual(docs["vscode/README.md"], "docs/vscode/")
        self.assertEqual(docs["docs/divergences/DIVERGENCES-QB64PE.md"], "docs/differences-qb64pe/")
        self.assertEqual(docs["docs/reference/README.md"], "docs/")
        self.assertEqual(docs["docs/reference/coming-from-qb64pe.md"], "docs/coming-from-qb64pe/")
        self.assertEqual(docs["docs/reference/entries/left-str.md"], "docs/reference/left-str/")
        self.assertEqual(docs["docs/reference/chapters/strings.md"], "docs/chapters/strings/")

    def test_the_guide_and_the_two_glossaries_have_their_addresses(self):
        docs = {d.src: d.addr for d in build.find_documents(FIXTURE)}
        self.assertEqual(docs["docs/guide/README.md"], "docs/guide/")
        self.assertEqual(docs["docs/guide/cookbook/say-hello.md"], "docs/guide/cookbook/say-hello/")
        self.assertEqual(docs["docs/reference/glossary.md"], "docs/glossary/")
        self.assertEqual(docs["docs/GLOSSARY.md"], "docs/compiler-glossary/")

    def test_the_two_changelogs_have_their_addresses(self):
        docs = {d.src: d.addr for d in build.find_documents(FIXTURE)}
        self.assertEqual(docs["CHANGELOG.md"], "docs/changelog/")
        self.assertEqual(docs["vscode/CHANGELOG.md"], "docs/changelog-vscode/")

    def test_a_checkout_with_no_guide_builds(self):
        # The guide is in QB64Rust since 2026-12-03; release 0.4.0 has none.
        c = Checkout()
        try:
            shutil.rmtree(c.path / "docs/guide")
            c.build()
            self.assertFalse((c.out / "docs/guide").exists())
            self.assertNotIn(">The guide</a>", c.page("docs/manual"))
        finally:
            c.close()

    def test_a_project_record_is_not_shown(self):
        docs = {d.src for d in build.find_documents(FIXTURE)}
        self.assertNotIn("docs/todo/STATUS.md", docs)

    def test_no_checkout_fails_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            code = build.main([str(Path(tmp) / "empty"), "--out", str(out), "--no-search"])
            self.assertEqual(code, 1)
            self.assertFalse(out.exists())
            with self.assertRaisesRegex(build.BuildError, "no docs folder"):
                build.Site(Path(tmp))

    def test_a_checkout_from_before_the_move_builds(self):
        # QB64Rust moved the two registers into docs/divergences/ on 2026-11-30; release 0.4.0 has them in docs/.
        c = Checkout()
        try:
            for name in ("DIVERGENCES-QB64PE", "DIVERGENCES-QB45"):
                (c.path / f"docs/divergences/{name}.md").rename(c.path / f"docs/{name}.md")
                page = c.path / f"docs/reference/coming-from-{name[12:].lower()}.md"
                page.write_text(page.read_text(encoding="utf-8").replace("../divergences/", "../"),
                                encoding="utf-8")
            docs = {d.src: d.addr for d in build.find_documents(c.path)}
            self.assertEqual(docs["docs/DIVERGENCES-QB64PE.md"], "docs/differences-qb64pe/")
            self.assertEqual(docs["docs/DIVERGENCES-QB45.md"], "docs/differences-qb45/")
            c.build()
            self.assertIn('<a href="../../docs/differences-qb64pe/">the differences</a>',
                          c.page("docs/coming-from-qb64pe"))
        finally:
            c.close()

    def test_a_missing_listed_document_fails(self):
        c = Checkout()
        try:
            (c.path / "docs/QUICKSTART.md").unlink()
            with self.assertRaisesRegex(build.BuildError, r"docs/QUICKSTART\.md: missing"):
                c.build()
            self.assertFalse(c.out.exists())
        finally:
            c.close()

    def test_a_reference_folder_the_build_does_not_know_fails(self):
        c = Checkout()
        try:
            c.write("docs/reference/other/x.md", "# X\n")
            with self.assertRaisesRegex(build.BuildError, "does not know where"):
                c.build()
        finally:
            c.close()


class Anchors(Built):
    def test_github_slugs(self):
        self.assertEqual(build.github_slug("What's new?"), "whats-new")
        self.assertEqual(build.github_slug("1. Choose a download"), "1-choose-a-download")
        self.assertEqual(build.github_slug("Language server (qb64rust)"), "language-server-qb64rust")

    def test_headings_get_githubs_anchors(self):
        manual = self.page("docs/manual/")
        for anchor in ("options", "options-1", "whats-new", "the--x-option", "on-linux"):
            self.assertIn(f'id="{anchor}"', manual)


class Links(Built):
    def test_a_link_to_a_shown_document_with_an_anchor(self):
        self.assertIn('href="../docs/manual/#on-linux"', self.page("start/"))

    def test_a_link_between_reference_pages(self):
        self.assertIn('href="../../../docs/reference/right-str/#behavior"', self.page("docs/reference/left-str/"))

    def test_a_link_to_another_file_goes_to_github(self):
        manual = self.page("docs/manual/")
        self.assertIn(f'href="{build.GITHUB}/blob/main/tools/thing/README.md"', manual)
        self.assertIn(f'href="{build.GITHUB}/tree/main/tools/thing"', manual)

    def test_the_changelogs_link_each_other_on_the_site(self):
        self.assertIn('href="../../docs/changelog-vscode/"', self.page("docs/changelog/"))
        vscode = self.page("docs/changelog-vscode/")
        # vscode/CHANGELOG.md links the compiler's by its GitHub address, since the file ships in the extension.
        self.assertIn('href="../../docs/changelog/"', vscode)
        self.assertIn('href="../../docs/changelog/#987"', vscode)
        self.assertNotIn(f"{build.GITHUB}/blob/main/CHANGELOG.md", vscode)

    def test_a_github_link_pinned_to_a_tag_stays_on_github(self):
        c = Checkout()
        try:
            pinned = f"{build.GITHUB}/blob/v0.4.0/CHANGELOG.md#no-such-heading"
            c.append("vscode/CHANGELOG.md", f"\nSee [x]({pinned}).\n")
            c.build()
            self.assertIn(f'href="{pinned}"', c.page("docs/changelog-vscode/"))
        finally:
            c.close()

    def test_the_sidebar_lists_both_changelogs(self):
        manual = self.page("docs/manual/")
        self.assertIn('<a href="../../docs/changelog/">What\'s new: the compiler</a>', manual)
        self.assertIn('<a href="../../docs/changelog-vscode/">What\'s new: the VS Code extension</a>', manual)

    def test_a_github_link_to_a_missing_heading_of_a_shown_document_fails(self):
        c = Checkout()
        try:
            c.append("vscode/CHANGELOG.md", f"\nSee [x]({build.GITHUB}/blob/main/CHANGELOG.md#no-such-heading).\n")
            with self.assertRaisesRegex(build.BuildError, "#no-such-heading"):
                c.build()
        finally:
            c.close()

    def test_outside_and_same_page_links_stay(self):
        manual = self.page("docs/manual/")
        self.assertIn('href="https://example.org/page"', manual)
        self.assertIn('href="#on-linux"', manual)

    def test_html_in_the_text_is_shown_as_text(self):
        self.assertIn("&lt;name&gt;", self.page("docs/porting-pds/"))


class BrokenLinks(unittest.TestCase):
    def check(self, text, *expected):
        c = Checkout()
        try:
            line = c.append("docs/GLOSSARY.md", text) + text.split("See")[0].count("\n")
            with self.assertRaises(build.BuildError) as cm:
                c.build()
            message = str(cm.exception)
            self.assertIn(f"docs/GLOSSARY.md:{line}:", message)
            for e in expected:
                self.assertIn(e, message)
        finally:
            c.close()

    def test_a_link_to_a_missing_file_fails(self):
        self.check("\nSee [nothing](reference/entries/no-such-word.md).\n", "no-such-word.md", "does not exist")

    def test_a_link_to_a_missing_heading_fails(self):
        self.check("\nSee [nothing](MANUAL.md#no-such-heading).\n", "#no-such-heading", "does not have")

    def test_a_link_out_of_the_checkout_fails(self):
        self.check("\nSee [nothing](../../outside.md).\n", "out of the checkout")


class Version(unittest.TestCase):
    def test_no_git_names_the_version(self):
        c = Checkout()
        try:
            c.build()
            self.assertIn("Documentation for version 9.8.7.", c.page("docs/manual/"))
        finally:
            c.close()

    def test_a_commit_after_the_release_and_uncommitted_files(self):
        c = Checkout()
        try:
            c.git("init", "-q")
            c.git("add", "-A")
            c.git("commit", "-q", "-m", "fixture")
            site = c.build()
            short = site.commit[:7]
            manual = c.page("docs/manual/")
            self.assertIn(f"Documentation for version 9.8.7, with changes made after it (commit {short}).", manual)
            self.assertNotIn("not committed", manual)
            self.assertIn(f"{build.GITHUB}/blob/{site.commit}/tools/thing/README.md", manual)

            c.git("tag", "v9.8.7")
            c.build()
            manual = c.page("docs/manual/")
            self.assertIn("Documentation for version 9.8.7.", manual)
            self.assertNotIn("changes made after", manual)

            c.append("docs/MANUAL.md", "\nAn edit.\n")
            c.build()
            self.assertIn("Built from files that are not committed.", c.page("docs/manual/"))
        finally:
            c.close()


class Private(unittest.TestCase):
    def test_a_path_of_the_checkout_in_a_document_fails_the_build(self):
        c = Checkout()
        try:
            c.append("docs/GLOSSARY.md", f"\nBuilt in {c.path.resolve()}.\n")
            with self.assertRaisesRegex(build.BuildError, "private"):
                c.build()
        finally:
            c.close()


class Output(unittest.TestCase):
    def test_a_second_build_leaves_no_old_page(self):
        c = Checkout()
        try:
            c.build()
            (c.out / "old").mkdir()
            (c.out / "old" / "index.html").write_text("old", encoding="utf-8")
            c.build()
            self.assertFalse((c.out / "old").exists())
        finally:
            c.close()

    def test_a_folder_no_build_wrote_is_not_emptied(self):
        c = Checkout()
        try:
            c.out.mkdir()
            (c.out / "mine.txt").write_text("keep", encoding="utf-8")
            with self.assertRaisesRegex(build.BuildError, "no build wrote"):
                c.build()
            self.assertTrue((c.out / "mine.txt").exists())
        finally:
            c.close()

    def test_a_link_inside_the_site_that_leads_nowhere_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "index.html").write_text('<a href="docs/">x</a><a href="#here">y</a>', encoding="utf-8")
            with self.assertRaisesRegex(build.BuildError, "leads to no file"):
                build.check_site_links(out)


class KeptCopy(unittest.TestCase):
    """site-build "Each earlier version's documentation is kept": earlier checkouts, written under their versions."""

    @classmethod
    def setUpClass(cls):
        """Build the fixture, version 9.8.7, with the versions 9.8.0 and 0.5.0 kept."""
        cls.c = Checkout()
        cls.old = Checkout()
        cls.old.write("vscode/package.json", '{"name": "fixture", "version": "9.8.0"}')
        cls.old.write("docs/guide/cookbook/old-one.md", "# An old recipe\n\nIt is gone from the current guide.\n")
        cls.oldest = Checkout()
        cls.oldest.write("vscode/package.json", '{"name": "fixture", "version": "0.5.0"}')
        cls.site = build.Site(cls.c.path)
        # Given with the oldest first: the site lists the latest first.
        cls.result = cls.site.build(cls.c.out, search=False, earlier=[build.Site(cls.oldest.path, kept=True),
                                                                      build.Site(cls.old.path, kept=True)])

    @classmethod
    def tearDownClass(cls):
        """Remove the three checkouts."""
        cls.c.close()
        cls.old.close()
        cls.oldest.close()

    def page(self, addr):
        return self.c.page(addr)

    def test_the_kept_pages_are_under_the_version(self):
        """Each version has its pages in its own folder."""
        for addr in ("", "start/", "docs/", "docs/manual/", "docs/reference/left-str/", "docs/guide/cookbook/say-hello/"):
            for version in ("9.8.0", "0.5.0"):
                self.assertTrue((self.c.out / version / addr / "index.html").is_file(), f"{version}/{addr}")
        # The current site has the list of versions besides the fixture's pages, and 9.8.0 has one more recipe.
        self.assertEqual(self.result["kept"], {"9.8.0": self.result["pages"], "0.5.0": self.result["pages"] - 1})

    def test_a_kept_page_says_so_and_links_the_current_page(self):
        """The line at the top names the version and links the current page and the list."""
        text = self.page("9.8.0/docs/reference/left-str/")
        self.assertIn("Documentation for QB64Rust 9.8.0, an earlier version.", text)
        self.assertIn('<a href="../../../../docs/versions/">All versions</a>', text)
        self.assertIn('<a href="../../../../docs/reference/left-str/">The current documentation</a>', text)
        self.assertIn("Documentation for version 9.8.0.", text)

    def test_the_bar_of_a_kept_page_stays_in_view(self):
        """It stays below the top bar, and the sidebars and a jump to a heading leave room for it."""
        css = (self.c.out / "static/site.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"(?m)^\.kept \{[^}]*position: sticky; top: 60px;")
        for rule in (r"html", r"\.side", r"\.toc"):
            self.assertRegex(css, r"(?m)^" + rule + r" \{[^}]*var\(--kept\)", rule)

    def test_only_release_0_5_0_says_its_programs_are_in_qb64pes_language(self):
        """Later releases write their programs for the edition next."""
        self.assertIn("in the language QB64pe takes", self.page("0.5.0/docs/manual/"))
        self.assertNotIn("in the language QB64pe takes", self.page("9.8.0/docs/manual/"))

    def test_a_web_search_engine_is_asked_to_leave_a_kept_page_out(self):
        """Only a kept page has noindex."""
        self.assertIn('<meta name="robots" content="noindex">', self.page("9.8.0/docs/manual/"))
        self.assertNotIn('name="robots"', self.page("docs/manual/"))

    def test_a_kept_page_with_no_current_page_links_the_front_page(self):
        text = self.page("9.8.0/docs/guide/cookbook/old-one/")
        self.assertIn('<a href="../../../../../docs/">The current documentation</a>', text)

    def test_a_kept_page_is_not_indexed_and_searches_the_current_site(self):
        text = self.page("9.8.0/docs/reference/left-str/")
        self.assertNotIn("data-pagefind-body", text)
        self.assertIn('<body data-root="../../../../">', text)
        self.assertIn('href="../../../../static/site.css"', text)
        self.assertFalse((self.c.out / "9.8.0" / "static").exists())
        self.assertIn("data-pagefind-body", self.page("docs/reference/left-str/"))

    def test_a_kept_pages_links_stay_in_the_kept_copy(self):
        text = self.page("9.8.0/docs/reference/left-str/")
        self.assertIn('<a href="../../../start/">Get started</a>', text)
        build.check_site_links(self.c.out)

    def test_the_current_front_page_links_the_list_of_versions(self):
        """The link is on the current front page, not on a kept one."""
        self.assertIn('is kept: <a href="../docs/versions/">all versions</a>', self.page("docs/"))
        self.assertNotIn("is kept", self.page("9.8.0/docs/"))

    def test_the_list_of_versions_has_each_version_the_latest_first(self):
        """The list has the current version, then the kept ones, and is not indexed."""
        text = self.page("docs/versions/")
        rows = re.findall(r'<li><a href="([^"]+)">Version ([^<]+)</a>', text)
        self.assertEqual(rows, [("../../docs/", "9.8.7"), ("../../9.8.0/docs/", "9.8.0"),
                                ("../../0.5.0/docs/", "0.5.0")])
        self.assertNotIn("data-pagefind-body", text)
        self.assertFalse((self.c.out / "9.8.0/docs/versions").exists())

    def test_a_current_page_has_no_line(self):
        self.assertNotIn('class="kept"', self.page("docs/reference/left-str/"))

    def test_without_an_earlier_checkout_nothing_is_kept(self):
        """A plain build has no list, line or link."""
        c = Checkout()
        try:
            c.build()
            self.assertNotIn("is kept", c.page("docs/"))
            self.assertFalse((c.out / "docs/versions").exists())
            self.assertNotIn('class="kept"', c.page("docs/manual/"))
        finally:
            c.close()

    def test_the_kept_front_page_counts_no_pages_for_search(self):
        text = self.page("9.8.0/docs/")
        self.assertIn("search finds the current documentation", text)
        self.assertNotIn("pages in all", text)
        self.assertIn("pages in all", self.page("docs/"))

    def kept_build(self, version, release=False):
        """Build the fixture, version 9.8.7, with an earlier checkout of version."""
        c, old = Checkout(), Checkout()
        try:
            old.write("vscode/package.json", f'{{"name": "fixture", "version": "{version}"}}')
            if release:
                c.git("init", "-q")
                c.git("add", "-A")
                c.git("commit", "-q", "-m", "fixture")
                c.git("tag", "v9.8.7")
            build.Site(c.path).build(c.out, search=False, earlier=[build.Site(old.path, kept=True)])
        finally:
            c.close()
            old.close()

    def test_a_later_release_fails(self):
        with self.assertRaisesRegex(build.BuildError, "version 9.10.0, which is not earlier than the current version 9.8.7"):
            self.kept_build("9.10.0")

    def test_the_same_release_fails(self):
        with self.assertRaisesRegex(build.BuildError, "which is not earlier"):
            self.kept_build("9.8.7", release=True)

    def test_the_same_version_with_changes_after_it_is_kept(self):
        self.kept_build("9.8.7")

    def test_two_checkouts_of_one_version_fail(self):
        """One would overwrite the other's folder."""
        with self.assertRaisesRegex(build.BuildError, "the same version: 9.8.0, 9.8.0"):
            build.Site(self.c.path).build(self.c.root / "twice", search=False,
                                          earlier=[build.Site(self.old.path, kept=True) for _ in range(2)])

    def test_a_version_that_is_no_number_fails(self):
        c = Checkout()
        try:
            c.write("vscode/package.json", '{"name": "fixture", "version": "../x"}')
            with self.assertRaisesRegex(build.BuildError, "cannot name the kept copy's folder"):
                build.Site(c.path, kept=True)
        finally:
            c.close()


class EarlierTags(unittest.TestCase):
    """site-build "Each earlier version's documentation is kept": which release tags are taken."""

    TAGS = ["v0.10.0", "v0.4.0", "v0.5.0", "v0.6.0", "v0.6.1", "v0.9.0", "vscode-v0.8.0", "v0.12.0-rc1", "v0.11.0"]

    def test_a_release_takes_the_last_of_each_earlier_version(self):
        """0.6.1 stands for 0.6; 0.4.0, a candidate and the extension's own tags are left out."""
        self.assertEqual(build.earlier_tags(self.TAGS, "0.11.0", True), ["v0.5.0", "v0.6.1", "v0.9.0", "v0.10.0"])

    def test_changes_after_a_release_take_that_release_too(self):
        """The current site is then not that release."""
        self.assertEqual(build.earlier_tags(self.TAGS, "0.11.0", False)[-2:], ["v0.10.0", "v0.11.0"])

    def test_a_fix_release_takes_the_place_of_the_one_before(self):
        """0.11.1 leaves 0.11.0 out."""
        self.assertEqual(build.earlier_tags(self.TAGS, "0.11.1", True)[-1], "v0.10.0")

    def test_an_older_release_takes_none_after_it(self):
        """Publishing 0.9.0 again keeps nothing later."""
        self.assertEqual(build.earlier_tags(self.TAGS, "0.9.0", True), ["v0.5.0", "v0.6.1"])


class AllVersions(unittest.TestCase):
    """build.py --all-versions: the kept versions come from the checkout's tags."""

    def setUp(self):
        """Make the fixture a repository."""
        self.c = Checkout()
        self.c.git("init", "-q")

    def tearDown(self):
        """Remove it."""
        self.c.close()

    def release(self, version):
        """Commit the fixture as version and tag it."""
        self.c.write("vscode/package.json", f'{{"name": "fixture", "version": "{version}"}}')
        self.c.git("add", "-A")
        self.c.git("commit", "-q", "-m", version)
        self.c.git("tag", f"v{version}")

    def run_build(self):
        """Run the command; returns its exit code and what it printed."""
        r = subprocess.run([sys.executable, str(ROOT / "build.py"), str(self.c.path), "--out", str(self.c.out),
                            "--no-search", "--all-versions"], capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def test_each_tag_is_built_as_it_was(self):
        """Each version's manual has the text of its own tag."""
        self.release("0.5.0")
        self.c.append("docs/MANUAL.md", "\n## Only since 0.6.0\n\nNew text.\n")
        self.release("0.6.0")
        self.c.append("docs/MANUAL.md", "\n## Only since 0.7.0\n\nNew text.\n")
        self.release("0.7.0")
        code, said = self.run_build()
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r"Kept \d+ pages of version 0\.6\.0 in 0\.6\.0/ \(\d+\.\d s\)")
        self.assertNotIn("Only since", self.c.page("0.5.0/docs/manual/"))
        self.assertIn("Only since 0.6.0", self.c.page("0.6.0/docs/manual/"))
        self.assertNotIn("Only since 0.7.0", self.c.page("0.6.0/docs/manual/"))
        self.assertIn("Only since 0.7.0", self.c.page("docs/manual/"))
        self.assertFalse((self.c.out / "0.7.0").exists())

    def test_a_kept_page_links_a_file_its_checkout_leaves_out(self):
        """A source outside docs/ still links to the file on GitHub."""
        self.release("0.5.0")
        commit = subprocess.run(["git", "-C", str(self.c.path), "rev-parse", "HEAD"], capture_output=True, text=True,
                                check=True).stdout.strip()
        self.release("0.6.0")
        code, said = self.run_build()
        self.assertEqual(code, 0, said)
        self.assertIn(f'href="{build.GITHUB}/blob/{commit}/verification/v1_strings.bas"',
                      self.c.page("0.5.0/docs/reference/left-str/"))

    def test_the_checkout_is_left_as_it_was(self):
        """No change, worktree or branch is left in the checkout."""
        self.release("0.5.0")
        self.release("0.6.0")
        code, said = self.run_build()
        self.assertEqual(code, 0, said)
        for args in (["status", "--porcelain"], ["worktree", "list"], ["branch", "--list"]):
            r = subprocess.run(["git", "-C", str(self.c.path), *args], capture_output=True, text=True, check=True)
            self.assertLessEqual(len(r.stdout.splitlines()), 1, r.stdout)
        self.assertFalse((self.c.path / ".git/worktrees").exists())

    def test_changes_after_a_release_are_listed_beside_it(self):
        """The two rows of version 0.6.0 have names that differ."""
        self.release("0.5.0")
        self.release("0.6.0")
        self.c.append("docs/MANUAL.md", "\nMore.\n")
        self.c.git("commit", "-q", "-a", "-m", "after")
        code, said = self.run_build()
        self.assertEqual(code, 0, said)
        rows = re.findall(r'<li><a href="([^"]+)">Version ([^<]+)</a>', self.c.page("docs/versions/"))
        self.assertEqual(rows[:2], [("../../docs/", "0.6.0, with changes made after it"),
                                    ("../../0.6.0/docs/", "0.6.0")])

    def test_a_version_with_no_release_yet_is_listed_by_its_number(self):
        """0.6.0 has no tag, so nothing was made after it."""
        self.release("0.5.0")
        self.release("0.6.0")
        self.c.git("tag", "-d", "v0.6.0")
        code, said = self.run_build()
        self.assertEqual(code, 0, said)
        rows = re.findall(r'<li><a href="[^"]+">Version ([^<]+)</a>', self.c.page("docs/versions/"))
        self.assertEqual(rows, ["0.6.0", "0.5.0"])

    def test_a_commit_whose_files_git_cannot_list_fails(self):
        """Without the list, a kept page would lose its links to GitHub and no one would know."""
        self.release("0.5.0")
        real = build.git
        with mock.patch.object(build, "git", lambda at, *args: None if args[0] == "ls-tree" else real(at, *args)):
            with self.assertRaisesRegex(build.BuildError, "could not list the files"):
                build.Site(self.c.path, kept=True)

    def test_a_checkout_without_earlier_tags_fails(self):
        """The message says how to get the tags; nothing is written."""
        self.release("0.6.0")
        code, said = self.run_build()
        self.assertEqual(code, 1)
        self.assertIn("git fetch --tags", said)
        self.assertFalse(self.c.out.exists())


# ---------------------------------------------------------------------------------------------------------
# site-pages

class Home(Built):
    def test_the_button_names_the_version_and_the_page_count(self):
        home = self.page("")
        self.assertIn("Version 9.8.7 for Windows and Linux", home)
        entries = len(list((FIXTURE / "docs/reference/entries").glob("*.md")))
        self.assertIn(f"{entries} reference pages", home)

    def test_whats_new_leads_to_the_compilers_changelog(self):
        self.assertIn('<a class="whatsnew" href="docs/changelog/">What\'s new in 9.8.7</a>', self.page(""))


class DocPages(Built):
    def test_a_recipe_page_links_the_guide_and_the_reference(self):
        page = self.page("docs/guide/cookbook/say-hello/")
        crumbs = page.split("<h1", 1)[0]
        self.assertIn('<a href="../../../../docs/guide/">The guide</a>', crumbs)
        self.assertIn('<a href="../../../../docs/reference/print/"><code>PRINT</code></a>', page)
        self.assertIn('<pre class="code basic">', page)
        self.assertNotIn("begin generated", page)

    def test_a_picture_a_page_shows_is_copied_into_the_site(self):
        c = Checkout()
        try:
            (c.path / "docs/guide/cookbook/dot.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            c.append("docs/guide/cookbook/say-hello.md", "\n![A dot](dot.png)\n")
            c.build()
            self.assertEqual((c.out / "docs/guide/cookbook/dot.png").read_bytes(), b"\x89PNG\r\n\x1a\n")
            self.assertIn('<img src="../../../../docs/guide/cookbook/dot.png" alt="A dot"',
                          c.page("docs/guide/cookbook/say-hello/"))
        finally:
            c.close()

    def test_the_sidebar_names_the_guide_and_the_compiler_glossary(self):
        side = self.page("docs/manual/").split('<aside class="side"', 1)[1].split("</aside>", 1)[0]
        self.assertIn('<a href="../../docs/guide/">The guide</a>', side)
        self.assertIn('<a href="../../docs/compiler-glossary/">Compiler glossary</a>', side)
        self.assertIn('<a href="../../docs/glossary/">Glossary of BASIC terms</a>', side)

    def test_the_sidebar_of_a_reference_page_lists_its_area(self):
        page = self.page("docs/reference/left-str/")
        side = page.split('<aside class="side"', 1)[1].split("</aside>", 1)[0]
        self.assertIn("<h4>Strings</h4>", side)
        self.assertIn('class="word here" aria-current="page">LEFT$</a>', side)
        self.assertIn(">RIGHT$</a>", side)
        self.assertIn(">Images</a>", side)

    def test_the_contents_list_has_each_heading(self):
        toc = self.page("docs/manual/").split('<nav class="toc"', 1)[1].split("</nav>", 1)[0]
        for anchor in ("options", "options-1", "whats-new", "the--x-option", "on-linux", "testing-your-code"):
            self.assertIn(f'href="#{anchor}"', toc)

    def test_the_example_comes_before_the_behavior(self):
        page = self.page("docs/reference/left-str/")
        order = [page.index(f"sec sec-{s}") for s in ("syntax", "arguments", "result", "example", "behavior",
                                                     "errors", "availability", "see-also")]
        self.assertEqual(order, sorted(order))

    def test_a_page_with_no_example_keeps_its_order(self):
        page = self.page("docs/reference/right-str/")
        order = [page.index(f"sec sec-{s}") for s in ("syntax", "behavior", "availability", "see-also")]
        self.assertEqual(order, sorted(order))

    def test_the_badges(self):
        self.assertIn('<span class="badge">Function</span>', self.page("docs/reference/left-str/"))
        self.assertIn('<span class="badge ok">Supported</span>', self.page("docs/reference/left-str/"))
        self.assertIn('<span class="badge no">Rejected</span>', self.page("docs/reference/right-str/"))
        self.assertIn('<span class="badge unknown">Not checked</span>', self.page("docs/reference/line/"))
        self.assertIn('<span class="badge">Metacommand</span>', self.page("docs/reference/meta-include/"))

    def test_the_sources_fold(self):
        page = self.page("docs/reference/left-str/")
        fold = page.split('<details class="src"', 1)[1].split("</details>", 1)[0]
        self.assertIn("(5 source notes)", fold)
        self.assertIn("A negative count gives", fold)
        self.assertIn(f'href="{build.GITHUB}/blob/main/verification/v1_strings.bas"', fold)
        self.assertIn('href="../../../docs/differences-qb64pe/"', fold)
        self.assertIn('href="../../../docs/differences-qb45/"', fold)
        self.assertIn(f'href="{build.GITHUB}/blob/main/openspec/specs/language/strings/spec.md"', fold)
        self.assertIn(f'href="{build.GITHUB}/blob/main/tools/thing/README.md#L1-L2"', fold)
        self.assertIn("An item of a list", fold)
        self.assertIn("The table under “Behavior”.", fold)
        self.assertIn("<code>no\\such\\file</code></p>", fold.replace("; <a", "</p>"))
        self.assertNotIn("<!--", page)

    def test_a_page_with_no_sources_has_no_fold(self):
        self.assertNotIn('<details class="src"', self.page("docs/reference/print/"))

    def test_a_chapter_has_its_fold(self):
        self.assertIn("(1 source note)", self.page("docs/chapters/strings/"))

    def test_the_text_is_not_changed(self):
        self.assertIn("A count of 0 gives <code>&quot;&quot;</code>.", self.page("docs/reference/left-str/"))

    def test_basic_code_links_its_words(self):
        page = self.page("docs/reference/left-str/")
        self.assertIn('<a class="k" href="../../../docs/reference/print/">PRINT</a>', page)
        self.assertIn('<span class="k">LEFT$</span>', page)  # its own page: no link
        self.assertIn('<a class="k" href="../../../docs/reference/line-input/">LINE INPUT</a>', page)


class Highlighting(unittest.TestCase):
    PAGES = {"PRINT": "print", "FOR": "print", "TO": "print", "NEXT": "print", "LINE INPUT": "line-input",
             "LINE": "line", "LEFT$": "left-str", "$INCLUDE": "meta-include", "REM": "rem", "INPUT": "input"}

    def render(self, code, own=""):
        return build.Highlighter(self.PAGES).render(code, own, "./")

    @staticmethod
    def text_of(rendered):
        return html.unescape(re.sub(r"<[^>]+>", "", rendered))

    def test_a_word_inside_a_string_is_no_link(self):
        out = self.render('PRINT "FOR sale"')
        self.assertIn('<span class="s">&quot;FOR sale&quot;</span>'.replace("&quot;", '"'), out)
        self.assertEqual(out.count("<a "), 1)

    def test_comments(self):
        self.assertIn("<span class=\"c\">' PRINT here</span>", self.render("x = 1 ' PRINT here"))
        self.assertIn('<span class="c">REM PRINT here</span>', self.render("REM PRINT here"))

    def test_two_words_are_one_link(self):
        out = self.render('LINE INPUT "Name"; n$')
        self.assertIn('<a class="k" href="./docs/reference/line-input/">LINE INPUT</a>', out)
        self.assertNotIn("reference/line/", out)

    def test_a_dollar_function_and_a_metacommand(self):
        self.assertIn('href="./docs/reference/left-str/">LEFT$</a>', self.render("a$ = LEFT$(b$, 1)"))
        self.assertIn('href="./docs/reference/meta-include/">$INCLUDE</a>', self.render("$INCLUDE: 'x.bi'"))

    def test_the_word_of_its_own_page_is_no_link(self):
        out = self.render("PRINT LEFT$(a$, 1)", own="left-str")
        self.assertIn('<span class="k">LEFT$</span>', out)
        self.assertNotIn("left-str/", out)

    def test_numbers(self):
        out = self.render("x = &HFF + 1.5E3 + 2%")
        for n in ("&amp;HFF", "1.5E3", "2%"):
            self.assertIn(f'<span class="n">{n}</span>', out)

    def test_the_code_is_unchanged(self):
        code = ("' head\nREM x\na$ = \"PRINT\" + LEFT$(b$, 2) ' t\nLINE INPUT \"a\"; s$\n"
                "FOR i = 1 TO 10: PRINT i;: NEXT\n$INCLUDE: 'f.bi'\nx# = .5 & y <> z\n\"open")
        self.assertEqual(self.text_of(self.render(code)), code)


class DocsHome(Built):
    def test_every_entry_and_chapter_is_linked(self):
        page = self.page("docs/")
        for f in (FIXTURE / "docs/reference/entries").glob("*.md"):
            self.assertIn(f'href="reference/{f.stem}/"', page.replace("../docs/", ""))
        for f in (FIXTURE / "docs/reference/chapters").glob("*.md"):
            self.assertIn(f'href="chapters/{f.stem}/"', page.replace("../docs/", ""))

    def test_the_chapters_text_is_only_its_paragraph(self):
        page = self.page("docs/")
        self.assertIn("<p>How each area works as a whole.</p>", page)

    def test_the_areas_have_anchors(self):
        page = self.page("docs/")
        self.assertIn('id="area-strings"', page)
        self.assertIn('id="by-area"', page)


class Start(Built):
    def test_the_four_downloads_name_the_version(self):
        page = self.page("start/")
        for name in ("qb64rust-win32-x64-9.8.7.vsix", "qb64rust-linux-x64-9.8.7.vsix",
                     "qb64rust-win-x64-9.8.7.zip", "qb64rust-linux-x64-9.8.7.tar.gz"):
            self.assertIn(f"/releases/download/v9.8.7/{name}", page)
        self.assertEqual(page.count('class="btn '), 4)

    def test_without_scripts_both_ways_are_in_the_page(self):
        page = self.page("start/")
        panels = re.findall(r'<section class="tabpanel"[^>]*>', page)
        self.assertEqual(len(panels), 2)
        for p in panels:
            self.assertNotIn("hidden", p)
        self.assertIn('id="install-the-extension"', page)
        self.assertIn('id="install-it-on-linux"', page)
        self.assertIn('href="#install-the-extension"', page)

    def test_the_table_of_downloads_is_replaced(self):
        page = self.page("start/")
        self.assertNotIn("<table", page.split('class="choose"', 1)[1].split("</section>", 1)[0])
        self.assertIn("What your machine needs:", page)

    def test_a_quick_start_without_its_four_sections_fails(self):
        c = Checkout()
        try:
            text = (c.path / "docs/QUICKSTART.md").read_text(encoding="utf-8")
            c.write("docs/QUICKSTART.md", text.split("## 4. Next steps")[0])
            with self.assertRaisesRegex(build.BuildError, "four ## sections"):
                c.build()
        finally:
            c.close()


# ---------------------------------------------------------------------------------------------------------
# site-search

class Words(Built):
    TABLE = [["LEFT$", "left-str", "LEFT$"], ["_LOADIMAGE", "_loadimage", "_LOADIMAGE"],
             ["$INCLUDE", "meta-include", "$INCLUDE"], ["INPUT", "input", "INPUT"], ["INPUT$", "input-str", "INPUT$"],
             ["LINE INPUT", "line-input", "LINE INPUT"]]

    def test_the_lookup(self):
        self.assertEqual(build.lookup_word(self.TABLE, "left$"), ["left-str"])
        self.assertEqual(build.lookup_word(self.TABLE, "LEFT"), ["left-str"])
        self.assertEqual(build.lookup_word(self.TABLE, "loadimage"), ["_loadimage"])
        self.assertEqual(build.lookup_word(self.TABLE, "$INCLUDE"), ["meta-include"])
        self.assertEqual(build.lookup_word(self.TABLE, "input$"), ["input-str", "input"])
        self.assertEqual(build.lookup_word(self.TABLE, "input"), ["input", "input-str"])
        self.assertEqual(build.lookup_word(self.TABLE, "line  input"), ["line-input"])
        self.assertEqual(build.lookup_word(self.TABLE, "nothing"), [])

    def test_the_word_list_is_written(self):
        table = json.loads((self.c.out / "words.json").read_text(encoding="utf-8"))
        self.assertIn(["PRINT USING", "print", "PRINT"], table)
        self.assertEqual(build.lookup_word(table, "loadimage"), ["_loadimage"])

    def test_the_documentation_is_marked_for_search(self):
        self.assertIn("data-pagefind-body", self.page("docs/reference/left-str/"))
        self.assertIn("data-pagefind-body", self.page("start/"))
        self.assertNotIn("data-pagefind-body", self.page(""))
        self.assertNotIn("data-pagefind-body", self.page("docs/"))
        fold = self.page("docs/reference/left-str/").split('<details class="src"', 1)[1][:60]
        self.assertIn('data-pagefind-ignore="all"', fold)


if __name__ == "__main__":
    unittest.main()
