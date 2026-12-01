#!/usr/bin/env python3
"""Render an editorial review from the session’s current structured extractions."""
import argparse
from collections import Counter
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import quote

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'map-transcript-scenes/scripts'))
import scene_map
import environment_observations as environment
import weather_observations as weather
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / '_scripts'))
from session_bundles import session_identity

from transcript_core import atomic, current_hash, lock, parse_units, safe, seconds

VAULT = scene_map.VAULT
OBSERVATIONS = ((weather, 'Weather in Play'), (environment, 'Climate, biome and human use'))

WATCHES = {'dawn', 'morning', 'midday', 'afternoon', 'dusk', 'midnight'}
LEGACY_SEGMENTS = '0.1-transcript-segments-draft'
BACKFILLED_SEGMENTS = '0.2-transcript-segments-draft'
SHARED_CLASSES = ('combat', 'meta_discussion', 'table_talk', 'session_framing')
SEGMENT_CLASSES = {
    LEGACY_SEGMENTS: ('gameplay', *SHARED_CLASSES),
    BACKFILLED_SEGMENTS: ('exploration', 'social_interaction', 'planning', *SHARED_CLASSES, 'gameplay'),
}
VERSIONS = {'time-markers': '0.5-time-markers-draft', 'location-markers': '0.4-location-markers-draft',
            'entity-map': 4, 'interactions': 1, 'combat': '0.1-combat-draft',
            'segments': LEGACY_SEGMENTS}
LEGACY_OUTPUTS = ('time-watches.json', 'structured-data-review.md')


def output_names(manifest):
    stem = manifest.name.removesuffix('-session.yaml')
    return tuple(f'{stem}-{name}' for name in LEGACY_OUTPUTS)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_sources(manifest, input_dir, time_path):
    identity = session_identity(manifest, vault=VAULT)
    bundle = scene_map.load(manifest, vault_root=VAULT, allow_unknown_dates=True)
    bundle['sessionIdentity'] = identity
    stem = manifest.name.removesuffix('-session.yaml')
    paths = {key: input_dir / f'{stem}-{key}.json' for key in VERSIONS}
    if time_path is not None:
        paths['time-markers'] = time_path
    sources = {}
    fingerprints = {}
    for key, path in paths.items():
        require(path.is_relative_to(VAULT), f'{key} must be inside the vault: {path}')
        require(path.is_file(), f'Missing {key}: {path}')
        raw = path.read_bytes()
        sources[key] = json.loads(raw)
        supported = SEGMENT_CLASSES if key == 'segments' else (VERSIONS[key],)
        require(sources[key].get('schemaVersion') in supported,
                f'Unsupported {key} version in {path.name}. Expected one of {tuple(supported)}.')
        fingerprints[key] = {'path': path.relative_to(VAULT).as_posix(),
                             'sha256': hashlib.sha256(raw).hexdigest()}

    def check_binding(binding, key):
        expected = fingerprints[key]
        require(all(binding[k] == v for k, v in expected.items()),
                f'A dependency refers to a different {key} file or revision')

    expected = weather.provenance(bundle)
    for key in ('time-markers', 'location-markers', 'combat', 'segments'):
        binding = sources[key]['provenance']
        require(all(binding[k] == v for k, v in expected.items()), f'Stale source for {key}')
    for key in ('interactions', 'entity-map'):
        require(sources[key]['sessionYaml'] == bundle['sessionYaml'], f'Wrong session for {key}')
    require(sources['entity-map']['inputs']['sessionInputs'] == bundle['inputs'], 'Stale entity inputs')
    require(sources['interactions']['inputs']['transcript']['sha256'] == bundle['sourceSha256'],
            'Stale transcript in interactions')
    check_binding(sources['interactions']['inputs']['entityMap'], 'entity-map')
    segments_binding = sources['combat']['provenance']['segments']
    check_binding(segments_binding, 'segments')
    require(segments_binding.get('schemaVersion') == sources['segments']['schemaVersion'],
            'Combat refers to a different segment format')
    if 'timeMarkers' in sources['location-markers']['provenance']:
        check_binding(sources['location-markers']['provenance']['timeMarkers'], 'time-markers')
    for product, _ in OBSERVATIONS:
        path = product.output_path(manifest, input_dir)
        if path.exists():
            require(path.is_relative_to(VAULT), f'{product.KEY} must be inside the vault')
            raw = path.read_bytes()
            paths[product.KEY] = path
            info = {'path': path.relative_to(VAULT).as_posix(), 'sha256': hashlib.sha256(raw).hexdigest()}
            fingerprints[product.KEY] = info
            try:
                document = json.loads(raw)
                product.validate(bundle, document)
            except (ValueError, KeyError, TypeError, OSError) as error:
                info['unavailable'] = str(error)
                bundle.setdefault('observationIssues', {})[product.KEY] = f'Observations need review before use. {error}'
            else:
                sources[product.KEY] = document
    return bundle, paths, sources, fingerprints


def exclusive_time(intervals, classes):
    """Count each millisecond once, assigning overlaps to the first source interval."""
    events = {}
    for order, (category, begin, finish) in enumerate(intervals):
        if begin == finish:
            continue
        events.setdefault(begin, []).append((order, category))
        events.setdefault(finish, []).append((order, None))
    totals = dict.fromkeys(classes, 0)
    active = {}
    previous = 0
    for point in sorted(events):
        if active:
            totals[active[min(active)]] += point - previous
        for order, category in events[point]:
            if category is None:
                active.pop(order)
            else:
                active[order] = category
        previous = point
    return totals


def recording_time(bundle, segments, schema_version=LEGACY_SEGMENTS):
    require(schema_version in SEGMENT_CLASSES, f'Unsupported segment format: {schema_version}')
    classes = SEGMENT_CLASSES[schema_version]
    result = dict(recording=None, elapsed=None, speaking=None, notes=[])
    artifacts = bundle['data']['transcriptProcessing']['artifacts']
    artifact = artifacts.get('cleaned') or artifacts.get('prepared')
    if not artifact:
        result['notes'].append('No registered cleaned or prepared UID transcript with timestamps is available.')
        return result
    raw = (bundle['root'] / artifact['path']).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == bundle['fingerprints'][artifact['path']],
            'Timed transcript changed during review')
    try:
        units = parse_units(raw.decode())
    except ValueError as error:
        result['notes'].append(f'Invalid or missing UID timestamps: {error}.')
        return result
    require({unit['uid']: i for i, unit in enumerate(units)} == bundle['positions'],
            'Timed UID source differs from the polished transcript coverage')
    bounds = [tuple(round(seconds(v) * 1000) for v in unit['timing'].split('-')) for unit in units]
    start_group = {g['startUid'] for g in bundle['groups']}
    end_group = {g['endUid'] for g in bundle['groups']}
    pos = bundle['positions']
    next_pos = 0
    speech, blocks = [], []
    for segment in segments:
        category = segment['category']
        start, end = (segment['source'][k] for k in ('startUid', 'endUid'))
        require(category in classes and start in start_group and end in end_group,
                f"Invalid classification or boundary at {segment['id']}")
        require(pos[start] == next_pos and pos[end] >= next_pos,
                f"Segment gap or overlap at {segment['id']}")
        block = bounds[next_pos:pos[end] + 1]
        speech.extend((category, begin, finish) for begin, finish in block)
        blocks.append((category, min(b for b, _ in block), max(e for _, e in block)))
        next_pos = pos[end] + 1
    require(next_pos == len(units), 'Segments do not cover all timed speech')
    if any(bounds[i][0] < bounds[i - 1][0] for i in range(1, len(bounds))):
        result['notes'].append('Timestamp starts run backwards; clock resets or reordered sources make recording and category durations ambiguous.')
        return result
    result.update(start=min(b for b, _ in bounds), end=max(e for _, e in bounds),
                  elapsed=exclusive_time(blocks, classes), speaking=exclusive_time(speech, classes))
    result['recording'] = result['end'] - result['start']
    result['overlap'] = sum(e - b for _, b, e in speech) - sum(result['speaking'].values())
    return result


def check_places(location_data):
    places = location_data['places']
    checked = set()

    def visit(ident, trail):
        require(ident not in trail, 'Containment cycle in location dictionary')
        if ident in checked:
            return
        place = places[ident]
        if 'vaultPath' in place:
            value = place['vaultPath']
            require(isinstance(value, str) and bool(value.strip()), 'Invalid location vaultPath')
            path = (VAULT / value).resolve()
            require(not Path(value).is_absolute() and path.is_relative_to(VAULT.resolve()) and path.is_file(),
                    f'Location vaultPath must resolve to a file inside the vault: {value}')
        for relation in place.get('relations', []):
            require(relation.get('target') in places, 'Unknown parent or related location')
            if relation['relation'] == 'within':
                require(relation.get('evidence'), 'Containment needs extraction evidence')
                visit(relation['target'], trail | {ident})
        checked.add(ident)

    for ident in places:
        visit(ident, set())
    for marker in location_data.get('markers', []):
        for context in marker.get('locationContext', []):
            require(context.get('subject') in places and context.get('target') in places,
                    'Unknown location in temporary context')


def place_paths(places, ident):
    """Use only asserted containment; the caller validates references and cycles."""
    place = places[ident]
    parents = [relation for relation in place.get('relations', []) if relation['relation'] == 'within']
    paths, notes = [], []
    for relation in parents:
        parent_paths, parent_notes = place_paths(places, relation['target'])
        paths.extend(path + [ident] for path in parent_paths)
        notes.extend(parent_notes)
        if relation.get('note'):
            notes.append(f"{place['label']} within {places[relation['target']]['label']}: {relation['note']}")
    if place.get('note'):
        notes.append(f"{place['label']}: {place['note']}")
    return paths or [[ident]], notes


def check_rows(edit, sources, bundle):
    def ids(key, field):
        return {entry['id'] for entry in sources[key][field]}

    all_times = ids('time-markers', 'markers')
    primary = []
    for row in edit['watches']:
        require(row['markers'] and row['summary'] and row['day'], 'Empty watch row')
        require(len(row['summary'].split()) <= 28, 'Condense watch evidence to the anchor or elapsed time')
        require(row['basis'] in {'stated', 'mixed', 'inferred', 'open'}, 'Invalid watch basis')
        require(all(row[k] in WATCHES | {None} for k in ('startWatch', 'endWatch')), 'Unknown watch')
        require(row.get('clock', 'adventure') in {'adventure', 'local'}, 'Unknown clock')
        for start, end in row.get('sourceRanges', []):
            scene_map.source_bounds(bundle, scene_map.source(start, end), 'Supplementary watch evidence')
        dates = [date.fromisoformat(row[k]) for k in ('startDate', 'endDate') if row.get(k)]
        require(dates == sorted(dates), 'Reversed civil date range')
        if 'dateWindow' in row:
            window = row['dateWindow']
            require(not dates and isinstance(window, list) and len(window) == 2,
                    'Use dateWindow only for an event somewhere within two bounds')
            require(date.fromisoformat(window[0]) <= date.fromisoformat(window[1]), 'Reversed date window')
        primary.extend(row['markers'])
    require(Counter(primary) == Counter({ident: 1 for ident in all_times}), 'Missing, extra, or repeated primary time marker')
    location_data = sources['location-markers']
    check_places(location_data)
    places = location_data['places']
    markers = {m['id']: m for m in location_data['markers']}
    require(set(edit.get('placeLabels', {})) <= places.keys(), 'Unknown place in short labels')
    for local, chain in edit.get('settingPaths', {}).items():
        require(local in places and isinstance(chain, list) and chain and set(chain) <= places.keys(),
                'A setting path needs known local and setting IDs')
        require(len(set([local, *chain])) == len(chain) + 1, 'Setting path repeats a place')
        for start, end in zip([local, *chain], chain):
            require(not places[start].get('mobile') and any(r['target'] == end and r.get('evidence')
                    for r in places[start].get('relations', [])), 'Setting path needs an evidenced place relation')
    for row in edit['locations']:
        require(row['markers'] and set(row['markers']) <= markers.keys(), 'Unknown or missing location reference')
        cited = [markers[ident] for ident in row['markers']]
        require(row['places'] and set(row['places']) <= places.keys(), 'Choose locations from the place dictionary')
        actors = {actor for m in cited for actor in m['actors']}
        require(row['actors'] and set(row['actors']) <= actors, 'Choose actors named in the cited markers')
        require(row['kind'] in {'presence', 'approach', 'observation'}, 'Unknown location row kind')
        if row['kind'] == 'observation':
            require(all(m['type'] == 'observation' for m in cited), 'Use observation markers for observed places')
            require(any(m['place'] in row['places'] for m in cited), 'Observed location needs a matching target')
            if row.get('from'):
                require(row['from'] in places, 'Unknown observer location')
                require(all(m.get('observerPlace') == row['from'] for m in cited), 'Observer position differs')
        else:
            played = [m for m in cited if m.get('context') in (None, 'flashback')]
            if row['kind'] == 'approach':
                require(len(row['places']) == 1 and any(m.get('to') == row['places'][0]
                        and m.get('completion') == 'underway' for m in played), 'Approach needs an underway marker')
            else:
                if len(row['places']) > 1:
                    basis = row.get('routeBasis')
                    require(isinstance(basis, str) and basis.strip(),
                            'Arrow routes need routeBasis explaining JSON evidence for travel rather than substantive played stops')
                visited = {m['place'] for m in played if m['type'] == 'presence'}
                for m in played:
                    if m['type'] != 'movement' or m['completion'] in {'planned', 'canceled'}:
                        continue
                    visited.add(m.get('from'))
                    visited.update(stop.get('place') for stop in m.get('route', []))
                    if m.get('completion') == 'arrived':
                        visited.add(m.get('to'))
                require(set(row['places']) <= visited, 'Physical locations need matching presence or travel evidence')
    entities = {entity['id']: entity for entity in sources['entity-map']['entities']}
    seen = set()
    for row in edit['entities']:
        require(isinstance(row['ids'], list) and len(row['ids']) == 1,
                'Use exactly one entity ID per review row; write its own session-specific summary')
        require(isinstance(row.get('summary'), str) and row['summary'].strip(),
                'Each entity needs its own nonempty session-specific summary')
        members = set(row['ids'])
        require(members and members <= entities.keys() and not seen & members, 'Invalid entity references')
        require(all(entities[ident].get('importance') in {'star', 'supporting'} for ident in members),
                'Only star and supporting entities belong in the review summary')
        seen.update(members)
    stars = {e['id'] for e in sources['entity-map']['entities'] if e['importance'] == 'star'}
    require(stars <= seen, 'Missing star in the cast summary')
    records = sources['combat']['combats']
    require([v['id'] for v in records] == [v['id'] for v in edit['combats']], 'Missing or extra encounter')
    for combat, row in zip(records, edit['combats']):
        require([r['round'] for r in combat['rounds']] == list(range(1, len(row['rounds']) + 1)),
                f"Round coverage differs in {combat['id']}")
        require(bool(combat.get('openingActions')) == bool(row.get('opening')), 'Opening action coverage differs')


def table(headers, rows):
    def cell(value):
        return str(value).replace('|', r'\|').replace('\n', ' ')
    return '\n'.join('| ' + ' | '.join(map(cell, row)) + ' |'
                     for row in [headers, ['---'] * len(headers), *rows])


def recording_time_table(timing):
    elapsed, speaking = timing['elapsed'], timing['speaking']
    elapsed_total, speaking_total = sum(elapsed.values()), sum(speaking.values())

    def row(label, e, s):
        return [label, duration(e), f'{100 * e / elapsed_total:.1f}%' if elapsed_total else '—',
                duration(s), f'{100 * s / speaking_total:.1f}%' if speaking_total else '—']

    rows = []
    for category in elapsed:
        label = category.replace('_', ' ').capitalize()
        rows.append(row(label, elapsed[category], speaking[category]))
    rows.append(row('**Total**', elapsed_total, speaking_total))
    return table(['Segment class', 'Elapsed (h:mm:ss)', 'Elapsed share', 'Speaking (h:mm:ss)', 'Speaking share'], rows)


def duration(ms):
    minutes, sec = divmod(round(ms / 1000), 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours}:{minutes:02}:{sec:02}'


def watch_name(row):
    first, last = row['startWatch'], row['endWatch']
    if first == last:
        return (first or 'open').title()
    return f'{(first or "open").title()} → {last or "open"}'


def date_range(first, last):
    def full(day):
        return f'{day:%B} {day.day}, {day.year}'
    if first == last:
        return full(first)
    if first.year != last.year:
        return f'{full(first)} – {full(last)}'
    end = str(last.day) if first.month == last.month else f'{last:%B} {last.day}'
    return f'{first:%B} {first.day}–{end}, {last.year}'


def watch_day(row):
    if 'dateWindow' in row:
        return 'During ' + date_range(*(date.fromisoformat(v) for v in row['dateWindow']))
    first, last = (row.get(k) for k in ('startDate', 'endDate'))
    if first and last:
        return date_range(date.fromisoformat(first), date.fromisoformat(last))
    if first or last:
        day = date.fromisoformat(first or last)
        return ('From ' if first else 'Through ') + date_range(day, day)
    return row['day']


def marker_ids(markers):
    # Compress only consecutive IDs that are actually present.
    groups = []
    for ident in markers:
        match = re.fullmatch(r'([a-z]+)(\d+)', ident)
        if groups:
            prev = groups[-1][-1]
            if match and prev.startswith(match[1]) and int(prev[len(match[1]):]) + 1 == int(match[2]):
                groups[-1].append(ident)
                continue
        groups.append([ident])
    return ', '.join(g[0] if len(g) == 1 else f'{g[0]}–{g[-1]}' for g in groups)


def render(bundle, paths, sources, edit, output, timing):
    def link(path, label):
        return f'[{label}]({quote(os.path.relpath(path, output))})'
    campaign, number = bundle['sessionIdentity']
    lines = [f"# {campaign} · Session {number}", '## Review flags']
    limits = [f"{k} — {v['limitations']}" for k, v in sources.items()
              if k != environment.KEY and v.get('limitations')]
    lines.append('\n'.join(f'- {f}' for f in edit['flags']) or 'No human action requested.')
    lines.extend(['## In-world time', edit['dates']])
    rows = []
    for row in edit['watches']:
        text = row['summary']
        if row.get('scope'):
            text = f"**{row['scope']}** · {text}"
        watch = watch_name(row)
        if row.get('clock') == 'local':
            watch += ' (local)'
        rows.append([watch_day(row), watch, '—' if row['basis'] == 'open' else row['basis'],
                     text, marker_ids(row['markers'])])
    lines.append(table(['Day', 'Watch', 'Basis', 'Time evidence', 'Markers'], rows)
                 if rows else 'No supported time markers.')
    lines.append('## Locations')
    location_data = sources['location-markers']
    places = location_data['places']
    labels = {key: place['label'] for key, place in places.items()}
    labels.update(edit.get('placeLabels', {}))
    linked_labels = {key: link(VAULT / place['vaultPath'], labels[key]) if place.get('vaultPath') else labels[key]
                     for key, place in places.items()}
    markers = {marker['id']: marker for marker in location_data.get('markers', [])}

    def describe(ident):
        paths, notes = place_paths(places, ident)
        descriptions = []
        for path in paths:
            parts = []
            for key in path:
                label = linked_labels[key]
                setting = edit.get('settingPaths', {}).get(key)
                if setting and setting[-1] not in path:
                    label = f'{linked_labels[setting[-1]]} — {label}'
                parts.append(label)
            descriptions.append(' › '.join(parts))
        return ' / '.join(descriptions), notes

    def context_for(row, notes):
        context = list(notes)
        relevant = set(row['places']) | {row.get('from')}
        for ident in row['markers']:
            for placement in markers[ident].get('locationContext', []):
                if placement['subject'] not in relevant:
                    continue
                subject, subject_notes = describe(placement['subject'])
                target, target_notes = describe(placement['target'])
                text = f"{subject} — {placement['relation'].replace('_', ' ')} {target} ({ident})"
                if placement.get('note'):
                    text += ': ' + placement['note']
                context.extend([text, *subject_notes, *target_notes])
        return '; '.join(dict.fromkeys(context))

    def location_table(headers, rows):
        if any(row[-1] for row in rows):
            return table(headers + ['Context'], rows)
        return table(headers, [row[:-1] for row in rows])

    visits, observations = [], []
    for row in edit['locations']:
        names_of_actors = ['Party' if actor == 'party' else actor for actor in row['actors']]
        actors = ' and '.join(names_of_actors) if len(names_of_actors) == 2 else ', '.join(names_of_actors)
        described = [describe(place) for place in row['places']]
        names = [name for name, _ in described]
        notes = [note for _, qualifications in described for note in qualifications]
        refs = marker_ids(row['markers'])
        if row['kind'] == 'observation':
            if row.get('via'):
                actors += f" ({row['via']})"
            origin, origin_notes = describe(row['from']) if row.get('from') else ('—', [])
            observations.append([' · '.join(names), actors, origin, refs, context_for(row, notes + origin_notes)])
        else:
            location = ' → '.join(names)
            if row['kind'] == 'approach':
                location = 'Approach to ' + location
            visits.append([location, actors, refs, context_for(row, notes)])
    if visits:
        lines.append(location_table(['Location', 'Present', 'Markers'], visits))
    if observations:
        lines.append(location_table(['Observed location', 'Observer', 'From', 'Markers'], observations))
    if not visits and not observations:
        lines.append('No location markers.')
    for product, heading in OBSERVATIONS:
        issue = bundle.get('observationIssues', {}).get(product.KEY)
        lines.extend(['## ' + heading, issue or product.review_section(bundle, sources.get(product.KEY))])
    entity_map = {e['id']: e for e in sources['entity-map']['entities']}
    kinds = Counter(e['importance'] for e in entity_map.values())
    lines.extend(['## Entities',
                  f"Stars {kinds['star']} · Supporting {kinds['supporting']}"])
    rows = []
    for row in edit['entities']:
        entity = entity_map[row['ids'][0]]
        rows.append([entity['label'], entity['importance'], row['summary'], row['ids'][0]])
    if rows:
        lines.append(table(['Entity', 'Importance', 'Role in this session', 'IDs'], rows))
    lines.append('## Combat')
    if not edit['combats']:
        lines.append('No classified combat encounters.')
    for combat, row in zip(sources['combat']['combats'], edit['combats']):
        lines.append(f"### {combat['encounter']}")
        if row.get('opening'):
            lines.append(row['opening'])
        lines.append(table(['Round', 'What happened'], list(enumerate(row['rounds'], 1))))
        lines.append(row['ending'])
    lines.append('## Recording time')
    if timing['recording'] is None:
        lines.append('Recording length, segment elapsed time, and speaking time are unavailable.')
    else:
        elapsed_total = sum(timing['elapsed'].values())
        lines.extend([
            f"Recording length (transcript timestamp extent): **{duration(timing['recording'])}** "
            f"({duration(timing['start'])} → {duration(timing['end'])}). Full audio length, including any silence outside these timestamps, is not established.",
            recording_time_table(timing),
            'Elapsed time spans each segment block’s first UID start through its latest UID end, including internal pauses. '
            'Speaking time covers timestamped utterances only. Each millisecond is counted once; overlaps belong to the earliest source block or utterance. '
            'Each share uses its own column total.',
            f"Outside segment spans: **{duration(timing['recording'] - elapsed_total)}** in gaps between blocks."
        ])
        if timing['overlap']:
            lines.append(f"Overlapping utterance timestamps: {timing['overlap'] / 1000:.3f} cumulative seconds counted once.")
    lines.extend(timing['notes'])
    if limits:
        lines.extend(['## Source limitations', '\n'.join(f'- {item}' for item in limits)])
    watch_name_on_disk, _ = output_names(bundle['manifest'])
    lines.append('Sources · ' + ' · '.join([link(bundle['source'], 'Transcript'),
                 *[link(paths[k], k.replace('-', ' ').title()) for k in paths],
                 link(output / watch_name_on_disk, 'Watch data'),
                 *[link(VAULT / item['path'], item['label']) for item in edit.get('contextSources', [])]]))
    return '\n\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path, help='Registered session YAML')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare', action='store_true', help='Print an editorial draft bound to current inputs and outputs')
    mode.add_argument('--editorial', type=Path, help='Render a completed draft from --prepare')
    parser.add_argument('--input-dir', type=Path, help='Alternate directory of same-session extractions')
    parser.add_argument('--time-markers', type=Path, help='Select a separately produced time extraction')
    parser.add_argument('--output-dir', type=Path, help='Destination for isolated reviews')
    args = parser.parse_args()
    manifest = args.manifest.resolve()
    input_dir = (args.input_dir or manifest.parent).resolve()
    time_path = args.time_markers.resolve() if args.time_markers else None
    output = (args.output_dir or manifest.parent).resolve()
    if input_dir != manifest.parent or time_path and time_path != manifest.with_name(
            manifest.name.replace('-session.yaml', '-time-markers.json')):
        require(output != manifest.parent, 'Select a separate --output-dir for alternate extraction inputs')
    require(output == manifest.parent or not list(output.glob('*-session.yaml')),
            'Another registered session cannot be the output directory')
    bundle, paths, sources, fingerprints = read_sources(manifest, input_dir, time_path)

    with lock(bundle['root']):
        scene_map.check_inputs(bundle)
        for product, _ in OBSERVATIONS:
            require(product.output_path(manifest, input_dir).exists() == (product.KEY in paths),
                    f'{product.KEY} appeared or disappeared during review')
        for key, path in paths.items():
            require(file_hash(path) == fingerprints[key]['sha256'], f'{key} changed during review')
        watch_file, review_file = output_names(manifest)
        previous = {name: current_hash(safe(output, name)) for name in (watch_file, review_file)}
        if output == manifest.parent:
            previous.update({name: current_hash(safe(output, name)) for name in LEGACY_OUTPUTS})
        if args.prepare:
            draft = dict(inputs=fingerprints, previous=previous, dates='', flags=[], watches=[],
                         locations=[], entities=[], combats=[])
            print(json.dumps(draft, ensure_ascii=False, indent=2))
            return
        edit = json.loads(args.editorial.read_bytes())
        require(edit.get('inputs') == fingerprints, 'Review inputs changed. Inspect them and prepare a new draft.')
        for item in edit.get('contextSources', []):
            require(item['label'].strip() and current_hash(safe(VAULT, item['path'])) == item['sha256']
                    and item['sha256'], 'Supplementary source changed or missing')
        check_rows(edit, sources, bundle)
        timing = recording_time(bundle, sources['segments']['segments'], sources['segments']['schemaVersion'])
        watches = {'schemaVersion': '0.1-time-watches', 'sessionYaml': bundle['sessionYaml'],
                   'source': fingerprints['time-markers'],
                   'transcript': {'path': bundle['source'].relative_to(VAULT).as_posix(),
                                  'sha256': bundle['sourceSha256']},
                   'dateAssessment': edit['dates'],
                   'watches': [dict(row, day=watch_day(row)) for row in edit['watches']]}
        if edit.get('contextSources'):
            watches['contextSources'] = edit['contextSources']
        products = {watch_file: scene_map.encoded(watches),
                    review_file: render(bundle, paths, sources, edit, output, timing).encode()}
        expected = edit.get('previous', {})
        require(expected.keys() == previous.keys(), 'Missing previous output snapshot')
        for name in LEGACY_OUTPUTS:
            require(previous.get(name) == expected.get(name), f'{name} changed during review')
        changed = []
        for name, data in products.items():
            if previous[name] == hashlib.sha256(data).hexdigest():
                continue  # Already applied, including a retry after an interrupted write.
            require(previous[name] == expected[name], f'{name} changed. Inspect it before regenerating the review.')
            changed.append(name)
        for name in changed:
            atomic(output, name, products[name])


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError) as error:
        sys.exit(f'Review could not be built: {error}')
