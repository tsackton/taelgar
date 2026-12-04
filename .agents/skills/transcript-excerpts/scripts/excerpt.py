#!/usr/bin/env python3
"""Retrieve an inclusive UID range from a polished transcript, preserving complete turns."""
from pathlib import Path
import argparse
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'process-transcript' / 'scripts'))
import polished_source
from transcript_core import atomic, lock, require, safe, sha


def select(turns, coverage, bounds):
    groups = polished_source.turn_groups(turns)
    if bounds:
        # A turn can span UIDs and consecutive speakers can share a UID.
        # Expand to the whole connected group at both ends of the passage.
        uid_group = {uid: i for i, group in enumerate(groups)
                     for turn in group['turns'] for uid, _, _ in turn['spans']}
        positions = {uid: i for i, (uid, _, _) in enumerate(coverage)}
        start, end = bounds
        require(start in positions and end in positions, 'Unknown source UID in requested range')
        require(positions[start] <= positions[end], 'Reversed UID range')
        groups = groups[uid_group[start]:uid_group[end] + 1]
    text = ''.join(turn['raw'] for group in groups for turn in group['turns'])
    return groups[0]['startUid'], groups[-1]['endUid'], text


def save(bundle, name, content, expected):
    require(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name), 'Use a short lowercase name with optional hyphens')
    relative = f'cleaned/transcript-excerpts/{name}-transcript.md'
    # Serialize against corrections and other excerpt writers using the bundle lock.
    with lock(bundle['root']):
        path = safe(bundle['root'], relative)
        for source, digest in bundle['fingerprints'].items():
            require(path != safe(bundle['root'], source), 'Excerpt would replace a source')
            require(sha(safe(bundle['root'], source).read_bytes()) == digest, 'Source changed while preparing excerpt')
        if path.exists():
            old = path.read_bytes()
            if old == content:
                return path
            require(expected == sha(old), 'Excerpt already exists. Inspect it before refreshing with --expect-sha256.')
        else:
            require(expected is None, 'The excerpt selected for refresh is missing')
        atomic(bundle['root'], relative, content)
        return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--session-yaml', type=Path, help='Use the registered polished transcript')
    source.add_argument('--transcript', type=Path, help='Read standalone polished Markdown with UID spans')
    parser.add_argument('--uids', nargs=2, metavar=('FIRST', 'LAST'), help='Include both endpoints. Defaults to all turns.')
    parser.add_argument('--save-as', metavar='NAME', help='Save this excerpt in the selected session bundle')
    parser.add_argument('--expect-sha256', help='Hash of an inspected saved excerpt to refresh')
    args = parser.parse_args()
    if args.save_as and not args.session_yaml:
        parser.error('--save-as needs a session bundle')
    if args.expect_sha256 and not args.save_as:
        parser.error('--expect-sha256 needs --save-as')
    try:
        newline = '\n'
        if args.session_yaml:
            bundle = polished_source.load(args.session_yaml, allow_unknown_dates=True)
            turns, coverage = bundle['turns'], bundle['coverage']
        else:
            standalone = args.transcript.read_bytes().decode('utf-8')
            if '\r\n' in standalone and '\n' not in standalone.replace('\r\n', ''):
                newline = '\r\n'
                standalone = standalone.replace('\r\n', '\n')
            _, turns, coverage = polished_source.read_polished(standalone)
        first, last, text = select(turns, coverage, args.uids)
        print(f'Included {first} through {last}', file=sys.stderr)
        if args.save_as:
            source_path = bundle['source'].relative_to(bundle['root']).as_posix()
            heading = f'# {args.save_as.replace("-", " ")}\n\nSource: {source_path}\nSource UIDs: {first} through {last}\n\n'
            print(save(bundle, args.save_as, (heading + text).encode(), args.expect_sha256))
        else:
            sys.stdout.buffer.write(text.replace('\n', newline).encode())
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
