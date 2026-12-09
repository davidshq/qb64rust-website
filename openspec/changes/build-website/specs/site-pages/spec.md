# Spec Delta

## Purpose

The pages a visitor sees: the home page, "Get started", the documentation front page and a documentation page.
This spec says what each one shows, so that a newcomer can install QB64Rust and look a word up without help.

## ADDED Requirements

### Requirement: Every page has the same top bar and footer
Every page SHALL have a top bar with the site's name, links to "Get started" and "Documentation", a way to
search, and a link to the project on GitHub. Every page SHALL have a footer with links to the downloads and to
the issue tracker.

#### Scenario: The top bar on a reference page
- **WHEN** a visitor opens the page of `LEFT$`
- **THEN** the top bar links to the home page, "Get started", the documentation front page and GitHub

#### Scenario: The top bar on a narrow screen
- **WHEN** the page is 400 pixels wide
- **THEN** the top bar's links are reachable through a menu button, and no part of the page needs sideways
  scrolling except a code block or a table

### Requirement: The home page leads to the install steps
The home page SHALL say in one sentence what QB64Rust is, and SHALL show a "Get started" button that names the
current version and the systems it runs on, with a link "What's new in" the version under it that leads to the
page of `CHANGELOG.md`. It SHALL show a short BASIC program, the features of the editor,
the debugger and the tests, a section for people who have QB64pe programs, and links to reference pages.

#### Scenario: The first screen
- **WHEN** a visitor opens the home page on a screen 1300 pixels wide and 700 high
- **THEN** the sentence, the "Get started" button with the version, and the BASIC program are visible without
  scrolling

#### Scenario: The version on the button
- **WHEN** the site was built from a checkout whose version is 0.3.0
- **THEN** the button says version 0.3.0

### Requirement: "Get started" is the quick start, with the downloads at its top
The "Get started" page SHALL show the text of `docs\QUICKSTART.md`. Above it, it SHALL show a download button
for each of the four release files, named with the built version, each linking to the project's releases on
GitHub.

#### Scenario: The download for the visitor's system
- **WHEN** a visitor on Windows opens the page
- **THEN** the Windows extension's download is the first and most prominent button

#### Scenario: A visitor on macOS
- **WHEN** a visitor on macOS opens the page
- **THEN** the page says that there is no macOS release

#### Scenario: Without scripts
- **WHEN** the browser runs no script
- **THEN** all four download buttons and the whole text are shown

### Requirement: The two ways to install are tabs
The "Get started" page SHALL show the quick start's section for VS Code and its section for the compiler on its
own as two tabs, with the VS Code tab open first. A link to a heading inside a closed tab SHALL open that tab.

#### Scenario: Choosing the compiler
- **WHEN** a visitor picks the tab "The compiler on its own"
- **THEN** that section is shown and the VS Code section is hidden

#### Scenario: A link into the closed tab
- **WHEN** a visitor follows a link to the heading "Install it on Linux"
- **THEN** the compiler's tab is open and the heading is in view

### Requirement: The documentation front page is an index
The documentation front page SHALL show a search box, a card for each of the quick start, the manual, "Coming
from QB64pe" and "Coming from QuickBASIC 4.5", the list of chapters, and every word of the language reference
grouped by area, each word a link to its page.

#### Scenario: Every word is on the index
- **WHEN** the reference has 401 pages
- **THEN** every one of them is linked from the documentation front page, under its area

### Requirement: A documentation page has a sidebar and a contents list
A documentation page SHALL show a sidebar that lists the documentation's parts with the current page marked,
and a list of the page's own headings that link to them. A reference page's sidebar SHALL list the other words
of its area.

#### Scenario: The sidebar of a reference page
- **WHEN** a visitor opens the page of `LEFT$`, whose area is "Strings"
- **THEN** the sidebar lists the words of "Strings" with `LEFT$` marked, and links to the other areas

#### Scenario: The contents list
- **WHEN** a visitor opens the manual
- **THEN** each `##` heading of the manual is in the contents list, and choosing one scrolls to it

### Requirement: A reference page shows its example before its rules
A reference page SHALL show its sections in this order: the summary, "Syntax", "Arguments", "Result",
"Example", then the remaining sections in the document's order. A page with no example keeps the document's
order.

#### Scenario: The page of LEFT$
- **WHEN** a visitor opens the page of `LEFT$`
- **THEN** "Example" comes after "Result" and before "Behavior"

### Requirement: A reference page shows its availability as a badge
A reference page SHALL show, under its title, a badge made from the opening words of its "Availability" block,
up to the first punctuation mark, and SHALL still show the block's full text.

#### Scenario: A supported word
- **WHEN** the availability block of `left-str.md` starts with "Supported."
- **THEN** the page of `LEFT$` shows a badge "Supported" under the title

#### Scenario: A word no program checks
- **WHEN** an availability block starts with "Not checked: no call-site program, example or probe uses it."
- **THEN** the page's badge says "Not checked"

### Requirement: BASIC code is colored and its words link to their pages
A code block marked `qb64` or `basic` SHALL show keywords, strings and comments in different colors. A word in
it that has a reference page SHALL link to that page, except on that word's own page.

#### Scenario: A word in an example
- **WHEN** the example on the page of `LEFT$` uses `PRINT`
- **THEN** `PRINT` in the example links to the page of `PRINT`, and `LEFT$` in it is no link

#### Scenario: A word inside a string
- **WHEN** an example holds `PRINT "FOR sale"`
- **THEN** `FOR` inside the string is no link and has the string's color

### Requirement: A reference page shows where its rules come from
A page whose document holds `src:` comments SHALL show them in a closed fold at the end of the page, each with
the sentence it belongs to. A source that names a file of the checkout SHALL link to that file on GitHub.

#### Scenario: The sources of LEFT$
- **WHEN** a visitor opens the fold on the page of `LEFT$`
- **THEN** it lists 8 notes, and the one for "A negative count…" names `verification\v20_c_string_edges`

#### Scenario: A page with no sources
- **WHEN** a document holds no `src:` comment
- **THEN** its page shows no fold

### Requirement: The pages follow the system's light or dark setting
Every page SHALL have a light and a dark form and SHALL show the one the visitor's system asks for. In both,
body text and links SHALL meet the WCAG 2.1 AA contrast ratio of 4.5 to 1.

#### Scenario: A system set to dark
- **WHEN** the visitor's system prefers a dark color scheme
- **THEN** the pages have a dark background and light text

### Requirement: The pages work from the keyboard
Every link, button, tab and the search SHALL be reachable and usable with the keyboard alone, with a visible
focus mark, and each page SHALL start with a link that skips to its main content.

#### Scenario: Tabbing through "Get started"
- **WHEN** a visitor presses Tab from the top of the page
- **THEN** the first stop is "Skip to content", and the tabs can be changed with the keyboard
