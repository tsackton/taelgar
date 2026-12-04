"""Read and verify polished transcript turns and their original UID spans."""
from __future__ import annotations

from datetime import date
from pathlib import Path
import re
from urllib.parse import quote

import yaml

from session_artifacts import digest, object_fields
from transcript_core import parse_units, require, safe, sha

VAULT = Path(__file__).resolve().parents[4]
SOURCE_ID = 'transcriptProcessing.artifacts.polishedMarkdown'
SPAN = re.compile(r'^%% ([^\n%]+) %%\n', re.M)
PART = re.compile(r'(u\d{4,}):(\d+)-(\d+)')


def parse_polished(text):
    require('\r' not in text, 'Expected LF polished Markdown; do not normalize the source here')
    matches = [m for m in SPAN.finditer(text) if PART.match(m.group(1))]
    require(matches, 'Polished transcript has no supported UID:offset source comments')
    header = text[:matches[0].start()]
    turns = []
    for i, match in enumerate(matches):
        spans = []
        for part in match.group(1).split(', '):
            m = PART.fullmatch(part)
            require(m is not None, f'Malformed source span: {part}')
            uid, start, end = m.groups()
            require(int(end) > int(start), f'Empty or reversed source span: {part}')
            spans.append((uid, int(start), int(end)))
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[match.end():end]
        require(body.strip(), 'Empty mapped turn')
        turns.append({'spans': spans, 'body': body, 'raw': text[match.start():end]})
    return header, turns


def coverage(turns):
    result, seen = [], set()
    for turn in turns:
        for uid, start, end in turn['spans']:
            if result and uid == result[-1][0]:
                require(start == result[-1][2], f'Gap or overlap inside {uid}')
                result[-1] = (uid, result[-1][1], end)
            else:
                require(uid not in seen and start == 0, f'Reordered, repeated or partial UID: {uid}')
                seen.add(uid)
                result.append((uid, start, end))
    return result


def read_polished(text):
    header, turns = parse_polished(text)
    mapped = coverage(turns)
    require('%% interactions-draft: ' not in header, 'Input is already a derivative')
    for turn in turns:
        require(re.match(r'[^\n:]+: ', turn['body']) is not None, 'Expected a speaker-labelled polished turn')
        require(not re.search(r'^%%', turn['body'], re.M), 'Unsupported or malformed comment in polished turn; inspect without altering source')
    return header, turns, mapped


def turn_groups(turns):
    """Keep complete connected turns together when speakers share a source UID."""
    groups = []
    for turn in turns:
        start, end = turn['spans'][0][0], turn['spans'][-1][0]
        if groups and start == groups[-1]['endUid']:
            groups[-1]['endUid'] = end
            groups[-1]['turns'].append(turn)
        else:
            groups.append({'startUid': start, 'endUid': end, 'turns': [turn]})
    return groups


def indexed_text(text):
    """Index source order, linked turns and original line numbers once per transcript."""
    header, turns, mapped = read_polished(text)
    groups = turn_groups(turns)
    lines, group_index = {}, {}
    line = header.count('\n') + 1
    for i, group in enumerate(groups):
        for turn in group['turns']:
            for uid, _, _ in turn['spans']:
                lines.setdefault(uid, line)
                group_index[uid] = i
            line += turn['raw'].count('\n')
    return {'header': header, 'turns': turns, 'coverage': mapped, 'groups': groups,
            'positions': {uid: i for i, (uid, _, _) in enumerate(mapped)},
            'groupIndex': group_index, 'lines': lines}


def load(session_yaml, vault_root=None, *, allow_unknown_dates=False, allow_source_changes=False):
    """Load the registered source and its index. A vault root also binds it to its session identity."""
    manifest = Path(session_yaml).absolute()
    require(manifest.name.endswith('-session.yaml') and manifest.parent.name == 'cleaned',
            'Expected cleaned/<stem>-session.yaml inside a session bundle')
    root = manifest.parent.parent.resolve()
    manifest = safe(root, 'cleaned/' + manifest.name)
    if vault_root is not None:
        vault = Path(vault_root).resolve()
        require(manifest.is_relative_to(vault), 'Session YAML must be inside the selected vault')
        session_relative = manifest.relative_to(vault).as_posix()
        safe(vault, session_relative)
    manifest_bytes = manifest.read_bytes()
    try:
        data = yaml.safe_load(manifest_bytes)
    except (yaml.YAMLError, ValueError) as exc:
        raise ValueError(f'Invalid session YAML: {exc}') from exc
    require(isinstance(data, dict) and data.get('sourceType') == 'transcript', 'YAML sourceType must be transcript')
    dates = {}
    for field in ('realWorldDate', 'drStart', 'drEnd'):
        if allow_unknown_dates and data.get(field) is None:
            continue
        value = str(data.get(field, ''))
        require(bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', value)), f'YAML needs a known {field} date (YYYY-MM-DD)')
        try:
            dates[field] = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f'Invalid {field}: {value}') from exc
    if 'drStart' in dates and 'drEnd' in dates:
        require(dates['drEnd'] >= dates['drStart'], 'YAML drEnd precedes drStart')
    artifacts = data.get('transcriptProcessing', {}).get('artifacts', {})
    artifact = artifacts.get('polishedMarkdown', {})
    require(isinstance(artifact, dict) and artifact.get('path'), f'YAML must register {SOURCE_ID}.path; propose a repair without editing YAML')
    source = safe(root, artifact['path'])
    require(source.is_file(), f'YAML polished transcript cannot be located: {source}')
    source_bytes = source.read_bytes()
    source_sha = sha(source_bytes)
    require(allow_source_changes or not artifact.get('sha256') or source_sha == artifact['sha256'], 'Polished transcript differs from its YAML fingerprint')
    bundle = indexed_text(source_bytes.decode('utf-8'))
    # Strengthen coverage against retained cleaned text when registered. It is never edited.
    fingerprints = {manifest.relative_to(root).as_posix(): sha(manifest_bytes), artifact['path']: source_sha}
    cleaned = artifacts.get('cleaned')
    if cleaned:
        path = safe(root, cleaned['path'])
        raw = path.read_bytes()
        cleaned_sha = sha(raw)
        require(allow_source_changes or not cleaned.get('sha256') or cleaned_sha == cleaned['sha256'], 'Cleaned transcript differs from its YAML fingerprint')
        units = parse_units(raw.decode('utf-8'))
        require(bundle['coverage'] == [(u['uid'], 0, len(u['text'])) for u in units], 'Polished mapping does not completely cover cleaned UIDs')
        fingerprints[cleaned['path']] = cleaned_sha
    bundle.update(root=root, manifest=manifest, data=data, source=source,
                  fingerprints=fingerprints, sourceSha256=source_sha)
    if vault_root is not None:
        sources = {SOURCE_ID: source_sha}
        if cleaned:
            sources['transcriptProcessing.artifacts.cleaned'] = fingerprints[cleaned['path']]
        metadata = {k: v for k, v in data.items() if k != 'interactionExtraction'}
        inputs = {'sessionYamlDigest': digest(metadata), 'sources': sources}
        bundle.update(vault=vault, sessionYaml=session_relative, inputs=inputs,
                      inputDigest=digest({'sessionYaml': session_relative, 'inputs': inputs}))
    return bundle


def source(start, end):
    return {'kind': 'transcript', 'sourceId': SOURCE_ID, 'startUid': start, 'endUid': end}


def _uid_bounds(bundle, first, last, label):
    positions = bundle['positions']
    for key, uid in (('startUid', first), ('endUid', last)):
        require(isinstance(uid, str) and uid in positions, f'{label} has unknown {key}: {uid}')
    require(positions[first] <= positions[last], f'{label} range is reversed')
    return positions[first], positions[last]


def evidence_bounds(bundle, first, last, label):
    """Require a saved range to include both complete endpoint groups."""
    bounds = _uid_bounds(bundle, first, last, label)
    index, groups = bundle['groupIndex'], bundle['groups']
    require(groups[index[first]]['startUid'] == first and groups[index[last]]['endUid'] == last,
            f'{label} boundary splits a polished turn or shared UID group')
    return bounds


def source_bounds(bundle, value, label):
    object_fields(value, {'kind', 'sourceId', 'startUid', 'endUid'}, set(), label)
    require(value['kind'] == 'transcript' and value['sourceId'] == SOURCE_ID,
            f'{label} must reference the YAML polished transcript artifact')
    return evidence_bounds(bundle, value['startUid'], value['endUid'], label)


def passage_groups(bundle, first=None, last=None):
    """Read whole turns, expanding either requested endpoint when speakers share a UID."""
    groups, index = bundle['groups'], bundle['groupIndex']
    first = groups[0]['startUid'] if first is None else first
    last = groups[-1]['endUid'] if last is None else last
    _uid_bounds(bundle, first, last, 'reading window')
    return groups[index[first]:index[last] + 1]


def window(bundle, start_uid=None, end_uid=None, view='auto'):
    require(view in {'auto', 'polished'}, 'Unknown reading view')
    selected = passage_groups(bundle, start_uid, end_uid)
    return 'View: polished source\n\n' + ''.join(
        f"[{group['startUid']}–{group['endUid']}]\n" + ''.join(turn['body'] for turn in group['turns'])
        for group in selected)


def source_link(bundle, ref):
    label = f"{ref['startUid']}–{ref['endUid']}"
    line = bundle['lines'][ref['startUid']]
    return f"[{label}](<{quote(str(bundle['source']), safe='/')}:{line}>)"
