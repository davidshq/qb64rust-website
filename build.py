#!/usr/bin/env python3
"""Build QB64Rust's website from a QB64Rust checkout.

    python build.py <checkout> [--out _site] [--serve] [--port 8000] [--base sub] [--no-search]
                    [--all-versions]

The build reads the checkout's documents, writes static HTML into the output folder, checks every link
and runs Pagefind for the search. It only reads the checkout. The specs are under openspec/; the
reasons for each choice are in the change build-website's design.md.
"""

from __future__ import annotations

import argparse
import functools
import html
import http.server
import json
import posixpath
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

from markdown_it import MarkdownIt
from markdown_it.renderer import RendererHTML

HERE = Path(__file__).resolve().parent
REPO = "davidshq/QB64Rust"
GITHUB = "https://github.com/" + REPO

# The file the build leaves in its output, so that it never deletes a folder it did not write.
MARKER = ".qb64rust-site"
# The files a page may show as a picture, copied into the site (site-build "A picture a page shows").
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".svg")


class BuildError(Exception):
    """A fault in the build's input. The message names the file, and the line where there is one."""


# ---------------------------------------------------------------------------------------------------------
# Which documents the site shows, and where (design D3)

GUIDES = [
    # (file in the checkout, address on the site, kind, label in the sidebar)
    ("docs/QUICKSTART.md", "start/", "start", "Quick start"),
    ("docs/MANUAL.md", "docs/manual/", "guide", "The manual"),
    ("vscode/README.md", "docs/vscode/", "guide", "The VS Code extension"),
    ("docs/divergences/DIVERGENCES-QB64PE.md", "docs/differences-qb64pe/", "guide", "Differences from QB64pe"),
    ("docs/divergences/DIVERGENCES-QB45.md", "docs/differences-qb45/", "guide", "Differences from QuickBASIC 4.5"),
    # Not docs/glossary/: that is the reference's glossary of BASIC terms, docs/reference/glossary.md.
    ("docs/GLOSSARY.md", "docs/compiler-glossary/", "guide", "Compiler glossary"),
    ("docs/PORTING-PDS.md", "docs/porting-pds/", "guide", "Porting from BASIC PDS 7.1"),
    ("CHANGELOG.md", "docs/changelog/", "guide", "What's new: the compiler"),
    ("vscode/CHANGELOG.md", "docs/changelog-vscode/", "guide", "What's new: the VS Code extension"),
]
# A shown document linked by its address on GitHub, as vscode/CHANGELOG.md links CHANGELOG.md: the file also
# ships in the extension's package, where a relative link leads nowhere. The site links its page instead. A link
# pinned to a tag or commit stays on GitHub: it names that version of the file, not the one the site shows.
GITHUB_FILE = re.compile(r"https://github\.com/" + re.escape(REPO) + r"/blob/main/([^#]+)(?:#(.*))?$")
LABELS = {src: label for src, _, _, label in GUIDES}
GUIDE_INDEX = "docs/guide/README.md"

# Where a listed document was before QB64Rust moved it (2026-11-30). A checkout from before the move, such as
# release 0.4.0 (main at 1a732ef), still has it there. The build takes the earlier place when the listed one is missing.
EARLIER = {
    "docs/divergences/DIVERGENCES-QB64PE.md": "docs/DIVERGENCES-QB64PE.md",
    "docs/divergences/DIVERGENCES-QB45.md": "docs/DIVERGENCES-QB45.md",
}

# The first release whose documentation the site keeps (design D12). Release 0.4.0 has no guide, and those before
# it have no reference.
FIRST_KEPT = (0, 5, 0)
# Up to this release every program of the documentation was in the language QB64pe takes.
LAST_FOR_QB64PE = (0, 5, 0)
# The page that lists the versions.
VERSIONS = "docs/versions/"


@dataclass
class Doc:
    src: str  # path in the checkout, with forward slashes
    addr: str  # address on the site: "docs/manual/"; "" is the home page
    kind: str  # start, guide, index, appendix, entry, chapter
    tokens: list = field(default_factory=list)
    anchors: set = field(default_factory=set)
    title: str = ""


def find_documents(checkout: Path) -> list[Doc]:
    """The documents the site shows, in a fixed order. Fails before anything is written."""
    if not (checkout / "docs").is_dir():
        raise BuildError(f"{checkout}: no docs folder here. Give the path of a QB64Rust checkout")
    docs = []
    for src, addr, kind, _ in GUIDES:
        if not (checkout / src).is_file() and src in EARLIER and (checkout / EARLIER[src]).is_file():
            src = EARLIER[src]
        if not (checkout / src).is_file():
            raise BuildError(f"{src}: missing from the checkout, and the site shows it")
        docs.append(Doc(src, addr, kind))
    ref = checkout / "docs" / "reference"
    if not (ref / "README.md").is_file():
        raise BuildError("docs/reference/README.md: missing from the checkout, and the site shows it")
    if not (ref / "inventory.json").is_file():
        raise BuildError("docs/reference/inventory.json: missing from the checkout, and the build needs it")
    for path in sorted(ref.rglob("*.md")):
        src = path.relative_to(checkout).as_posix()
        parts = path.relative_to(ref).parts
        if parts == ("README.md",):
            docs.append(Doc(src, "docs/", "index"))
        elif len(parts) == 1:
            docs.append(Doc(src, f"docs/{path.stem.lower()}/", "appendix"))
        elif len(parts) == 2 and parts[0] == "entries":
            docs.append(Doc(src, f"docs/reference/{path.stem}/", "entry"))
        elif len(parts) == 2 and parts[0] == "chapters":
            docs.append(Doc(src, f"docs/chapters/{path.stem}/", "chapter"))
        else:
            raise BuildError(f"{src}: the build does not know where a page from this folder goes")
    # The guide beside the reference (QB64Rust's docs/guide/, since 2026-12-03). An earlier checkout has none.
    guide = checkout / "docs" / "guide"
    if (guide / "README.md").is_file():
        for path in sorted(guide.rglob("*.md")):
            src = path.relative_to(checkout).as_posix()
            folder = path.parent if path.name == "README.md" else path.with_suffix("")
            docs.append(Doc(src, folder.relative_to(checkout).as_posix() + "/", "guide"))
    seen: dict[str, str] = {}
    for d in docs:
        if d.addr in seen:
            raise BuildError(f"{d.src} and {seen[d.addr]} would both be the page {d.addr}")
        seen[d.addr] = d.src
    return docs


# ---------------------------------------------------------------------------------------------------------
# Small helpers

def github_slug(text: str) -> str:
    """The anchor GitHub gives a heading: lower case, punctuation dropped, each space a hyphen."""
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def is_comment(s: str) -> bool:
    return s.lstrip().startswith("<!--")


def inline_text(tok) -> str:
    """The plain text of an inline token, as a reader sees it."""
    out = []
    for c in tok.children or []:
        if c.type in ("text", "code_inline"):
            out.append(c.content)
        elif c.type in ("softbreak", "hardbreak"):
            out.append(" ")
        elif c.type == "html_inline" and not is_comment(c.content):
            out.append(c.content)
    return "".join(out)


def first_sentence(text: str, limit: int = 160) -> str:
    text = " ".join(text.split())
    m = re.search(r"(?<=[.!?:])\s", text)
    if m:
        text = text[: m.start()]
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def root_of(addr: str) -> str:
    """The relative link from the page at addr to the site's root."""
    return "../" * addr.count("/") or "./"


def link(from_addr: str, to_addr: str) -> str:
    """The relative link from the page at from_addr to the address to_addr (which may hold a #)."""
    r = "../" * from_addr.count("/") + to_addr
    return r or "./"


def version_key(version: str) -> tuple[int, ...]:
    """A version's numbers, for comparing: "0.5.0" gives (0, 5, 0). A suffix such as "-dev" is left out."""
    return tuple(int(n) for n in re.findall(r"\d+", version.split("-")[0].split("+")[0]))


def fill(template: str, **values: str) -> str:
    """Put values into a template's {{name}} slots. A slot with no value is an error."""
    def put(m: re.Match) -> str:
        if m.group(1) not in values:
            raise BuildError(f"template slot {{{{{m.group(1)}}}}} has no value")
        return values[m.group(1)]
    return re.sub(r"\{\{(\w+)\}\}", put, template)


def template(name: str) -> str:
    return (HERE / "templates" / name).read_text(encoding="utf-8")


def git(checkout: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(checkout), *args], capture_output=True, text=True,
                           encoding="utf-8", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


# ---------------------------------------------------------------------------------------------------------
# BASIC code: colors, and a link from each known word to its page (design D5)

WORD_RE = re.compile(r"\$?[A-Za-z_][A-Za-z0-9_.]*(?:~?(?:%%|&&|##|[$%&!#`]))?")
NUM_RE = re.compile(r"&[HhOoBb][0-9A-Fa-f]+(?:~?(?:%%|&&|[%&]))?"
                    r"|(?:\d+\.?\d*|\.\d+)(?:[EeDd][+-]?\d+)?(?:~?(?:%%|&&|##|[%&!#]))?")


class Highlighter:
    def __init__(self, word_pages: dict[str, str]):
        self.pages = word_pages  # upper-case word -> page
        self.pairs: dict[str, list[tuple[str, str]]] = {}  # first word -> [(second word, whole word)]
        for w in word_pages:
            if " " in w:
                first, second = w.split(" ", 1)
                self.pairs.setdefault(first, []).append((second, w))

    def render(self, code: str, own_page: str, root: str) -> str:
        out: list[str] = []
        i, n = 0, len(code)

        def span(cls: str, text: str) -> None:
            out.append(f'<span class="{cls}">{html.escape(text, quote=False)}</span>')

        while i < n:
            ch = code[i]
            if ch == "'":
                j = code.find("\n", i)
                j = n if j < 0 else j
                span("c", code[i:j])
                i = j
                continue
            if ch == '"':
                j = i + 1
                while j < n and code[j] not in '"\n':
                    j += 1
                if j < n and code[j] == '"':
                    j += 1
                span("s", code[i:j])
                i = j
                continue
            if ch.isdigit() or (ch in ".&" and NUM_RE.match(code, i)):
                m = NUM_RE.match(code, i)
                if m:
                    span("n", m.group(0))
                    i = m.end()
                    continue
            m = WORD_RE.match(code, i)
            if m:
                word, end = m.group(0), m.end()
                upper = word.upper()
                if upper == "REM":
                    j = code.find("\n", i)
                    j = n if j < 0 else j
                    span("c", code[i:j])
                    i = j
                    continue
                for second, whole in self.pairs.get(upper, []):
                    m2 = re.compile(r"[ \t]+(" + WORD_RE.pattern + ")").match(code, end)
                    if m2 and m2.group(1).upper() == second:
                        word, end, upper = code[i:m2.end()], m2.end(), whole
                        break
                page = self.pages.get(upper)
                if page and page != own_page:
                    out.append(f'<a class="k" href="{root}docs/reference/{page}/">'
                               f"{html.escape(word, quote=False)}</a>")
                elif page:
                    span("k", word)
                else:
                    out.append(html.escape(word, quote=False))
                i = end
                continue
            out.append(html.escape(ch, quote=False))
            i += 1
        return "".join(out)


# ---------------------------------------------------------------------------------------------------------
# The search's word list (design D6). site.js does the same lookup in the browser.

def word_key(s: str) -> str:
    return re.sub(r"^_", "", re.sub(r"\s+", " ", s.strip().upper()).replace("$", ""))


def lookup_word(table: list[list[str]], query: str) -> list[str]:
    """The pages of the words a query names, the exact spelling first. table rows: [word, page, title]."""
    q, key = query.strip().upper(), word_key(query)
    hits = [row for row in table if word_key(row[0]) == key]
    hits.sort(key=lambda row: row[0] != q)
    pages: list[str] = []
    for row in hits:
        if row[1] not in pages:
            pages.append(row[1])
    return pages


# ---------------------------------------------------------------------------------------------------------
# The site

class Site:
    """The site made from one checkout: its documents, its pages and how they are written."""

    def __init__(self, checkout: Path, kept: bool = False):
        """Read the checkout's documents. kept says that it is an earlier version's."""
        self.checkout = checkout
        # A kept site is an earlier release's documentation, written into a folder of the current site that is
        # named by its version (site-build "Each earlier version's documentation is kept").
        self.kept = kept
        self.seconds = 0.0  # for a kept site: the time it took to read and write it
        self.current_addrs: set[str] = set()  # for a kept site: the addresses of the current site's pages
        self.earlier: list[Site] = []  # for the current site: the kept sites, the latest first
        self.tracked: set[str] = set()  # for a kept site: every file of its commit
        self.folders: set[str] = set()  # and every folder
        self.images: set[str] = set()  # pictures the pages show, by their path in the checkout
        self.docs = find_documents(checkout)
        self.by_src = {d.src: d for d in self.docs}
        for src, earlier in EARLIER.items():
            if src not in self.by_src:
                self.by_src[src] = self.by_src[earlier]
        self.inventory = json.loads((checkout / "docs/reference/inventory.json").read_text(encoding="utf-8"))
        self.read_state()
        self.md = self.make_markdown()
        self.parse_all()
        self.make_word_tables()
        self.read_index()
        self.highlighter = Highlighter(self.word_pages)

    # --- the checkout's version and git state (design D7)

    def read_state(self) -> None:
        """Read the checkout's version, commit and changes, and for a kept site the files of its commit."""
        pkg = self.checkout / "vscode" / "package.json"
        if not pkg.is_file():
            raise BuildError("vscode/package.json: missing from the checkout, and the build reads the version from it")
        self.version = json.loads(pkg.read_text(encoding="utf-8")).get("version") or ""
        if not self.version:
            raise BuildError("vscode/package.json: has no version")
        if self.kept and not re.fullmatch(r"\d+(\.\d+)*", self.version):
            raise BuildError(f"vscode/package.json: the version {self.version} cannot name the kept copy's folder")
        self.commit = None
        self.release = False
        self.dirty = False
        top = git(self.checkout, "rev-parse", "--show-toplevel")
        if top and Path(top).resolve() == self.checkout.resolve():
            self.commit = git(self.checkout, "rev-parse", "HEAD")
        if self.commit and self.kept:
            # A kept checkout holds only the folders the pages are made from (check_out).
            listed = git(self.checkout, "ls-tree", "-r", "-z", "--name-only", "HEAD")
            if not listed:
                raise BuildError(f"{self.checkout}: git could not list the files of its commit")
            self.tracked = set(listed.split("\0")) - {""}
            for name in self.tracked:
                while (name := posixpath.dirname(name)) and name not in self.folders:
                    self.folders.add(name)
        if self.commit:
            tags = (git(self.checkout, "tag", "--points-at", "HEAD") or "").split()
            self.release = f"v{self.version}" in tags
            paths = ([d.src for d in self.docs if d.kind in ("start", "guide")]
                     + ["docs/reference", "vscode/package.json"])
            self.dirty = bool(git(self.checkout, "status", "--porcelain", "--", *paths))

    def is_file(self, path: str) -> bool:
        """Whether the checkout's commit has this file, also when a kept checkout leaves it out."""
        return (self.checkout / path).is_file() or path in self.tracked

    def is_dir(self, path: str) -> bool:
        """Whether the checkout's commit has this folder, also when a kept checkout leaves it out."""
        return (self.checkout / path).is_dir() or path.rstrip("/") in self.folders

    def version_note(self) -> str:
        if self.commit and not self.release:
            note = (f"Documentation for version {self.version}, with changes made after it "
                    f"(commit {self.commit[:7]}).")
        else:
            note = f"Documentation for version {self.version}."
        if self.dirty:
            note += " Built from files that are not committed."
        return note

    def github(self, path: str, kind: str = "blob") -> str:
        return f"{GITHUB}/{kind}/{self.commit or 'main'}/{path}"

    # --- Markdown

    def make_markdown(self) -> MarkdownIt:
        md = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"])
        site = self

        def html_block(self, tokens, idx, options, env):
            c = tokens[idx].content
            return "" if is_comment(c) else f"<p>{html.escape(c.strip())}</p>\n"

        def html_inline(self, tokens, idx, options, env):
            c = tokens[idx].content
            return "" if is_comment(c) else html.escape(c)

        def fence(self, tokens, idx, options, env):
            tok = tokens[idx]
            lang = (tok.info.strip().split() or [""])[0].lower()
            if lang in ("qb64", "basic"):
                doc = env["doc"]
                own = doc.src.rsplit("/", 1)[-1][:-3] if doc.kind == "entry" else ""
                body = site.highlighter.render(tok.content, own, root_of(doc.addr))
                return f'<pre class="code basic"><code>{body}</code></pre>\n'
            cls = f"code {esc(lang)}" if lang else "code"
            return f'<pre class="{cls}"><code>{html.escape(tok.content, quote=False)}</code></pre>\n'

        md.add_render_rule("html_block", html_block)
        md.add_render_rule("html_inline", html_inline)
        md.add_render_rule("fence", fence)
        return md

    def parse_all(self) -> None:
        for d in self.docs:
            text = (self.checkout / d.src).read_text(encoding="utf-8")
            d.tokens = self.md.parse(text, {})
            counts: dict[str, int] = {}
            for i, t in enumerate(d.tokens):
                if t.type == "heading_open":
                    words = inline_text(d.tokens[i + 1])
                    base = github_slug(words)
                    k = counts.get(base, 0)
                    counts[base] = k + 1
                    slug = base if k == 0 else f"{base}-{k}"
                    t.attrSet("id", slug)
                    d.anchors.add(slug)
                    if t.tag == "h1" and not d.title:
                        d.title = words
            if not d.title:
                raise BuildError(f"{d.src}: has no # heading for its title")
        start = self.by_src["docs/QUICKSTART.md"]
        start.anchors |= {"downloads"}

    # --- words of the language

    def make_word_tables(self) -> None:
        words = self.inventory.get("words")
        if not isinstance(words, list) or not words:
            raise BuildError("docs/reference/inventory.json: has no list of words")
        entries = {d.src.rsplit("/", 1)[-1][:-3]: d for d in self.docs if d.kind == "entry"}
        self.entries = entries
        self.word_pages = {}
        self.page_words: dict[str, list[dict]] = {}
        for w in words:
            page = w.get("page")
            if page not in entries:
                raise BuildError(f"docs/reference/inventory.json: the word {w.get('word')} names the page "
                                 f"{page}, which is not in docs/reference/entries")
            self.word_pages[w["word"].upper()] = page
            self.page_words.setdefault(page, []).append(w)
        self.page_area: dict[str, str] = {}
        for page, d in entries.items():
            ws = self.page_words.get(page, [])
            own = [w for w in ws if w["word"].upper() == d.title.upper()]
            if own:
                self.page_area[page] = own[0]["area"]
            elif ws:
                self.page_area[page] = max({w["area"] for w in ws}, key=[w["area"] for w in ws].count)
            else:
                self.page_area[page] = "Other words"
        self.search_table = [[w["word"], w["page"], entries[w["page"]].title] for w in words]

    def area_pages(self, area: str) -> list[str]:
        pages = [p for p, a in self.page_area.items() if a == area]
        return sorted(pages, key=lambda p: (self.entries[p].title.lstrip("$_").upper(), self.entries[p].title))

    def areas(self) -> list[str]:
        order: list[str] = [label for label, _ in self.area_rows]
        for a in self.page_area.values():
            if a not in order:
                order.append(a)
        return order

    # --- links (site-build "Links between documents lead to pages")

    def resolve(self, doc: Doc, href: str, line: int) -> str:
        """The link a page writes for href in doc. Fails on a missing file or anchor."""
        m = GITHUB_FILE.match(href)
        if m and unquote(m.group(1)) in self.by_src:
            tdoc = self.by_src[unquote(m.group(1))]
            frag = unquote(m.group(2) or "")
            if frag and frag not in tdoc.anchors:
                raise BuildError(f"{doc.src}:{line}: link '{href}' names an anchor that {tdoc.src} does not have")
            return link(doc.addr, tdoc.addr) + ("#" + frag if frag else "")
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", href) or href.startswith("//"):
            return href
        path, _, frag = href.partition("#")
        frag = unquote(frag)
        if not path:
            if frag and frag not in doc.anchors:
                raise BuildError(f"{doc.src}:{line}: link '{href}' names an anchor this page does not have")
            return "#" + frag if frag else "#"
        target = posixpath.normpath(posixpath.join(posixpath.dirname(doc.src), unquote(path)))
        if target.startswith("../") or target == "..":
            raise BuildError(f"{doc.src}:{line}: link '{href}' leads out of the checkout")
        tdoc = self.by_src.get(target)
        if tdoc:
            if frag and frag not in tdoc.anchors:
                raise BuildError(f"{doc.src}:{line}: link '{href}' names an anchor that {target} does not have")
            return link(doc.addr, tdoc.addr) + ("#" + frag if frag else "")
        if self.is_file(target):
            return self.github(target) + ("#" + frag if frag else "")
        if self.is_dir(target):
            return self.github(target, "tree")
        raise BuildError(f"{doc.src}:{line}: link '{href}' names a file that does not exist")

    def target_doc(self, doc: Doc, href: str) -> Doc | None:
        path = href.partition("#")[0]
        target = posixpath.normpath(posixpath.join(posixpath.dirname(doc.src), unquote(path)))
        return self.by_src.get(target)

    def rewrite_links(self, doc: Doc) -> None:
        if getattr(doc, "rewritten", False):
            return
        doc.rewritten = True
        for t in doc.tokens:
            if t.type != "inline":
                continue
            line = (t.map[0] + 1) if t.map else 0
            for c in t.children or []:
                if c.type == "link_open":
                    c.attrSet("href", self.resolve(doc, c.attrGet("href") or "", line))
                elif c.type == "image":
                    src = c.attrGet("src") or ""
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(doc.src), unquote(src)))
                    if (not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", src) and target.lower().endswith(IMAGE_SUFFIXES)
                            and not target.startswith("../") and (self.checkout / target).is_file()):
                        # A picture the page shows is copied into the site at its path in the checkout.
                        self.images.add(target)
                        c.attrSet("src", link(doc.addr, target))
                    else:
                        c.attrSet("src", self.resolve(doc, src, line))

    def render(self, doc: Doc, tokens: list) -> str:
        return self.md.renderer.render(tokens, self.md.options, {"doc": doc})

    # --- where a page's rules come from (site-pages "A reference page shows where its rules come from")

    def take_sources(self, doc: Doc) -> list[tuple[str, list[str]]]:
        """The src: comments of a document, each with the start of the sentence it ends."""
        notes, said, heading = [], "", ""
        for i, t in enumerate(doc.tokens):
            if t.type == "heading_open":
                heading = inline_text(doc.tokens[i + 1])
            elif t.type == "paragraph_open":
                said = first_sentence(inline_text(doc.tokens[i + 1]))
            elif t.type == "table_open":
                said = f"The table under “{heading}”."
            elif t.type == "html_block":
                m = re.match(r"\s*<!--\s*src:(.*?)-->", t.content, re.S)
                if m:
                    notes.append((said, [s.strip() for s in m.group(1).split(";") if s.strip()]))
        return notes

    def source_link(self, doc: Doc, s: str) -> str:
        """One source of a rule, linked to its page or its file on GitHub when there is one."""
        label = f"<code>{html.escape(s, quote=False)}</code>"
        m = re.fullmatch(r"([DQ])-\d+", s)
        if m:
            target = ("docs/divergences/DIVERGENCES-QB64PE.md" if m.group(1) == "D"
                      else "docs/divergences/DIVERGENCES-QB45.md")
            return f'<a href="{link(doc.addr, self.by_src[target].addr)}">{label}</a>'
        m = re.fullmatch(r"read:\s*(.+?)(?::(\d+)(?:-(\d+))?)?", s)
        if m:
            path = m.group(1).replace("\\", "/")
            if self.is_file(path):
                lines = ""
                if m.group(2):
                    lines = f"#L{m.group(2)}" + (f"-L{m.group(3)}" if m.group(3) else "")
                return f'<a href="{esc(self.github(path) + lines)}">{label}</a>'
            return label
        m = re.fullmatch(r'([a-z0-9-]+(?:/[a-z0-9-]+)+)\s+"(.+)"', s)
        if m:
            spec = f"openspec/specs/{m.group(1)}/spec.md"
            if self.is_file(spec):
                return f'<a href="{esc(self.github(spec))}">{label}</a>'
            return label
        path = s.replace("\\", "/")
        for cand in (path, path + ".bas"):
            if self.is_file(cand):
                return f'<a href="{esc(self.github(cand))}">{label}</a>'
        if path and self.is_dir(path):
            return f'<a href="{esc(self.github(path, "tree"))}">{label}</a>'
        return label

    def sources_fold(self, doc: Doc) -> str:
        notes = self.take_sources(doc)
        if not notes:
            return ""
        items = "".join(
            f'<li><p class="said">{html.escape(said or "This page", quote=False)}</p>'
            f'<p class="from">{"; ".join(self.source_link(doc, s) for s in srcs)}</p></li>'
            for said, srcs in notes)
        n = len(notes)
        return (f'<details class="src" data-pagefind-ignore="all"><summary>Where each rule on this page '
                f'comes from ({n} source note{"s" if n != 1 else ""})</summary><ol>{items}</ol></details>')

    # --- the parts of a page

    def sections(self, tokens: list) -> tuple[list, list[tuple[str, str, list]]]:
        """A document's tokens split at its ## headings: (before the first, [(title, id, tokens)])."""
        pre: list = []
        secs: list[tuple[str, str, list]] = []
        for i, t in enumerate(tokens):
            if t.type == "heading_open" and t.tag == "h2" and t.level == 0:
                secs.append((inline_text(tokens[i + 1]), t.attrGet("id") or "", []))
            (secs[-1][2] if secs else pre).append(t)
        return pre, secs

    def toc(self, secs: list[tuple[str, str, list]]) -> str:
        if not secs:
            return ""
        items = "".join(f'<a href="#{esc(sid)}">{html.escape(title, quote=False)}</a>' for title, sid, _ in secs)
        return f'<h4>On this page</h4>{items}'

    def sidebar(self, doc: Doc) -> str:
        if doc.kind == "entry":
            return self.entry_sidebar(doc)

        def a(target: Doc | None, label: str, href: str | None = None) -> str:
            here = target is doc
            h = href if href is not None else link(doc.addr, target.addr)
            cur = ' class="here" aria-current="page"' if here else ""
            return f'<a href="{h}"{cur}>{html.escape(label, quote=False)}</a>'

        coming = [d for d in self.appendix_docs if d.src.rsplit("/", 1)[-1].startswith("coming-from")]
        others = [d for d in self.appendix_docs if d not in coming]
        out = ["<h4>Using QB64Rust</h4>"]
        for src in ("docs/QUICKSTART.md", "docs/MANUAL.md", "vscode/README.md"):
            out.append(a(self.by_src[src], LABELS[src]))
        if GUIDE_INDEX in self.by_src:
            out.append(a(self.by_src[GUIDE_INDEX], "The guide"))
        out += [a(d, d.title) for d in coming]
        out.append(a(self.by_src["docs/PORTING-PDS.md"], LABELS["docs/PORTING-PDS.md"]))
        out.append("<h4>The language, by chapter</h4>")
        out += [a(d, d.title) for d in self.chapter_docs]
        out.append("<h4>Reference</h4>")
        out.append(a(None, "Every word, by area", link(doc.addr, "docs/#by-area")))
        out += [a(d, d.title) for d in others]
        out.append("<h4>The project</h4>")
        for src in ("docs/divergences/DIVERGENCES-QB64PE.md", "docs/divergences/DIVERGENCES-QB45.md",
                    "docs/GLOSSARY.md", "CHANGELOG.md", "vscode/CHANGELOG.md"):
            out.append(a(self.by_src[src], LABELS[src]))
        return "".join(out)

    def entry_sidebar(self, doc: Doc) -> str:
        page = doc.src.rsplit("/", 1)[-1][:-3]
        area = self.page_area[page]
        out = ['<label class="sr" for="wordfilter">Filter the words</label>'
               '<input id="wordfilter" class="filter" type="search" placeholder="Filter words…" hidden>',
               f"<h4>{html.escape(area, quote=False)}</h4>", '<div class="wordlist">']
        for p in self.area_pages(area):
            d = self.entries[p]
            cur = ' class="word here" aria-current="page"' if d is doc else ' class="word"'
            out.append(f'<a href="{link(doc.addr, d.addr)}"{cur}>{html.escape(d.title, quote=False)}</a>')
        out.append("</div><h4>Other areas</h4>")
        for label in self.areas():
            if label != area:
                out.append(f'<a href="{link(doc.addr, "docs/#" + area_id(label))}">'
                           f"{html.escape(label, quote=False)}</a>")
        return "".join(out)

    # --- the index document, docs/reference/README.md

    def read_index(self) -> None:
        """Read the chapters, the appendices and the words by area from the index, before any link is
        rewritten. Each link must name a page."""
        index = self.by_src["docs/reference/README.md"]

        def doc_of(href: str) -> Doc:
            d = self.target_doc(index, href)
            if not d:
                raise BuildError(f"docs/reference/README.md: link '{href}' does not name a page of the site")
            return d
        self.chapter_docs = [doc_of(h) for h, _ in self.index_list("chapters")]
        self.appendix_docs = [doc_of(h) for h, _ in self.index_list("appendices")]
        self.area_rows = [(label, [(doc_of(h), text) for h, text in links])
                          for label, links in self.index_by_area()]

    def index_list(self, section_id: str) -> list[tuple[str, str]]:
        """The (href, text) of each link in a ## section of docs/reference/README.md."""
        index = self.by_src["docs/reference/README.md"]
        _, secs = self.sections(index.tokens)
        for _, sid, toks in secs:
            if sid == section_id:
                found = []
                for t in toks:
                    if t.type == "inline":
                        kids = t.children or []
                        for j, c in enumerate(kids):
                            if c.type == "link_open":
                                text = kids[j + 1].content if j + 1 < len(kids) else ""
                                found.append((c.attrGet("href") or "", text))
                return found
        raise BuildError(f"docs/reference/README.md: has no section '{section_id}', which the documentation's "
                         f"front page is made from")

    def index_by_area(self) -> list[tuple[str, list[tuple[str, str]]]]:
        """The bullets of README.md's "By area": (area, [(href, word)])."""
        index = self.by_src["docs/reference/README.md"]
        _, secs = self.sections(index.tokens)
        for _, sid, toks in secs:
            if sid == "by-area":
                rows = []
                for t in toks:
                    if t.type != "inline":
                        continue
                    kids = t.children or []
                    label, links = "", []
                    for j, c in enumerate(kids):
                        if c.type == "strong_open" and j + 1 < len(kids):
                            label = kids[j + 1].content
                        elif c.type == "link_open":
                            text = "".join(k.content for k in kids[j + 1:j + 3] if k.type in ("text", "code_inline"))
                            links.append((c.attrGet("href") or "", text))
                    if label:
                        rows.append((label, links))
                return rows
        raise BuildError("docs/reference/README.md: has no section 'By area', which the documentation's front "
                         "page is made from")

    # --- pages

    def page(self, addr: str, title: str, description: str, body: str, nav: str = "") -> str:
        """A whole page: body inside the site's frame, with the line at the top of a kept page."""
        root = root_of(addr)

        def here(name: str) -> str:
            return ' class="here" aria-current="page"' if name == nav else ""
        # top is the whole site's root: its style, its script and its search. A kept page is one folder below it.
        top, banner, robots = root, "", ""
        if self.kept:
            top = "../" * (addr.count("/") + 1)
            # The search covers the current documentation only, so a kept page is not indexed.
            body = body.replace(" data-pagefind-body", "")
            now = addr if addr in self.current_addrs else "docs/"
            language = (' <span class="language">Its programs are written in the language QB64pe takes.</span>'
                        if version_key(self.version) <= LAST_FOR_QB64PE else "")
            banner = (f'<div class="kept" role="note"><div class="wrap">Documentation for QB64Rust '
                      f'{esc(self.version)}, an earlier version.{language} '
                      f'<a href="{top}{now}">The current documentation</a> · '
                      f'<a href="{top}{VERSIONS}">All versions</a></div></div>')
            # A search engine on the web is asked to show the current page, not one of its earlier versions.
            robots = '<meta name="robots" content="noindex">\n'
        return fill(template("base.html"),
                    title=esc(title), description=esc(description), root=root, top=top, banner=banner, robots=robots,
                    body=body,
                    here_start=here("start"), here_docs=here("docs"), here_ref=here("ref"),
                    version=esc(self.version), version_note=esc(self.version_note()),
                    releases=f"{GITHUB}/releases", issues=f"{GITHUB}/issues", github=GITHUB)

    def doc_page(self, doc: Doc) -> str:
        self.rewrite_links(doc)
        pre, secs = self.sections(doc.tokens)
        badges, crumbs = "", ""
        if doc.kind == "entry":
            secs = reorder_entry(secs)
            badges = self.badges(doc, secs)
            page = doc.src.rsplit("/", 1)[-1][:-3]
            area = self.page_area[page]
            crumbs = (f'<a href="{link(doc.addr, "docs/")}">Documentation</a> › '
                      f'<a href="{link(doc.addr, "docs/#by-area")}">Language reference</a> › '
                      f'<a href="{link(doc.addr, "docs/#" + area_id(area))}">{html.escape(area, quote=False)}</a>')
        elif doc.kind == "chapter":
            crumbs = (f'<a href="{link(doc.addr, "docs/")}">Documentation</a> › '
                      f'<a href="{link(doc.addr, "docs/#chapters")}">Chapters</a>')
        elif doc.src.startswith("docs/guide/") and doc.src != GUIDE_INDEX:
            crumbs = (f'<a href="{link(doc.addr, "docs/")}">Documentation</a> › '
                      f'<a href="{link(doc.addr, self.by_src[GUIDE_INDEX].addr)}">The guide</a>')
        else:
            crumbs = f'<a href="{link(doc.addr, "docs/")}">Documentation</a>'
        # The title, then the badges, then the rest of what comes before the first ## heading.
        h1_end = next((i for i, t in enumerate(pre) if t.type == "heading_close" and t.tag == "h1"), -1)
        content = [self.render(doc, pre[:h1_end + 1]), badges, self.render(doc, pre[h1_end + 1:])]
        for _, sid, toks in secs:
            content.append(f'<section class="sec sec-{esc(sid)}">{self.render(doc, toks)}</section>')
        body = fill(template("doc.html"),
                    sidebar=self.sidebar(doc), crumbs=crumbs, content="".join(content),
                    sources=self.sources_fold(doc), prevnext=self.prevnext(doc), toc=self.toc(secs),
                    h1class="word" if doc.kind == "entry" else "plain")
        summary = next((first_sentence(inline_text(pre[i + 1])) for i, t in enumerate(pre)
                        if t.type == "paragraph_open"), doc.title)
        nav = "ref" if doc.kind == "entry" else "docs"
        return self.page(doc.addr, f"{doc.title} · QB64Rust", summary, body, nav)

    def badges(self, doc: Doc, secs: list) -> str:
        page = doc.src.rsplit("/", 1)[-1][:-3]
        ws = self.page_words.get(page, [])
        own = [w for w in ws if w["word"].upper() == doc.title.upper()] or ws
        kinds: list[str] = []
        for w in own:
            for k in w.get("kinds", []):
                if k not in kinds:
                    kinds.append(k)
        out = [f'<span class="badge">{html.escape(k.capitalize(), quote=False)}</span>' for k in kinds]
        for title, _, toks in secs:
            if title == "Availability":
                para = next((inline_text(toks[i + 1]) for i, t in enumerate(toks) if t.type == "paragraph_open"), "")
                phrase = re.split(r"[.,:;]", para, 1)[0].strip()
                if phrase:
                    cls = {"Supported": "ok", "Rejected": "no"}.get(phrase, "unknown")
                    out.append(f'<span class="badge {cls}">{html.escape(phrase, quote=False)}</span>')
        return f'<div class="badges">{"".join(out)}</div>' if out else ""

    def prevnext(self, doc: Doc) -> str:
        if doc.kind != "entry":
            return ""
        page = doc.src.rsplit("/", 1)[-1][:-3]
        pages = self.area_pages(self.page_area[page])
        i = pages.index(page)
        parts = []
        if i > 0:
            d = self.entries[pages[i - 1]]
            parts.append(f'<a href="{link(doc.addr, d.addr)}"><span>Previous</span>{html.escape(d.title, quote=False)}</a>')
        else:
            parts.append("<span></span>")
        if i + 1 < len(pages):
            d = self.entries[pages[i + 1]]
            parts.append(f'<a class="next" href="{link(doc.addr, d.addr)}"><span>Next</span>'
                         f"{html.escape(d.title, quote=False)}</a>")
        return f'<nav class="prevnext" aria-label="Words of this area">{"".join(parts)}</nav>'

    def home_page(self) -> str:
        chips = []
        for label, w in HOME_WORDS:
            page = self.word_pages.get(w)
            if not page:
                raise BuildError(f"the home page links the word {w}, which has no reference page")
            chips.append(f'<a href="docs/reference/{page}/">{html.escape(label, quote=False)}</a>')
        n_entries = sum(1 for d in self.docs if d.kind == "entry")
        body = fill(template("home.html"), version=esc(self.version), entries=str(n_entries),
                    changelog=link("", self.by_src["CHANGELOG.md"].addr),
                    chapters=str(sum(1 for d in self.docs if d.kind == "chapter")), chips="".join(chips))
        return self.page("", "QB64Rust: write, run and debug QB64 programs",
                         "QB64Rust is a new compiler, editor support and debugger for QB64 programs.", body)

    def docs_home(self) -> str:
        """The documentation's front page."""
        index = self.by_src["docs/reference/README.md"]
        self.rewrite_links(index)
        pre, secs = self.sections(index.tokens)
        h1_end = next((i for i, t in enumerate(pre) if t.type == "heading_close" and t.tag == "h1"), -1)
        intro = self.render(index, pre[h1_end + 1:])
        chapters = [f'<li><a href="{link("docs/", d.addr)}">{html.escape(d.title, quote=False)}</a></li>'
                    for d in self.chapter_docs]
        chapters_text = ""
        for _, sid, toks in secs:
            if sid == "chapters":
                chapters_text = " ".join(inline_text(toks[i + 1]) for i, t in enumerate(toks)
                                         if t.type == "paragraph_open" and t.level == 0 and not t.hidden)
        areas = []
        for label, links in self.area_rows:
            chips = "".join(f'<a href="{link("docs/", d.addr)}">{html.escape(text, quote=False)}</a>'
                            for d, text in links)
            areas.append(f'<h3 id="{area_id(label)}" class="area">{html.escape(label, quote=False)}</h3>'
                         f'<div class="words">{chips}</div>')
        appendices = [f'<li><a href="{link("docs/", d.addr)}">{html.escape(d.title, quote=False)}</a></li>'
                      for d in self.appendix_docs]
        n_pages = sum(1 for d in self.docs if d.kind in ("entry", "chapter", "guide", "appendix", "start"))
        n_entries = sum(1 for d in self.docs if d.kind == "entry")
        earlier = ""
        if self.kept:
            # The kept pages are not indexed, so the count of this copy's pages would say what search does not do.
            search_hint = ('<p class="hint">On this page and the pages below it, search finds the current '
                           'documentation. Press <kbd>/</kbd> on any page to search.</p>')
        else:
            search_hint = (f'<p class="hint">Search covers the quick start, the manual, the {len(chapters)} chapters '
                           f'and all {n_entries} reference pages: {n_pages} pages in all. Press <kbd>/</kbd> on '
                           f'any page to search.</p>')
        if self.earlier:
            earlier = (f'<p class="hint">This is the documentation of version {esc(self.version)}. That of each '
                       f'earlier version is kept: <a href="{link("docs/", VERSIONS)}">all versions</a>.</p>')
        body = fill(template("docs-home.html"), search_hint=search_hint, earlier=earlier,
                    sidebar=self.sidebar(index), intro=intro, chapters_text=html.escape(chapters_text, quote=False),
                    chapters="".join(chapters), areas="".join(areas), appendices="".join(appendices),
                    start=link("docs/", "start/"), manual=link("docs/", "docs/manual/"),
                    from_qb64pe=link("docs/", "docs/coming-from-qb64pe/"),
                    from_qb45=link("docs/", "docs/coming-from-qb45/"))
        return self.page("docs/", "Documentation · QB64Rust",
                         "The documentation of QB64Rust: the quick start, the manual and the language reference.",
                         body, "docs")

    def versions_page(self) -> str:
        """The list of the versions whose documentation the site holds, the latest first."""
        # A checkout with changes made after its release is listed beside that release, so its name says so.
        released = any(old.version == self.version for old in self.earlier)
        later = ", with changes made after it" if released else ""
        rows = [f'<li><a href="{link(VERSIONS, "docs/")}">Version {esc(self.version)}{later}</a>: the current '
                f'documentation</li>']
        for old in self.earlier:
            note = (": its programs are written in the language QB64pe takes"
                    if version_key(old.version) <= LAST_FOR_QB64PE else "")
            rows.append(f'<li><a href="{link(VERSIONS, f"{old.version}/docs/")}">Version {esc(old.version)}</a>'
                        f'{note}</li>')
        content = ("<h1>All versions</h1><p>The documentation of each version of QB64Rust, as it was when that "
                   "version was released. Search finds the current documentation only.</p>"
                   f"<ul>{''.join(rows)}</ul>")
        body = fill(template("doc.html"), sidebar=self.sidebar(Doc("", VERSIONS, "versions")),
                    crumbs=f'<a href="{link(VERSIONS, "docs/")}">Documentation</a>', content=content, sources="",
                    prevnext="", toc="", h1class="plain").replace(" data-pagefind-body", "")
        return self.page(VERSIONS, "All versions · QB64Rust", "The documentation of each version of QB64Rust.",
                         body, "docs")

    def start_page(self) -> str:
        doc = self.by_src["docs/QUICKSTART.md"]
        self.rewrite_links(doc)
        pre, secs = self.sections(doc.tokens)
        if len(secs) != 4:
            raise BuildError("docs/QUICKSTART.md: the Get started page expects four ## sections (choosing a "
                             "download, VS Code, the compiler on its own, next steps); it has "
                             f"{len(secs)}: " + ", ".join(t for t, _, _ in secs))
        h1_end = next((i for i, t in enumerate(pre) if t.type == "heading_close" and t.tag == "h1"), -1)
        intro = self.render(doc, pre[h1_end + 1:])
        # Section 1: its words, with the table of downloads replaced by the buttons.
        s1_title, s1_id, s1 = secs[0]
        kept, skip = [], False
        for t in s1[3:]:
            if t.type == "table_open":
                skip = True
            if not skip:
                kept.append(t)
            if t.type == "table_close":
                skip = False
        v = self.version
        files = {
            "win-vsix": f"qb64rust-win32-x64-{v}.vsix", "linux-vsix": f"qb64rust-linux-x64-{v}.vsix",
            "win-zip": f"qb64rust-win-x64-{v}.zip", "linux-tar": f"qb64rust-linux-x64-{v}.tar.gz",
        }
        base = f"{GITHUB}/releases/download/v{v}/"
        downloads = fill(template("downloads.html"), version=esc(v),
                         **{k.replace("-", "_"): esc(base + f) for k, f in files.items()},
                         **{k.replace("-", "_") + "_name": esc(f) for k, f in files.items()},
                         releases=f"{GITHUB}/releases/tag/v{esc(v)}")
        first = (f'<section class="choose" id="{esc(s1_id)}"><h2 id="downloads">{html.escape(s1_title, quote=False)}</h2>'
                 f"{downloads}{self.render(doc, kept)}</section>")
        panels = []
        for title, sid, toks in secs[1:3]:
            label = re.sub(r"^\d+\.\s*", "", title)
            panels.append(f'<section class="tabpanel" id="{esc(sid)}" data-tab-label="{esc(label)}">'
                          f"{self.steps(doc, toks)}</section>")
        last = secs[3][2]
        body = fill(template("start.html"), intro=intro, choose=first,
                    panels="".join(panels), next=f'<section class="sec">{self.render(doc, last)}</section>')
        return self.page("start/", "Get started · QB64Rust",
                         first_sentence(re.sub(r"<[^>]+>", "", intro)), body, "start")

    def steps(self, doc: Doc, toks: list) -> str:
        """A ## section of the quick start, each ### heading in it a numbered step."""
        head, steps = [], []
        for t in toks:
            if t.type == "heading_open" and t.tag == "h3":
                steps.append([])
            (steps[-1] if steps else head).append(t)
        out = [self.render(doc, head)]
        if steps:
            out.append('<ol class="steps">' + "".join(f"<li>{self.render(doc, s)}</li>" for s in steps) + "</ol>")
        return "".join(out)

    # --- writing it all

    def all_pages(self) -> dict[str, str]:
        """Every page of the site, by its address."""
        pages: dict[str, str] = {"": self.home_page(), "docs/": self.docs_home(), "start/": self.start_page()}
        for d in self.docs:
            if d.kind in ("guide", "appendix", "entry", "chapter"):
                pages[d.addr] = self.doc_page(d)
        if self.earlier:
            if VERSIONS in pages:
                raise BuildError(f"{VERSIONS} is already a page of the site, and the list of versions goes there")
            pages[VERSIONS] = self.versions_page()
        return pages

    def write_pages(self, pages: dict[str, str], folder: Path) -> None:
        """The pages, and the pictures they show, under folder."""
        for addr, text in pages.items():
            path = folder / addr / "index.html"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
        for src in sorted(self.images):
            (folder / src).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.checkout / src, folder / src)

    def build(self, out: Path, search: bool = True, earlier: list[Site] | None = None) -> dict:
        """Write the site into out. earlier holds the kept sites, each written into the folder its version names."""
        # Checked before any page is made, so that a wrong release fails at once.
        for old in earlier or []:
            if not old.kept:
                raise BuildError("the earlier documentation must be read as a kept site")
            # A later release, or the same release published again, would keep a copy that is not earlier. The same
            # version is allowed when the current checkout is not that release: the changes made after it.
            older, newer = version_key(old.version), version_key(self.version)
            if older > newer or (older == newer and self.release):
                raise BuildError(f"the earlier documentation is version {old.version}, which is not earlier "
                                 f"than the current version {self.version}")
        self.earlier = sorted(earlier or [], key=lambda old: version_key(old.version), reverse=True)
        versions = [old.version for old in self.earlier]
        if len(set(versions)) < len(versions):
            raise BuildError(f"two earlier checkouts have the same version: {', '.join(versions)}")
        pages = self.all_pages()
        kept: dict[str, dict[str, str]] = {}
        for old in self.earlier:
            if any(addr.startswith(f"{old.version}/") for addr in pages):
                raise BuildError(f"the kept copy's folder {old.version}/ is already a page of the site")
            start = time.perf_counter()
            old.current_addrs = set(pages)
            try:
                kept[old.version] = old.all_pages()
            except BuildError as e:
                raise BuildError(f"version {old.version}: {e}") from e
            old.seconds += time.perf_counter() - start
        prepare_output(out)
        self.write_pages(pages, out)
        for old in self.earlier:
            start = time.perf_counter()
            old.write_pages(kept[old.version], out / old.version)
            old.seconds += time.perf_counter() - start
        shutil.copytree(HERE / "static", out / "static")
        (out / "words.json").write_text(json.dumps(self.search_table, ensure_ascii=False), encoding="utf-8")
        (out / ".nojekyll").write_text("", encoding="utf-8")
        check_site_links(out)
        indexed = None
        n_docs = sum(1 for d in self.docs if d.kind in ("guide", "appendix", "entry", "chapter", "start"))
        if search:
            indexed = run_pagefind(out, n_docs)
        check_private(out, [self.checkout, out] + [old.checkout for old in self.earlier])
        return {"pages": len(pages), "documentation_pages": n_docs, "indexed": indexed,
                "kept": {v: len(p) for v, p in kept.items()}}


# The word chips of the home page: (what the chip says, the inventory's word whose page it opens).
HOME_WORDS = [("LEFT$", "LEFT$"), ("PRINT USING", "PRINT USING"), ("SELECT CASE", "SELECT"),
              ("_LOADIMAGE", "_LOADIMAGE"), ("_PUTIMAGE", "_PUTIMAGE"), ("_SNDPLAY", "_SNDPLAY"),
              ("_KEYHIT", "_KEYHIT"), ("DIM", "DIM"), ("OPEN", "OPEN"), ("_MOUSEX", "_MOUSEX"),
              ("$INCLUDE", "$INCLUDE")]


def area_id(label: str) -> str:
    return "area-" + github_slug(label)


def reorder_entry(secs: list) -> list:
    """A reference page's sections with "Example" moved after Syntax, Arguments and Result (design D4)."""
    ex = [s for s in secs if s[0] == "Example"]
    if not ex:
        return secs
    rest = [s for s in secs if s[0] != "Example"]
    at = 0
    for i, s in enumerate(rest):
        if s[0] in ("Syntax", "Arguments", "Result"):
            at = i + 1
    return rest[:at] + ex + rest[at:]


def earlier_tags(tags: list[str], version: str, release: bool) -> list[str]:
    """The release tags whose documentation is kept beside version: the last of each 0.x from FIRST_KEPT on.

    When version is a release, its own 0.x is left out, since the current site shows it. When it is not, the
    checkout has changes made after its version, and that version's release is kept too.
    """
    now = version_key(version)
    last: dict[tuple[int, ...], str] = {}
    for tag in tags:
        if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
            continue
        key = version_key(tag)
        if key < FIRST_KEPT or key > now or (release and key[:2] == now[:2]):
            continue
        if key[:2] not in last or key > version_key(last[key[:2]]):
            last[key[:2]] = tag
    return sorted(last.values(), key=version_key)


def check_out(checkout: Path, tag: str, folder: Path) -> None:
    """Check tag out of the checkout's repository into folder, with only what the pages are made from.

    The clone shares the repository's objects, and leaves the checkout itself as it is.
    """
    for args in (["clone", "--quiet", "--shared", "--no-checkout", str(checkout.resolve()), str(folder)],
                 ["-C", str(folder), "sparse-checkout", "set", "docs", "vscode"],
                 ["-C", str(folder), "-c", "advice.detachedHead=false", "checkout", "--quiet", tag]):
        r = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            raise BuildError(f"{tag}: git could not check it out:\n{r.stderr.strip()}")


def read_earlier(site: Site, folder: Path) -> list[Site]:
    """The kept site of each earlier version, read from a checkout of its tag that is made in folder."""
    tags = earlier_tags((git(site.checkout, "tag") or "").split(), site.version, site.release)
    if not tags:
        raise BuildError(f"{site.checkout}: has no tag of a release from 0.5.0 on that is earlier than "
                         f"{site.version}. When the checkout lacks its tags, fetch them: git fetch --tags")
    sites = []
    for tag in tags:
        start = time.perf_counter()
        check_out(site.checkout, tag, folder / tag)
        try:
            old = Site(folder / tag, kept=True)
        except BuildError as e:
            raise BuildError(f"{tag}: {e}") from e
        old.seconds = time.perf_counter() - start
        sites.append(old)
    return sites


def prepare_output(out: Path) -> None:
    """Empty the output folder, refusing a folder that holds files and was not written by a build."""
    if out.exists():
        if any(out.iterdir()) and not (out / MARKER).exists():
            raise BuildError(f"{out}: holds files that no build wrote; give an empty or new folder")
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / MARKER).write_text("Written by build.py. The next build empties this folder.\n", encoding="utf-8")


def check_site_links(out: Path) -> None:
    """Every link inside the site leads to a page, and every #anchor to an id on it."""
    ids: dict[Path, set] = {}

    def ids_of(p: Path) -> set:
        if p not in ids:
            ids[p] = set(re.findall(r'\bid="([^"]+)"', p.read_text(encoding="utf-8")))
        return ids[p]

    problems = []
    for page in sorted(out.rglob("*.html")):
        text = page.read_text(encoding="utf-8")
        for m in re.finditer(r'\b(?:href|src)="([^"]*)"', text):
            url = html.unescape(m.group(1))
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", url) or url.startswith("//"):
                continue
            path, _, frag = url.partition("#")
            target = page if not path else (page.parent / unquote(path))
            if path.endswith("/") or (path and target.is_dir()):
                target = target / "index.html"
            rel = page.relative_to(out).as_posix()
            if not target.is_file():
                problems.append(f"{rel}: link '{url}' leads to no file")
            elif frag and target.suffix == ".html" and unquote(frag) not in ids_of(target):
                problems.append(f"{rel}: link '{url}' names an id the page does not have")
    if problems:
        raise BuildError("links inside the site lead nowhere:\n  " + "\n  ".join(problems[:30]))


def run_pagefind(out: Path, expected: int) -> int | None:
    r = subprocess.run([sys.executable, "-m", "pagefind", "--site", str(out)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode:
        raise BuildError("Pagefind failed:\n" + r.stdout + r.stderr)
    m = re.search(r"Indexed (\d+) page", r.stdout)
    if not m:
        return None
    n = int(m.group(1))
    if n != expected:
        raise BuildError(f"Pagefind indexed {n} pages, but the build wrote {expected} documentation pages")
    return n


def check_private(out: Path, folders: list[Path]) -> None:
    """No path of the machine that built the site is in its text files (site-build "Nothing private")."""
    needles = set()
    for f in folders + [Path.home()]:
        p = str(f.resolve())
        needles |= {p.lower(), p.replace("\\", "/").lower()}
    host = socket.gethostname().lower()
    found = []
    for path in out.rglob("*"):
        if path.suffix not in (".html", ".css", ".js", ".json", ".txt", ".xml"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace").lower()
        for n in needles:
            if n and n in text:
                found.append(f"{path.relative_to(out).as_posix()}: holds the path {n}")
        if len(host) >= 4 and re.search(r"(?<![\w-])" + re.escape(host) + r"(?![\w-])", text):
            found.append(f"{path.relative_to(out).as_posix()}: holds the machine's name")
    if found:
        raise BuildError("the built site holds private details:\n  " + "\n  ".join(found[:20]))


def serve(out: Path, port: int, base: str) -> None:
    """Serve the site on 127.0.0.1 only, under /base/ when base is given."""
    prefix = "/" + base.strip("/") + "/" if base.strip("/") else "/"

    class Handler(http.server.SimpleHTTPRequestHandler):
        extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                          ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
                          ".json": "application/json", ".wasm": "application/wasm", ".html": "text/html"}

        def translate_path(self, path: str) -> str:
            p = path.split("?", 1)[0].split("#", 1)[0]
            if not p.startswith(prefix):
                return str(out / "__no_such_file__")
            return super().translate_path("/" + p[len(prefix):])

        def log_message(self, fmt: str, *args) -> None:
            pass

    handler = functools.partial(Handler, directory=str(out))
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        print(f"Serving the site at http://127.0.0.1:{httpd.server_address[1]}{prefix}  (Ctrl+C stops it)",
              flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


def main(argv: list[str] | None = None) -> int:
    """Run the command line; returns the exit code."""
    ap = argparse.ArgumentParser(description="Build QB64Rust's website from a QB64Rust checkout.")
    ap.add_argument("checkout", help="the QB64Rust checkout, such as ..\\QB64Rust")
    ap.add_argument("--out", default=str(HERE / "_site"), help="the output folder (default: _site)")
    ap.add_argument("--serve", action="store_true", help="serve the site on 127.0.0.1 after building it")
    ap.add_argument("--port", type=int, default=8000, help="the preview's port (default: 8000)")
    ap.add_argument("--base", default="", help="serve the site under this sub-folder, such as 'sub'")
    ap.add_argument("--no-search", action="store_true", help="leave out the search index")
    ap.add_argument("--all-versions", action="store_true",
                    help="keep the documentation of each earlier release from 0.5.0 on, read from the checkout's tags")
    args = ap.parse_args(argv)
    try:
        site = Site(Path(args.checkout))
        with tempfile.TemporaryDirectory(prefix="qb64rust-site-", ignore_cleanup_errors=True) as tmp:
            earlier = read_earlier(site, Path(tmp)) if args.all_versions else []
            result = site.build(Path(args.out), search=not args.no_search, earlier=earlier)
    except BuildError as e:
        print(f"build.py: error: {e}", file=sys.stderr)
        return 1
    print(f"Built {result['pages']} pages ({result['documentation_pages']} documentation pages"
          + (f", {result['indexed']} indexed for search" if result["indexed"] is not None else "")
          + f"). {site.version_note()}")
    for old in site.earlier:
        print(f"Kept {result['kept'][old.version]} pages of version {old.version} in {old.version}/ "
              f"({old.seconds:.1f} s).")
    if args.serve:
        serve(Path(args.out), args.port, args.base)
    return 0


if __name__ == "__main__":
    sys.exit(main())
