# QB64Rust website

The source of QB64Rust's website: a home page, "Get started", and the documentation with search.

The pages are not written here. `build.py` makes them from the Markdown of a QB64Rust checkout: its quick start,
its manual, the VS Code extension's README and the language reference. A change of those documents reaches the
site by building it again.

## What you need

- Python 3.10 or later.
- A checkout of [QB64Rust](https://github.com/davidshq/QB64Rust). The commands below expect it beside this
  folder, at `..\QB64Rust`.

Set up once:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

On Linux, use `.venv/bin/python` in place of `.venv\Scripts\python`, here and below.

## Build, look, test

| To do this | Run |
|---|---|
| Build the site into `_site` | `.venv\Scripts\python build.py ..\QB64Rust` |
| Build it and view it at `http://127.0.0.1:8000/` | `.venv\Scripts\python build.py ..\QB64Rust --serve` |
| Build it with every earlier version's documentation | `.venv\Scripts\python build.py ..\QB64Rust --all-versions` |
| Run the tests | `.venv\Scripts\python -m unittest discover tests` |

`--all-versions` keeps the documentation of each earlier release from 0.5.0 on. It finds them by the checkout's
release tags, so a new release needs no change here. Of the fix releases of one version, such as 0.6.0 and 0.6.1,
only the last is kept. Each is written under its version, such as `0.5.0/`, and each of its pages names that
version at its top and links to the current page. The page `docs/versions/` lists them all. Search covers the
current documentation only. The build prints how long each version took.

The build fails on a link that leads nowhere, and names the document, its line and the link. Fix the link in
QB64Rust, not here.

Search works only when the site is served. A page opened straight from the `_site` folder shows its text, but
its search says that it needs the site to be served.

## Publishing it

The site is published to GitHub Pages by the workflow `.github\workflows\pages.yml`, "Publish the site". It
runs only when a person starts it, and it builds from the QB64Rust tag or commit it is given. It runs the
tests first and publishes nothing if they fail.

These steps are the maintainer's. Menu names are GitHub's, as of November 2026.

1. On GitHub, create an empty repository for the site, with no README or license (this repo has its own). Its
   name is part of the address: a repository `qb64rust-website` is served at
   `https://<owner>.github.io/qb64rust-website/`.
2. Push this repo's `main` to it. The workflow can be run only from the default branch.
3. In the repository, click **Settings**. In the sidebar's "Code, planning, and automation" section, click
   **Pages**. Under "Build and deployment", under "Source", select **GitHub Actions**. Skip the workflow
   templates GitHub suggests: this repo has its own.
4. Click **Actions**, then **Publish the site** in the left sidebar, then **Run workflow**. Keep the branch
   `main`, give the QB64Rust tag, such as `v0.6.0`, and click **Run workflow**. From a command
   prompt, `gh workflow run pages.yml -f qb64rust_ref=v0.6.0` does the same. The documentation of
   each earlier version from 0.5.0 on is published with it. When one of them fails to build and the release
   cannot wait, untick "Include the documentation of each earlier version", or add `-f earlier_versions=false`.
   The site then has the current documentation only, until the next publication.
5. When the run ends, its "deploy" job shows the site's address. Open it and try a search.

Steps 1 to 3 are done once; step 4 is what you repeat to publish again.

Publish from a release tag, so that the site describes the version people download. The tag `v0.3.0`
is too old: it has no language reference and no quick start. So the first publication, on 2026-11-26, was
built from QB64Rust's `main` at `48649a8`, as a one-time exception. Publish from the next release's tag.

## How it is made

| Path | What it holds |
|---|---|
| `build.py` | The whole build: which documents become pages, Markdown to HTML, links, BASIC colors, search |
| `templates\` | The HTML around each kind of page |
| `static\` | `site.css` and `site.js`, copied as they are |
| `tests\` | The tests; `tests\fixture\` is a tiny checkout written for them |
| `.github\workflows\pages.yml` | Publishes the site to GitHub Pages, when started by hand |
| `openspec\` | The specs and the change that built the site |

## License

MIT ([LICENSE](LICENSE)).
