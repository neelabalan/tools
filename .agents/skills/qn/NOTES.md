# Writing notes with qn

qn notes are plain markdown files. qn keeps no database of note content:
organization comes entirely from `#tags` in the text plus a tagged link index
built from those tags. The philosophy is to use tags effectively. There is
no search command, and none is needed. Before adding anything (especially a
URL), decide which tag it belongs to and where it fits.

## Note layout

- `<8-hex-id>.md`: topic notes. `qn new '<text>'` writes the text to a new
  note and prints its path; `qn` (interactive) creates an empty note and
  opens the editor. The hex name is random. The content and tags carry the
  meaning.
- `inbox.md`: capture target. `qn append '<text>'` adds a timestamped
  `### YYYY-MM-DD HH:MM:SS` entry. Capture here first, organize later.
- `command.md`: command bookmarks (`command:` / `tag:` / `description:`
  blocks separated by `---`), managed by `qn cm`.
- `daily/YYYYMMDD.md`, `weekly/YYYYMMDD-YYYYMMDD.md`, `monthly/YYYYMM.md`:
  journals.
- `archived/`: finished weekly notes and retired topic notes.
- `images/`: attachments.

## Writing a note

Notes are malleable markdown; the conventions that matter:

- Open the note with a tag line declaring its topic: `#python #asyncio` or
  `> #linux #networking`. This is the note's identity.
- Body is nested bullet lists (4-space indent), quotes, or prose - whatever
  fits the topic. One note per topic; split when it grows.
- Inline `#tags` mark facets inside the body: `#quote`, `#todo`, `#idea`,
  `#questions`.
- Date tags (`#20260101`) mark when a capture or consolidation happened.

## Tags

### Creating tags

- Lowercase alphanumeric, no spaces: `#databases`, `#networking`. Inside
  qn-links blocks only `#([a-z0-9]+)` is recognized, so keep qn-links tags
  lowercase.
- Check the vocabulary before inventing: `qn tags` lists every unique tag
  across all notes. Reuse an existing tag when it fits; the vocabulary is
  large, and overlapping near-duplicate tags dilute retrieval.
- Common tag families:
    - topics: `#python` `#rust` `#go` `#linux` `#k8s` `#llm`
    - resource types (mostly inside qn-links): `#reference` `#videos`
      `#books` `#paper` `#tools`
    - status/meta: `#todo` `#idea` `#questions` `#quote` `#capture`
      `#consolidation` `#important` `#later`
    - dates: `#20250101`

### Retrieving with tags

1. `qn tags` - the full vocabulary.
2. `rg -l '#python' <notes_dir>` - notes carrying a tag.
3. `rg '#python' -C 3 <notes_dir>` - tag mentions with context.
4. Narrow further: `rg -l '#todo' <notes_dir> | xargs rg -l '#python'`.
5. Saved commands: `qn cm list --tag git [--query text] [--json]`.
6. Links by tag: query the link index (see below).

## Link management

URLs live in a tagged block delimited by HTML comments:

```
<!-- qn-links -->
- #python
    - #asyncio
        - https://docs.python.org/3/library/asyncio-task.html
    - #reference
        - https://peps.python.org/ #videos
<!-- /qn-links -->
```

Rules:

- `- #tag` lines open a tag group; 4-space indentation nests sub-tags. A URL
  inherits every tag on the path above it.
- A tag after a URL on the same line adds an extra tag to that URL.
- A URL with no tag anywhere above it is indexed as `untagged` - a smell;
  give it a group.
- Each URL lives in exactly one place. `qn links catalog` fails if the same
  URL appears in two tag blocks; `qn links dupes` reports URLs repeated
  anywhere in the notes.
- Bare URLs in note bodies are indexed as `untagged`. When you know the tag,
  move the URL into the qn-links block instead.

Commands:

- `qn links catalog`: rescan all notes, rebuild the index at
  `~/.config/qn/qn.db`, fetch titles for new URLs (needs network).
- `qn links audit`: report dead links (offline).
- `qn links dupes`: report duplicate URLs (offline).
- `qn links browse`: web UI for the index (port from qn config).

Retrieving from the index (sqlite, `~/.config/qn/qn.db`):

```
-- links for a tag, with titles
sqlite3 ~/.config/qn/qn.db "
  SELECT l.url, l.title FROM links l
  JOIN link_tags lt ON l.url = lt.url
  WHERE lt.tag_name = 'python' ORDER BY l.domain"

-- tag vocabulary by link count
sqlite3 ~/.config/qn/qn.db "
  SELECT tag_name, link_count FROM tags ORDER BY link_count DESC"

-- where a URL lives
sqlite3 ~/.config/qn/qn.db "SELECT file_path FROM links WHERE url = '<url>'"
```

Schema: `links(url, title, status, status_code, last_checked, domain,
first_seen, file_path)`, `tags(tag_name, link_count)`,
`link_tags(url, tag_name)`.

## Workflow

1. **Capture**: `qn append` to the inbox; add inline tags when obvious.
2. **Consolidate**: review the inbox periodically; move entries into topic
   notes with a proper tag line; mark the pass with `#consolidation` and a
   date tag.
3. **Organize**: file URLs into the topic note's qn-links block under the
   right tag group; run `qn links catalog` after editing links.
4. **Archive**: move finished weekly notes and retired topic notes to
   `archived/`.

## Rules for agents

- Think about tags before adding: which tag, which note, which qn-links
  group.
- Reuse existing tags (`qn tags`) before inventing new ones.
- Keep qn-links tags lowercase alphanumeric.
- Never leave a URL bare in a note body when its tag is known; put it in the
  qn-links block.
- After link edits: `qn links dupes` (offline) and `qn links catalog`
  (network) to refresh the index.
- Notes are malleable: don't force structure, but keep the tag line and
  qn-links conventions - they are what makes tags and retrieval work.