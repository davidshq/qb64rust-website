# Tasks

Standing rules: `..\QB64Rust\AGENTS.md`. The QB64Rust checkout is read, never edited, by this change.

## 1. The repo

- [x] 1.1 Write `.gitignore` (`_site/`, `__pycache__/`, `.venv/`) and `requirements.txt` with `markdown-it-py`
      and `pagefind[extended]` pinned to exact versions. Verify: `pip install -r requirements.txt` succeeds in a
      fresh virtual environment, and `python -m pagefind --version` prints the pinned version.
- [x] 1.2 Write `README.md` (what the repo is, how to build, preview and test) and a short `CLAUDE.md` that
      says QB64Rust's rules hold here and where the QB64Rust checkout is expected. Verify: every command in the
      README runs as written once group 2 is built; run them again in task 7.1.
- [x] 1.3 Write `LICENSE` (MIT, as QB64Rust). Verify: the file names the same holder as `..\QB64Rust\LICENSE`.

## 2. The build's core

- [x] 2.1 Write `build.py` with its command line (`build.py <checkout> [--out _site] [--serve]`), the list of
      shown documents and their addresses (design D3), and the failures for no `docs\` and for a missing listed
      document. Write `tests\fixture\`, a small checkout made for the tests. Verify: unit tests for the address
      of each kind of document and for both failures pass.
- [x] 2.2 Render Markdown with `markdown-it-py` (tables, fenced code, comments kept) into `templates\base.html`
      and `templates\doc.html`, and copy `static\`. Add GitHub's heading anchors. Verify: unit tests for the
      anchors (a repeat heading, punctuation, a heading with code) pass, and a test holds every anchor of
      `MANUAL.md` and `vscode\README.md` that another shown document links to.
- [x] 2.3 Rewrite links: to a shown document (relative, with its anchor), to another file of the checkout (to
      GitHub at the built commit), and leave outside links alone. Fail on a missing file or a missing anchor,
      naming the document, the line and the link. Verify: unit tests on the fixture for each of the three
      kinds and for both failures pass.
- [x] 2.4 Read the version from `vscode\package.json` and the commit and the "not committed" state from git;
      put them in the footer (design D7). Verify: unit tests with a fixture that is a git repo, clean and with
      an edit, pass.
- [x] 2.5 Scan the output for the absolute paths of the checkout and of the output folder, and fail if one is
      found. Verify: a test that plants such a path in a fixture document fails the build.
- [x] 2.6 Build the real documents: run `build.py ..\QB64Rust`. Verify: it ends without error, or each failure
      is a real broken link in QB64Rust, listed for the user and not worked around here.

## 3. The look: templates from the mockups

- [x] 3.1 Move `mockups\site.css` to `static\site.css` and make `base.html` from the mockups' top bar and
      footer, without the mockup ribbon and without the "Play" link. Add the "Skip to content" link, visible
      focus marks, and the menu button for narrow screens. Verify: at 400 pixels wide the menu button opens
      the links and no page scrolls sideways; Tab reaches every control with a visible mark.
- [x] 3.2 Make `templates\home.html` from `mockups\index.html`, with the version, the page count and the
      chapter count filled in by the build, and no placeholder box (design D9). Verify: a test finds the
      built version on the button and the count of `entries\` files in the text.
- [x] 3.3 Check the contrast of text and links in the light and the dark form, and change the colors that
      fail. Verify: `tests\test_contrast.py` lists each pair of text and background colors in `site.css`, in
      both forms, and passes only when all are at 4.5 to 1 or more.

## 4. The documentation pages

- [x] 4.1 Build the sidebar and the contents list of a documentation page: the documentation's parts with the
      current page marked; for a reference page, the words of its area from `inventory.json`. Verify: a test
      on the built page of `LEFT$` finds the words of "Strings" with `LEFT$` marked, and on the manual finds
      each `##` heading in the contents list.
- [x] 4.2 Render a reference page in sections (design D4): "Example" after "Result", the availability badge,
      the kind badge, and the "Sources" fold from the `src:` comments, each source a link to GitHub where it
      names a file. Verify: unit tests on a fixture entry for the order, both badges, a page with no example
      and a page with no sources; on the real `LEFT$` the fold holds 8 notes.
- [x] 4.3 Write the BASIC scanner (design D5) and link each known word to its page, except on its own page.
      Verify: unit tests for a word inside a string, a comment with `'` and with `REM`, `LINE INPUT` as one
      word, a `$` function, a metacommand, and that the text of the code is unchanged character for character
      on every `qb64` and `basic` fence of the real documents.
- [x] 4.4 Make the documentation front page from `docs\reference\README.md`: the search box, the four cards,
      the chapters and the words by area as chips (`mockups\docs.html`). Verify: a test finds a link to every
      file of `entries\` and of `chapters\` on the built page.
- [x] 4.5 Make "Get started" from `QUICKSTART.md` (design D8): the download buttons with the built version,
      the two tabs, numbered steps, section 4 below, and the failure when the four sections are not found.
      Add the script for the tabs, for a link into a closed tab, and for the visitor's system. Verify: unit
      tests for the four file names, for the failure, and that with scripts off both sections and all four
      buttons are in the page; by hand, the tabs work with the keyboard.

## 5. Search

- [x] 5.1 Run Pagefind over `_site\` as the build's last step, with `data-pagefind-body` on the main column
      and `data-pagefind-ignore` on the "Sources" fold. Verify: after a build, `_site\pagefind\` exists and
      Pagefind's own report counts as many pages as the build wrote documentation pages.
- [x] 5.2 Write `words.json` from the inventory (design D6) and the search box in `static\site.js`: the `/`
      key, Escape, the exact word first, then Pagefind's results with title and excerpt, and the message when
      the page is opened as a file. Verify: unit tests on the lookup table for `left$`, `LEFT`, `loadimage`
      and `$INCLUDE`; by hand in the preview, the four searches of `specs\site-search\spec.md` give the
      results it names.
- [x] 5.3 Add `--serve` (Python's `http.server` on `127.0.0.1`) and check search with the site under a
      sub-folder. Verify: the server refuses a connection on the machine's other addresses, and a search
      works at `http://127.0.0.1:<port>/sub/`.

## 6. Publishing

- [x] 6.1 Write `.github\workflows\pages.yml` (design D11): started by hand with the QB64Rust tag or commit,
      it runs the tests and the build and deploys to Pages. Look up and pin the current versions of the
      actions it uses. Verify: the workflow file passes a YAML parse and names no `on: push`; its first real
      run is a workflow follow-up below.
- [x] 6.2 Record in `README.md` the steps that are the user's: creating the GitHub repo, pushing, enabling
      Pages with "GitHub Actions" as the source, and starting the workflow. Verify: the steps name the exact
      menu entries, checked against GitHub's documentation on the day they are written.

## 7. The whole

- [x] 7.1 Write the whole-build test (design D10): page counts, every `href` and `src` resolves, no private
      path, one `<h1>` and a `<title>` per page. Run the README's commands as written. Verify:
      `python -m unittest discover tests` passes against `..\QB64Rust`.
- [x] 7.2 Look at the built site in the preview at 1300 and 400 pixels, light and dark: the home page, "Get
      started", the documentation front page, the manual, one chapter, `LEFT$`, `PRINT USING`, `$INCLUDE` and
      "Run-time errors". Verify: each of the nine pages is listed with what was seen, and each fault found is
      fixed or named.
- [x] 7.3 Remove `mockups\` once the templates replace it, and add a row for this change to
      `..\QB64Rust\docs\DECISIONS.md` only if the build departed from the decision of 2026-11-26. Verify:
      `git status` shows no file under `mockups\`, and the built home page matches the mockup's layout.

## 8. The documentation of each earlier version (added 2026-12-08, every version since 2026-12-30)

- [x] 8.1 `build.py --all-versions` (design D12): each earlier release from 0.5.0 on under its version, the line
      on each of its pages, no search index of them, the list at `docs/versions/`, and the workflow. Verify: the
      classes `KeptCopy`, `EarlierTags` and `AllVersions` of `tests\test_build.py` pass; a build of the tag
      `v0.11.0` with all versions passes its link check and indexes only the current pages. Done on 2026-12-30:
      535 current pages, 532 indexed, and six kept versions, 66 MB in all, in about 2 minutes on Windows.

## Workflow follow-up

- The user creates the GitHub repo, pushes, and enables Pages.
- The first publication waits for the first QB64Rust release whose tag holds `docs\reference\` (design D7).
  Then: start the workflow with that tag, and check the published site by hand, search included.
- Archive the change after the user has reviewed the built site.
