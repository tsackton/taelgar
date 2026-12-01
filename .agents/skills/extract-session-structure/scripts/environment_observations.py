#!/usr/bin/env python3
"""Save place-specific climate, habitat and human-use evidence from a played session."""
import json
from pathlib import Path
import re
import sys

import yaml

sys.dont_write_bytecode = True
import observation_io as observations
from observation_io import open_bundle, provenance, require, scene_map

KEY = 'environment-observations'
VERSION = '0.1-environment-observations'
FOLDER = Path('Background/Climate and Environment')
DESTINATIONS = {'climate': 'Climate by Place', 'biome': 'Climate by Place',
                'human-use': 'Agriculture and Seasonal Landscapes'}
BASIS = {'observed': 'Seen in play', 'usual': 'Described as typical', 'reported': 'Reported by'}


def output_path(manifest, directory):
    return observations.output_path(manifest, directory, KEY)


def destination(kind):
    return FOLDER / (DESTINATIONS[kind] + '.md')


def validate(bundle, document):
    observations.validate_header(bundle, document, KEY, VERSION)
    groups = observations.evidence_groups(bundle)
    seen = set()
    for row in document['observations']:
        scene_map.object_fields(row, {'id', 'place', 'kind', 'basis', 'description', 'evidence', 'review'},
                                {'date', 'attribution', 'note'}, 'environment observation')
        ident = row['id']
        require(isinstance(ident, str) and re.fullmatch(r'e[0-9]+', ident) and ident not in seen,
                'Environment IDs must be unique e IDs')
        seen.add(ident)
        require(isinstance(row['kind'], str) and row['kind'] in DESTINATIONS,
                f'{ident} needs climate, biome or human-use')
        require(isinstance(row['basis'], str) and row['basis'] in BASIS,
                f'{ident} needs observed, usual or reported')
        require((row['basis'] == 'reported') == ('attribution' in row),
                f'{ident}: identify the source of a reported claim in attribution')
        require(row['review'] in ('proposed', 'accepted', 'deferred', 'declined'),
                f'{ident} has unknown review status')
        for field in ('place', 'description', 'date', 'attribution', 'note'):
            if field in row:
                scene_map.string(row[field], f'{ident} {field}')
        observations.check_evidence(groups, row['evidence'], 'environment')


def load_environment(manifest):
    bundle = open_bundle(manifest)
    document = json.loads(output_path(bundle['manifest'], bundle['manifest'].parent).read_bytes())
    validate(bundle, document)
    return bundle, document


def uid_range(item):
    if item['startUid'] == item['endUid']:
        return item['startUid']
    return item['startUid'] + '–' + item['endUid']


def entry_line(bundle, document, row):
    place = row['place']
    if 'date' in row:
        place += ', ' + row['date']
    basis = BASIS[row['basis']]
    if row['basis'] == 'reported':
        basis += ' ' + row['attribution']
    transcript = bundle['source'].relative_to(bundle['vault']).with_suffix('').as_posix()
    refs = ', '.join(dict.fromkeys(uid_range(item) for item in row['evidence']))
    cites = [f'[[{transcript}|Transcript {refs}]]']
    if 'sessionNote' in document:
        note = Path(document['sessionNote'])
        cites.insert(0, f'[[{note.with_suffix("").as_posix()}|{note.stem}]]')
    return f'- **{place}.** {basis}. {row["description"]} ' + ' · '.join(cites)


def review_section(bundle, document):
    if document is None:
        return 'Environmental observations have not been extracted for this bundle.'
    lines = []
    for row in document['observations']:
        if row['review'] == 'declined':
            continue
        lines.extend([entry_line(bundle, document, row),
                      f'  - {row["id"]} · {row["review"]} · {row["kind"]} → [[{destination(row["kind"]).stem}]]'])
        for item in row['evidence']:
            lines.append(f'  - {uid_range(item)} · “{item["quote"]}”')
        if row.get('note'):
            lines.append('  - ' + row['note'])
    if not lines:
        if document['observations']:
            lines.append('All extracted environmental entries were declined in review.')
        elif document.get('limitations'):
            lines.append('No environmental observations in the covered passages.')
        else:
            lines.append('No place-specific climate, biome or human-use evidence established in this transcript.')
    if document.get('limitations'):
        lines = [f"**Partial coverage.** {document['limitations']}", '', *lines]
    return '\n'.join(lines)


def main():
    observations.observation_cli(KEY, VERSION, validate, __doc__)


if __name__ == '__main__':
    try:
        main()
    except (KeyError, ValueError, OSError, yaml.YAMLError) as error:
        sys.exit(f'Environment observations: {error}')
