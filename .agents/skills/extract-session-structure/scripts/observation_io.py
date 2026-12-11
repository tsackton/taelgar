#!/usr/bin/env python3
"""Shared provenance, evidence validation and review-safe saving for transcript observations."""
import argparse
import json
from pathlib import Path
import sys

import yaml

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'process-transcript/scripts'))
import polished_source
import session_artifacts as artifacts
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / '_tools/Scripts'))
from taelgar.sessions import session_identity, session_number
from transcript_core import atomic, current_hash, lock, require, safe, sha


def open_bundle(manifest, vault_root=None):
    manifest = manifest.resolve()
    vault = polished_source.VAULT if vault_root is None else vault_root
    identity = session_identity(manifest, vault=vault)
    bundle = polished_source.load(manifest, vault_root=vault, allow_unknown_dates=True)
    bundle['sessionIdentity'] = identity
    return bundle


def provenance(bundle):
    manifest = bundle['manifest']
    return dict(sessionId=manifest.name.removesuffix('-session.yaml'), sessionYaml=bundle['sessionYaml'],
                sessionYamlSha256=bundle['fingerprints'][manifest.relative_to(bundle['root']).as_posix()],
                transcriptPath=bundle['source'].relative_to(bundle['vault']).as_posix(),
                transcriptSha256=bundle['sourceSha256'])


def output_path(manifest, directory, key):
    return safe(directory, manifest.name.removesuffix('-session.yaml') + '-' + key + '.json')


def load_observations(manifest, key, validate):
    bundle = open_bundle(manifest)
    manifest = bundle['manifest']
    document = json.loads(output_path(manifest, manifest.parent, key).read_bytes())
    validate(bundle, document)
    return bundle, document


def validate_header(bundle, document, key, version):
    label = key.split('-')[0]
    artifacts.object_fields(document, {'schemaVersion', 'provenance', 'observations'},
                            {'sessionNote', 'limitations'}, key)
    require(document['schemaVersion'] == version, f'Unsupported {label} observation format')
    require(document['provenance'] == provenance(bundle), f'Stale source for {key}')
    if 'sessionNote' in document:
        artifacts.string(document['sessionNote'], 'sessionNote')
        path = safe(bundle['vault'], document['sessionNote'])
        require(path.is_file() and path.suffix == '.md', f'Missing {label} session note')
        with path.open(encoding='utf-8-sig') as note:
            require(note.readline().strip() == '---', f'{label.capitalize()} session note needs frontmatter')
            header = []
            for line in note:
                if line.rstrip() == '---':
                    break
                header.append(line)
            else:
                raise ValueError(f'{label.capitalize()} session note has unclosed frontmatter')
        try:
            fields = yaml.safe_load(''.join(header))
        except yaml.YAMLError as error:
            raise ValueError(f'Invalid {label} session note frontmatter: {error}') from error
        require(isinstance(fields, dict) and
                (fields.get('campaign'), session_number(fields.get('sessionNumber'))) == bundle['sessionIdentity'],
                f'{label.capitalize()} session note refers to a different campaign or session')
    if 'limitations' in document:
        artifacts.string(document['limitations'], f'{label} limitations')
    require(isinstance(document['observations'], list), f'{label.capitalize()} observations must be a list')


def check_evidence(bundle, items, label):
    require(isinstance(items, list) and items, f'{label.capitalize()} needs exact transcript evidence')
    for item in items:
        artifacts.object_fields(item, {'startUid', 'endUid', 'quote'}, set(), f'{label} evidence')
        for field in ('startUid', 'endUid'):
            artifacts.string(item[field], field)
        first, last = item['startUid'], item['endUid']
        polished_source.evidence_bounds(bundle, first, last, f'{label} quote')
        group = bundle['groups'][bundle['groupIndex'][first]]
        require(group['endUid'] == last, f'Cite one whole polished UID group per {label} quote')
        excerpt = item['quote']
        require(isinstance(excerpt, str) and excerpt.strip() and any(excerpt in t['body'] for t in group['turns']),
                f"{label.capitalize()} quote missing from {item['startUid']}–{item['endUid']}")


def check_decisions(previous, document, reviewed, label):
    old = {row['id']: row for row in previous.get('observations', [])}
    new = {row['id']: row for row in document['observations']}
    require(reviewed <= new.keys(), f'A reviewed ID must be retained in the {label} observations')
    for ident in old.keys() | new.keys():
        before, after = old.get(ident, {}), new.get(ident, {})
        decided = any(row.get('review', 'proposed') != 'proposed' or
                      'dmConfirmation' in row.get('forecastDay', {}) for row in (before, after))
        if decided and before != after:
            require(ident in reviewed, f'Preserve human {label} decision {ident} or supply its explicit --review')
    if any(r['review'] == 'accepted' and r['id'] not in reviewed for r in old.values()):
        require(document.get('sessionNote') == previous.get('sessionNote'),
                f'Changing the session link affects accepted {label} entries')


def observation_cli(key, version, validate, description):
    label = key.split('-')[0]
    parser = argparse.ArgumentParser(description=description)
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
    path = output_path(manifest, directory, key)
    require(path not in {bundle['root'] / rel for rel in bundle['fingerprints']}, f'{label.capitalize()} output aliases source')
    with lock(bundle['root']):
        artifacts.check_inputs(bundle)
        raw = path.read_bytes() if path.exists() else None
        previous = json.loads(raw) if raw is not None else {}
        fingerprint = sha(raw) if raw is not None else None
        if args.prepare:
            document = previous or dict(schemaVersion=version, provenance=provenance(bundle), observations=[])
            working = dict(previousSha256=fingerprint, document=document)
            if document['provenance'] != provenance(bundle):
                working['currentProvenance'] = provenance(bundle)
            print(json.dumps(working, ensure_ascii=False, indent=2))
            return
        draft = json.loads(args.save.read_bytes())
        document = draft['document']
        validate(bundle, document)
        data = artifacts.encoded(document)
        if raw == data:
            return
        require(draft['previousSha256'] == fingerprint, f'{label.capitalize()} observations changed. Inspect the latest file.')
        check_decisions(previous, document, set(args.review), label)
        require(current_hash(path) == fingerprint, f'{label.capitalize()} file changed before save')
        atomic(directory, path.name, data)
