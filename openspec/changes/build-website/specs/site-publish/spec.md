# Spec Delta

## Purpose

Publishing puts a built site on GitHub Pages. This spec says who starts it, which commit of QB64Rust the
published documents come from, and what stops a bad site from going out.

## ADDED Requirements

### Requirement: Publishing is started by a person and names what it builds
The publish workflow SHALL run only when a person starts it, and SHALL take the tag or commit of QB64Rust to
build from as its input. It SHALL NOT run on a push. It SHALL publish the documentation of each earlier version
with it, found by QB64Rust's release tags, unless the person turns that off.

#### Scenario: A push to this repo
- **WHEN** a commit is pushed to this repo's `main`
- **THEN** the published site does not change

#### Scenario: A publication of a release
- **WHEN** a person starts the workflow with the tag of a QB64Rust release
- **THEN** the site on GitHub Pages is built from that tag's documents and names that release's version

#### Scenario: The earlier versions in a publication
- **WHEN** a person starts the workflow with the tag `v0.11.0`
- **THEN** the published site also holds the documentation of 0.5.0 to 0.10.0, each under its version

#### Scenario: An earlier version that fails to build
- **WHEN** the documentation of 0.5.0 fails to build, and a person starts the workflow with the earlier versions
  turned off
- **THEN** the current documentation is published without any earlier version

### Requirement: Only a site that passes its checks is published
The workflow SHALL run the build, the search step and the site's tests, and SHALL publish only when all three
succeed. A failure SHALL leave the site that was published before in place.

#### Scenario: A broken link in the documents
- **WHEN** the named commit of QB64Rust holds a document with a broken link
- **THEN** the workflow fails, names the link, and the published site is unchanged

### Requirement: The published site works at the address GitHub Pages gives it
The published site SHALL work at a project address of the form `https://<owner>.github.io/<repo>/` and at a
domain of its own, with no rebuild between the two.

#### Scenario: The project address
- **WHEN** the site is published without a domain of its own
- **THEN** every page, style sheet, script and search file loads under `/<repo>/`

### Requirement: The same site can be built and viewed on a developer's machine
A developer SHALL be able to build the site from a local QB64Rust checkout and view it, search included,
through a local server that listens on `127.0.0.1` only.

#### Scenario: A local preview
- **WHEN** a developer builds the site and starts the preview
- **THEN** the site is served on `127.0.0.1`, a search gives results, and no other machine can reach it
