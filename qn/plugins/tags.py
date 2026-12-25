"""print tag usage counts as TSV, or plain tag list with --plain"""

import collections
import pathlib
import sys

from _utils import EXIT_OK
from _utils import count_tags


class Plugin:
    def __init__(self, ctx: dict):
        self.ctx = ctx

    def run(self) -> int:
        notes_dir = pathlib.Path(self.ctx['notes_dir'])
        counts: collections.Counter[str] = collections.Counter()
        for file_path in notes_dir.rglob('*.md'):
            try:
                content = file_path.read_text(encoding='utf-8', errors='ignore')
            except OSError:
                continue
            counts.update(count_tags(content))

        if not counts:
            print('no tags found.', file=sys.stderr)
            return EXIT_OK

        if self.ctx['args'].get('plain'):
            print('\n'.join(sorted(counts, key=str.lower)))
        else:
            width = max(len(tag) for tag in counts)
            for tag, count in sorted(counts.items(), key=lambda item: (-item[1], item[0].lower())):
                print(f'{tag:<{width}}\t{count}')
        return EXIT_OK


def register(parser) -> None:
    parser.add_argument('--plain', action='store_true', help='print tags without counts')


def run(ctx: dict) -> int:
    return Plugin(ctx).run()


if __name__ == '__main__':
    import json

    sys.exit(run(json.load(sys.stdin)))