# shared helpers for qn plugins. files starting with "_" are helper modules, not plugins.
import collections
import json
import pathlib
import re
import subprocess
import sys

# exit codes: 0 = success, 1 = failure, 2 = usage (like gb). duplicated in qn core.
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2


URL_RE = re.compile(r'https?://\S+')

def extract_tags(content: str) -> set[str]:
    return set(re.findall(r'#(\w+)', URL_RE.sub(' ', content)))


def count_tags(content: str) -> collections.Counter[str]:
    return collections.Counter(re.findall(r'#(\w+)', URL_RE.sub(' ', content)))


def expand_path(path_str: str) -> pathlib.Path:
    if not path_str or '..' in path_str:
        raise ValueError(f'invalid path: {path_str}')
    return pathlib.Path(path_str).expanduser().resolve()


def prompt(prompt_text: str) -> str:
    # qn pipes ctx via stdin, so interactive prompts must read from the terminal
    if sys.stdin.isatty():
        return input(prompt_text).strip()
    try:
        with open('/dev/tty') as tty:
            print(prompt_text, end='', flush=True)
            return tty.readline().strip()
    except OSError:
        print(prompt_text, end='')
        return ''


def open_in_editor(ctx: dict, file_path: pathlib.Path, also_open_directory: bool = False) -> int:
    editor = ctx['config'].get('editor', 'vim')
    if not editor or any(c in editor for c in ';&|`') or '$(' in editor:
        print(f'invalid editor command: {editor}')
        return EXIT_ERROR

    cmd = [editor, ctx['notes_dir'], str(file_path)] if also_open_directory else [editor, str(file_path)]
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError:
        print(f'failed to open {file_path} with {editor}')
        return EXIT_ERROR
    except FileNotFoundError:
        print(f"editor '{editor}' not found")
        return EXIT_ERROR
    return EXIT_OK


def save_config(ctx: dict, config: dict) -> None:
    config_path = pathlib.Path(ctx['config_path'])
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(config, indent=4))
    config_path.chmod(0o600)
