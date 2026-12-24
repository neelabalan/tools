---
name: px
description: >-
  Scaffold, run, test, and check single-file projects in python/js/ts/rust/go
  with the px CLI. Use when working in a directory that contains a .px.json
  file, or when asked to create, run, test, or check code files in a px
  project.
---

# px: flat, per-language project runner

px manages small multi-language projects with a flat layout: one directory per
language, and files addressed by bare filename. A `.px.json` in the current
working directory marks a px project.

## Project model

- `.px.json` lists the configured languages and their directories (by default
  one directory per language: `python/`, `js/`, `ts/`, `rust/`, `go/`).
- Every command takes a **bare filename** (e.g. `foo.rs`); px resolves it to
  the language directory. Subdirectories are not supported.
- Filenames must not start with a digit.
- Each language uses its native tooling: uv (python), pnpm+tsx (js/ts),
  cargo (rust), go (go).

## Configuration (.px.json)

`.px.json` defines the project: which languages are available and where their
files live. Before creating or modifying anything, check whether `.px.json`
already exists in the working directory. If it does, read it and work within
its configuration.

For a new experiment, create a `.px.json` with a `languages` object keyed by
language (`python`, `js`, `ts`, `rust`, `go`). Each entry:

- `dir` (required): flat directory for the language's files, e.g. `"python"`.
  A single name only; path separators are rejected.
- `source_template` (optional): text `px new` writes into a new source file.
- `test_template` (optional): starter text for tests. Written to a separate
  `<stem>_test<suffix>` file (e.g. `foo_test.py`) for python/js/ts/go; rust
  inlines it into the source file instead.

Minimal Python-only experiment:

```json
{
  "languages": {
    "python": {
      "dir": "python",
      "source_template": "def main():\n    pass\n\n\nif __name__ == '__main__':\n    main()\n",
      "test_template": "def test_main():\n    pass\n"
    }
  }
}
```

Add more language entries as needed. Run `px init -y` afterward to set up the
toolchain; it initializes only the languages listed in the file, so a minimal
config stays fast.

## Agent workflow

1. Check for `.px.json` in the working directory. If present, read it and work
   within its configuration. If absent, create one for your experiment (see
   Configuration), then run `px init -y` to set up the toolchain. Exit 7 means
   a required tool (uv/pnpm/cargo/go) is missing; install it and re-run.
2. Create a file: `px new foo.rs`.
   - stdout reports what was created (see Output format below).
   - Exit 0 = created; exit 6 = it already existed (the path is still printed).
   - px never opens an editor here; use your own file tools to edit.
3. Edit the file with your own file-editing tools.
4. `px check foo.rs`: syntax/type check.
5. `px test foo.rs`: run the file's tests.
6. `px run foo.rs`: execute the file.

## Output format (stdout, plain text)

`px new` prints one `key: value` pair per line:

```
created: /absolute/path/to/rust/foo.rs
language: rust
test: /absolute/path/to/rust/foo_test.rs
```

- The first line is `created:` if the file was created, or `exists:` if it
  already existed (exit code 6 in that case).
- `language:` is the language px resolved the extension to.
- `test:` appears only when a separate test file was created or already
  exists. Rust inlines tests into the source file, so there is no `test:` line
  for `.rs` files.

`px run`, `px test`, and `px check` pass the underlying tool's output and exit
code straight through. Errors from any command go to stderr.

## Exit codes

- 0 success
- 1 general error
- 2 usage error (bad arguments, invalid filename)
- 3 not a px project (no `.px.json` in cwd)
- 4 invalid `.px.json`
- 5 file not found (`run`/`test`/`check`)
- 6 file already exists (`new`)
- 7 required tool missing (uv/pnpm/cargo/go)

`run`/`test`/`check` propagate the underlying tool's exit code.

## Rules for agents

- `init -y`, `new`, `run`, `test`, and `check` are the full agent interface.
  `px open` is not for agents: it launches `$EDITOR` and blocks. Never run it.
- `px new` is non-interactive and safe to run headless.
- `px init` requires `-y`/`--yes` to run non-interactively.
- Pass bare filenames only: `px run foo.rs`, not `px run rust/foo.rs`.
- `run`/`test`/`check` inherit the terminal; their output and exit code come
  from the underlying tool (uv/pytest, tsx, cargo, go).