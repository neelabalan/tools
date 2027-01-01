# Authoring qn plugins

Every qn command is a plugin: a single `.py` file in `qn/plugins/`. Files
starting with `_` are shared helper modules, not plugins. qn discovers plugins
by globbing that directory, so dropping in a new file adds a new subcommand
with no registration step.

## Contract

A plugin module must expose two functions:

- `register(parser)`: build the plugin's argparse subcommands. qn calls this
  in-process at startup to build the real argparse tree, so it must be fast
  and import-safe (stdlib only at import time).
- `run(ctx) -> int`: do the work and return an exit code: 0 = success,
  1 = failure, 2 = usage. qn runs the plugin file isolated via
  `uv run --script`, piping a ctx dict as JSON on stdin, and propagates the
  plugin's exit code. Return non-zero on failure instead of printing and
  returning 0. Agents detect failure from the exit code.

The `if __name__ == '__main__'` block reads ctx from stdin and exits with
`run`'s return code:

```python
if __name__ == '__main__':
    import json
    import sys

    sys.exit(run(json.load(sys.stdin)))
```

## The ctx dict

`run(ctx)` receives:

- `config`: merged config dict (defaults + `~/.config/qn/qn.json`)
- `config_path`: path to the config file
- `notes_dir`: resolved notes directory (absolute path string)
- `plugins_dir`: path to `qn/plugins/`
- `editor`: configured editor command
- `timestamp_format`: `'%Y-%m-%d %H:%M:%S'`
- `args`: parsed argparse args as a dict (keyed by the subcommand `dest`)

Prefer ctx data over code: anything stateless should come from ctx.

## Minimal example

```python
"""greet - example plugin"""

import pathlib


class Plugin:
    def __init__(self, ctx: dict):
        self.ctx = ctx

    def run(self) -> int:
        notes_dir = pathlib.Path(self.ctx['notes_dir'])
        print(f'notes live in {notes_dir}')
        return 0


def register(parser) -> None:
    pass


def run(ctx: dict) -> int:
    return Plugin(ctx).run()


if __name__ == '__main__':
    import json
    import sys

    sys.exit(run(json.load(sys.stdin)))
```

Save as `qn/plugins/greet.py`; `qn greet` now works.

## Subcommands

Use `register(parser)` to add subcommands via `parser.add_subparsers(dest=...)`.
The `dest` key becomes the arg in `ctx['args']`. See `cm.py` and `journ.py`
for nested subcommand patterns.

## Runtime dependencies

Plugins run via `uv run --script`, so third-party deps go in a PEP 723
metadata block at the top of the file:

```python
# /// script
# requires-python = "==3.13.*"
# dependencies = ["rich"]
# ///
```

Keep imports stdlib-only at module top level (`register` runs in-process);
import heavy deps inside `run()` if needed.

## Shared helpers

`plugins/_utils.py` holds ctx-taking helpers (`open_in_editor`, `expand_path`,
`save_config`) and the exit-code constants `EXIT_OK` (0), `EXIT_ERROR` (1), and
`EXIT_USAGE` (2). Import with `from _utils import ...`. Use the constants
instead of bare literals in `return`/`sys.exit` for clarity. Note: qn core
duplicates these helpers and constants so it stays a single self-contained
script; keep both copies in sync manually.

## Interactive prompts

qn pipes ctx via stdin, so `input()` will hit EOF. If a plugin must prompt,
read from the terminal instead. See `_prompt` in `cm.py` for the `/dev/tty`
fallback pattern.