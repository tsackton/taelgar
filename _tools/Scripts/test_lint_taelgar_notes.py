"""Regression tests for the staged Taelgar lint workflow."""

from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
from types import SimpleNamespace

import pytest

import generate_worldbuilding_discussion_index as discussion
from lint_fixture_vault import make_vault
from lint_json import compact_json, pretty_json
import lint_taelgar_notes as batch
import validate_taelgar_note as lint


COMPLETED_AT = "2026-08-19T18:30:00-04:00"


def make_batch_vault(tmp_path):
    root = Path(tempfile.mkdtemp(prefix="lint-vault-", dir=tmp_path))
    make_vault(root)
    write_note(root, "Background/Languages.md", "# Languages\n\n##### Common\n_Real world analog_: Modern English\n")
    (root / batch.LANGUAGE_GUIDANCE_PATH).write_text(pretty_json({
        "schemaVersion": 2,
        "sourcePath": "Background/Languages.md",
        "sourceSha256": "fixture",
        "families": [{
            "entryType": "family",
            "family": "Northros",
            "lookupTerms": ["Northros"],
            "guidance": {
                "kind": "family", "mappingStatus": "defined", "analogueText": "Semitic languages generally",
                "sourceHeading": "Northros Language Family", "sourceLine": 1,
            },
            "sourceHeading": "Northros Language Family", "sourceHeadingLine": 1,
        }],
        "languages": [{
            "entryType": "language", "language": "Common", "lookupTerms": ["Common"],
            "directGuidance": {
                "kind": "direct", "mappingStatus": "defined", "analogueText": "Modern English",
                "sourceHeading": "Common", "sourceLine": 1,
            },
            "fallbackGuidance": [], "sourceHeading": "Common", "sourceHeadingLine": 1,
        }],
    }), encoding="utf-8")
    return root


def person_note(name, *, linted=False):
    lint_fields = f'lintedAt: "2026-08-19T09:00:00-04:00"\nlintVersion: "{lint.VERSION}"\n' if linted else ""
    return f"""---
headerVersion: 1
{lint_fields}tags: [person]
name: {name}
species: human
pronunciation: NAYM
knownTo: []
POV: 1750
---
# {name}

{name} is a documented person in this test vault.

%%^Metadata:names:v1%%
- {{name: {name}, language: Common, pronunciation: NAYM}}
%%^End%%

%%^povNotes:v1%%
Temporal coverage: a DR 1750 biographical portrait.
%%^End%%
"""


def meta_note(name, *, version, open=False):
    tags = "[meta, status/check/lint]" if open else "[meta]"
    report = "\n%%^Lint%%\n- [ ] **Suggestion — old.review:** Old review item.\n%%^End%%\n" if open else ""
    return f"""---
headerVersion: 1
lintedAt: "2026-08-19T09:00:00-04:00"
lintVersion: "{version}"
tags: {tags}
name: {name}
POV: modern
---
# {name}

{name} describes a lint workflow fixture in this test vault.

%%^povNotes:v1%%
Temporal coverage: modern; this meta reference has no narrower in-world limitation.
%%^End%%
{report}
"""


def manifest_for(root, paths):
    records = []
    for path in paths:
        data = (root / path).read_bytes()
        records.append({
            "path": path, "file": {"sha256": batch.sha256(data), "bytes": len(data)},
            "priorCompletionState": batch.completion_state(lint.ParsedNote(path, data)),
        })
    manifest = {"schemaVersion": batch.SCHEMA_VERSION, "validatorVersion": lint.VERSION, "notes": records}
    return manifest, batch.sha256(pretty_json(manifest))


def prepared_manifest_for(root, paths):
    manifest = batch.Preparer(root=root).prepare(paths)
    return manifest, batch.sha256(pretty_json(manifest))


def build_workspace(root, paths, *, max_tokens=40_000):
    manifest, manifest_sha = manifest_for(root, paths)
    review_dir, workspace = stage_manifest(root, manifest, manifest_sha, max_tokens=max_tokens)
    return manifest, manifest_sha, review_dir, workspace


def stage_manifest(root, manifest, manifest_sha, *, max_tokens=40_000):
    review_dir = Path(tempfile.mkdtemp(prefix="lint-review-", dir=root.parent))
    workspace = batch.WorkspaceBuilder(
        root=root, manifest=manifest, manifest_sha256=manifest_sha, output_dir=review_dir, max_tokens=max_tokens,
    ).build()
    return review_dir, workspace


def workspace_results(review_dir):
    workspace = json.loads((review_dir / "workspace.json").read_text(encoding="utf-8"))
    for shard in workspace["shards"]:
        result_path = review_dir / shard["result"]
        result = json.loads(result_path.read_text(encoding="utf-8"))
        for decision in result["notes"]:
            yield decision
            decision["selfReview"] = completed_self_review()
            decision["candidateSha256"] = batch.file_sha256(staged_candidate_path(review_dir, decision["path"]))
        result_path.write_text(pretty_json(result), encoding="utf-8")


def load_workspace_decisions(root, manifest, manifest_sha, review_dir):
    return batch.WorkspaceLoader(
        root=root, manifest=manifest, manifest_sha256=manifest_sha, review_dir=review_dir,
    ).decisions()


def staged_candidate_path(review_dir, path):
    workspace = json.loads((review_dir / "workspace.json").read_text(encoding="utf-8"))
    shard = next(item for item in workspace["shards"] if path in item["paths"])
    return review_dir / "candidates" / shard["id"] / path


def lint_report(rule_id):
    return f"""%%^Lint%%
## Taelgar note lint

### Applied changes
- None.

### Validated judgments
- No additional validated judgments.

### Open findings
- [ ] **Suggestion — {rule_id}:** Human review is still required.
%%^End%%"""


def underdeveloped_report(rule_id):
    return lint_report(rule_id).replace("### Open findings", """### Editorial assessment
- **Underdeveloped** — The fixture omits its central account.

### Open findings""")


def expansion_candidate():
    return {
        "addition": "Add one bounded fixture detail.",
        "benefit": "It makes the fixture more useful.",
        "sources": [{
            "path": "Meta/Source.md", "evidence": "The source records the bounded fixture detail.",
            "certainty": "established",
        }],
    }


def staged_decisions(root, manifest, manifest_sha):
    """Load real staged copies for finalizer tests where every note is eligible."""
    review_dir, _ = stage_manifest(root, manifest, manifest_sha)
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    for decision in decisions["notes"]:
        decision["eligibility"] = "eligible"
    return decisions


def finalizer(root, manifest, manifest_sha, decisions):
    for decision in decisions["notes"]:
        decision["selfReview"] = completed_self_review()
    return batch.Finalizer(
        root=root, manifest=manifest, manifest_sha256=manifest_sha, decisions=decisions, completed_at=COMPLETED_AT,
    )


def completed_self_review():
    return {
        "complete": True,
        "evidenceAndVerdict": True,
        "privacySanity": True,
        "candidateValidation": True,
        "notes": None,
    }


def git(root, *args, env=None):
    return subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, encoding="utf-8",
        env=dict(os.environ, **(env or {})),
    ).stdout


def dig(document, *keys):
    for key in keys:
        if document is None:
            return None
        if isinstance(document, list):
            document = document[key] if key < len(document) else None
        else:
            document = document.get(key)
    return document


def cli(arguments):
    return batch.CLI([str(argument) for argument in arguments])


def file_write(path, data):
    if isinstance(data, bytes):
        return Path(path).write_bytes(data)
    return Path(path).write_text(data, encoding="utf-8")

def write_note(root, path, data):
    path = root / path
    path.parent.mkdir(parents=True, exist_ok=True)
    file_write(path, data)
    return path


def byte_size(value):
    return len(value.encode("utf-8") if isinstance(value, str) else value)


def test_shared_nonpublic_review_includes_comments_inside_date_and_campaign_blocks():
    comment = '%% Editorial question needing review. %%'
    for scope in [None, 'Date:1730', 'Campaign:itc']:
        body = ((f'%%^{scope}%%\nPublic prose.\n{comment}\n%%^End%%\n') if scope else comment)
        note = lint.ParsedNote('People/Example.md', body)
        assert batch.shared_nonpublic_units(note) == [batch.shared_nonpublic_unit('comment', comment)], repr(scope)


def test_shared_nonpublic_review_counts_campaign_none_as_one_unit():
    block = '%%^Campaign:none%%\nPrivate notes.\n%% Editorial question. %%\n%%^End%%'
    note = lint.ParsedNote('People/Example.md', block)
    assert batch.shared_nonpublic_units(note) == [batch.shared_nonpublic_unit('Campaign:none', block)]


def test_batch_dm_preload_preserves_per_note_results(tmp_path):
    root = make_batch_vault(tmp_path)
    write_note(root, 'People/Alpha Person.md', person_note('Alpha Person'))
    write_note(root, 'People/Beta Person.md', person_note('Beta Person'))
    write_note(root, '_DM_/Shared Notes.md', '# Shared Notes\n\n[[Alpha Person]] is linked. Beta Person is named.\n')
    index = lint.NoteIndex(Path(root))
    notes = []
    for name in ['Alpha Person', 'Beta Person']:
        path = (f'People/{name}.md')
        notes.append(lint.ParsedNote(path, (root / path).read_text(encoding='utf-8')))
    individual = lint.DMNoteScanner(root=root, index=index)
    expected = {note.path: individual.mentions(note) for note in notes}
    batched = lint.DMNoteScanner(root=root, index=index)
    batched.preload(notes)
    assert {note.path: batched.mentions(note) for note in notes} == expected


def test_preparer_builds_traceable_clustered_dm_dossier_and_relevant_language_guidance(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Chardonians/Alpha Person.md'
    write_note(
        root,
        path,
        person_note('Alpha Person').replace('species: human', 'species: human\nancestry: Chardonian', 1),
    )
    for index in range(2):
        write_note(root, (f'_DM_/Family {index + 1}.md'), '# Notes\n\n[[Alpha Person]] wears a silver badge.\n')
    manifest = batch.Preparer(root=root).prepare([path])
    record = manifest['notes'][0]
    dossier = record['dmEvidence']
    assert dossier['sourceCount'] == 2
    assert len(dossier['clusters']) == 1
    assert dig(dossier, 'clusters', 0, 'duplicateKind') == 'exact'
    assert dig(dossier, 'clusters', 0, 'sourcePaths') == ['_DM_/Family 1.md', '_DM_/Family 2.md']
    assert all(('silver badge' in source['contexts'][0]['text']) for source in dossier['sources'])
    languages = [entry['language'] for entry in dig(record, 'languageGuidance', 'entries')]
    assert 'Common' in languages
    common = next((entry for entry in dig(
        record,
        'languageGuidance',
        'entries',
    ) if (entry['language'] == 'Common')), None)
    assert dig(common, 'directGuidance', 'analogueText') == 'Modern English'
    assert dig(record, 'languageGuidance', 'sidecar', 'schemaVersion') == 2


def test_preparer_matches_family_level_language_guidance(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Northros Name.md'
    write_note(root, path, person_note('Northros Name').replace('language: Common', 'language: Northros', 1))
    manifest = batch.Preparer(root=root).prepare([path])
    entries = dig(manifest, 'notes', 0, 'languageGuidance', 'entries')
    family = next((entry for entry in entries if ((entry['entryType'] == 'family') and (entry['family'] == 'Northros'))), None)
    assert family is not None
    assert dig(family, 'guidance', 'analogueText') == 'Semitic languages generally'
    assert 'Northros' in family['matchedLookupTerms']


def test_freshness_scanner_includes_newer_untracked_invention_sources(tmp_path):
    root = make_batch_vault(tmp_path)
    write_note(root, 'People/Alpha Person.md', person_note('Alpha Person', linted=True))
    git(root, 'init', '-q')
    git(root, 'config', 'user.email', 'lint-test@example.invalid')
    git(root, 'config', 'user.name', 'Lint Test')
    git(root, 'add', '.')
    git(
        root,
        'commit',
        '-q',
        '-m',
        'base',
        env={'GIT_AUTHOR_DATE': '2026-08-19T08:00:00-04:00', 'GIT_COMMITTER_DATE': '2026-08-19T08:00:00-04:00'},
    )
    source = Path(root, 'Campaigns', 'New Invention.md')
    write_note(root, 'Campaigns/New Invention.md', '# New Invention\n\n[[Alpha Person]] gained a title.\n')
    modified = datetime.fromisoformat('2026-08-19T10:00:00-04:00')
    os.utime(source, (modified.timestamp(), modified.timestamp()))
    index = lint.NoteIndex(Path(root))
    scanner = lint.FreshnessScanner(root=root, index=index, baseline_ref='HEAD')
    freshness = scanner.scan({'note': {'path': 'People/Alpha Person.md'}}, linted_at='2026-08-19T09:00:00-04:00')
    candidate = freshness['candidates'][0]
    assert candidate is not None
    assert candidate['path'] == 'Campaigns/New Invention.md'
    assert candidate['mentionChanged']
    assert candidate['workingTreeChanged']
    assert candidate['lastCommit'] is None


def test_freshness_scanner_keeps_target_ineligible_markdown_notes_as_evidence(tmp_path):
    root = make_batch_vault(tmp_path)
    target = 'People/Alpha Person.md'
    write_note(root, target, person_note('Alpha Person', linted=True))
    git(root, 'init', '-q')
    git(root, 'config', 'user.email', 'lint-test@example.invalid')
    git(root, 'config', 'user.name', 'Lint Test')
    git(root, 'add', '.')
    git(root, 'commit', '-q', '-m', 'base')
    evidence_paths = [
        '.chatgpt/Hidden Evidence.md',
        'Campaigns/.chatgpt/Nested Hidden Evidence.md',
        'Campaigns/_generated/Generated Evidence.md',
        'Worldbuilding/Provisional Evidence.md',
    ]
    modified = datetime.fromisoformat('2026-08-19T10:00:00-04:00')
    for path in evidence_paths:
        write_note(root, path, '# Evidence\n\n[[Alpha Person]] changed.\n')
        os.utime((root / path), (modified.timestamp(), modified.timestamp()))
    index = lint.NoteIndex(Path(root))
    assert not index.resolve('Hidden Evidence')
    assert not index.resolve('Nested Hidden Evidence')
    assert index.resolve('Generated Evidence') == ['Campaigns/_generated/Generated Evidence.md']
    scanner = lint.FreshnessScanner(root=root, index=index, baseline_ref='HEAD')
    freshness = scanner.scan({'note': {'path': target}}, linted_at='2026-08-19T09:00:00-04:00')
    assert sorted([item['path'] for item in freshness['candidates']]) == sorted(evidence_paths)


def test_preparer_marks_unlinted_notes_for_review_without_a_git_baseline(tmp_path):
    root = make_batch_vault(tmp_path)
    write_note(root, 'People/Alpha Person.md', person_note('Alpha Person', linted=False))
    manifest = batch.Preparer(root=root).prepare(['People/Alpha Person.md'])
    record = manifest['notes'][0]
    assert dig(record, 'routing', 'reason') == 'unlinted'
    assert dig(record, 'routing', 'reviewRecommended')
    assert dig(record, 'freshness', 'skipped') == 'The note has no prior lint timestamp.'
    assert manifest['validatorVersion'] == lint.VERSION


def test_preparer_hashes_raw_bytes_and_reports_invalid_utf8(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Alpha Person.md'
    raw = (person_note('Alpha Person').encode('utf-8') + b'A damaged byte follows: \xff.\n')
    write_note(root, path, raw)
    manifest = batch.Preparer(root=root).prepare([path])
    record = manifest['notes'][0]
    assert dig(record, 'file', 'sha256') == batch.sha256(raw)
    assert dig(record, 'file', 'bytes') == byte_size(raw)
    findings = dig(record, 'deterministic', 'findings')
    assert 'file.invalid_utf8' in [finding['ruleId'] for finding in findings]
    assert dig(
        record,
        'deterministic',
        'summary',
        'errors',
    ) == sum((finding['severity'] == 'error') for finding in findings)


def test_preparer_carries_the_pov_review_gate_without_changing_linter_version(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Campaigns/Great Library Campaign/Session Notes/Session 1.md'
    write_note(
        root,
        path,
        f'---\nlintedAt: "2026-08-19T09:00:00-04:00"\nlintVersion: "{lint.POV_REVIEW_VERSION}"\n'
        'tags: [session-note]\ncampaign: Great Library\nPOV: 1748\n---\n'
        '# Session 1\n\nThe party crossed the river during this session.\n',
    )
    git(root, 'init', '-q')
    git(root, 'config', 'user.email', 'lint-test@example.invalid')
    git(root, 'config', 'user.name', 'Lint Test')
    git(root, 'add', '.')
    git(root, 'commit', '-q', '-m', 'record lint state')
    manifest = batch.Preparer(root=root).prepare([path])
    record = manifest['notes'][0]
    assert manifest['validatorVersion'] == lint.VERSION
    assert not dig(record, 'deterministic', 'reviewGates', 'pov', 'required')
    assert not dig(record, 'deterministic', 'reviewGates', 'pov', 'povNotesApplicable')
    assert 'metadata.pov_notes_missing' not in [finding['ruleId'] for finding in dig(
        record,
        'deterministic',
        'findings',
    )]


def test_preparer_can_force_only_the_dm_review_gate_for_targeted_repair(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Forced DM Review.md'
    note = person_note(
        'Forced DM Review',
        linted=True,
    ).replace('knownTo: []\n', 'knownTo: []\ndm_owner: tim\ndm_notes: none\n', 1)
    write_note(root, path, note)
    dm_path = Path(root, '_DM_', 'Forced DM Review Notes.md')
    write_note(root, '_DM_/Forced DM Review Notes.md', '# Notes\n\n[[Forced DM Review]] has private material.\n')
    old_time = datetime.fromisoformat('2026-08-19T08:00:00-04:00')
    os.utime(dm_path, (old_time.timestamp(), old_time.timestamp()))
    git(root, 'init', '-q')
    git(root, 'config', 'user.email', 'lint-test@example.invalid')
    git(root, 'config', 'user.name', 'Lint Test')
    git(root, 'add', '.')
    git(root, 'commit', '-q', '-m', 'record lint state')
    ordinary = batch.Preparer(root=root).prepare([path])
    forced = batch.Preparer(root=root, force_dm_notes_review=True).prepare([path])
    assert ordinary['forcedReviewGates'] == []
    assert not dig(ordinary, 'notes', 0, 'deterministic', 'reviewGates', 'dmNotes', 'required')
    assert forced['forcedReviewGates'] == ['dmNotes']
    assert dig(forced, 'notes', 0, 'deterministic', 'reviewGates', 'dmNotes', 'required')
    assert [source['path'] for source in [element for finding in [finding for finding in dig(
        forced,
        'notes',
        0,
        'deterministic',
        'findings',
    ) if (finding['ruleId'] == 'dm.notes_private_evidence_review')] for element in dig(finding, 'details', 'sources')]] == ['_DM_/Forced DM Review Notes.md']


def test_newer_local_dm_evidence_routes_a_current_note_for_review(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Alpha Person.md'
    text = person_note('Alpha Person', linted=True)
    write_note(root, path, text)
    dm_path = '_DM_/New Secret.md'
    write_note(root, dm_path, '# New Secret\n\n[[Alpha Person]] has a new secret.\n')
    modified = datetime.fromisoformat('2026-08-19T10:00:00-04:00')
    os.utime((root / dm_path), (modified.timestamp(), modified.timestamp()))
    note = lint.ParsedNote(path, text)
    report = {'summary': {'errors': 0}, 'findings': []}
    sources = [{'path': dm_path, 'modifiedAt': modified.isoformat(timespec='microseconds'), 'matchKinds': ['link']}]
    preparer = object.__new__(batch.Preparer)
    setattr(preparer, 'root', Path(root))
    dm_freshness = preparer._dm_freshness_for(note, sources)
    routing = preparer._routing_for(note, {'candidates': []}, dm_freshness, report)
    assert [item['path'] for item in dm_freshness['candidates']] == [dm_path]
    assert dig(dm_freshness, 'candidates', 0, 'matchKinds') == ['link']
    assert routing['reviewRecommended']
    assert routing['reason'] == 'newer_private_dm_evidence'


def test_older_local_dm_evidence_does_not_route_a_validated_note(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Alpha Person.md'
    text = person_note('Alpha Person', linted=True)
    write_note(root, path, text)
    note = lint.ParsedNote(path, text)
    sources = [{'path': '_DM_/Existing Secret.md', 'modifiedAt': '2026-08-19T08:00:00-04:00', 'matchKinds': ['link']}]
    report = {'summary': {'errors': 0}, 'findings': []}
    preparer = object.__new__(batch.Preparer)
    setattr(preparer, 'root', Path(root))
    dm_freshness = preparer._dm_freshness_for(note, sources)
    routing = preparer._routing_for(note, {'candidates': []}, dm_freshness, report)
    assert not dm_freshness['candidates']
    assert not routing['reviewRecommended']
    assert routing['reason'] == 'current_with_no_newer_invention_candidate'


def test_git_baseline_prefers_the_commit_that_records_the_lint_state(tmp_path):
    root = make_batch_vault(tmp_path)
    write_note(root, 'Meta/Current.md', meta_note('Current', version=lint.VERSION))
    git(root, 'init', '-q')
    git(root, 'config', 'user.email', 'lint-test@example.invalid')
    git(root, 'config', 'user.name', 'Lint Test')
    git(root, 'add', '.')
    commit = git(
        root,
        'commit',
        '-q',
        '-m',
        'record lint state',
        env={'GIT_AUTHOR_DATE': '2026-08-19T10:00:00-04:00', 'GIT_COMMITTER_DATE': '2026-08-19T10:00:00-04:00'},
    )
    ref = git(root, 'rev-parse', 'HEAD').strip()
    path = 'Meta/Current.md'
    note = lint.ParsedNote(path, (root / path).read_text(encoding='utf-8'))
    baseline = batch.GitBaselineResolver(root).resolve(note)
    assert baseline['ref'] == ref
    assert baseline['kind'] == 'lint_state_commit'
    assert commit == ''


def test_git_baseline_falls_back_to_the_timestamp_commit_while_lint_state_is_uncommitted(tmp_path):
    root = make_batch_vault(tmp_path)
    write_note(root, 'Meta/Current.md', '---\ntags: [meta]\nname: Current\n---\n# Current\n')
    git(root, 'init', '-q')
    git(root, 'config', 'user.email', 'lint-test@example.invalid')
    git(root, 'config', 'user.name', 'Lint Test')
    git(root, 'add', '.')
    git(
        root,
        'commit',
        '-q',
        '-m',
        'base',
        env={'GIT_AUTHOR_DATE': '2026-08-19T08:00:00-04:00', 'GIT_COMMITTER_DATE': '2026-08-19T08:00:00-04:00'},
    )
    ref = git(root, 'rev-parse', 'HEAD').strip()
    write_note(root, 'Meta/Current.md', meta_note('Current', version=lint.VERSION))
    path = 'Meta/Current.md'
    note = lint.ParsedNote(path, (root / path).read_text(encoding='utf-8'))
    baseline = batch.GitBaselineResolver(root).resolve(note)
    assert baseline['ref'] == ref
    assert baseline['kind'] == 'timestamp_commit'


def test_git_baseline_survives_human_clearing_of_report_and_tag(tmp_path):
    root = make_batch_vault(tmp_path)
    write_note(root, 'Meta/Current.md', meta_note('Current', version=lint.VERSION, open=True))
    git(root, 'init', '-q')
    git(root, 'config', 'user.email', 'lint-test@example.invalid')
    git(root, 'config', 'user.name', 'Lint Test')
    git(root, 'add', '.')
    git(
        root,
        'commit',
        '-q',
        '-m',
        'record open lint',
        env={'GIT_AUTHOR_DATE': '2026-08-19T10:00:00-04:00', 'GIT_COMMITTER_DATE': '2026-08-19T10:00:00-04:00'},
    )
    ref = git(root, 'rev-parse', 'HEAD').strip()
    write_note(root, 'Meta/Current.md', meta_note('Current', version=lint.VERSION))
    path = 'Meta/Current.md'
    note = lint.ParsedNote(path, (root / path).read_text(encoding='utf-8'))
    baseline = batch.GitBaselineResolver(root).resolve(note)
    assert baseline['ref'] == ref
    assert baseline['kind'] == 'lint_state_commit'


def test_preparer_rejects_any_worldbuilding_dot_or_underscore_directory_segment(tmp_path):
    root = make_batch_vault(tmp_path)
    paths = [
        'Worldbuilding/Idea.md',
        'Campaigns/Worldbuilding/Idea.md',
        '.chatgpt/Idea.md',
        'Campaigns/.chatgpt/Idea.md',
        '_generated/Idea.md',
        'Campaigns/_generated/Idea.md',
    ]
    for path in paths:
        write_note(root, path, '# Idea\n')
    for path in paths:
        with pytest.raises(batch.BatchError) as error:
            batch.Preparer(root=root).prepare([path])
        assert 'outside Taelgar Note Linter scope' in str(error.value)


def test_cli_skips_objectively_sentence_less_notes_before_preparation(tmp_path):
    root = make_batch_vault(tmp_path)
    notes = {
        'Meta/Frontmatter Only.md': '---\ntags: [meta]\n---\n',
        'Meta/Heading Only.md': '---\ntags: [meta]\n---\n# Heading Only\n',
        'Meta/Image Only.md': '---\ntags: [source]\n---\n![[map.png]]\n',
        'Meta/Comment Sentence.md': '---\ntags: [meta]\n---\n# Comment Sentence\n\n%% This comment records a complete subject-matter sentence. %%\n',
    }
    for path, text in notes.items():
        write_note(root, path, text)
    output = (root / 'manifest.json')
    result = cli(['prepare', '--root', root, '--output', output, *list(notes.keys())]).run()
    manifest = json.loads(output.read_text(encoding='utf-8'))
    assert result == 0
    assert [note['path'] for note in manifest['notes']] == ['Meta/Comment Sentence.md']
    assert dig(manifest, 'selectionSummary', 'requested') == 4
    assert dig(manifest, 'selectionSummary', 'skippedNoReviewableProse') == 3
    assert sorted(dig(
        manifest,
        'selectionSummary',
        'skippedNoReviewableProsePaths',
    )) == ['Meta/Frontmatter Only.md', 'Meta/Heading Only.md', 'Meta/Image Only.md']
    assert dig(manifest, 'selectionSummary', 'skippedAlreadyLinted') == 0


def test_preparer_workspace_and_finalizer_reject_objectively_sentence_less_notes(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Meta/Heading Only.md'
    write_note(root, path, '---\ntags: [meta]\n---\n# Heading Only\n')
    with pytest.raises(batch.BatchError) as prepare_error:
        batch.Preparer(root=root).prepare([path])
    manifest, manifest_sha = manifest_for(root, [path])
    with pytest.raises(batch.BatchError) as workspace_error:
        stage_manifest(root, manifest, manifest_sha)
    decisions = {
        'schemaVersion': batch.DECISION_SCHEMA_VERSION,
        'validatorVersion': lint.VERSION,
        'manifestSha256': manifest_sha,
        'notes': [{
            'path': path,
            'candidateSha256': batch.file_sha256(root / path),
            'eligibility': 'eligible',
            'editorialVerdict': 'Sufficient',
            'outcome': 'clean',
            'lintReport': None,
            'dmNotesReview': {'required': False, 'clusterReviews': []},
            'secretReview': [],
        }],
    }
    with pytest.raises(batch.BatchError) as finalize_error:
        finalizer(root, manifest, manifest_sha, decisions).finalize()
    for error in [prepare_error, workspace_error, finalize_error]:
        assert 'no authored body candidate' in str(error.value)


def test_workspace_and_finalizer_reject_manifests_with_excluded_paths(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Campaigns/_generated/Old Lint.md'
    write_note(root, path, meta_note('Old Lint', version=lint.VERSION))
    manifest, manifest_sha = manifest_for(root, [path])
    with pytest.raises(batch.BatchError) as workspace_error:
        stage_manifest(root, manifest, manifest_sha)
    decisions = {
        'schemaVersion': batch.DECISION_SCHEMA_VERSION,
        'validatorVersion': lint.VERSION,
        'manifestSha256': manifest_sha,
        'notes': [{
            'path': path,
            'candidateSha256': batch.file_sha256(root / path),
            'eligibility': 'eligible',
            'editorialVerdict': 'Sufficient',
            'outcome': 'clean',
            'lintReport': None,
        }],
    }
    with pytest.raises(batch.BatchError) as finalize_error:
        finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert 'outside Taelgar Note Linter scope' in str(workspace_error.value)
    assert 'outside Taelgar Note Linter scope' in str(finalize_error.value)


def test_cli_rejects_retired_batch_commands(capsys):
    assert cli(['snapshot']).run() == 2
    usage = capsys.readouterr().err
    assert 'workspace' in usage and 'snapshot' not in usage
    assert cli(['finalize', '--manifest', 'manifest.json', '--decisions', 'decisions.json']).run() == 2
    assert 'invalid option: --decisions' in capsys.readouterr().err
    assert cli(['finalize', '--manifest', 'manifest.json']).run() == 2
    assert '--review-dir' in capsys.readouterr().err


def test_cli_finalizes_only_from_review_workspace(tmp_path, capsys):
    root = make_batch_vault(tmp_path)
    path = 'People/Scholar.md'
    original = person_note('Scholar')
    target = write_note(root, path, original)
    manifest = tmp_path / 'manifest.json'
    review_dir = tmp_path / 'review'
    assert cli(['prepare', '--root', root, '--output', manifest, path]).run() == 0
    args = ['--root', root, '--manifest', manifest, '--review-dir', review_dir]
    assert cli(['workspace', *args]).run() == 0
    capsys.readouterr()
    for decision in workspace_results(review_dir):
        decision.update(eligibility='eligible', editorialVerdict='Sufficient', outcome='clean')
    assert cli(['finalize', *args]).run() == 0
    result = json.loads(capsys.readouterr().out)
    assert not result['wrote'] and [n['path'] for n in result['notes']] == [path]
    assert target.read_text(encoding='utf-8') == original
    assert cli(['finalize', *args, '--write']).run() == 0
    written = json.loads(capsys.readouterr().out)
    assert written['wrote'] and written['notes'][0]['sha256'] == batch.file_sha256(target)
    assert target.read_text(encoding='utf-8') != original


def test_cli_skips_valid_prior_lints_unless_relint_is_explicit(tmp_path):
    root = make_batch_vault(tmp_path)
    current = 'Meta/Current.md'
    stale = 'Meta/Stale.md'
    unlinted = 'People/Unlinted.md'
    write_note(root, current, meta_note('Current', version=lint.VERSION))
    write_note(root, stale, meta_note('Stale', version='2.2'))
    write_note(root, unlinted, person_note('Unlinted'))
    git(root, 'init', '-q')
    git(root, 'config', 'user.email', 'lint-test@example.invalid')
    git(root, 'config', 'user.name', 'Lint Test')
    git(root, 'add', '.')
    git(root, 'commit', '-q', '-m', 'base')
    ordinary_output = (root / 'ordinary.json')
    relint_output = (root / 'relint.json')
    ordinary_result = cli(['prepare', '--root', root, '--output', ordinary_output, current, stale, unlinted]).run()
    relint_result = cli(['prepare', '--root', root, '--re-lint', '--output', relint_output, current, stale]).run()
    ordinary = json.loads(ordinary_output.read_text(encoding='utf-8'))
    relint = json.loads(relint_output.read_text(encoding='utf-8'))
    assert ordinary_result == 0
    assert [note['path'] for note in ordinary['notes']] == [unlinted]
    assert dig(ordinary, 'selectionSummary', 'skippedAlreadyLinted') == 2
    assert relint_result == 0
    assert sorted([note['path'] for note in relint['notes']]) == sorted([current, stale])


def test_cli_requires_explicit_relint_for_linted_discovery_flags(tmp_path, capsys):
    root = make_batch_vault(tmp_path)
    result = cli(['prepare', '--root', root, '--all-linted']).run()
    assert result == 2
    _stdout, stderr = capsys.readouterr()
    assert 'require --re-lint' in stderr


def test_cli_rejects_broad_discovery_mixed_with_named_scope(tmp_path, capsys):
    root = make_batch_vault(tmp_path)
    result = cli(['prepare', '--root', root, '--re-lint', '--all-linted', 'Meta/Named.md']).run()
    assert result == 2
    _stdout, stderr = capsys.readouterr()
    assert 'cannot be combined with named targets' in stderr


def test_cli_returns_an_empty_manifest_when_no_stale_notes_exist(tmp_path):
    root = make_batch_vault(tmp_path)
    write_note(root, 'Meta/Current.md', meta_note('Current', version=lint.VERSION))
    output = (root / 'empty-stale-manifest.json')
    result = cli(['prepare', '--root', root, '--re-lint', '--stale', '--output', output]).run()
    manifest = json.loads(output.read_text(encoding='utf-8'))
    assert result == 0
    assert manifest['notes'] == []
    assert dig(manifest, 'selectionSummary', 'selected') == 0


def test_workspace_and_finalizer_write_clean_and_open_states_together(tmp_path):
    root = make_batch_vault(tmp_path)
    write_note(root, 'Meta/Clean.md', meta_note('Clean', version='2.2'))
    write_note(root, 'Meta/Open.md', meta_note('Open', version='2.2', open=True))
    manifest, manifest_sha, review_dir, _ = build_workspace(root, ['Meta/Clean.md', 'Meta/Open.md'])
    clean_path = root / 'Meta/Clean.md'
    candidate = staged_candidate_path(review_dir, 'Meta/Clean.md')
    file_write(
        candidate,
        candidate.read_text(encoding='utf-8').replace('name: Clean\n', 'name: Clean\naliases: [Clean Note]\n', 1),
    )
    for decision in workspace_results(review_dir):
        decision['eligibility'] = 'eligible'
        if decision['path'] == 'Meta/Clean.md':
            decision['editorialVerdict'] = 'Sufficient'
            decision['outcome'] = 'clean'
        else:
            decision['editorialVerdict'] = 'Sufficient, worth expanding'
            decision['outcome'] = 'open'
            decision['expansionCandidate'] = expansion_candidate()
            decision['lintReport'] = lint_report('review.open')
    assert 'aliases: [Clean Note]' not in clean_path.read_text(encoding='utf-8')
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    result = finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    clean = clean_path.read_text(encoding='utf-8')
    open = Path(root, 'Meta', 'Open.md').read_text(encoding='utf-8')
    assert result['wrote']
    assert (f'lintedAt: "{COMPLETED_AT}"') in clean
    assert (f'lintVersion: "{lint.VERSION}"') in clean
    assert 'aliases: [Clean Note]' in clean
    assert 'status/check/lint' not in clean
    assert '%%^Lint%%' not in clean
    assert 'status/check/lint' in open
    assert 'review.open' in open
    assert result['completedAt'] == COMPLETED_AT
    for record in result['notes']:
        assert batch.file_sha256(Path(root, record['path'])) == record['sha256']


REPORT_CASES = json.loads((Path(__file__).parent / "tests/fixtures/lint-reports.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", REPORT_CASES, ids=lambda case: case["name"])
def test_shared_report_cases(case):
    source = case["source"]
    note = lint.ParsedNote("Meta/Trial.md", source)
    report = note.lint_report
    assert batch.report_rule_ids(source) == case["rules"]
    if case.get("missing"):
        assert report is None
        assert batch.completion_state(note)["lintBlockCount"] == 0
        return
    if case.get("unsafe"):
        assert report.boundary_error
        assert note.text_without_lint == source
        with pytest.raises(batch.BatchError, match="Cannot safely replace"):
            batch.completion_state(note)
        return
    assert not report.boundary_error
    block = note.body[report.start:report.end]
    assert batch.completion_state(note)["lintBlockSha256"] == batch.sha256(block)
    assert note.text_without_lint == source.replace(block, "", 1)
    if case.get("rejectWrite"):
        with pytest.raises(batch.BatchError):
            batch.validate_report(block, "open", note.path)
    else:
        assert batch.validate_report(block, "open", note.path) == block


@pytest.mark.parametrize("outcome", ["clean", "open"])
def test_finalizer_preserves_examples_article_and_persistent_blocks(tmp_path, outcome):
    root = make_batch_vault(tmp_path)
    path = "Meta/Open.md"
    examples = """The marker is `%%^Lint%%`.
<!-- %%^Lint%% -->
```md
%%^Lint%%
%%^Metadata:names:v1%%
Example only.
%%^End%%
%%^End%%
```
Preserve this sentence.
"""
    original = meta_note("Open", version="2.2", open=True).replace("%%^povNotes:v1%%", examples + "\n%%^povNotes:v1%%")
    write_note(root, path, original)
    manifest, digest = manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, digest)
    decisions["notes"][0].update(editorialVerdict="Sufficient", outcome=outcome,
                                  lintReport=lint_report("review.current") if outcome == "open" else None)
    finalizer(root, manifest, digest, decisions).finalize(write=True)
    result = lint.ParsedNote(path, (root / path).read_bytes())
    assert result.body_without_lint.rstrip() == original[original.index("# Open\n"):original.rindex("%%^Lint%%")].rstrip()
    assert len(result.persistent_spans) == 1
    assert ("status/check/lint" in result.tags) == (outcome == "open")
    assert "old.review" not in result.text


def test_dm_evidence_must_be_in_its_own_section_and_each_task_needs_a_rule():
    report = lint_report("review.current")
    literal = report.replace("Human review is still required.", "Check the `%%SECRET` delimiter.")
    assert batch.validate_report(literal, "open", "Trial.md") == literal
    for extra in ("- [[_DM_/Unscoped]]", "- [ ] Missing rule.", "### DM evidence\n- [[_DM_/Test]] plus details"):
        with pytest.raises(batch.BatchError):
            batch.validate_report(report.replace("%%^End%%", extra + "\n%%^End%%"), "open", "Trial.md")


def test_finalizer_replaces_old_report_containing_copy_ready_block_markers(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Meta/Open.md'
    text = meta_note(
        'Open',
        version='2.2',
        open=True,
    ).replace('- [ ] **Suggestion — old.review:** Old review item.', '- [ ] **Suggestion — old.review:** Copy `%%^Campaign:dufr%% Example. %%^End%%`.', 1)
    write_note(root, path, text)
    manifest, manifest_sha = manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decision = decisions['notes'][0]
    decision['editorialVerdict'] = 'Sufficient'
    decision['outcome'] = 'open'
    decision['lintReport'] = lint_report('review.current')
    finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    result = (root / path).read_text(encoding='utf-8')
    assert 'old.review' not in result
    assert 'Campaign:dufr' not in result
    assert len(re.findall(re.escape('%%^Lint%%'), result)) == 1
    assert 'review.current' in result


def test_finalizer_rejects_a_live_file_changed_after_preparation(tmp_path):
    root = make_batch_vault(tmp_path)
    write_note(root, 'Meta/Clean.md', meta_note('Clean', version='2.2'))
    manifest, manifest_sha = manifest_for(root, ['Meta/Clean.md'])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decisions['notes'][0]['editorialVerdict'] = 'Sufficient'
    decisions['notes'][0]['outcome'] = 'clean'
    path = Path(root, 'Meta', 'Clean.md')
    file_write(path, path.read_text(encoding='utf-8').replace('# Clean', '# Clean changed elsewhere', 1))
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    assert 'changed after preparation' in str(error.value)
    assert 'lintVersion: "2.2"' in path.read_text(encoding='utf-8')


@pytest.mark.parametrize("missing", ["_candidatePath", "candidateSha256"])
def test_finalizer_requires_staged_evidence_even_if_live_note_matches(tmp_path, missing):
    root = make_batch_vault(tmp_path)
    path = 'Meta/Clean.md'
    original = meta_note('Clean', version='2.2')
    target = write_note(root, path, original)
    manifest, manifest_sha = manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decision = decisions['notes'][0]
    decision.update(editorialVerdict='Sufficient', outcome='clean', expectedSha256=batch.file_sha256(target))
    del decision[missing]
    with pytest.raises(batch.BatchError, match='Staged candidate'):
        finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    assert target.read_text(encoding='utf-8') == original


def test_workspace_rejects_missing_candidate_before_finalization(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Meta/Clean.md'
    write_note(root, path, meta_note('Clean', version='2.2'))
    manifest, digest, review_dir, _ = build_workspace(root, [path])
    staged_candidate_path(review_dir, path).unlink()
    with pytest.raises(batch.BatchError, match="Staged candidate is missing"):
        load_workspace_decisions(root, manifest, digest, review_dir)


def test_finalizer_preflights_every_result_before_writing_any_note(tmp_path):
    root = make_batch_vault(tmp_path)
    write_note(root, 'Meta/First.md', meta_note('First', version='2.2'))
    write_note(root, 'Meta/Second.md', meta_note('Second', version='2.2'))
    manifest, manifest_sha = manifest_for(root, ['Meta/First.md', 'Meta/Second.md'])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decisions['notes'][0]['editorialVerdict'] = 'Sufficient'
    decisions['notes'][0]['outcome'] = 'clean'
    decisions['notes'][1]['editorialVerdict'] = 'Sufficient'
    decisions['notes'][1]['outcome'] = 'open'
    decisions['notes'][1]['lintReport'] = '%%^Lint%%\nNo task.\n%%^End%%'
    with pytest.raises(batch.BatchError):
        finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    assert 'lintVersion: "2.2"' in Path(root, 'Meta', 'First.md').read_text(encoding='utf-8')
    assert 'lintVersion: "2.2"' in Path(root, 'Meta', 'Second.md').read_text(encoding='utf-8')


def test_workspace_loader_merges_shards_independently_of_workspace_order(tmp_path):
    root = make_batch_vault(tmp_path)
    paths = []
    for name in ['Alpha', 'Beta', 'Gamma']:
        path = (f'Meta/{name}.md')
        write_note(root, path, meta_note(name, version='2.2'))
        paths.append(path)
    manifest, manifest_sha, review_dir, workspace = build_workspace(root, paths, max_tokens=1)
    for decision in workspace_results(review_dir):
        decision['eligibility'] = 'eligible'
        decision['editorialVerdict'] = 'Sufficient'
        decision['outcome'] = 'clean'
    workspace['shards'].reverse()
    file_write(Path(review_dir, 'workspace.json'), pretty_json(workspace))
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    assert [decision['path'] for decision in decisions['notes']] == sorted(paths)
    assert [Path(d['_candidatePath']) for d in decisions['notes']] == [
        staged_candidate_path(review_dir, path) for path in sorted(paths)
    ]


def test_workspace_finalizer_uses_staged_candidates_and_leaves_ineligible_notes_unchanged(tmp_path):
    root = make_batch_vault(tmp_path)
    eligible_path = 'Meta/Eligible.md'
    ineligible_path = 'Meta/Placeholder.md'
    write_note(root, eligible_path, meta_note('Eligible', version='2.2'))
    placeholder = '---\ntags: [meta]\n---\n# Placeholder\n\n%% TODO %%\n'
    write_note(root, ineligible_path, placeholder)
    manifest, manifest_sha, review_dir, _workspace = build_workspace(root, [eligible_path, ineligible_path])
    staged_eligible = staged_candidate_path(review_dir, eligible_path)
    file_write(
        staged_eligible,
        staged_eligible.read_text(encoding='utf-8').replace(
            'name: Eligible\n',
            'name: Eligible\naliases: [Eligible Record]\n',
            1,
        ),
    )
    for decision in workspace_results(review_dir):
        if decision['path'] == eligible_path:
            decision['eligibility'] = 'eligible'
            decision['editorialVerdict'] = 'Sufficient, worth expanding'
            decision['outcome'] = 'open'
            decision['expansionCandidate'] = expansion_candidate()
            decision['lintReport'] = lint_report('review.open')
        else:
            decision['eligibility'] = 'ineligible'
            decision['eligibilityReason'] = 'The authored comment is only an editorial placeholder.'
            decision['editorialVerdict'] = None
            decision['outcome'] = None
            decision['dmNotesReview'] = None
            decision['sharedNonpublicReview'] = []
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    result = finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    eligible = (root / eligible_path).read_text(encoding='utf-8')
    assert 'aliases: [Eligible Record]' in eligible
    assert (f'lintVersion: "{lint.VERSION}"') in eligible
    assert 'review.open' in eligible
    assert (root / ineligible_path).read_text(encoding='utf-8') == placeholder
    assert next((note for note in result['notes'] if (note['path'] == ineligible_path)), None)['outcome'] == 'ineligible'


def test_finalizer_reports_mechanical_and_targeted_review_paths(tmp_path):
    root = make_batch_vault(tmp_path)
    paths = ['Meta/Routine.md', 'Meta/Metadata.md', 'Meta/Body.md']
    for path in paths:
        write_note(root, path, meta_note(Path(path).stem, version='2.2'))
    manifest, manifest_sha, review_dir, _workspace = build_workspace(root, paths)
    metadata_candidate = staged_candidate_path(review_dir, 'Meta/Metadata.md')
    body_candidate = staged_candidate_path(review_dir, 'Meta/Body.md')
    file_write(
        metadata_candidate,
        metadata_candidate.read_text(encoding='utf-8').replace(
            'name: Metadata\n',
            'name: Metadata\naliases: [Metadata Record]\n',
            1,
        ),
    )
    file_write(
        body_candidate,
        body_candidate.read_text(encoding='utf-8').replace('Body describes', 'Body clearly describes', 1),
    )
    for decision in workspace_results(review_dir):
        decision['eligibility'] = 'eligible'
        decision['editorialVerdict'] = 'Sufficient'
        decision['outcome'] = 'clean'
        if decision['path'] == 'Meta/Body.md':
            decision['bodyEdits'] = [{
                'original': 'Body describes',
                'replacement': 'Body clearly describes',
                'basis': 'objective_grammar',
            }]
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    result = finalizer(root, manifest, manifest_sha, decisions).finalize()
    summary = result['reviewSummary']
    reviews = {note['path']: note['review'] for note in result['notes']}
    assert summary['mechanicalOnlyPaths'] == ['Meta/Routine.md']
    assert sorted(summary['targetedReviewPaths']) == ['Meta/Body.md', 'Meta/Metadata.md']
    assert dig(summary, 'categories', 'body_prose') == ['Meta/Body.md']
    assert dig(summary, 'categories', 'metadata') == ['Meta/Metadata.md']
    assert dig(reviews, 'Meta/Routine.md', 'level') == 'mechanical'
    assert dig(reviews, 'Meta/Metadata.md', 'level') == 'targeted'
    assert dig(reviews, 'Meta/Body.md', 'level') == 'targeted'


def test_finalizer_rejects_new_trailing_whitespace_before_any_write(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Meta/Whitespace.md'
    write_note(root, path, meta_note('Whitespace', version='2.2'))
    original = (root / path).read_text(encoding='utf-8')
    manifest, manifest_sha, review_dir, _workspace = build_workspace(root, [path])
    candidate = staged_candidate_path(review_dir, path)
    file_write(candidate, candidate.read_text(encoding='utf-8').replace('test vault.\n', 'test vault. \n', 1))
    for decision in workspace_results(review_dir):
        decision['eligibility'] = 'eligible'
        decision['editorialVerdict'] = 'Sufficient'
        decision['outcome'] = 'clean'
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    assert 'introduces whitespace errors' in str(error.value)
    assert (root / path).read_text(encoding='utf-8') == original


def test_whitespace_preflight_ignores_unchanged_existing_trailing_space():
    before = '# Existing\n\nThis line already has trailing space. \n'
    after = (f'---\nlintedAt: now\n---\n{before}')
    assert not batch.introduced_whitespace_errors(before, after)


def test_whitespace_preflight_handles_secret_blocks_without_running_the_vault_filter():
    before = '# Private\n\n%%SECRET Existing private material. %%\n'
    after = (f'---\nlintedAt: now\n---\n{before}')
    assert not batch.introduced_whitespace_errors(before, after)
    with_new_trailing_space = after.replace('private material. %%\n', 'private material. %% \n', 1)
    assert len(batch.introduced_whitespace_errors(before, with_new_trailing_space)) == 1


def test_change_classifier_routes_private_status_and_custom_syntax_changes():
    before = ('---\ntags: [meta]\ndm_notes: none\n---\n# Review\n\nA visible statement.\n')
    after = (
        '---\ntags: [meta, status/gameupdate/gl]\ndm_notes: color\n---\n# Review\n\nA visible statement.\n'
        '\n%%^Campaign:none%%\nPrivate planning.\n%%^End%%\n'
    )
    review = batch.classify_change(before, after)
    assert review['level'] == 'targeted'
    assert 'metadata' in review['categories']
    assert 'body_prose' in review['categories']
    assert 'private_or_visibility_sensitive' in review['categories']
    assert 'non_lint_status' in review['categories']
    assert 'custom_syntax' in review['categories']


def test_finalizer_accepts_the_supported_editorial_verdict_and_state_matrix(tmp_path):
    root = make_batch_vault(tmp_path)
    cases = {
        'Sufficient Clean': ['Sufficient', 'clean', None],
        'Sufficient Open': ['Sufficient', 'open', lint_report('review.open')],
        'Worth Clean': ['Sufficient, worth expanding', 'clean', None],
        'Worth Open': ['Sufficient, worth expanding', 'open', lint_report('metadata.review')],
        'Underdeveloped Open': ['Underdeveloped', 'open', underdeveloped_report('coverage.established_fact_missing')],
    }
    paths = []
    for name in cases:
        path = (f'Meta/{name}.md')
        write_note(root, path, meta_note(name, version='2.2'))
        paths.append(path)
    manifest, manifest_sha = manifest_for(root, paths)
    decisions = staged_decisions(root, manifest, manifest_sha)
    for decision in decisions['notes']:
        verdict, outcome, report = cases[Path(decision['path']).stem]
        decision['editorialVerdict'] = verdict
        decision['outcome'] = outcome
        decision['lintReport'] = report
        if (verdict == 'Sufficient, worth expanding'):
            decision['expansionCandidate'] = expansion_candidate()
        if (verdict == 'Underdeveloped'):
            decision['editorialAssessment'] = 'The fixture omits its central account.'
    result = finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert sorted([note['outcome'] for note in result['notes']]) == sorted([outcome for _verdict, outcome, _report in cases.values()])
    assert 'Benefit: It makes the fixture more useful.' in result['handoff']
    assert '> Add one bounded fixture detail.' in result['handoff']
    assert '[[Meta/Source]] — established' in result['handoff']


def test_finalizer_rejects_invalid_editorial_lifecycle_combinations(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Meta/Editorial.md'
    write_note(root, path, meta_note('Editorial', version='2.2'))
    manifest, manifest_sha = manifest_for(root, [path])
    underdeveloped_clean = staged_decisions(root, manifest, manifest_sha)
    underdeveloped_clean['notes'][0].update({'editorialVerdict': 'Underdeveloped', 'outcome': 'clean'})
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, underdeveloped_clean).finalize()
    assert 'must remain open' in str(error.value)
    worth_finding = staged_decisions(root, manifest, manifest_sha)
    worth_finding['notes'][0].update({
        'editorialVerdict': 'Sufficient, worth expanding',
        'outcome': 'open',
        'lintReport': lint_report('editorial.worth_expanding'),
        'expansionCandidate': expansion_candidate(),
    })
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, worth_finding).finalize()
    assert 'cannot be represented' in str(error.value)
    self_reviewed = staged_decisions(root, manifest, manifest_sha)
    self_reviewed['notes'][0].update({
        'editorialVerdict': 'Underdeveloped',
        'outcome': 'open',
        'lintReport': underdeveloped_report('editorial.note_underdeveloped'),
        'editorialAssessment': 'The fixture lacks a central uninvented dimension.',
    })
    result = finalizer(root, manifest, manifest_sha, self_reviewed).finalize()
    assert result['notes'][0]['editorialVerdict'] == 'Underdeveloped'


@pytest.mark.parametrize("legacy_route", [False, True])
def test_finalizer_adds_compact_discussion_route_only_to_underdeveloped_notes(tmp_path, legacy_route):
    root = make_batch_vault(tmp_path)
    underdeveloped_path = 'People/Discussion Route.md'
    sufficient_path = 'People/Reference Voice.md'
    write_note(root, underdeveloped_path, person_note('Discussion Route'))
    write_note(root, sufficient_path, person_note('Reference Voice'))
    write_note(
        root,
        'Worldbuilding/Talk/First Discussion.md',
        '# First\n\n[[Discussion Route]] and [[Reference Voice]] are discussed here.\n',
    )
    write_note(
        root,
        'Worldbuilding/Brainstorming/Second Discussion.md',
        '# Second\n\nDiscussion Route and Reference Voice receive more discussion here.\n',
    )
    manifest, manifest_sha = manifest_for(root, [underdeveloped_path, sufficient_path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    for decision in decisions['notes']:
        if decision['path'] == underdeveloped_path:
            decision['editorialVerdict'] = 'Underdeveloped'
            decision['outcome'] = 'open'
            decision['lintReport'] = underdeveloped_report('editorial.note_underdeveloped')
            if legacy_route:
                decision["lintReport"] = decision["lintReport"].replace(
                    "### Open findings", batch.LEGACY_DISCUSSION_RESEARCH_ROUTE + "\n\n### Open findings"
                )
            decision['editorialAssessment'] = 'The fixture omits its central account.'
        else:
            decision['editorialVerdict'] = 'Sufficient'
            decision['outcome'] = 'open'
            decision['lintReport'] = lint_report('editorial.reference_voice')
    cache_path = Path(root, discussion.OUTPUT_PATH)
    assert not Path(cache_path).exists()
    result = finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    assert Path(cache_path).is_file()
    route = batch.DISCUSSION_RESEARCH_ROUTE
    underdeveloped = (root / underdeveloped_path).read_text(encoding='utf-8')
    sufficient = (root / sufficient_path).read_text(encoding='utf-8')
    assert len(re.findall(re.escape(route), underdeveloped)) == 1
    assert batch.LEGACY_DISCUSSION_RESEARCH_ROUTE not in underdeveloped
    assert underdeveloped.index('### Editorial assessment') < underdeveloped.index(route)
    assert underdeveloped.index(route) < underdeveloped.index('### Open findings')
    assert route not in sufficient
    assert 'Discussion research' not in result['handoff']
    assert 'Worldbuilding/Talk/First Discussion' not in underdeveloped


def test_underdeveloped_check_only_finalization_builds_missing_discussion_data_without_writing(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Missing Discussion Sidecar.md'
    write_note(root, path, person_note('Missing Discussion Sidecar'))
    manifest, manifest_sha = manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decisions['notes'][0].update({
        'editorialVerdict': 'Underdeveloped',
        'outcome': 'open',
        'lintReport': underdeveloped_report('editorial.note_underdeveloped'),
        'editorialAssessment': 'The fixture omits its central account.',
        'selfReview': completed_self_review(),
    })
    cache_path = Path(root, discussion.OUTPUT_PATH)
    original = (root / path).read_bytes()
    assert not Path(cache_path).exists()
    result = batch.Finalizer(
        root=root,
        manifest=manifest,
        manifest_sha256=manifest_sha,
        decisions=decisions,
        completed_at=COMPLETED_AT,
    ).finalize()
    assert result['wrote'] is False
    assert not Path(cache_path).exists()
    assert (root / path).read_bytes() == original


def test_finalizer_requires_worker_self_review_without_a_second_adjudicator(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Meta/Self Review.md'
    write_note(root, path, meta_note('Self Review', version='2.2'))
    manifest, manifest_sha = manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decisions['notes'][0].update({'editorialVerdict': 'Sufficient', 'outcome': 'clean'})
    with pytest.raises(batch.BatchError) as error:
        batch.Finalizer(
            root=root,
            manifest=manifest,
            manifest_sha256=manifest_sha,
            decisions=decisions,
            completed_at=COMPLETED_AT,
        ).finalize()
    assert 'requires completed evidence, privacy-sanity, and candidate self-review' in str(error.value)


def test_finalizer_requires_declared_objective_body_edits(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Meta/Prose.md'
    write_note(root, path, meta_note('Prose', version='2.2'))
    manifest, manifest_sha, review_dir, _workspace = build_workspace(root, [path])
    candidate = staged_candidate_path(review_dir, path)
    file_write(
        candidate,
        candidate.read_text(encoding='utf-8').replace('Prose describes', 'Prose elegantly describes', 1),
    )
    for decision in workspace_results(review_dir):
        decision['eligibility'] = 'eligible'
        decision['editorialVerdict'] = 'Sufficient'
        decision['outcome'] = 'clean'
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert 'declared objective edit' in str(error.value)


def test_finalizer_requires_open_findings_for_public_or_redundant_shared_material(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Meta/Shared.md'
    note = meta_note('Shared', version='2.2').replace(
        '\n%%^povNotes:v1%%',
        '\n%% The visible article already records this fixture fact. %%\n\n%%^povNotes:v1%%',
        1,
    )
    write_note(root, path, note)
    manifest, manifest_sha, review_dir, _workspace = build_workspace(root, [path])
    for decision in workspace_results(review_dir):
        decision['eligibility'] = 'eligible'
        decision['editorialVerdict'] = 'Sufficient'
        decision['outcome'] = 'clean'
        decision['sharedNonpublicReview'][0].update({
            'disposition': 'redundant_with_public',
            'summary': 'The shared comment duplicates the visible fixture fact.',
        })
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert 'requires open editorial.shared_material_redundant' in str(error.value)
    for decision in workspace_results(review_dir):
        decision['outcome'] = 'open'
        decision['lintReport'] = lint_report('editorial.shared_material_redundant')
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    result = finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert result['notes'][0]['outcome'] == 'open'


def test_finalizer_accepts_distinct_identical_shared_comments(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Meta/Duplicate Shared Comments.md'
    comment = '%% This repeated private fixture guidance is intentional. %%'
    note = meta_note(
        'Duplicate Shared Comments',
        version='2.2',
    ).replace('\n%%^povNotes:v1%%', (f'\n{comment}\n\n{comment}\n\n%%^povNotes:v1%%'), 1)
    write_note(root, path, note)
    manifest, manifest_sha, review_dir, _workspace = build_workspace(root, [path])
    for decision in workspace_results(review_dir):
        decision['eligibility'] = 'eligible'
        decision['editorialVerdict'] = 'Sufficient'
        decision['outcome'] = 'clean'
        for review in decision['sharedNonpublicReview']:
            review['disposition'] = 'dm_only'
            review['summary'] = 'The repeated fixture guidance remains intentionally private.'
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    result = finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert result['notes'][0]['outcome'] == 'clean'


def test_finalizer_reports_positive_dm_attestation_sources_mechanically(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/DM Review.md'
    write_note(
        root,
        path,
        person_note('DM Review').replace('knownTo: []\n', 'knownTo: []\ndm_owner: tim\ndm_notes: important\n', 1),
    )
    source_path = '_DM_/DM Review Notes.md'
    write_note(root, source_path, '# DM Review Notes\n\n[[DM Review]] has private support.\n')
    manifest, manifest_sha = prepared_manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decision = decisions['notes'][0]
    source_review = dig(decision, 'dmNotesReview', 'clusterReviews', 0)
    assert dig(decision, 'dmNotesReview', 'required')
    assert source_review['clusterId'] == 'dm-cluster-001'
    source_review['disposition'] = 'matching'
    source_review['summary'] = 'Confirmed as a direct subject link.'
    source_review['recovery'] = 'not_applicable'
    decision['editorialVerdict'] = 'Sufficient'
    link = batch.dm_note_wikilink(source_path)
    decision['outcome'] = 'clean'
    decision['lintReport'] = None
    clean_result = finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert link in clean_result['handoff']
    assert 'supports the positive `dm_notes` attestation' in clean_result['handoff']
    decision['outcome'] = 'open'
    decision['lintReport'] = lint_report('review.current')
    finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    written = (root / path).read_text(encoding='utf-8')
    assert re.compile('^### DM evidence$', re.M).search(written)
    assert re.compile((f'^- {re.escape(link)}$'), re.M).search(written)


def test_workspace_requires_complete_dm_review_after_repairing_invalid_yaml(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Repaired Person.md'
    original = person_note('Repaired Person').replace(
        'knownTo: []\n',
        'whereabouts:\n  - {type: home, start:1673, location: Somewhere}\nknownTo: []\ndm_owner: tim\ndm_notes: important\n',
        1,
    )
    write_note(root, path, original)
    write_note(root, '_DM_/Repaired Person Notes.md', '# Notes\n\n[[Repaired Person]] has private support.\n')
    assert lint.ParsedNote(path, original).yaml_error is not None
    manifest, manifest_sha = prepared_manifest_for(root, [path])
    original_manifest = compact_json(manifest)
    record = manifest['notes'][0]
    assert not dig(record, 'deterministic', 'reviewGates', 'dmNotes', 'required')
    assert len(dig(record, 'dmEvidence', 'clusters')) == 1
    review_dir = Path(tempfile.mkdtemp(prefix='lint-yaml-repair.', dir=tmp_path))
    batch.WorkspaceBuilder(root=root, manifest=manifest, manifest_sha256=manifest_sha, output_dir=review_dir).build()
    file_write(staged_candidate_path(review_dir, path), original.replace('start:1673', 'start: 1673', 1))
    for decision in workspace_results(review_dir):
        decision['eligibility'] = 'eligible'
        decision['editorialVerdict'] = 'Sufficient'
        decision['outcome'] = 'clean'
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    assert 'required review gate' in str(error.value)
    assert (root / path).read_text(encoding='utf-8') == original
    decision = decisions['notes'][0]
    decision['dmNotesReview']['required'] = True
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    assert 'every evidence cluster exactly once' in str(error.value)
    assert (root / path).read_text(encoding='utf-8') == original
    decision['dmNotesReview']['clusterReviews'] = [{
        'clusterId': cluster['id'],
        'disposition': 'matching',
        'summary': 'Confirmed direct subject link supports the positive attestation.',
        'recovery': 'not_applicable',
        'chatSummary': None,
        'candidate': None,
    } for cluster in dig(record, 'dmEvidence', 'clusters')]
    result = finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    assert result['wrote']
    assert result['notes'][0]['outcome'] == 'clean'
    assert '[[_DM_/Repaired Person Notes]]' in result['handoff']
    assert compact_json(manifest) == original_manifest
    assert 'start: 1673' in (root / path).read_text(encoding='utf-8')


def test_finalizer_skips_older_dm_clusters_when_review_gate_is_not_required(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Skipped DM Review.md'
    write_note(
        root,
        path,
        person_note(
            'Skipped DM Review',
            linted=True,
        ).replace('knownTo: []\n', 'knownTo: []\ndm_owner: tim\ndm_notes: none\n', 1),
    )
    source_path = '_DM_/Skipped DM Review Notes.md'
    write_note(root, source_path, '# Notes\n\n[[Skipped DM Review]] has older private support.\n')
    git(root, 'init', '-q')
    git(root, 'config', 'user.email', 'lint-test@example.invalid')
    git(root, 'config', 'user.name', 'Lint Test')
    git(root, 'add', '.')
    git(
        root,
        'commit',
        '-q',
        '-m',
        'base',
        env={'GIT_AUTHOR_DATE': '2026-08-19T08:30:00-04:00', 'GIT_COMMITTER_DATE': '2026-08-19T08:30:00-04:00'},
    )
    source = (root / source_path)
    older = datetime.fromisoformat('2026-08-19T08:00:00-04:00')
    os.utime(source, (older.timestamp(), older.timestamp()))
    manifest, manifest_sha = prepared_manifest_for(root, [path])
    record = manifest['notes'][0]
    assert dig(record, 'deterministic', 'reviewGates', 'dmNotes', 'required') is False
    assert len(dig(record, 'dmEvidence', 'clusters')) == 1
    decisions = staged_decisions(root, manifest, manifest_sha)
    decision = decisions['notes'][0]
    assert dig(decision, 'dmNotesReview', 'required') is False
    assert not dig(decision, 'dmNotesReview', 'clusterReviews')
    decision['editorialVerdict'] = 'Sufficient'
    decision['outcome'] = 'clean'
    result = finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert result['notes'][0]['outcome'] == 'clean'


def test_finalizer_omits_unhelpful_dm_notes_none_matches_from_mechanical_handoff(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/No Recovery.md'
    write_note(
        root,
        path,
        person_note('No Recovery').replace('knownTo: []\n', 'knownTo: []\ndm_owner: tim\ndm_notes: none\n', 1),
    )
    source_path = '_DM_/No Recovery Notes.md'
    write_note(root, source_path, '# Notes\n\n[[No Recovery]] repeats the public note.\n')
    manifest, manifest_sha = prepared_manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decision = decisions['notes'][0]
    dig(
        decision,
        'dmNotesReview',
        'clusterReviews',
        0,
    ).update({'disposition': 'matching', 'summary': 'Confirmed as a direct subject link.', 'recovery': 'no_recoverable_material'})
    decision['editorialVerdict'] = 'Sufficient'
    decision['outcome'] = 'clean'
    link = batch.dm_note_wikilink(source_path)
    result = finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert link not in result['handoff']


def test_finalizer_generates_private_recovery_handoff_and_open_note_links(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Recoverable.md'
    write_note(
        root,
        path,
        person_note('Recoverable').replace('knownTo: []\n', 'knownTo: []\ndm_owner: tim\ndm_notes: none\n', 1),
    )
    source_path = '_DM_/Recoverable Notes.md'
    write_note(
        root,
        source_path,
        '# Recoverable\n\n%%^Campaign:none%%\nhuman\nsession notes\n[[Recoverable]] wears a silver badge.\n%%^End%%\n',
    )
    manifest, manifest_sha = prepared_manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decision = decisions['notes'][0]
    chat_summary = 'The private note adds a distinctive silver badge absent from the public article.'
    candidate = 'Recoverable wears a distinctive silver badge.'
    cluster = decision['dmNotesReview']['clusterReviews'][0]
    cluster.update(
        disposition='matching', summary='Confirmed as a direct subject link.',
        recovery='public_candidate', chatSummary=chat_summary, candidate=candidate,
    )
    decision['editorialVerdict'] = 'Sufficient'
    decision['outcome'] = 'clean'
    link = batch.dm_note_wikilink(source_path)
    clean_result = finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert 'Destination: public' in clean_result['handoff']
    assert chat_summary in clean_result['handoff']
    assert candidate in clean_result['handoff']
    assert (f'- {link}') in clean_result['handoff']
    decision['outcome'] = 'open'
    decision['lintReport'] = lint_report('review.current')
    open_result = finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    written = (root / path).read_text(encoding='utf-8')
    assert re.compile((f'^- {re.escape(link)}$'), re.M).search(written)
    assert "Sources: recorded in the note's Lint block." in open_result['handoff']


def test_finalizer_generates_recoverable_secret_handoff(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Secret Recovery.md'
    note = person_note('Secret Recovery').replace(
        '\n%%^Metadata:names:v1%%',
        '\n%%SECRET Code is 1234. %%\n\n%%^Metadata:names:v1%%',
        1,
    )
    write_note(root, path, note)
    manifest, manifest_sha = prepared_manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decision = decisions['notes'][0]
    secret_review = decision['secretReview'][0]
    summary = 'The SECRET block contains a short access code absent from the visible article.'
    candidate = "Record access code 1234 in Secret Recovery's private reference material."
    secret_review.update({'disposition': 'private_candidate', 'summary': summary, 'candidate': candidate})
    decision['editorialVerdict'] = 'Sufficient'
    decision['outcome'] = 'clean'
    result = finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert 'Destination: private' in result['handoff']
    assert summary in result['handoff']
    assert candidate in result['handoff']


def test_finalizer_ignores_links_in_the_old_lint_block_and_supports_identical_secret_blocks(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Old Private Link.md'
    source_path = '_DM_/Old Private Link Notes.md'
    link = batch.dm_note_wikilink(source_path)
    note = person_note('Old Private Link').replace('tags: [person]', 'tags: [person, status/check/lint]', 1)
    note = note.replace('knownTo: []\n', 'knownTo: []\ndm_owner: tim\ndm_notes: none\n', 1)
    repeated_secret = '%%SECRET Repeated secret detail for ordinal testing. %%'
    note = note.replace(
        '\n%%^Metadata:names:v1%%',
        f'\n{repeated_secret}\n\n{repeated_secret}\n\n%%^Metadata:names:v1%%',
        1,
    )
    note += (
        f'\n%%^Lint%%\nRecovered source:\n- {link}\n\n'
        '- [ ] **Suggestion — old.review:** Old task.\n%%^End%%\n'
    )
    write_note(root, path, note)
    write_note(root, source_path, '# Notes\n\n[[Old Private Link]] has a recoverable bronze clasp.\n')
    manifest, manifest_sha = prepared_manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decision = decisions['notes'][0]
    summary = 'The private source adds a bronze clasp absent from the article.'
    candidate = 'Old Private Link wears a bronze clasp.'
    cluster = decision['dmNotesReview']['clusterReviews'][0]
    cluster.update(
        disposition='matching', summary='Confirmed as a direct subject link.',
        recovery='public_candidate', chatSummary=summary, candidate=candidate,
    )
    for review in decision['secretReview']:
        review.update({
            'disposition': 'no_recoverable_material',
            'summary': 'The repeated SECRET block adds no useful recovery candidate.',
        })
    assert [review['ordinal'] for review in decision['secretReview']] == [1, 2]
    decision['editorialVerdict'] = 'Sufficient'
    decision['outcome'] = 'clean'
    result = finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert summary in result['handoff']
    assert candidate in result['handoff']
    assert (f'- {link}') in result['handoff']


def test_finalizer_requires_no_local_evidence_finding_when_every_dm_candidate_is_rejected(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Rejected DM Candidate.md'
    write_note(
        root,
        path,
        person_note('Rejected DM Candidate').replace(
            'knownTo: []\n',
            'knownTo: []\ndm_owner: tim\ndm_notes: color\n',
            1,
        ),
    )
    write_note(root, '_DM_/Rejected DM Candidate Notes.md', '# Notes\n\n[[Rejected DM Candidate]] is a collision.\n')
    manifest, manifest_sha = prepared_manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decision = decisions['notes'][0]
    source_review = dig(decision, 'dmNotesReview', 'clusterReviews', 0)
    source_review['disposition'] = 'not_matching'
    source_review['summary'] = 'Rejected as a subject-name collision.'
    source_review['recovery'] = 'not_applicable'
    decision['editorialVerdict'] = 'Sufficient'
    decision['outcome'] = 'open'
    decision['lintReport'] = lint_report('review.current')
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert 'requires open dm.notes_no_local_evidence' in str(error.value)
    decision['lintReport'] = lint_report('dm.notes_no_local_evidence')
    finalizer(root, manifest, manifest_sha, decisions).finalize()


def test_finalizer_preserves_documented_name_values_but_allows_supported_additions(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'People/Documented.md'
    note = person_note('Documented').replace(
        '- {name: Documented, language: Common, pronunciation: NAYM}',
        '- {name: Documented, language: Common, status: documented}',
        1,
    )
    example = ('```yaml\n%%^Metadata:names:v1%%\n- {name: Example, language: Example}\n%%^End%%\n```\n')
    note = note.replace('%%^Metadata:names:v1%%', (f'{example}\n%%^Metadata:names:v1%%'), 1)
    write_note(root, path, note)
    manifest, manifest_sha, review_dir, _workspace = build_workspace(root, [path])
    candidate = staged_candidate_path(review_dir, path)
    file_write(candidate, candidate.read_text(encoding='utf-8').replace('language: Common', 'language: unknown', 1))
    for decision in workspace_results(review_dir):
        decision['eligibility'] = 'eligible'
        decision['editorialVerdict'] = 'Sufficient'
        decision['outcome'] = 'clean'
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert 'documented name value changed' in str(error.value)
    file_write(
        candidate,
        (root / path).read_text(encoding='utf-8').replace(
            'language: Common, status: documented',
            'language: Common, pronunciation: NAYM, status: documented',
            1,
        ),
    )
    for decision in workspace_results(review_dir):
        decision['eligibility'] = 'eligible'
        decision['editorialVerdict'] = 'Sufficient'
        decision['outcome'] = 'clean'
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    result = finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert result['notes'][0]['outcome'] == 'clean'


def test_underdeveloped_note_can_carry_distinct_coverage_and_invention_findings(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Meta/Two Gaps.md'
    write_note(root, path, meta_note('Two Gaps', version='2.2'))
    manifest, manifest_sha = manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    report = underdeveloped_report('coverage.established_fact_missing').split('### Editorial assessment')[0] + (
        '### Editorial assessment\n'
        '- **Underdeveloped** — The fixture omits one established fact and one separate uninvented dimension.\n\n'
        '### Open findings\n'
        '- [ ] **Warning — coverage.established_fact_missing:** Add the established fixture fact.\n'
        '- [ ] **Suggestion — editorial.note_underdeveloped:** Develop the separate central dimension.\n'
        '%%^End%%'
    )
    decisions['notes'][0].update({
        'editorialVerdict': 'Underdeveloped',
        'editorialAssessment': 'The fixture has distinct established and uninvented central gaps.',
        'outcome': 'open',
        'lintReport': report,
    })
    result = finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert result['notes'][0]['editorialVerdict'] == 'Underdeveloped'
    assert result['notes'][0]['outcome'] == 'open'


def test_workspace_refuses_incomplete_results_and_changed_live_targets_before_any_write(tmp_path):
    root = make_batch_vault(tmp_path)
    paths = []
    for name in ['First', 'Second']:
        path = (f'Meta/{name}.md')
        write_note(root, path, meta_note(name, version='2.2'))
        paths.append(path)
    originals = {path: (root / path).read_text(encoding='utf-8') for path in paths}
    manifest, manifest_sha, review_dir, _workspace = build_workspace(root, paths, max_tokens=1)
    first_result = json.loads(Path(review_dir, 'results', 'shard-001.json').read_text(encoding='utf-8'))
    first_result['notes'][0].update({'eligibility': 'eligible', 'editorialVerdict': 'Sufficient', 'outcome': 'clean'})
    file_write(Path(review_dir, 'results', 'shard-001.json'), pretty_json(first_result))
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    assert 'completed semantic eligibility' in str(error.value)
    for path in paths:
        assert (root / path).read_text(encoding='utf-8') == originals[path]
    for decision in workspace_results(review_dir):
        decision['eligibility'] = 'eligible'
        decision['editorialVerdict'] = 'Sufficient'
        decision['outcome'] = 'clean'
    changed_path = Path(root, paths[-1])
    file_write(
        changed_path,
        changed_path.read_text(encoding='utf-8').replace('# Second', '# Second changed elsewhere', 1),
    )
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)
    assert 'changed after preparation' in str(error.value)
    assert Path(root, paths[0]).read_text(encoding='utf-8') == originals[paths[0]]


def test_workspace_rejects_duplicate_assignments_manifest_mismatches_and_changed_staged_completion_state(tmp_path):
    root = make_batch_vault(tmp_path)
    paths = []
    for name in ['Alpha', 'Beta']:
        path = (f'Meta/{name}.md')
        write_note(root, path, meta_note(name, version='2.2'))
        paths.append(path)
    manifest, manifest_sha, review_dir, workspace = build_workspace(root, paths, max_tokens=1)
    duplicate = json.loads(compact_json(workspace))
    duplicate['shards'][-1]['paths'] = [dig(duplicate, 'shards', 0, 'paths', 0)]
    file_write(Path(review_dir, 'workspace.json'), pretty_json(duplicate))
    with pytest.raises(batch.BatchError) as error:
        load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    assert 'more than once' in str(error.value)
    file_write(Path(review_dir, 'workspace.json'), pretty_json(workspace))
    result_path = Path(review_dir, dig(workspace, 'shards', 0, 'result'))
    result = json.loads(result_path.read_text(encoding='utf-8'))
    result['manifestSha256'] = 'wrong-manifest'
    file_write(result_path, pretty_json(result))
    with pytest.raises(batch.BatchError) as error:
        load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    assert 'does not match' in str(error.value)
    result['manifestSha256'] = manifest_sha
    file_write(result_path, pretty_json(result))
    for decision in workspace_results(review_dir):
        decision['eligibility'] = 'eligible'
        decision['editorialVerdict'] = 'Sufficient'
        decision['outcome'] = 'clean'
    staged_path = staged_candidate_path(review_dir, paths[0])
    file_write(
        staged_path,
        staged_path.read_text(encoding='utf-8').replace('lintVersion: "2.2"', 'lintVersion: "9.9"', 1),
    )
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert 'changed after its review result' in str(error.value)
    workspace = json.loads(Path(review_dir, 'workspace.json').read_text(encoding='utf-8'))
    shard = next((item for item in workspace['shards'] if (paths[0] in item['paths'])), None)
    result_path = Path(review_dir, shard['result'])
    result = json.loads(result_path.read_text(encoding='utf-8'))
    next((decision for decision in result['notes'] if (decision['path'] == paths[0])), None)['candidateSha256'] = batch.file_sha256(staged_path)
    file_write(result_path, pretty_json(result))
    decisions = load_workspace_decisions(root, manifest, manifest_sha, review_dir)
    with pytest.raises(batch.BatchError) as error:
        finalizer(root, manifest, manifest_sha, decisions).finalize()
    assert 'Staged lint completion state changed' in str(error.value)


def test_cli_json_outputs_are_private(tmp_path):
    root = make_batch_vault(tmp_path)
    path = 'Meta/Private Output.md'
    write_note(root, path, person_note('Private Output'))
    output = (root / 'manifest.json')
    file_write(output, 'old\n')
    Path(output).chmod(0o644)
    result = cli(['prepare', '--root', root, '--output', output, path]).run()
    assert result == 0
    assert stat.S_IMODE(output.stat().st_mode) == 0o600


def test_freshness_scanner_reuses_git_evidence_for_notes_with_one_baseline(tmp_path):
    root = make_batch_vault(tmp_path)
    for name in ("Alpha Person", "Beta Person"):
        write_note(root, f"People/{name}.md", person_note(name))
    source = "Campaigns/Shared Update.md"
    write_note(root, source, "# Shared Update\n\n[[Alpha Person]] and [[Beta Person]] changed.\n")
    responses = {
        ("diff", "--name-only", "-z", "baseline", "--"): f"{source}\0",
        ("ls-files", "--others", "--exclude-standard", "-z", "--"): "",
        ("diff", "--unified=0", "baseline", "--", source): "+[[Alpha Person]] and [[Beta Person]] changed.\n",
        ("diff", "--numstat", "baseline", "--", source): f"1\t0\t{source}\n",
        ("log", "-1", "--format=%H%x09%cI%x09%s", "--", source): "abc123\t2026-08-19T12:00:00-04:00\tUpdate\n",
    }

    class RecordedScanner(lint.FreshnessScanner):
        def __init__(self, **arguments):
            self.calls = []
            super().__init__(**arguments)

        def git(self, *arguments):
            self.calls.append(arguments)
            return responses[arguments]

    scanner = RecordedScanner(root=root, index=lint.NoteIndex(root), baseline_ref="baseline")
    for name in ("Alpha Person", "Beta Person"):
        scanner.scan({"note": {"path": f"People/{name}.md"}})
    assert sum(call[:3] == ("diff", "--name-only", "-z") for call in scanner.calls) == 1
    assert sum(call[:2] == ("diff", "--unified=0") for call in scanner.calls) == 1
    assert sum(call[:2] == ("diff", "--numstat") for call in scanner.calls) == 1
    assert sum(call[0] == "log" for call in scanner.calls) == 1


def test_preparer_keeps_selected_note_evidence_and_hash_from_before_a_concurrent_edit(tmp_path, monkeypatch):
    root = make_batch_vault(tmp_path)
    path = "People/Scholar.md"
    original = person_note("Alpha Person", linted=True)
    changed = person_note("A Different Person").replace("language: Common", "language: Northros")
    write_note(root, path, original)
    git(root, "init", "-q")
    git(root, "add", ".")
    git(
        root, "-c", "user.name=Lint Test", "-c", "user.email=lint-test@example.invalid", "commit", "-qm", "base",
        env={"GIT_AUTHOR_DATE": COMPLETED_AT, "GIT_COMMITTER_DATE": COMPLETED_AT},
    )
    source = "Campaigns/New Evidence.md"
    source_path = write_note(root, source, "Alpha Person gained a title.\n")
    modified_at = datetime.fromisoformat(COMPLETED_AT).timestamp()
    os.utime(source_path, (modified_at, modified_at))
    preparer = batch.Preparer(root=root)
    eligibility = batch.ensure_objectively_lintable_note

    def edit_after_check(note):
        eligibility(note)
        if note.path == path:
            write_note(root, path, changed)

    with monkeypatch.context() as patch:
        patch.setattr(batch, "ensure_objectively_lintable_note", edit_after_check)
        manifest = preparer.prepare([path])
    record = manifest["notes"][0]
    assert [entry["language"] for entry in record["languageGuidance"]["entries"]] == ["Common"]
    assert [entry["path"] for entry in record["freshness"]["candidates"]] == [source]
    assert record["deterministic"]["note"]["name"] == "Alpha Person"
    assert record["file"]["bytes"] == len(original.encode("utf-8"))
    assert record["file"]["sha256"] == batch.sha256(original)
    review_dir = tmp_path / "review"
    review_dir.mkdir()
    with pytest.raises(batch.BatchError, match="Live note changed after preparation"):
        batch.WorkspaceBuilder(
            root=root, manifest=manifest, manifest_sha256=batch.sha256(compact_json(manifest)), output_dir=review_dir,
        ).build()
    assert not list(review_dir.iterdir())


def test_cli_discovers_current_and_stale_linted_notes(tmp_path):
    root = make_batch_vault(tmp_path)
    write_note(root, "Meta/Current.md", meta_note("Current", version=lint.VERSION))
    write_note(root, "Meta/Stale.md", meta_note("Stale", version="2.2"))
    for path in ("Worldbuilding/Linted.md", "Campaigns/_generated/Linted.md", "Campaigns/.chatgpt/Linted.md"):
        write_note(root, path, meta_note("Excluded", version="2.2"))
    all_linted = batch.CLI.discover_notes(root, SimpleNamespace(stale=False))
    stale = batch.CLI.discover_notes(root, SimpleNamespace(stale=True))
    assert [note.path for note in all_linted] == ["Meta/Current.md", "Meta/Stale.md"]
    assert [note.path for note in stale] == ["Meta/Stale.md"]


def test_finalizer_rolls_back_a_post_write_checksum_mismatch(tmp_path):
    root = make_batch_vault(tmp_path)
    path = "Meta/Clean.md"
    original = meta_note("Clean", version="2.2")
    target = write_note(root, path, original)
    manifest, manifest_sha = manifest_for(root, [path])
    decisions = staged_decisions(root, manifest, manifest_sha)
    decisions["notes"][0].update(editorialVerdict="Sufficient", outcome="clean", selfReview=completed_self_review())

    class CorruptingFinalizer(batch.Finalizer):
        def _stage_candidate(self, candidate):
            entry = super()._stage_candidate(candidate)
            with entry["new_file"].open("ab") as stream:
                stream.write(b"\ncorrupted after staging\n")
            return entry

    with pytest.raises(batch.BatchError, match="Written file checksum mismatch"):
        CorruptingFinalizer(
            root=root, manifest=manifest, manifest_sha256=manifest_sha, decisions=decisions, completed_at=COMPLETED_AT,
        ).finalize(write=True)
    assert target.read_text(encoding="utf-8") == original


@pytest.mark.parametrize("failure", ["restore", "concurrent_edit"])
def test_incomplete_rollback_retains_original_and_restores_other_notes(tmp_path, monkeypatch, failure):
    root = make_batch_vault(tmp_path)
    paths = ["Meta/First.md", "Meta/Second.md", "Meta/Third.md"]
    originals = {}
    for path in paths:
        originals[path] = meta_note(Path(path).stem, version="2.2")
        write_note(root, path, originals[path])
    manifest, manifest_sha = manifest_for(root, paths)
    decisions = staged_decisions(root, manifest, manifest_sha)
    for decision in decisions["notes"]:
        decision.update(editorialVerdict="Sufficient", outcome="clean")
    replace = os.replace

    def fail_third_write(source, target):
        if target == root / paths[2]:
            if failure == "concurrent_edit":
                (root / paths[1]).write_text("Concurrent edit\n", encoding="utf-8")
            raise OSError("third replacement failed")
        if failure == "restore" and target == root / paths[1] and source.name.startswith(".taelgar-lint-old-"):
            raise OSError("second restore failed")
        replace(source, target)

    monkeypatch.setattr(os, "replace", fail_third_write)
    with pytest.raises(batch.BatchError, match="Incomplete rollback") as caught:
        finalizer(root, manifest, manifest_sha, decisions).finalize(write=True)

    backup, = (root / "Meta").glob(".taelgar-lint-old-*")
    assert str(backup) in str(caught.value)
    assert backup.read_text() == originals[paths[1]]
    assert (root / paths[0]).read_text() == originals[paths[0]]
    assert (root / paths[2]).read_text() == originals[paths[2]]
    if failure == "concurrent_edit":
        assert (root / paths[1]).read_text() == "Concurrent edit\n"
    assert not list((root / "Meta").glob(".taelgar-lint-new-*"))


def test_workspace_balances_token_bounded_shards_with_singleton_oversize_notes(tmp_path):
    root = make_batch_vault(tmp_path)
    paths = [f"Meta/Fixture {index:02}.md" for index in range(23)]
    for path in paths:
        write_note(root, path, meta_note(Path(path).stem, version="2.2"))
    manifest, manifest_sha = manifest_for(root, paths)
    with pytest.raises(batch.BatchError, match="outside the vault"):
        batch.WorkspaceBuilder(
            root=root, manifest=manifest, manifest_sha256=manifest_sha, output_dir=root / ".lint-review",
        )
    review_dir = tmp_path / "review"
    workspace = batch.WorkspaceBuilder(
        root=root, manifest=manifest, manifest_sha256=manifest_sha, output_dir=review_dir, max_tokens=4_000,
    ).build()
    shards = workspace["shards"]
    assert len(shards) > 1
    estimates = [shard["estimatedInputTokens"] for shard in shards]
    assert max(estimates) <= 4_000
    assert max(estimates) - min(estimates) < 2_000
    assert sorted(path for shard in shards for path in shard["paths"]) == sorted(paths)
    for path in paths:
        assert staged_candidate_path(review_dir, path).read_bytes() == (root / path).read_bytes()
    tiny = batch.WorkspaceBuilder(
        root=root, manifest=manifest, manifest_sha256=manifest_sha, output_dir=tmp_path / "tiny-review", max_tokens=1,
    ).build()
    assert [shard["noteCount"] for shard in tiny["shards"]] == [1] * len(paths)
    assert all(shard["estimatedInputTokens"] > 1 for shard in tiny["shards"])
