"""Tests of the whole site, built from a real QB64Rust checkout with search.

The checkout is ..\\QB64Rust beside this repo, or the folder named by QB64RUST_CHECKOUT. Without one, the tests
are skipped with a message. The build takes about 20 seconds.
"""

import html
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

CHECKOUT = Path(os.environ.get("QB64RUST_CHECKOUT") or ROOT.parent / "QB64Rust")


@unittest.skipUnless((CHECKOUT / "docs" / "reference").is_dir(), f"no QB64Rust checkout at {CHECKOUT}")
class WholeSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        cls.site = build.Site(CHECKOUT)
        cls.result = cls.site.build(cls.out, search=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def page(self, addr):
        return (self.out / addr / "index.html").read_text(encoding="utf-8")

    def test_one_page_per_document(self):
        ref = CHECKOUT / "docs" / "reference"
        for folder, addr in (("entries", "docs/reference"), ("chapters", "docs/chapters")):
            names = {p.stem for p in (ref / folder).glob("*.md")}
            built = {p.parent.name for p in (self.out / addr).glob("*/index.html")}
            self.assertEqual(names, built, folder)
        self.assertGreaterEqual(len(list((ref / "entries").glob("*.md"))), 400)

    def test_search_indexed_every_documentation_page(self):
        self.assertTrue((self.out / "pagefind" / "pagefind.js").is_file())
        self.assertEqual(self.result["indexed"], self.result["documentation_pages"])

    def test_every_link_and_file_resolves(self):
        build.check_site_links(self.out)

    def test_each_page_has_one_h1_and_a_title(self):
        for p in self.out.rglob("index.html"):
            if "pagefind" in p.parts:
                continue
            text = p.read_text(encoding="utf-8")
            rel = p.relative_to(self.out).as_posix()
            self.assertEqual(len(re.findall(r"<h1[\s>]", text)), 1, rel)
            self.assertRegex(text, r"<title>[^<]+</title>", rel)

    def test_nothing_private(self):
        needles = {str(CHECKOUT.resolve()).lower(), str(self.out.resolve()).lower(), str(Path.home()).lower()}
        needles |= {n.replace("\\", "/") for n in needles}
        for p in self.out.rglob("*"):
            if p.suffix in (".html", ".js", ".css", ".json"):
                text = p.read_text(encoding="utf-8", errors="replace").lower()
                for n in needles:
                    self.assertNotIn(n, text, p.relative_to(self.out).as_posix())

    def test_the_anchors_other_documents_link_to_exist(self):
        links = {"docs/MANUAL.md": set(), "vscode/README.md": set()}
        for d in self.site.docs:
            text = (CHECKOUT / d.src).read_text(encoding="utf-8")
            for m in re.finditer(r"\]\(([^)#\s]+)#([^)\s]+)\)", text):
                target = os.path.normpath(os.path.join(os.path.dirname(d.src), m.group(1))).replace("\\", "/")
                if target in links:
                    links[target].add(m.group(2))
        self.assertTrue(links["docs/MANUAL.md"])
        for src, anchors in links.items():
            page = self.page(self.site.by_src[src].addr)
            for a in anchors:
                self.assertIn(f'id="{a}"', page, f"{src}#{a}")

    def test_left_str(self):
        page = self.page("docs/reference/left-str/")
        side = page.split('<aside class="side"', 1)[1].split("</aside>", 1)[0]
        self.assertIn("<h4>Strings</h4>", side)
        self.assertIn('class="word here" aria-current="page">LEFT$</a>', side)
        self.assertIn(">RIGHT$</a>", side)
        fold = page.split('<details class="src"', 1)[1].split("</details>", 1)[0]
        self.assertIn("(8 source notes)", fold)
        note = fold.split("A negative count gives", 1)[1].split("</li>", 1)[0]
        self.assertIn("verification\\v20_c_string_edges", note)
        self.assertLess(page.index("sec sec-example"), page.index("sec sec-behavior"))
        self.assertIn('<span class="badge ok">Supported</span>', page)

    def test_the_manuals_contents_list(self):
        page = self.page("docs/manual/")
        toc = page.split('<nav class="toc"', 1)[1].split("</nav>", 1)[0]
        doc = self.site.by_src["docs/MANUAL.md"]
        _, secs = self.site.sections(doc.tokens)
        self.assertGreater(len(secs), 5)
        for title, sid, _ in secs:
            self.assertIn(f'href="#{sid}">{html.escape(title, quote=False)}</a>', toc)

    def test_every_basic_fence_keeps_its_text(self):
        n = 0
        for d in self.site.docs:
            for t in self.site.md.parse((CHECKOUT / d.src).read_text(encoding="utf-8"), {}):
                if t.type == "fence" and (t.info.strip().split() or [""])[0].lower() in ("qb64", "basic"):
                    out = self.site.highlighter.render(t.content, "", "./")
                    self.assertEqual(html.unescape(re.sub(r"<[^>]+>", "", out)), t.content, d.src)
                    n += 1
        self.assertGreater(n, 300)

    def test_the_front_page_links_every_entry_and_chapter(self):
        page = self.page("docs/")
        ref = CHECKOUT / "docs" / "reference"
        for f in (ref / "entries").glob("*.md"):
            self.assertIn(f'href="../docs/reference/{f.stem}/"', page, f.stem)
        for f in (ref / "chapters").glob("*.md"):
            self.assertIn(f'href="../docs/chapters/{f.stem}/"', page, f.stem)

    def test_get_started(self):
        page = self.page("start/")
        v = self.site.version
        for name in (f"qb64rust-win32-x64-{v}.vsix", f"qb64rust-linux-x64-{v}.vsix", f"qb64rust-win-x64-{v}.zip",
                     f"qb64rust-linux-x64-{v}.tar.gz"):
            self.assertIn(name, page)
        self.assertEqual(len(re.findall(r'<section class="tabpanel"', page)), 2)

    def test_the_words_search_finds_first(self):
        t = self.site.search_table
        self.assertEqual(build.lookup_word(t, "left$")[0], "left-str")
        self.assertEqual(build.lookup_word(t, "LEFT")[0], "left-str")
        self.assertEqual(build.lookup_word(t, "loadimage")[0], "_loadimage")
        self.assertEqual(build.lookup_word(t, "$INCLUDE")[0], "meta-include")


if __name__ == "__main__":
    unittest.main()
