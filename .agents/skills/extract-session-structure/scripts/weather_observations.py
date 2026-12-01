#!/usr/bin/env python3
"""Validate and save played weather from the structured extraction's sequential read."""
import json
from pathlib import Path
import re
import sys

import yaml

sys.dont_write_bytecode = True
import observation_io as observations
from observation_io import open_bundle, provenance, require, safe, scene_map

KEY = 'weather-observations'
VERSION = '0.1-weather-observations'
PREP = Path('Background/Climate and Environment/Weather Prep')


def output_path(manifest, directory):
    return observations.output_path(manifest, directory, KEY)


def validate(bundle, document):
    observations.validate_header(bundle, document, KEY, VERSION)
    groups = observations.evidence_groups(bundle)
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
        observations.check_evidence(groups, row['evidence'], 'weather')
        if 'forecastDay' in row:
            day = row['forecastDay']
            scene_map.object_fields(day, {'path', 'heading'}, {'evidence', 'dmConfirmation'}, 'forecastDay')
            require(('evidence' in day) != ('dmConfirmation' in day),
                    'Forecast use needs transcript evidence or explicit DM confirmation')
            if 'evidence' in day:
                observations.check_evidence(groups, day['evidence'], 'weather')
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


def main():
    observations.observation_cli(KEY, VERSION, validate, __doc__)


if __name__ == '__main__':
    try:
        main()
    except (KeyError, ValueError, OSError, yaml.YAMLError) as error:
        sys.exit(f'Weather observations: {error}')
