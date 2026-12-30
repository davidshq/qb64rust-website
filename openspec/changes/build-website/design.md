# Design

## Context

See `proposal.md` for why. What shapes the approach:

- **The source is Markdown in another repo.** QB64Rust's `docs\` is written for GitHub: links between `.md`
  files with GitHub's heading anchors (`MANUAL.md#on-linux`), tables, fenced code. Measured on 2026-11-26: the
  fences are `text` (749), `qb64` (337), `toml` (10), `json` (4) and `basic` (2); there is one image and no
  raw HTML block in the reference pages.
- **The reference pages carry data in HTML comments**: `<!-- src: … -->` after each rule, and
  `<!-- begin generated: syntax|availability|example:<id> -->` blocks. A plain Markdown renderer drops them.
- **`docs\reference\inventory.json` lists 545 words**, each with its `page` and its `area`. It is written by
  QB64Rust's `tools\reference\reference.py render`.
- **QB64Rust already checks the reference's links** (`reference.py --check`). The manual, the quick start and
  the extension's README have no such check.
- **The look is settled** by the four mockups in `mockups\`: `site.css`, `index.html`, `start.html`,
  `docs.html`, `reference-left-str.html`.
- **The rules of `..\QB64Rust\AGENTS.md` hold here**: nothing private in the repo, nothing staged by Claude,
  American spelling, plain writing. A program on the host may listen on `127.0.0.1` only.

## Goals / Non-Goals

**Goals:**

- One Python file a person can read in a sitting, with no framework under it.
- No hand copy of any document: a change of `docs\` reaches the site by building again.
- A build that fails loudly on a broken link or a document it cannot place.
- Pages that work with scripts off, except search and the tabs' hiding.

**Non-Goals:**

- A general static site generator. The build knows these documents and no others.
- Incremental builds. 450 small pages build in seconds.
- Changing how QB64Rust's documents are written.

## Decisions

### D1. One Python program, `build.py`, with string templates

`build.py` reads the checkout, renders each document and writes `_site\`. Templates are HTML files in
`templates\` with `{{name}}` slots, filled by a ten-line function that fails on a slot with no value:
`base.html` (top bar, footer), `home.html`, `start.html`, `docs-home.html`, `doc.html`, `downloads.html`.
`static\` holds `site.css` and `site.js` and is copied as it is. Python's `string.Template` was the first plan;
its `$name` slots clash with the `$` of words such as `LEFT$` in the templates' text.

*Why not Jinja2:* five templates with a handful of slots need no loops in the template. The lists (sidebar,
chips) are built in Python, where they can be tested.

*Alternatives the user turned down on 2026-11-26:* Starlight, mdBook, Zola, MkDocs Material.

### D2. Markdown with `markdown-it-py`, pinned

`markdown-it-py` 4.3.0 (PyPI, needs Python 3.10 or later) parses CommonMark and has a `gfm-like` preset with
tables (its documentation, "Using markdown_it"). The build uses the `commonmark` preset with `table` and
`strikethrough` enabled, and `html` on so that comments survive to the build's own pass.

*Why not Python-Markdown:* it is not CommonMark, and GitHub renders these files as CommonMark. Nested lists and
code inside lists differ between the two.

Heading anchors are made by the build with GitHub's rule (lower case, spaces to `-`, punctuation dropped, a
`-1` suffix for a repeat), since every existing link uses GitHub's anchors. A test holds the anchors of
`MANUAL.md` and `vscode\README.md` that other documents link to.

### D3. The address of each page

Each page is a folder with an `index.html`, so addresses have no `.html`:

| Document | Address |
|---|---|
| home | `/` |
| `docs\QUICKSTART.md` | `/start/` |
| documentation front page | `/docs/` |
| `docs\MANUAL.md` | `/docs/manual/` |
| `vscode\README.md` | `/docs/vscode/` |
| `docs\divergences\DIVERGENCES-QB64PE.md`, `DIVERGENCES-QB45.md` (in `docs\` before 2026-11-30) | `/docs/differences-qb64pe/`, `/docs/differences-qb45/` |
| `docs\GLOSSARY.md`, `PORTING-PDS.md` | `/docs/compiler-glossary/` (`/docs/glossary/` until 2026-12-03, now the reference's glossary of BASIC terms), `/docs/porting-pds/` |
| `CHANGELOG.md`, `vscode\CHANGELOG.md` | `/docs/changelog/`, `/docs/changelog-vscode/` |
| `docs\guide\README.md`, `docs\guide\<folder>\<name>.md` (since 2026-12-03) | `/docs/guide/`, `/docs/guide/<folder>/<name>/` |
| `docs\reference\entries\<page>.md` | `/docs/reference/<page>/` |
| `docs\reference\chapters\<name>.md` | `/docs/chapters/<name>/` |
| `docs\reference\<other>.md` | `/docs/<other>/` |
| `docs\reference\README.md` | not a page of its own: `/docs/` is made from it |
| a picture a page shows, such as `docs\guide\tutorial\gem-hunt.png` (since 2026-12-03) | its path in the checkout, `/docs/guide/tutorial/gem-hunt.png` |

Every link the build writes is relative to the page it is on (`../../start/`), so the site works under
`/<repo>/` on GitHub Pages, under a domain, and from a local server, with no base setting.

### D4. A reference page is rendered in sections

The build splits an entry at its `##` headings, then:

- moves "Example" to follow "Result" (or "Arguments", or "Syntax", whichever is last present);
- reads the first word of the `availability` block for the badge, and the entry's `kinds` in the inventory for
  a second badge ("Function", "Statement", "Metacommand");
- collects each `src:` comment with the paragraph or list item it ends, and writes them as the "Sources" fold;
- keeps every other line, such as "From the built-in table (…)" under a generated syntax block. The words of
  a document are not changed (`site-build`).

The `begin generated` and `end generated` markers are removed; what is between them is rendered as Markdown.

### D5. BASIC highlighting of our own, from the inventory

A `qb64` or `basic` fence goes through a small scanner in `build.py`: a comment (`'` or `REM` to the end of
the line), a string (`"` to `"` or the end of the line), a number, or a word. A word found in the inventory is
a keyword, and gets a link when it has a page. Two-word entries of the inventory (`LINE INPUT`,
`SELECT CASE`, `PRINT USING`) are tried before single words.

*Why not Pygments:* its BASIC lexer does not know QB64's `_` words or metacommands, and it cannot link a word
to its page. The inventory is the project's own list of words, so the colors never disagree with the reference.

`text`, `toml` and `json` fences are shown plain.

### D6. Search: Pagefind's index, a small interface of our own

Pagefind 1.6.0 is on PyPI as `pagefind` with the extras `bin` and `extended` (its documentation, "Installing
and running Pagefind", "Running via Python"). `build.py` runs it over `_site\` as its last step, so the repo
needs no Node. It indexes only the element marked `data-pagefind-body`, which the `doc.html` template puts on
the page's main column; the "Sources" fold is marked `data-pagefind-ignore`.

The search box is our own, about 100 lines in `site.js`, on Pagefind's JavaScript API. It first looks the
typed text up in `words.json`, a list the build writes from the inventory (the word in upper case, and the
same without `$` and `_`, to its page). A match is shown as the first result. Pagefind's results follow.

*Why not Pagefind's ready-made interface:* it cannot put the exact word first, and `site-search` requires
that. Pagefind's weighting (`data-pagefind-weight`, 0 to 10) raises a title's rank but promises no order.

### D7. Which documents the published site shows

The user's decision is that the site describes the released version. The last release, `v0.3.0` of
2026-11-07, has no `docs\reference\` and no `docs\QUICKSTART.md`: 0 of the 401 pages exist at that tag. So:

- The build takes a path, not a tag. Which commit that path holds is the caller's business.
- Development and the tests use the working checkout at `..\QB64Rust`.
- The publish workflow takes a tag or commit as input and checks it out.
- **The first publication waits for the next QB64Rust release**, the first whose tag holds the reference. Until
  then the site can be built and viewed locally.

*Alternative, not taken:* publish now from a commit of `main`, with the 0.3.0 downloads. The pages would
describe things 0.3.0 does not do, such as the `build` folder and `--target wasm`. A newcomer who follows the
quick start would see something else on their screen.

The footer names the version from `vscode\package.json`. If that file's version has not been raised since the
last tag, the footer adds the short commit, so that an unreleased build never passes for a release.

### D8. "Get started" is made from `QUICKSTART.md`, not written twice

The mockup's `start.html` has tabs for Windows and for Linux. `QUICKSTART.md` is not split that way: its
section 2 is VS Code on both systems and its section 3 is the compiler on both. Writing the mockup's page by
hand would be a second copy that drifts.

So the page renders `QUICKSTART.md`. Section 1, "Choose a download", is replaced by the download buttons and
the list of what the machine needs. Sections 2 and 3 become the two tabs, taken by their position. Each `###`
heading inside a tab becomes a numbered step in the mockup's style. Section 4 is shown under the tabs. A
script picks which download button comes first from the visitor's system.

If `QUICKSTART.md` stops having these four `##` sections, the build fails and says which it expected.

### D9. The home page's text lives in its template

The home page's sentences are in `templates\home.html`. They were written from QB64Rust's `README.md` for the
mockup. The version, the page count ("401 reference pages") and the chapter count are filled in by the build.
The screenshot of VS Code at a breakpoint is a picture a person takes; until then the section shows the
feature list alone, with no empty box.

### D10. Tests

`tests\` uses `unittest`, as QB64Rust's tools do, and runs with `python -m unittest discover tests`.

- **Unit tests on small inputs**: GitHub's anchors, link rewriting, the section order of an entry, the sources
  fold, the BASIC scanner (a word in a string, a two-word statement, a `REM`), the word lookup's
  normalization.
- **A test of the whole build** against `..\QB64Rust` (skipped with a message when that folder is absent): the
  page counts match the files, every `href` and `src` of every page resolves to a file of `_site\`, no page
  holds the checkout's absolute path, each page has one `<h1>` and a `<title>`.
- **A fixture checkout** in `tests\fixture\`: a few small documents written for the test. A failure case
  copies the fixture into a temporary folder and plants its broken link or missing file there, so the fixture
  itself always builds. No document of QB64Rust is copied into this repo.
- **In a browser**: the search and the tabs are checked by hand with the local preview, at 1300 and 400
  pixels, light and dark. A headless-Chrome test is left out: it would add Node or a driver to a repo that
  otherwise needs neither.

### D11. Publishing

`.github\workflows\pages.yml`, started by hand (`workflow_dispatch`) with one input, the QB64Rust tag or
commit. It checks out this repo and `davidshq/QB64Rust` at that input, installs `requirements.txt`, runs the
tests and the build, and hands `_site\` to GitHub's Pages actions (`actions/upload-pages-artifact`,
`actions/deploy-pages`). The action versions are looked up and pinned when the workflow is written.

`build.py --serve` runs Python's `http.server` on `127.0.0.1` for the local preview.

### D12. The documentation of each earlier version is kept

The user decided on 2026-12-30 to keep every version, as full copies (`..\QB64Rust\docs\DECISIONS.md`). The
edition `next` changes from release to release, so the current pages are wrong for someone on an earlier one. The
list starts at 0.5.0: release 0.4.0 has no guide, and those before it have no language reference.

- `build.py <checkout> --all-versions` finds the versions by the checkout's tags (`earlier_tags`), so that no
  release has a list to update. Of the fix releases of one version it takes the last. Beside a release its own
  version is left out; beside a checkout with changes made after a release, that release is kept too.
- `check_out` makes a temporary clone for each tag. It shares the checkout's objects and leaves the checkout as
  it is. It holds only `docs\`, `vscode\` and the files of the root folder, about 900 of a release's 29,000
  files. Whether a page's source elsewhere exists is asked of git's own list (`Site.is_file`, `Site.is_dir`).
- Each clone is read as a `Site` with `kept=True`, and all its pages are written under `<version>/` of the
  output, by `Site.write_pages`. The version comes from the clone's `vscode\package.json`, so the folder of the
  tag `v0.5.0` is `0.5.0/`.
- A kept page is the page the build makes from that release, with four changes, all in `Site.page`:
  - a bar below the top bar (`class="kept"`), which stays in view while the page scrolls. The style sheet
    keeps its height in `--kept`, which `site.js` measures, since the text wraps on a phone. It names the
    version, links to the same address of the current site
    when that page exists, else to `docs/`, and links to the list of versions. For 0.5.0 it also says that the
    programs are in the language QB64pe takes: programs added after it are written for `next`;
  - `<meta name="robots" content="noindex">`, so that a web search finds the current page;
  - no `data-pagefind-body`, so Pagefind does not index it, and the count of indexed pages still equals the
    current site's documentation pages;
  - its style sheet, its script and its search come from the top of the site (the slot `{{top}}` of
    `base.html`). So a search on a kept page finds current pages, and `static\` is written once.
- Links inside a kept page stay in the kept copy, since every link of a page is relative (D3).
- `docs/versions/` lists the versions, the latest first (`Site.versions_page`), and the current documentation's
  front page links to it (`Site.docs_home`). A kept front page says that search finds the current documentation,
  in place of the count of pages search covers.
- `Site.build` fails when a kept version is later than the current one, or the same and the current checkout
  is that release's tag. The same version is allowed otherwise: a build of the changes made after a release,
  before its version is raised.
- The publish workflow builds all versions, unless its input `earlier_versions` is turned off: an old version
  that fails to build must not hold up a release. It checks QB64Rust out with its whole history, since a shallow
  checkout lacks the files of the earlier tags.

*Alternative, not taken:* a copy of the pages in QB64Rust's repo. About 500 pages there would need a check of
their own or be left to rot.

*Alternative, not taken:* a second site at another address. One site keeps one search and one place to publish.

*Alternative, not taken:* sharing the pages that did not change between two versions. It saves disk space that
is not short, about 9 MB a version against GitHub Pages' limit of 1 GB. A page also names its version and links
inside it, so no two are the same.

Each publication builds every version again, so it takes longer with each release, and a change of `build.py`
can break an old one. The build prints the time of each version. Once a publication takes over about 5 minutes,
store each finished version and unpack it instead.

## Risks / Trade-offs

- **We own the layout** → the mobile menu, focus marks and contrast are requirements in `site-pages` with their
  own tasks, not afterthoughts.
- **A change in how QB64Rust writes its pages breaks the build** (a new generated block, a new section) → the
  build fails with the file and line. It never guesses and never drops text silently.
- **The BASIC scanner is simple** → it can color a word wrongly in an odd line, such as a `DATA` line with an
  unquoted keyword. It changes no character of the code, so the worst case is a wrong color or link.
- **Pagefind under a sub-path** → Pagefind finds its files relative to its own script. The whole-build test
  cannot prove this; the local preview is served from a sub-folder once to check it, and the first publication
  is checked by hand.
- **The site cannot be published yet** (D7) → accepted. The work is not wasted: everything but the last step
  is done and tested, and publication is one workflow run when the release exists.
- **QB64Rust must be a public repo for the workflow to check it out** without a token → if it is private when
  the site is published, the workflow needs a deploy key, which is the user's to make.

## Open Questions

- The logo and the domain name (`DECISIONS.md`, 2026-11-26, "not decided"). Neither changes the build: the
  name is text in `base.html`, and D3's relative links fit any address.
- Whether the footer links to QB64pe's project. A matter of wording, decided when `base.html` is written.
