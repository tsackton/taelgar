#!/usr/bin/env python3
"""Validate and save played weather from the structured extraction's sequential read."""
import argparse
import json
from pathlib import Path
import re
import sys

import yaml

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'map-transcript-scenes/scripts'))
import scene_map
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / '_scripts'))
from session_bundles import session_identity, session_number
from transcript_core import atomic, current_hash, lock, safe

KEY = 'weather-observations'
VERSION = '0.1-weather-observations'
PREP = Path('Background/Climate and Environment/Weather Prep')
require = scene_map.require


def open_bundle(manifest):
    manifest = manifest.resolve()
    identity = session_identity(manifest, vault=scene_map.VAULT)
    bundle = scene_map.load(manifest, vault_root=scene_map.VAULT, allow_unknown_dates=True)
    bundle['sessionIdentity'] = identity
    return bundle


def provenance(bundle):
    manifest = bundle['manifest']
    return dict(sessionId=manifest.name.removesuffix('-session.yaml'), sessionYaml=bundle['sessionYaml'],
                sessionYamlSha256=bundle['fingerprints'][str(manifest.relative_to(bundle['root']))],
                transcriptPath=bundle['source'].relative_to(bundle['vault']).as_posix(),
                transcriptSha256=bundle['sourceSha256'])


def output_path(manifest, directory):
    return safe(directory, manifest.name.removesuffix('-session.yaml') + '-' + KEY + '.json')


def validate(bundle, document):
    scene_map.object_fields(document, {'schemaVersion', 'provenance', 'observations'},
                            {'sessionNote', 'limitations'}, KEY)
    require(document['schemaVersion'] == VERSION, 'Unsupported weather observation format')
    require(document['provenance'] == provenance(bundle), 'Stale source for weather-observations')
    if 'sessionNote' in document:
        scene_map.string(document['sessionNote'], 'sessionNote')
        path = safe(bundle['vault'], document['sessionNote'])
        require(path.is_file() and path.suffix == '.md', 'Missing weather session note')
        with path.open(encoding='utf-8-sig') as note:
            require(note.readline().strip() == '---', 'Weather session note needs frontmatter')
            header = []
            for line in note:
                if line.rstrip() == '---':
                    break
                header.append(line)
            else:
                raise ValueError('Weather session note has unclosed frontmatter')
        try:
            fields = yaml.safe_load(''.join(header))
        except yaml.YAMLError as error:
            raise ValueError(f'Invalid weather session note frontmatter: {error}') from error
        require(isinstance(fields, dict) and
                (fields.get('campaign'), session_number(fields.get('sessionNumber'))) == bundle['sessionIdentity'],
                'Weather session note refers to a different campaign or session')
    if 'limitations' in document:
        scene_map.string(document['limitations'], 'weather limitations')
    groups = {(g['startUid'], g['endUid']): g['turns'] for g in bundle['groups']}

    def check_evidence(items):
        require(isinstance(items, list) and items, 'Weather needs exact transcript evidence')
        for item in items:
            scene_map.object_fields(item, {'startUid', 'endUid', 'quote'}, set(), 'weather evidence')
            turns = groups.get((item['startUid'], item['endUid']))
            require(turns, 'Cite one whole polished UID group per weather quote')
            excerpt = item['quote']
            require(isinstance(excerpt, str) and excerpt.strip() and any(excerpt in t['body'] for t in turns),
                    f"Weather quote missing from {item['startUid']}–{item['endUid']}")

    require(isinstance(document['observations'], list), 'Weather observations must be a list')
    seen = set()
    for row in document['observations']:
        scene_map.object_fields(row, {'id', 'date', 'place', 'weather', 'evidence', 'review'},
                                {'note', 'forecastDay'}, 'weather observation')
        ident = row['id']
        require(isinstance(ident, str) and re.fullmatch(r'w[0-9]+', ident) and ident not in seen,
                'Weather IDs must be unique w IDs')
        seen.add(ident)
        for field in ('date', 'place', 'weather', 'note'):
            if field in row:
                scene_map.string(row[field], f'{ident} {field}')
        require(row['review'] in ('proposed', 'accepted', 'deferred', 'declined'), f'{ident} has unknown review status')
        check_evidence(row['evidence'])
        if 'forecastDay' in row:
            day = row['forecastDay']
            scene_map.object_fields(day, {'path', 'heading'}, {'evidence', 'dmConfirmation'}, 'forecastDay')
            require(('evidence' in day) != ('dmConfirmation' in day),
                    'Forecast use needs transcript evidence or explicit DM confirmation')
            if 'evidence' in day:
                check_evidence(day['evidence'])
            else:
                scene_map.string(day['dmConfirmation'], 'DM confirmation of forecast use')
            scene_map.string(day['path'], 'forecast path')
            scene_map.string(day['heading'], 'forecast day heading')
            path = safe(bundle['vault'], day['path'])
            require(path.resolve().is_relative_to(bundle['vault'] / PREP) and path.is_file() and path.suffix == '.md',
                    'Forecast day must be in a saved Weather Prep episode')
            headings = re.findall(r'^#{1,6}[ \t]+(.+?)[ \t]*$', path.read_text(encoding='utf-8'), re.M)
            require(headings.count(day['heading']) == 1, 'Missing or ambiguous forecast day heading')


def load_weather(manifest):
    bundle = open_bundle(manifest)
    document = json.loads(output_path(bundle['manifest'], bundle['manifest'].parent).read_bytes())
    validate(bundle, document)
    return bundle, document


def entry_line(bundle, document, row):
    note = Path(document.get('sessionNote') or bundle['source'].relative_to(bundle['vault']))
    link = f'[[{note.with_suffix("").as_posix()}|{note.stem}]]'
    if day := row.get('forecastDay'):
        episode = Path(day['path']).with_suffix('').as_posix()
        link += f' · [[{episode}#{day["heading"]}|{day["heading"]}]]'
    return f'- **{row["date"]} — {row["place"]}.** {row["weather"]} {link}'


def review_section(bundle, document):
    if document is None:
        return 'Played weather has not been extracted for this bundle.'
    entries = []
    for row in document['observations']:
        # Declines remain in the owning file for reruns, off the proposal list.
        if row['review'] == 'declined':
            continue
        refs = [item['startUid'] if item['startUid'] == item['endUid']
                else item['startUid'] + '–' + item['endUid'] for item in row['evidence']]
        entries.extend([entry_line(bundle, document, row),
                        f'  - {row["id"]} · {row["review"]} · {", ".join(dict.fromkeys(refs))}'
                        + (' · ' + row['note'] if row.get('note') else '')])
    if entries:
        return '\n'.join(entries)
    if document['observations']:
        return 'All extracted weather entries were declined in review.'
    return ('No weather observations in the covered passages.' if document.get('limitations')
            else 'No played weather established in this transcript.')


def check_decisions(previous, document, reviewed):
    old = {row['id']: row for row in previous.get('observations', [])}
    new = {row['id']: row for row in document['observations']}
    require(reviewed <= new.keys(), 'A reviewed ID must be retained in the weather observations')
    for ident in old.keys() | new.keys():
        before, after = old.get(ident, {}), new.get(ident, {})
        decided = any(row.get('review', 'proposed') != 'proposed' or
                      'dmConfirmation' in row.get('forecastDay', {}) for row in (before, after))
        if decided and before != after:
            require(ident in reviewed, f'Preserve human weather decision {ident} or supply its explicit --review')
    if any(r['review'] == 'accepted' and r['id'] not in reviewed for r in old.values()):
        require(document.get('sessionNote') == previous.get('sessionNote'),
                'Changing the session link affects accepted weather entries')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument('--prepare', action='store_true', help='Print a working copy with its prior fingerprint')
    actions.add_argument('--save', type=Path, help='Validate and save a completed working copy')
    parser.add_argument('--review', action='append', default=[], metavar='ID',
                        help='Apply the explicit human review decision for this ID')
    parser.add_argument('--output-dir', type=Path, help='Separate directory for a comparison trial')
    args = parser.parse_args()
    bundle = open_bundle(args.manifest)
    manifest = bundle['manifest']
    directory = (args.output_dir or manifest.parent).resolve()
    require(directory == manifest.parent or not list(directory.glob('*-session.yaml')),
            'Another registered session cannot be the output directory')
    path = output_path(manifest, directory)
    require(path not in {bundle['root'] / rel for rel in bundle['fingerprints']}, 'Weather output aliases source')
    with lock(bundle['root']):
        scene_map.check_inputs(bundle)
        raw = path.read_bytes() if path.exists() else None
        previous = json.loads(raw) if raw is not None else {}
        fingerprint = scene_map.draft.sha(raw) if raw is not None else None
        if args.prepare:
            document = previous or dict(schemaVersion=VERSION, provenance=provenance(bundle), observations=[])
            working = dict(previousSha256=fingerprint, document=document)
            if document['provenance'] != provenance(bundle):
                working['currentProvenance'] = provenance(bundle)
            print(json.dumps(working, ensure_ascii=False, indent=2))
            return
        draft = json.loads(args.save.read_bytes())
        document = draft['document']
        validate(bundle, document)
        data = scene_map.encoded(document)
        if raw == data:
            return
        require(draft['previousSha256'] == fingerprint, 'Weather observations changed. Inspect the latest file.')
        check_decisions(previous, document, set(args.review))
        require(current_hash(path) == fingerprint, 'Weather file changed before save')
        atomic(directory, path.name, data)


if __name__ == '__main__':
    try:
        main()
    except (KeyError, ValueError, OSError, yaml.YAMLError) as error:
        sys.exit(f'Weather observations: {error}')
