---
name: gb
description: >-
  Survey and manage many local git repositories with the gb CLI. Use when asked
  to audit, report on, update, or clean up git repositories under a directory
  tree, or to inspect a single repository's history.
---

# gb: git multitool

gb works with many local git repositories at once. Most commands scan a
directory tree for repositories and report or act on each one. `status` is the
primary survey command and the only one with `--json`; the rest print plain
text.

## Shared arguments

These apply to `status`, `pull`, `prune`, and `stale`:

- `paths...`: directories to scan for repositories. Default is the current
  directory. Repositories are found up to `--depth` levels below each path
  (default `2`).
- `--workers N`: concurrency (default `8`, or `4`/`5` where noted).

## Surveying (read-only)

### status

```
gb status [paths...] [--depth N] [--fetch] [--json] [--dirty] [--out-of-sync] [--quiet] [--workers N]
```

Reports each repository's state. Default output is a fixed-width table plus a
summary footer (for humans). **Agents should use `--json`.**

- `--json`: print a JSON array instead of the table.
- `--fetch`: run `git fetch` first so ahead/behind counts are accurate.
  Without it, ahead/behind reflects the last fetch (may be stale). Slower,
  uses the network. If a repo's fetch fails, it is labeled `fetch-failed` and
  its sync state is hidden; stale tracking info is never reported as truth.
- `--dirty` / `--out-of-sync`: filter the **table** to repos with uncommitted
  changes / repos ahead or behind upstream. **These do not apply to `--json`**
  (it prints all repos); filter the JSON yourself.
- `--quiet`: skip the summary footer (table mode only).

#### JSON output (`--json`)

A top-level JSON array, one object per repository, sorted by name. Fields are
omitted when zero/empty, so a clean repo is minimal:

```json
[
  { "name": "anyio", "path": "/Users/me/code/anyio", "branch": "master", "label": "clean" },
  { "name": "tools", "path": "/Users/me/code/tools", "branch": "main", "label": "dirty,ahead,no-upstream", "ahead": 1, "unstaged": 2 }
]
```

Fields: `name`, `path`, `label` always; `branch` when non-empty; `ahead`,
`behind`, `staged`, `unstaged`, `untracked`, `conflicts`, `stashes` only when
> 0; `error` and `fetch_error` when non-empty. `has_upstream` is never emitted
: a repo has no upstream iff `label` contains `no-upstream`. When `--fetch`
fails for a repo, `ahead`/`behind` are omitted (stale) and `fetch_error`
carries the reason.

#### Labels

`label` is a comma-joined list, in this order: `dirty`, then the sync state
(`diverged` | `ahead` | `behind`, or `fetch-failed`), then `no-upstream`. Tokens:

- `clean`: no changes, in sync with upstream, has an upstream.
- `dirty`: has uncommitted changes (staged, unstaged, untracked, or conflicts).
- `ahead` / `behind`: ahead of / behind upstream.
- `diverged`: both ahead and behind upstream.
- `fetch-failed`: `--fetch` could not reach the remote, so the sync state is
  unknown; no `ahead`/`behind`/`diverged` token is reported (stale data is not
  claimed). Only appears with `--fetch`.
- `no-upstream`: the current branch has no upstream branch.
- `error`: the repo could not be read; this is the **only** token present.

A repo with no upstream and uncommitted changes is `dirty,no-upstream`.

### stale

```
gb stale [paths...] [--depth N] [--days N] [--workers N]
```

Lists repos whose last commit is at least `--days` old (default `90`), sorted
most-idle first. Read-only.

- Output: one line per stale repo: `<name>  <N>d idle  last commit <date>  <path>`.
- If none match: `no repos idle for <N>+ days`.

### stats

```
gb stats [path]
```

Commit, contributor, and file statistics for **one** repository (default the
current directory). Read-only. Prints a plain-text report: average commits per
day/week/month, unique contributors, top committers, first/last commit dates,
lines added/removed, top changed files, branch and file counts, and files by
extension.

## Updating (mutates state, guarded)

### pull

```
gb pull [paths...] [--depth N] [--workers N]
```

Fast-forward pulls every clean repo. Uses `git pull --ff-only` (never merges or
rebases) and **skips** repos that are dirty, have no upstream, or have a status
error.

- Output: one line per repo (`pulled: <name>`, `skipped (<reason>): <name>`,
  or `failed: <name>: <error>`), then a `pulled: N, skipped: N, failed: N`
  summary.
- Exits 0 even if some repos fail; check the `failed:` lines.

### prune

```
gb prune [paths...] [--depth N] [--protect main,master] [--apply] [--workers N]
```

Deletes local branches already merged into the current branch.

- **Dry run by default**: prints `would delete: <repo>/<branch>` and deletes
  nothing. Pass `--apply` to actually delete.
- `--protect`: comma-separated branch names to never delete (default
  `main,master`).
- Output: `would delete:` / `deleted:` / `failed to delete:` per branch, or
  `no merged branches found`. A dry run ends with a reminder to pass `--apply`.

## Fetching from a forge (network)

### clone

```
gb clone <target> [--dest DIR] [--ssh] [--include-forks] [--include-archived] [--workers N] [--token T]
```

Clones every repository from a github/gitlab account, org, or group. `target`
is an account name or profile URL (e.g. `octocat`,
`https://github.com/octocat`). Skips repos that already exist at the
destination.

- Output: `cloned:` / `skipped (already exists):` / `failed:` per repo, then a
  summary.
- Works on github.com/gitlab.com without a login for public repos; pass
  `--token` (or use a saved `gb login`) for private repos or higher rate
  limits.

### fetch

```
gb fetch <url> [--dest DIR] [--workers N] [--token T]
```

Downloads a single file or folder from a repo URL (no full clone), e.g.
`https://github.com/owner/repo/tree/main/path`. Exits 1 if the destination
already exists, the path is not found, or a download fails.

## Credentials

### login

```
gb login [host] [--forge github|gitlab] [--with-token]
```

Saves an access token for a git host (default `github.com`) to
`~/.config/gb/credentials.json`.

- `--with-token`: read the token from **stdin** (non-interactive; use this as
  an agent), e.g. `gb login --with-token < token.txt`.
- Without `--with-token`, it prompts on the terminal (interactive). **Agents
  should not run bare `login`.**
- `--forge`: only needed for hosts other than github.com/gitlab.com.

### logout

```
gb logout [host]
```

Removes the saved token for a host. Prints `no saved login for <host>` if there
was none.

## Exit codes

- `0` success: everything succeeded, or nothing to do (`stale`/`prune` finding
  nothing, `pull` skipping all repos).
- `1` something failed: no git repositories found; path is not a git repository
  (`stats`); unknown host; missing required input (no account in `clone` target,
  empty token, `fetch` destination exists / not found); or `clone`/`pull`/`prune`
  where at least one repo failed (the per-repo `failed:` lines are printed first).

`status` is the exception: per-repo problems (an unreadable repo, a failed
`--fetch`) do **not** fail the command; they show in the output (`error` /
`fetch-failed` labels, `error` / `fetch_error` fields) and it still exits 0.

## Rules for agents

- `status` is the primary survey command and the only one with `--json`. Use
  `--json` to parse; the table is for humans.
- `--json` prints **all** repos and ignores `--dirty`/`--out-of-sync`. Apply
  those filters yourself (e.g. keep repos whose `label` contains `dirty`, or
  that have `ahead`/`behind`).
- Add `--fetch` to `status` only when you need accurate ahead/behind; it is
  slower and hits the network.
- Read-only and always safe: `status`, `stale`, `stats`.
- `pull` and `prune` mutate state but are guarded: `pull` is ff-only and skips
  dirty repos; `prune` is a dry run unless you pass `--apply`.
- Check exit codes: `clone`/`pull`/`prune` exit 1 if any repo failed. `status`
  exits 0 even when individual repos have errors; inspect the labels/fields.
- `clone` and `fetch` hit the network and write to disk; public repos need no
  login.
- For `login`, always use `--with-token` (stdin) to stay non-interactive; never
  run bare `login`, which prompts.