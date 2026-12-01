#!/usr/bin/env python3
"""Preview or file accepted environmental observations under a named region."""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from environment_observations import DESTINATIONS, destination, entry_line, load_environment
from weather_ledger import atomic, lock, propose, require, safe, sha


def transfer(manifest, ids, section, token=None):
    require(section and section.strip() == section and len(section.splitlines()) == 1
            and not section.startswith('#') and '%%' not in section, 'Supply a regional heading on one line.')
    require(ids and len(set(ids)) == len(ids), 'Select distinct environment observation IDs.')
    manifest = manifest.resolve()
    with lock(manifest.parent.parent):
        bundle, document = load_environment(manifest)
        by_id = {row['id']: row for row in document['observations']}
        campaign, number = bundle['sessionIdentity']
        entries = {}
        targets = set()
        for ident in ids:
            row = by_id.get(ident)
            require(row and row['review'] == 'accepted', f'{ident} has no accepted environment observation.')
            targets.add(destination(row['kind']))
            bullet = entry_line(bundle, document, row)
            require(bullet.startswith('- ') and len(bullet.splitlines()) == 1, f'{ident} needs one Markdown bullet.')
            entries[f'%% environment:{campaign}/{number}/{ident} %%'] = bullet
        require(len(targets) == 1, 'Group the selected rows by destination and region.')
        relative = targets.pop()
        ledger = safe(bundle['vault'], relative)
        with lock(ledger.parent):
            for other in {destination(kind) for kind in DESTINATIONS} - {relative}:
                other_text = safe(bundle['vault'], other).read_text()
                require(not any(key in other_text for key in entries),
                        f'Compare the selected entries already filed in {other.stem}.')
            raw = ledger.read_bytes()
            updated, heading, additions = propose(raw.decode('utf-8'), section, entries, campaign=False)
            snapshot = sha(json.dumps([relative.as_posix(), heading, sha(raw), list(entries.items())]))
            if additions and token is not None:
                require(token == snapshot, 'The note or selected entries changed. Inspect the new preview.')
                require(ledger.read_bytes() == raw, f'{ledger.stem} changed during review.')
                atomic(ledger.parent, ledger.name, updated.encode('utf-8'))
            return relative, heading, additions, snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('ids', nargs='+', help='Accepted environment observation IDs')
    parser.add_argument('--section', required=True, help='Regional heading as it appears in the destination note')
    parser.add_argument('--apply', metavar='PREVIEW_TOKEN', help='File the entries in the inspected preview')
    args = parser.parse_args()
    try:
        target, heading, additions, token = transfer(args.manifest, args.ids, args.section, args.apply)
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f'Environment observations: {error}\n')
    print(f'{target.stem} / {heading}')
    if additions:
        print('\n'.join(additions))
        print('Applied.' if args.apply is not None else f'Preview token: {token}')
    else:
        print('All selected entries are already present.')


if __name__ == '__main__':
    main()
