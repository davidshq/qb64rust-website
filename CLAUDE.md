# Project rules for Claude

**QB64Rust's rules hold here.** They are in `..\QB64Rust\AGENTS.md`. Above all: never stage, unstage or stash;
nothing private in the repo (no local paths, machine names or tokens, in files or in built output); no Claude
attribution line in commit messages; text with backslashes goes through the Edit and Write tools.

**This repo builds QB64Rust's website.** Its decision is the row of 2026-11-26 in
`..\QB64Rust\docs\DECISIONS.md`. Its specs are under `openspec\`.

**The QB64Rust checkout is read, never edited, from here.** The build expects it at `..\QB64Rust`. A broken link
or a wrong sentence found by the build is fixed in QB64Rust, as a change of its own there.

**A local preview listens on `127.0.0.1` only** (QB64Rust's working rule 6).
