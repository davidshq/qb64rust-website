# Spec Delta

## Purpose

Search is the main way into 450 pages of documentation. It runs in the visitor's browser from files made at
build time, so the site needs no server.

## ADDED Requirements

### Requirement: Search covers the documentation
The search SHALL find text in every documentation page. It SHALL leave out the top bar, the sidebar, the
footer and the "Sources" fold, so that a word is found where it is explained and not where it is only listed.

#### Scenario: A sentence of a reference page
- **WHEN** a visitor searches for "gives the first characters of a string", which only the page of `LEFT$` says
- **THEN** the results include the page of `LEFT$`

#### Scenario: A phrase many pages share
- **WHEN** a visitor searches for "rounded half to even", which 25 pages say
- **THEN** every one of those pages can be reached from the results, a dozen at a time

#### Scenario: A word of a sidebar
- **WHEN** a visitor searches for `RTRIM$`
- **THEN** the page of `LEFT$` is not a result merely because its sidebar lists `RTRIM$`

### Requirement: A word of the language finds its own page first
A search for the exact name of a word that has a reference page SHALL show that page as the first result,
whatever its case and with or without its `$` or `_`.

#### Scenario: A function with a dollar sign
- **WHEN** a visitor searches for `left$` or for `LEFT`
- **THEN** the first result is the page of `LEFT$`

#### Scenario: A word with an underscore
- **WHEN** a visitor searches for `loadimage`
- **THEN** the first result is the page of `_LOADIMAGE`

#### Scenario: A metacommand
- **WHEN** a visitor searches for `$INCLUDE`
- **THEN** the first result is the page of `$INCLUDE`

### Requirement: Search is one key away on every page
Every page SHALL open the search when the visitor presses `/` outside a text field, and from the search control
of the top bar. A result SHALL show the page's title and the words around the match.

#### Scenario: The slash key
- **WHEN** a visitor presses `/` on a reference page
- **THEN** the search opens with its text field focused

#### Scenario: Leaving the search
- **WHEN** the search is open and the visitor presses Escape
- **THEN** the search closes and the page is as it was

### Requirement: Search needs no server and no outside service
The search SHALL use only files of the site's own folder. It SHALL send what a visitor types to no other
address.

#### Scenario: A search on a static host
- **WHEN** the site is served by a host that only serves files
- **THEN** a search gives results, and the browser asks for files of the site's own address only

#### Scenario: The site opened from a folder
- **WHEN** a page is opened as a file, where a browser cannot load the search's files
- **THEN** the page shows its content, and the search says it needs the site to be served
