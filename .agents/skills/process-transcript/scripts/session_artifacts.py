"""Shared JSON, review fields and input guards for session evidence artifacts."""
import json
from pathlib import Path

import yaml

from transcript_core import require, safe, sha


CONFIDENCE_RATINGS = {'high', 'medium', 'low'}
REVIEW_STATUSES = {'unreviewed', 'automatedReviewed', 'humanReviewed'}


def read_manifest(session_yaml, vault_root=None):
    """Read and fingerprint the same manifest bytes used to select a source."""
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
    require(isinstance(data, dict), 'Session YAML must contain a mapping')
    bundle = {'root': root, 'manifest': manifest, 'data': data,
              'fingerprints': {manifest.relative_to(root).as_posix(): sha(manifest_bytes)}}
    if vault_root is not None:
        bundle.update(vault=vault, sessionYaml=session_relative)
    return bundle


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def digest(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True,
                               separators=(',', ':'), default=str))


def object_fields(value, required, optional, label):
    require(isinstance(value, dict), f'{label} must be an object')
    require(required <= value.keys(), f'{label} missing fields: {sorted(required - value.keys())}')
    require(value.keys() <= required | optional,
            f'{label} has unknown fields: {sorted(value.keys() - required - optional)}')


def string(value, label, limit=None, nullable=False):
    if value is None and nullable:
        return
    require(isinstance(value, str) and value.strip() and '\n' not in value and '\r' not in value,
            f'{label} must be nonempty single-line text')
    if limit:
        require(len(value.split()) <= limit, f'{label} exceeds {limit} words')


def validate_review(value, label='review'):
    object_fields(value, {'confidence', 'status'}, set(), label)
    require(isinstance(value['confidence'], str) and value['confidence'] in CONFIDENCE_RATINGS,
            f'{label} has unknown confidence')
    require(isinstance(value['status'], str) and value['status'] in REVIEW_STATUSES,
            f'{label} has unknown review status')


def check_inputs(bundle):
    for relative, expected in bundle['fingerprints'].items():
        require(sha(safe(bundle['root'], relative).read_bytes()) == expected,
                f'Input changed during mapping: {relative}')


def cell(value):
    return str(value or '—').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('|', '\\|').replace('\n', ' ')
