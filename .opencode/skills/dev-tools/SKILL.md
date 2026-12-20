---
name: Dev Tools
description: >-
  How to invoke the neelabalan/tools CLI suite (cleanup, dnv, gb, px, pynb, qn,
  vivaldi_export, dotsync, sysprobe) from agents. Use when running, automating,
  or explaining any of these dev tools.
---

# Dev Tools

Reference for calling the CLI tools in the `neelabalan/tools` repository. Every
tool is on `PATH` and is invoked by name. The Python tools are single-file `uv`
scripts (`#!/usr/bin/env -S uv run --script`); `dotsync` and `sysprobe` are
compiled Rust binaries.

## Quick reference

| Tool | Purpose | Invocation |
|------|---------|------------|
| `cleanup` | Reclaim disk space (build artifacts, caches) | `cleanup [path] [-n] [-y] [-c CLEANERS] [-t TYPES]` |
| `dnv` | Container-based dev environments | `dnv <install\|spin\|build\|craft\|ls\|rm\|shell>` |
| `gb` | Git multitool for GitHub/GitLab | `gb <status\|clone\|fetch\|pull\|prune\|stale\|stats\|login\|logout>` |
| `px` | Flat, per-language project runner | `px <init\|new\|run\|test\|check\|open>` |
| `pynb` | Python notebook project manager (uv) | `pynb <init\|new\|ls\|open>` |
| `qn` | Quick notes with plugins | `qn [open\|init\|prune\|append\|<plugin>]` |
| `vivaldi_export` | Export Vivaldi browser data to JSON | `vivaldi_export [-o OUT] [--history-only\|--bookmarks-only\|--sessions-only]` |
| `dotsync` | Dotfile synchronization | `dotsync <init\|setup\|status\|refresh\|backup\|destroy>` |
| `sysprobe` | System info as JSON | `sysprobe` |

## Agent safety: interactive vs non-interactive

Some commands block on input, open an editor, or take over the terminal. In an
automated context, avoid these or use the non-interactive flags noted below.

**Interactive — avoid or handle carefully:**

- `cleanup` prompts for confirmation unless `--yes`/`-y` is passed. Prefer
  `--dry-run`/`-n` first, then `--yes`.
- `dnv spin` replaces the process with an interactive container; `dnv shell`
  opens an interactive shell. Do not run these headless.
- `px new` and `px open` launch `$EDITOR`. Set `EDITOR=true` (or a no-op) to
  avoid blocking, or skip these commands.
- `pynb new` prompts "open in vscode?" and `pynb open` launches VS Code.
- `qn` with no subcommand and `qn open` launch the configured editor.
- `gb login` prompts for a token on a TTY. Use `gb login --with-token` and pipe
  the token on stdin instead.

**Safe / non-interactive:** `cleanup -n`/`-y`, `dnv install|build|craft|ls|rm`,
`gb status|clone|fetch|pull|prune|stale|stats|logout`, `px init|run|test|check`,
`pynb init|ls`, `qn prune|append` and the `qn` plugins, `vivaldi_export`,
`dotsync` (all subcommands), `sysprobe`.

---

## cleanup

Development-environment cleanup tool for reclaiming disk space. Scans a
directory for cleanable artifacts and caches.

```
cleanup [path] [--dry-run|-n] [--yes|-y] [--cleaners|-c CLEANERS] [--types|-t TYPES]
```

- `path`: directory to scan (default: current directory).
- Project cleaners run automatically when their project files are present:
  `python` (`__pycache__`, `.venv`, caches, `*.egg-info`), `node`
  (`node_modules`, `dist`, `build`, `.next`, `.nuxt`), `rust` (`target/`).
- System cleaners only run when named with `-c`: `docker`, `podman`, `brew`,
  `pip`, `uv`, `npm`.
- `-t/--types` applies to `docker`/`podman` only: `containers`, `images`,
  `volumes`, `networks`, `cache`.

```sh
cleanup --dry-run .                 # preview what would be cleaned
cleanup -c python,node .            # only Python and Node cleaners
cleanup -c python --yes .           # clean Python artifacts, no confirmation
cleanup -c docker -t images         # only unused Docker images
cleanup -c brew,npm                 # Homebrew and npm caches
```

Set `DEBUG=1` for debug logging (writes to `~/.dotfiles/.logs/cleanup/`).

## dnv

Development environment manager using containers (docker or podman). Builds and
runs dev environments from profiles defined in a KDL config.

```
dnv [--config PATH] <command>
```

- Config: `~/.config/dnv.kdl` by default (override with `--config`).
- Container engine: auto-detected (podman preferred, then docker); override with
  `CONTAINER_ENGINE`.

**Commands:**

- `install <packages...> [--dry-run]` — install configured packages on this host.
- `spin --profile <name> [--name <container>] [--rebuild]` — build (if needed)
  and start an interactive container. **Interactive: takes over the terminal.**
- `build --profile <name>` — build the image without starting it.
- `craft --profile <name>` — generate a Dockerfile only (no build).
- `ls` — list all devenv containers (running and stopped).
- `rm <names...> [--volumes]` — remove one or more containers.
- `shell <name> [--shell PATH]` — open a shell in an existing container.
  **Interactive.**

```sh
dnv install eza                     # install a configured package on the host
dnv install --dry-run eza           # preview the install plan
dnv build --profile workstation     # build image without starting
dnv craft --profile workstation     # generate Dockerfile only
dnv ls                              # list devenv containers
dnv rm mycontainer --volumes        # remove container and its volumes
```

Set `DEBUG=1` for debug logging (writes to `~/.cache/dnv/logs/`).

## gb

A multitool for working with git repositories across GitHub and GitLab.

```
gb <command> [args]
```

**Commands:**

- `status [paths...] [--depth N] [--fetch] [--workers N] [--dirty]
  [--out-of-sync] [--json] [--quiet]` — report status of local repos. `--json`
  is best for agents. `--fetch` gives accurate ahead/behind counts.
- `clone <target> [--dest DIR] [--ssh] [--include-forks] [--include-archived]
  [--workers N] [--token T]` — clone every repo from a user/org/group.
- `fetch <url> [--dest DIR] [--workers N] [--token T]` — download a single file
  or folder from a repo without a full clone.
- `pull [paths...] [--depth N] [--workers N]` — fast-forward pull every clean repo.
- `prune [paths...] [--depth N] [--protect BRANCHES] [--apply] [--workers N]` —
  delete local branches merged into the current branch. Dry run unless `--apply`.
- `stale [paths...] [--depth N] [--days N] [--workers N]` — list repos idle for
  N+ days (default 90).
- `stats [path]` — commit, contributor, and file statistics for one repository.
- `login [host] [--forge github|gitlab] [--with-token]` — save an access token.
  **Interactive unless `--with-token`** (reads token from stdin).
- `logout [host]` — remove the saved token for a host.

Credentials are stored in `~/.config/gb/credentials.json`.

```sh
gb status --json                    # machine-readable status of repos under cwd
gb status ~/code --dirty            # only repos with uncommitted changes
gb clone octocat --dest ~/clone     # clone all of a user's repos
gb fetch https://github.com/o/r/tree/main/src --dest ./src
gb prune --apply                    # delete merged branches (after dry run)
gb stats .                          # analytics for the current repo
echo "$TOKEN" | gb login --with-token
```

## px

A tiny, flat multi-language project runner for python/js/ts/rust/go. Requires a
`.px.json` marker file in the current directory (create with `px init`).

```
px <command> [file]
```

- `init` — create `.px.json` (if missing) and set up each language directory.
- `new <file>` — create `<file>` from a template (e.g. `px new foo.rs`).
  **Launches `$EDITOR` afterward.**
- `run <file>` — execute a file.
- `test <file>` — run tests for a file.
- `check <file>` — syntax/type-check a file.
- `open [lang]` — open the workspace or a language dir in the editor.
  **Interactive.**

Uses a flat layout: pass just a filename, and px resolves it to the one
directory per language.

```sh
px init                             # set up .px.json and language dirs
px run foo.rs                       # run a Rust file
px test foo.py                      # run Python tests
px check foo.ts                     # type-check a TypeScript file
```

## pynb

Python Notebook project manager built on uv. Profiles live in
`~/.dotfiles/.pynb.json`.

```
pynb <command> [--profile|-p NAME] [folder_name]
```

- `init` — initialize/reset the configuration file with default profiles.
- `new <folder_name>` — create a new notebook project (uv env + dependencies).
  **Prompts to open VS Code afterward.**
- `ls` — list notebook projects in a profile's directory.
- `open <folder_name>` — open an existing project in VS Code. **Interactive.**

```sh
pynb init                           # create the config file
pynb new my-analysis                # new project in the default profile
pynb new --profile ml experiment-01 # new project in the 'ml' profile
pynb ls --profile ml                # list projects in 'ml'
```

## qn

Quick Notes CLI with a plugin system. Config at `~/.config/qn/qn.json`; notes
default to `~/notes`.

```
qn [command] [args]
```

- *(no command)* — create a new note. **Opens the editor.**
- `open` / `o` — open the notes directory. **Opens the editor.**
- `init` — initialize configuration.
- `prune` — remove empty note files.
- `append` / `a <text>` — append timestamped text to the append note.
- Plugins (each a single `.py` in `qn/plugins/`, run as `qn <plugin> [args]`):
  - `backup` — backup and restore notes (plain or encrypted)
  - `cm` — command manager: bookmark and fzf-pick shell commands
  - `journ` — daily, weekly and monthly notes
  - `links` — manage URLs in notes
  - `stats` — note statistics (files, words, tags, size, dates)
  - `tags` — print all unique tags in notes

```sh
qn append some quick note           # append text (non-interactive)
qn prune                            # remove empty notes
qn stats                            # note statistics
qn tags                             # list all tags
```

## vivaldi_export

Export Vivaldi browser data (history, bookmarks, sessions) to JSON.

```
vivaldi_export [-o|--output PATH] [-p|--profile PATH]
               [--history-only] [--bookmarks-only] [--sessions-only]
```

- `-o/--output`: output JSON file (default: `vivaldi_export.json`).
- `-p/--profile`: Vivaldi profile path (default: auto-detected per OS).
- With no `--*-only` flag, exports history + bookmarks + sessions.

```sh
vivaldi_export -o export.json       # export everything
vivaldi_export --bookmarks-only     # only bookmarks
vivaldi_export --history-only -o hist.json
```

## dotsync

A dotfile synchronization tool (Rust). Manages config files across systems using
a git repository and profiles. State file: `~/.dotsync.state.json`.

```
dotsync <command>
```

- `init [--config FILE]` — clone the dotfiles repo and create the state file.
  Must be run before other commands.
- `setup --profile <name> [--dry-run]` — back up existing files and create
  symlinks for the profile. Falls back to `default` if the profile is missing.
- `status` — show the active profile and synced dotfiles.
- `refresh` — pull latest changes and update symlinks.
- `backup` — create a timestamped zip of the active profile's dotfiles.
- `destroy` — remove all symlinks for the active profile (and the state file).

```sh
dotsync init --config .dotsync.json
dotsync setup --profile default --dry-run
dotsync status
dotsync refresh
```

Set `LOG_LEVEL=debug` for verbose logging.

## sysprobe

Print system information as pretty-printed JSON to stdout: CPU, memory, OS,
GPU, disks, network interfaces, boot time, and uptime. Takes no arguments.

```sh
sysprobe
```

```sh
sysprobe | jq '.cpu, .memory, .uptime'   # extract fields with jq
```

---

## Repo build script (build.py)

Builds the Rust tools (`dotsync`, `sysprobe`) for multiple platforms. Run with
uv from the repo root.

```
uv run build.py [--tool dotsync|sysprobe] [--target TRIPLE]
                [--output-dir DIR] [--skip-tests] [--list-targets]
```

```sh
uv run build.py --list-targets              # show available build targets
uv run build.py --tool sysprobe             # build one tool for all targets
uv run build.py --skip-tests                # skip cargo test
```