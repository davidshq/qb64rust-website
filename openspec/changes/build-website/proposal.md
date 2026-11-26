# Proposal

## Why

QB64Rust has no website. A newcomer lands on a GitHub README, and the documentation is 450 Markdown files that
can only be read on GitHub, with no search. QB64pe's own address redirects to its forum, so a QB64 programmer
has no page anywhere that says "install this, then do that".

The user decided the outline on 2026-11-26 (`..\QB64Rust\docs\DECISIONS.md`): a small site, built by a step of
our own from QB64Rust's Markdown, in this repo, hosted on GitHub Pages. Four mockups in `mockups\` show the
look.

## What Changes

- **A build step** (`build.py`, Python) turns Markdown from a QB64Rust checkout into a folder of static HTML.
  It takes the checkout's path and writes `_site\`. It fails on a link that leads nowhere.
- **Four kinds of page**, as in the mockups:
  - a home page: one sentence, a "Get started" button that carries the version, three feature cards, word chips;
  - a "Get started" page made from `docs\QUICKSTART.md`, with the download buttons at its top;
  - a documentation front page: a search box, "start here" cards and the reference index by area;
  - a documentation page for each Markdown file the site shows: the manual, the extension's README, the 39
    chapters, the 401 reference pages, the appendices, the two "coming from" pages, the two lists of
    differences, the glossary and the PDS porting guide.
- **Reference pages get more than plain Markdown gives**: the example placed before "Behavior", the
  availability as a badge, BASIC code colored with each known word linked to its page, and the `src:`
  comments shown in a "Sources" fold at the end of the page.
- **Search in the browser** over every documentation page, with Pagefind, run after the build.
- **A GitHub Actions workflow** builds the site from a named commit or tag of QB64Rust and publishes it to
  GitHub Pages. It runs when started by hand, not on every push.
- **The repo's own records**: `README.md`, a short `CLAUDE.md` that points to QB64Rust's rules, `.gitignore`.
- **The mockups become the templates** and `mockups\` is then removed.

Not in this change:

- A game that plays on the home page (user: "skip for now").
- An editor that compiles in the browser. The compiler writes C++ and needs a C++ toolchain.
- A logo, a domain name, a blog, and documentation for more than one version at a time.
- Any edit of QB64Rust's documents. If the build finds a broken link there, it is reported, and fixed in
  QB64Rust as a change of its own.

## Capabilities

### New Capabilities

- `site-build`: the step that turns a QB64Rust checkout into the site's folder: its inputs, which files become
  pages, how links are rewritten, and what makes it fail.
- `site-pages`: what a visitor sees on each kind of page: the home page, "Get started", the documentation
  front page, and a documentation page with its sidebar, its contents list and the extras of a reference page.
- `site-search`: the search over the documentation that runs in the browser.
- `site-publish`: how a built site reaches GitHub Pages, and which version of the documents it shows.

### Modified Capabilities

None. This repo has no specs yet.

## Impact

- **This repo**: all new. `build.py`, `templates\`, `static\`, `tests\`, `.github\workflows\pages.yml`,
  `requirements.txt`.
- **QB64Rust**: read only. The build reads `docs\`, `vscode\README.md`, `vscode\package.json` (for the version)
  and `README.md`. One row is added to its `docs\LAYOUT.md` or `CLAUDE.md` only if the folder's purpose there
  needs more than the bullet it already has.
- **Dependencies**: Python 3.12, a Markdown library and Pagefind, each pinned in `requirements.txt`. No Node.
- **Outside services**: GitHub Pages and GitHub Actions. Enabling Pages on the repo, and pushing the repo to
  GitHub at all, are the user's steps.
- **A constraint found while planning**: the last release tag, `vscode-v0.3.0`, has no language reference and
  no `QUICKSTART.md`. Both were written after it. So the first publication cannot show "the documents of the
  release". `design.md` decision D7 says what to do about it.
