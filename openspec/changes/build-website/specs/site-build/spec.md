# Spec Delta

## Purpose

The build step turns the Markdown of a QB64Rust checkout into a folder of static HTML that any web host can
serve. This spec says what it reads, what it writes and what makes it fail.

## ADDED Requirements

### Requirement: One command builds the whole site
The build SHALL take the path of a QB64Rust checkout and write the complete site into one output folder. It
SHALL need no network access and no program other than Python and the packages named in `requirements.txt`.

#### Scenario: A build from a checkout
- **WHEN** the build is run with the path of a QB64Rust checkout that holds `docs\reference\`
- **THEN** the output folder holds `index.html`, the "Get started" page, the documentation front page and one
  HTML page for each document the site shows

#### Scenario: The output folder is replaced
- **WHEN** the build is run and the output folder holds pages of an earlier build
- **THEN** no page of the earlier build that the new build did not write is left in it

#### Scenario: No checkout
- **WHEN** the path given holds no `docs\` folder
- **THEN** the build stops with a message that names the path and writes nothing

### Requirement: The documents the site shows
The build SHALL make a page from each of these files of the checkout: `docs\QUICKSTART.md`, `docs\MANUAL.md`,
`vscode\README.md`, `docs\divergences\DIVERGENCES-QB64PE.md`, `docs\divergences\DIVERGENCES-QB45.md`,
`docs\GLOSSARY.md`, `docs\PORTING-PDS.md`, `CHANGELOG.md`, `vscode\CHANGELOG.md`, and every `.md` file under
`docs\reference\` and under `docs\guide\`.
It SHALL make a page from no other document. When a divergence register is not in `docs\divergences\`, the build
SHALL take it from `docs\`, where QB64Rust kept it until 2026-11-30. A checkout with no `docs\guide\`, from
before 2026-12-03, SHALL build without the guide. `docs\GLOSSARY.md` SHALL be the page `docs/compiler-glossary/`,
named "Compiler glossary", since `docs/glossary/` is the reference's glossary of BASIC terms.

#### Scenario: The guide's pages
- **WHEN** the checkout holds `docs\guide\README.md` and `docs\guide\cookbook\read-a-line.md`
- **THEN** the output holds the pages `docs/guide/` and `docs/guide/cookbook/read-a-line/`, and the sidebar of
  each documentation page links "The guide"

#### Scenario: A checkout with no guide
- **WHEN** the checkout has no `docs\guide\`
- **THEN** the build succeeds, and no page links a guide

#### Scenario: A checkout from before the registers moved
- **WHEN** the checkout is of release 0.4.0, with `docs\DIVERGENCES-QB64PE.md` and `docs\DIVERGENCES-QB45.md`
- **THEN** the build makes the same two pages from them, at the same addresses

#### Scenario: Every reference page is built
- **WHEN** `docs\reference\entries\` holds 401 files
- **THEN** the output holds 401 reference pages, one per file

#### Scenario: A project record is not shown
- **WHEN** the checkout holds `docs\todo\STATUS.md` and `docs\DECISIONS.md`
- **THEN** the output holds no page made from either

#### Scenario: A listed document is missing
- **WHEN** the checkout has no `docs\QUICKSTART.md`
- **THEN** the build fails and names the missing file

### Requirement: The words of a document are not changed
The build SHALL show every sentence, list, table and code block of a document as it is written. It MAY reorder
the sections of a reference page and MAY show a generated block in another form, as `site-pages` says.

#### Scenario: A page's text
- **WHEN** `left-str.md` says "A negative count gives `""` and raises no error."
- **THEN** the page of `LEFT$` holds that sentence with the same words

### Requirement: Links between documents lead to pages
The build SHALL rewrite a link from one shown document to another, with its anchor, into a link to that
document's page. Every link inside the site SHALL be relative, so that the site works under any address and
from any folder.

#### Scenario: A link to another reference page
- **WHEN** `left-str.md` links to `right-str.md`
- **THEN** the page of `LEFT$` links to the page of `RIGHT$`

#### Scenario: A link with an anchor
- **WHEN** `QUICKSTART.md` links to `MANUAL.md#on-linux`
- **THEN** the link leads to the manual's page, at the heading "On Linux"

#### Scenario: A link to a shown document by its address on GitHub
- **WHEN** `vscode\CHANGELOG.md` links to `https://github.com/davidshq/QB64Rust/blob/main/CHANGELOG.md`, since the
  file also ships in the extension's package, where a relative link leads nowhere
- **THEN** the link leads to the page of `CHANGELOG.md`, and the build fails if the link names a heading that
  page does not have

#### Scenario: The site under a sub-path
- **WHEN** the output folder is served as `https://example.org/some/path/`
- **THEN** every link, style sheet and script of every page still resolves

### Requirement: A link to a file the site does not show goes to GitHub
The build SHALL rewrite a link to a file of the checkout that is not a shown document into a link to that file
on GitHub, at the commit the site was built from.

#### Scenario: A link to a tool's README
- **WHEN** `MANUAL.md` links to `../tools/coverage/README.md`
- **THEN** the manual's page links to that file in `davidshq/QB64Rust` on GitHub at the built commit

### Requirement: A picture a page shows is part of the site
The build SHALL copy an image file of the checkout that a shown document displays (`![text](file.png)`, with the
suffix `.png`, `.jpg`, `.jpeg`, `.gif` or `.svg`) into the output, at its path in the checkout, and the page SHALL
show it by a relative link. A link to an image that is not displayed still goes to GitHub.

#### Scenario: The picture of the tutorial's first chapter
- **WHEN** `docs\guide\tutorial\01-first-program.md` shows `gem-hunt.png`
- **THEN** the output holds `docs/guide/tutorial/gem-hunt.png`, and the chapter's page shows it from there

### Requirement: A broken link fails the build
The build SHALL fail when a link in a shown document names a file that does not exist in the checkout, or an
anchor that the target page does not have. The message SHALL name the document, its line and the link.

#### Scenario: A link to a missing file
- **WHEN** a chapter links to `../entries/no-such-word.md`
- **THEN** the build fails and the message names the chapter, the line and `no-such-word.md`

#### Scenario: A link to a missing heading
- **WHEN** a page links to `MANUAL.md#no-such-heading`
- **THEN** the build fails and the message names the page, the line and the anchor

### Requirement: The site says which version it describes
The build SHALL read the version from `vscode\package.json` of the checkout and the commit from the checkout's
git state, and every page SHALL name the version in its footer. A build from a checkout with uncommitted
changes in the shown documents SHALL say so in the footer.

#### Scenario: The version in the footer
- **WHEN** `vscode\package.json` of the checkout says version 0.3.0
- **THEN** each page's footer says the documentation is for version 0.3.0

#### Scenario: A build from changed files
- **WHEN** the checkout has an uncommitted edit of `docs\MANUAL.md`
- **THEN** each page's footer says the site was built from files that are not committed

### Requirement: Each earlier version's documentation is kept
When asked for all versions, the build SHALL find the earlier releases from 0.5.0 on by the checkout's release
tags, and write the whole site of each into a folder of the output named by its version. Of the fix releases of
one version it SHALL keep only the last. It SHALL leave the checkout as it was. Each page of a kept version
SHALL name that version in a bar that stays in view while the page scrolls, SHALL link to the page at the same address of the current site, or to the
current documentation's front page when there is none, and SHALL link to the list of versions. The pages of
0.5.0 SHALL also say that their programs are in the language QB64pe takes. A page of the current site SHALL
list every version, the latest first, and the current documentation's front page SHALL link to it. Search SHALL
NOT index a kept page, a search started on a kept page SHALL find the current documentation, and a kept page
SHALL ask web search engines not to index it. When not asked for all versions, the build SHALL write no such
folder, line, list or link. The build SHALL fail when the checkout has no tag of an earlier release. When the
current site has changes made after a release that is kept too, the list SHALL say so beside its version.

#### Scenario: The versions kept beside release 0.11.0
- **WHEN** the build is given a checkout of the tag `v0.11.0` and asked for all versions
- **THEN** the output has the folders `0.5.0` to `0.10.0`, and `docs/versions/` lists them below 0.11.0

#### Scenario: A fix release
- **WHEN** the tags `v0.6.0` and `v0.6.1` exist and a later release is built
- **THEN** the output has `0.6.1/` and no `0.6.0/`

#### Scenario: The documentation of release 0.5.0
- **WHEN** the build keeps the release 0.5.0
- **THEN** the output has `0.5.0/docs/reference/print/`, whose top line says "Documentation for QB64Rust 0.5.0,
  an earlier version" and links to `docs/reference/print/` of the current site

#### Scenario: A link to a section of a kept page
- **WHEN** a visitor opens a kept page at a heading far down the page
- **THEN** the bar that names the version is visible, and it does not cover the heading

#### Scenario: A page that the current site no longer has
- **WHEN** the earlier release has a recipe whose page the current site does not have
- **THEN** the kept page's line links to the current documentation's front page

#### Scenario: A search
- **WHEN** a visitor searches for `PRINT`, on a current page or on a kept one
- **THEN** every result is a page of the current documentation

### Requirement: Nothing private reaches the output
The output SHALL hold no path of the machine that built it: no drive letter path of the checkout or of the
output folder, no user name and no host name.

#### Scenario: The built pages are scanned
- **WHEN** the build has finished
- **THEN** no file of the output holds the absolute path of the checkout or of the output folder
