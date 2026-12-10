#!/usr/bin/env python3
"""Preview or add selected, accepted observations to Weather in Play."""
import argparse
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'process-transcript/scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / '_tools/Scripts'))
from campaign_registry import load_campaigns
from transcript_core import atomic, lock, require, safe, sha

LEDGER = Path('Background/Climate and Environment/Weather in Play.md')


def selected_entries(bundle, document, ids, entry_line):
    by_id = {row['id']: row for row in document['observations']}
    require(ids and len(set(ids)) == len(ids), 'Select distinct accepted weather observation IDs.')
    campaign, number = bundle['sessionIdentity']
    entries = {}
    for ident in ids:
        row = by_id.get(ident)
        require(row is not None and row['review'] == 'accepted', f'{ident} has no accepted weather observation.')
        line = entry_line(bundle, document, row)
        require(line.startswith('- ') and len(line.splitlines()) == 1, f'{ident} needs one Markdown bullet.')
        entries[f'%% weather:{campaign}/{number}/{ident} %%'] = line
    return entries


def propose(text, section, entries, *, campaign=True):
    """Insert new bullets without rendering existing Markdown again."""
    lines = text.splitlines(keepends=True)
    newline = '\r\n' if '\r\n' in text else '\n'
    default_heading = section.removesuffix(' Campaign') if campaign else section
    labels = {section, default_heading}
    titles = {'## ' + label for label in labels}
    headings = [i for i, line in enumerate(lines) if line.rstrip() in titles]
    require(len(headings) <= 1, f'Ambiguous sections for {section}.')
    if headings:
        start = headings[0]
        heading = lines[start].rstrip()[3:]
        end = next((i for i in range(start + 1, len(lines))
                    if lines[i].startswith(('## ', '# ', '%%^'))), len(lines))
    else:
        start = -1
        heading = default_heading
        end = next((i for i, line in enumerate(lines) if line.startswith(('%%^povNotes:', '%%^Metadata:', '%%^Lint'))), len(lines))

    existing = [line.rstrip('\r\n') for line in lines]
    insert = []
    for key, bullet in entries.items():
        keyed = [i for i, line in enumerate(existing) if key in line]
        if keyed:
            require(len(keyed) == 1 and headings and start < keyed[0] < end
                    and existing[keyed[0]] == f'{bullet} {key}',
                    f'{key} already appears with different text or placement. Compare the existing entry.')
            continue
        # Unkeyed historical rows may link a different session or use other words.
        # A matching date/place label deserves comparison before a second bullet.
        label = re.match(r'- \*\*.+?\*\*', bullet)
        if bullet in existing:
            if not campaign:
                require(headings and all(start < i < end for i, line in enumerate(existing) if line == bullet),
                        'Compare the identical entry already filed under a different region.')
            continue
        if campaign and label and any(line.startswith(label[0]) for line in [*existing, *insert]):
            raise ValueError(f'Compare existing coverage of {label[0][2:]}. Merge any additional evidence into the existing row after approval.')
        insert.append(f'{bullet} {key}')
    if not insert:
        return text, heading, insert

    if headings and not campaign:
        # Regional entries belong to the selected H2, above any nested topics.
        end = next((i for i in range(start + 1, end) if lines[i].startswith('### ')), end)
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    before, after = ''.join(lines[:end]), ''.join(lines[end:])
    if before and not before.endswith('\n'):
        before += newline
    if not headings:
        before += f'{newline}## {heading}{newline}{newline}'
    elif end == start + 1:
        before += newline
    suffix = newline if after and after.splitlines()[0].strip() else ''
    return before + newline.join(insert) + newline + suffix + after, heading, insert


def transfer(manifest, ids, token=None):
    from weather_observations import entry_line, load_weather

    manifest = manifest.resolve()
    with lock(manifest.parent.parent):
        bundle, document = load_weather(manifest)
        ledger = safe(bundle['vault'], LEDGER)
        campaign_id, _ = bundle['sessionIdentity']
        name = load_campaigns(bundle['vault'])[campaign_id]['name']
        entries = selected_entries(bundle, document, ids, entry_line)
        # Two campaigns may update the same ledger at the same time.
        with lock(ledger.parent):
            raw = ledger.read_bytes()
            updated, heading, added = propose(raw.decode('utf-8'), name, entries)
            snapshot = sha(json.dumps([sha(raw), heading, list(entries.items())]))
            if added and token is not None:
                require(token == snapshot, 'The note or selected entries changed. Inspect the new preview.')
                require(ledger.read_bytes() == raw, 'Weather in Play changed during review.')
                atomic(ledger.parent, ledger.name, updated.encode('utf-8'))
            return heading, added, snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('ids', nargs='+', help='Accepted IDs whose entries are new to Weather in Play')
    parser.add_argument('--apply', metavar='PREVIEW_TOKEN', help='Add the entries in this inspected preview')
    args = parser.parse_args()
    try:
        heading, added, token = transfer(args.manifest, args.ids, args.apply)
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f'Weather in Play: {error}\n')
    print(f'## {heading}')
    if added:
        print('\n'.join(added))
        print('Applied.' if args.apply is not None else f'Preview token: {token}')
    else:
        print('All selected entries are already present.')


if __name__ == '__main__':
    main()
