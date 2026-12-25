---
name: qn
description: >-
  Read and manage personal quick notes with the qn CLI. Use when asked to
  find, read, add, organize, or back up markdown notes, journal entries,
  command bookmarks, or links in the notes directory.
---

# qn: quick notes

qn manages a directory of plain markdown notes. Notes are just files, so the
agent can find and edit them directly with rg/grep and the read/edit tools.
qn adds a tag index, journaling, command bookmarks, link auditing, and backups
on top. qn is tag-driven: there is no search command, and none is needed.
See `NOTES.md` in this directory for how notes are written: tag conventions,
qn-links blocks, and retrieval patterns.

## Locating the notes

Config lives at `~/.config/qn/qn.json`. The `notes_dir` key (e.g. `~/notes`)
is the notes directory; expand `~` before use. The link index sqlite db is at
`~/.config/qn/qn.db`. Read the config to resolve `notes_dir`, `append_note`,
`backup_dir`, and `editor`.

## Note layout

- `<8-hex-id>.md`: regular notes, tagged with `#tag` markers in the text
- `inbox.md`: append target for `qn append` (timestamped `###` entries)
- `command.md`: command bookmarks for `qn cm`
- `daily/YYYYMMDD.md`, `weekly/YYYYMMDD-YYYYMMDD.md`, `monthly/YYYYMM.md`:
  journal notes
- `archived/`, `images/`: supporting directories

## Tag-based workflow

Notes are organized by `#tag` markers. To work on a topic:

1. `qn tags`: list every unique tag across all notes.
2. `rg -l '#<tag>' <notes_dir>`: find the notes carrying that tag.
3. Read or edit the matched files directly.

`rg`/`grep` over the notes directory is the primary way to find note content.
URLs are additionally indexed by tag in `~/.config/qn/qn.db`; query it to
retrieve links by tag (see `NOTES.md`).

## Commands

### Safe (read-only)

- `qn tags`: print all unique tags.
- `qn stats`: note statistics (files, words, tags, size, date range).
- `qn links audit`: report dead links (run `qn links catalog` first).
- `qn links dupes`: report URLs appearing in multiple notes.
- `qn cm where`: print the path to `command.md`.
- `qn cm list [--tag <t>] [--query <text>] [--json]`: list saved commands,
  optionally filtered by tag or a substring across command/tags/description.
  `--json` prints `[{"command", "tags", "description"}]`.

### Mutating

- `qn append <text>`: append a timestamped entry to the `append_note` file
  (usually `inbox.md`).
- `qn cm new --command '<cmd>' --tag <t> --description '<desc>'`: bookmark a
  command. Pass all three flags to stay non-interactive; a missing
  `--description` falls back to a terminal prompt.
- `qn prune`: delete empty note files.
- `qn links catalog`: scan notes and rebuild the link index. Hits the network
  to fetch titles for new URLs.
- `qn backup create [--encrypt]`: back up the notes directory to `backup_dir`.

### Interactive (do not run as an agent)

These block on `$EDITOR`, fzf, or terminal prompts:

- `qn` (no args): create a note and open it in the editor.
- `qn open`: open the notes directory in the editor.
- `qn init`: interactive config setup.
- `qn journ daily|weekly|monthly`: create/open a journal note in the editor.
- `qn cm add`, `qn cm pick`, `qn cm edit`: fzf or editor driven.
- `qn backup restore`, `qn backup configure`: prompt driven.
- `qn links browse`: starts a local web server.

To create a journal note as an agent, write the file directly following the
layout above (e.g. `daily/20261224.md`).

## Rules for agents

- Exit codes: 0 = success, 1 = failure, 2 = usage. Check `$?` to detect
  failures; error messages go to stdout.
- Notes are plain markdown: prefer rg/grep plus read/edit tools for finding
  and changing note content.
- Use `qn tags` to discover the tag vocabulary, then rg for `#tag`.
- Never run the interactive commands above; they hang without a terminal.
- `qn append` is the built-in way to add timestamped entries.
- To retrieve a saved command, use `qn cm list --json` (add `--tag`/`--query`
  to filter); to save one, use `qn cm new` with all three flags. Edit or delete
  commands by editing `command.md` directly.
- `qn links catalog` needs network; `audit` and `dupes` are offline.
- `qn backup create` writes to `backup_dir` from config.

## Extending qn

Each qn command is a plugin: a single .py file in `qn/plugins/`. See
`PLUGINS.md` in this directory for the plugin authoring guide.