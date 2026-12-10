"""Behavioral tests: no live bundles or external services are mutated."""
import sys
sys.dont_write_bytecode = True
import argparse
import copy
import json
import re
import shutil
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import transcript_core as core
import transcript_pipeline as pipeline
import transcript_finalize as finalization
import yaml


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.parent = Path(self.temp.name).resolve()
        vault = self.parent / 'vault'
        campaign_root = vault / '_sessions' / 'example'
        self.root = campaign_root / 'session-001'
        self.root.mkdir(parents=True)
        (vault / '_tools/Config').mkdir(parents=True, exist_ok=True)
        (vault / '_tools/Config/campaign-registry.json').write_text('{"example":"Example.md"}')
        (vault / 'Example.md').write_text(
            '---\nname: Example\nsessionBundleDirectory: _sessions/example\n---\n')
        self.original = self.parent / 'raw.vtt'
        self.original.write_text('WEBVTT\n\n00:00:00.000 --> 00:00:03.000\nDM: Well, well, it got denser.\n\n00:00:03.000 --> 00:00:06.000\nPlayer: Anyways, I—I mean, are we going?\n')
        self.metadata = self.root / 'metadata.json'
        self.metadata.write_text(json.dumps({'campaign': 'Example', 'sessionNumber': 1, 'participants': [{'gameRole': 'DM'}, {'gameRole': 'Player'}]}))

    def tearDown(self):
        self.temp.cleanup()

    def prepare_fixture(self):
        """Supply an upstream prepared bundle; never use processing to create it.

        The captions here are deliberately simple test data, not a raw-input
        adapter. Real preparation integration is covered separately below.
        """
        manifest = self.root/'cleaned/session-001-session.yaml'
        if manifest.exists():
            return
        (self.root/'sources').mkdir(exist_ok=True)
        manifest.parent.mkdir(exist_ok=True)
        archived = self.root/'sources/raw.vtt'
        archived.write_bytes(self.original.read_bytes())
        entries = re.findall(r'^([^\n]+) --> ([^\n]+)\n([^:\n]+): ([^\n]+)$', self.original.read_text(), re.M)
        assert entries, 'Fixture needs simple timed captions'
        prepared = self.root/'cleaned/session-001-source-prepared.md'
        prepared.write_text(''.join(f'[u{i:04d} | {start}-{end} | {speaker}] {text}\n'
                                    for i, (start, end, speaker, text) in enumerate(entries, 1)))
        data = json.loads(self.metadata.read_text())
        data.update(sourceType='transcript', sourceInputPath=str(archived), preparedSourcePath=str(prepared))
        manifest.write_text(yaml.safe_dump(data, sort_keys=False))

    def init(self, **kwargs):
        self.prepare_fixture()
        args = argparse.Namespace(source=None, prepared=None, cleaned=None, chunk_words=1800)
        for k, v in kwargs.items(): setattr(args, k, v)
        with core.lock(self.root):
            return pipeline.initialize(self.root, args)

    def work(self, stage, chunk=None):
        with core.lock(self.root):
            path = pipeline.make_work(self.root, stage, chunk)['job']
        return core.read_json(path)

    def response(self, job, **kwargs):
        value = {'schemaVersion': 1, 'stage': job['stage'], 'chunkId': job['chunk']['id'], 'sourceSha256': job['sourceSha256'], **kwargs}
        p = self.root / job['responsePath']
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(value))
        with core.lock(self.root):
            return pipeline.submit(self.root, job['responsePath'])

    def review_issue(self, uid='u0001', **kwargs):
        return dict(uid=uid, target=dict(start=19, end=25, before='denser'), replacement='darker', kind='place', importance='material',
                    reason='A potentially misrecognized place description.',
                    recommendation='Consider darker as the candidate reading.',
                    question='Use darker, correct the wording, or leave unresolved?', **kwargs)

    def clean(self, **kwargs):
        return self.response(self.work('clean'), checks=sorted(core.CHECKS), edits=[], issues=[], mentions=[], **kwargs)

    def complete(self):
        self.clean()
        job = self.work('polish')
        self.response(job, turns=job['draftTurns'])
        self.response(self.work('quality'), verdict='pass', findings=[], checks=['wording','punctuation','speaker_turns','uncertainty','boundary_continuity'], note='Both turns retain repeated words, the false start, and the original question.')
        with core.lock(self.root): return pipeline.export(self.root)

    def finalize(self):
        with core.lock(self.root): return pipeline.finalize(self.root)

    def test_finalization_keeps_four_transcripts_and_metadata_only(self):
        self.init(); result = self.complete(); a = result['artifacts']
        self.metadata.unlink()  # Caller-supplied input is outside helper ownership.
        manifest = self.root / a['sessionMetadata']
        original_metadata = manifest.read_bytes() + b'# preserve this note\nextraField: untouched\n...\n'
        manifest.write_bytes(original_metadata)
        unrelated = self.root / 'cleaned/session-recap.md'
        unrelated.write_text('Unrelated recap.')
        retained = {a[k]: (self.root/a[k]).read_bytes() for k in finalization.RETAINED}
        result = self.finalize()
        self.assertTrue(result['finalized']); self.assertEqual(result['status'], 'complete')
        self.assertEqual({p.relative_to(self.root).as_posix() for p in self.root.rglob('*') if p.is_file()},
                         set(retained) | {a['sessionMetadata'], 'cleaned/session-recap.md'})
        for path, data in retained.items(): self.assertEqual((self.root/path).read_bytes(), data)
        self.assertEqual(unrelated.read_text(), 'Unrelated recap.')
        new_metadata = yaml.safe_load(manifest.read_bytes())
        del new_metadata[finalization.KEY]
        self.assertEqual(new_metadata, yaml.safe_load(original_metadata))
        self.assertIn(b'# preserve this note\nextraField: untouched', manifest.read_bytes())
        before = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(self.finalize(), result)
        self.assertEqual(self.init(), result)
        self.assertEqual(pipeline.status(self.root), result)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()})

    def test_finalization_refuses_unfinished_work_stale_exports_and_manual_edits(self):
        self.init()
        with self.assertRaisesRegex(core.PipelineError, 'before finalization'): self.finalize()
        result = self.complete(); state, units = pipeline.load(self.root)
        units[0]['text'] += ' Yes.'
        source = self.root / state['artifacts']['cleaned']; old_source = source.read_bytes()
        source.write_text(core.render_units(units))
        with self.assertRaises(core.PipelineError): self.finalize()
        source.write_bytes(old_source)
        edited = self.root / result['artifacts']['polishedMarkdown']; edited.write_text('Human revision')
        with self.assertRaises(core.PipelineError): self.finalize()
        self.assertEqual(edited.read_text(), 'Human revision')
        self.assertTrue((self.root/core.STATE).is_file())
        self.assertFalse((self.root/finalization.PLAN).exists())

    def test_finalize_resumes_after_work_removal_without_releasing_lock(self):
        self.init(); result = self.complete(); a = result['artifacts']
        atomic = finalization.atomic
        def interrupt(root, relative, data):
            if relative == a['sessionMetadata']:
                self.assertFalse((self.root/core.WORK).exists())
                with self.assertRaises(core.PipelineError):
                    with core.lock(self.root): pass
                raise OSError('simulated interruption after retiring work')
            return atomic(root, relative, data)
        with patch.object(finalization, 'atomic', side_effect=interrupt):
            with self.assertRaises(OSError): self.finalize()
        self.assertEqual(pipeline.status(self.root)['status'], 'needs_finalization')
        self.assertTrue(self.finalize()['finalized'])
        self.assertFalse((self.root/finalization.PLAN).exists())

    def test_interrupted_finalization_refuses_a_later_source_change(self):
        self.init(); result = self.complete()
        with patch.object(finalization, 'finish', side_effect=OSError('interrupted before retirement')):
            with self.assertRaises(OSError): self.finalize()
        source = self.root/result['artifacts']['cleaned']
        source.write_text(source.read_text() + '\nHuman edit\n')
        with self.assertRaisesRegex(core.PipelineError, 'Permanent transcript changed'): self.finalize()
        self.assertTrue((self.root/core.STATE).is_file())
        self.assertIn('Human edit', source.read_text())

    def test_finalization_rejects_symlinks_and_protected_paths_in_work(self):
        self.init(); self.complete()
        linked = self.root/core.WORK/'external'; linked.symlink_to(self.original)
        original = self.original.read_bytes()
        with self.assertRaisesRegex(core.PipelineError, 'symlink|escapes'): self.finalize()
        self.assertEqual(self.original.read_bytes(), original)
        linked.unlink()
        state, units = pipeline.load(self.root)
        path = core.WORK + '/prepared.md'
        (self.root/path).write_bytes((self.root/state['artifacts']['prepared']).read_bytes())
        state['artifacts']['prepared'] = path
        (self.root/core.STATE).write_bytes(core.encoded(state))
        with self.assertRaisesRegex(core.PipelineError, 'permanent reference'): self.finalize()
        self.assertTrue((self.root/path).is_file())

    def test_finalized_status_detects_later_source_changes_without_recreating_work(self):
        self.init(); self.complete(); result = self.finalize()
        source = self.root/result['artifacts']['prepared']; source.write_text('Changed baseline')
        result = pipeline.status(self.root)
        self.assertEqual(result['status'], 'changed_after_finalization')
        self.assertFalse(result['outputsCurrent'])
        self.assertFalse((self.root/core.WORK).exists())
        self.assertEqual(self.init()['status'], 'changed_after_finalization')

    def test_prepared_bundle_end_to_end_and_idempotent_resume(self):
        raw = self.original.read_bytes()
        self.init()
        excerpt = self.root / 'cleaned/beat-transcripts/old-transcript.md'
        excerpt.parent.mkdir()
        excerpt.write_bytes(b'Old excerpt with non-UTF-8 text: \xff')
        result = self.complete()
        self.assertEqual(result['status'], 'complete')
        self.assertTrue(result['outputsCurrent'])
        state = (self.root / core.STATE).read_bytes()
        self.init()
        self.assertEqual(state, (self.root / core.STATE).read_bytes())
        self.assertEqual(excerpt.read_bytes(), b'Old excerpt with non-UTF-8 text: \xff')
        self.assertEqual(raw, self.original.read_bytes())
        payload = core.read_json(self.root / result['artifacts']['polishedJson'])
        self.assertEqual(payload['turns'][0]['text'], 'Well, well, it got denser.')
        self.assertTrue((self.root / result['artifacts']['polishedHtml']).exists())

    def test_completed_review_and_html_are_disposable_but_references_are_required(self):
        self.init();result=self.complete();a=result['artifacts']
        (self.root/a['review']).unlink();(self.root/a['polishedHtml']).unlink()
        self.assertEqual(pipeline.status(self.root)['status'],'complete')
        self.assertTrue(pipeline.status(self.root)['outputsCurrent'])
        # Re-export can restore these views from retained state without new editorial work.
        with core.lock(self.root):pipeline.export(self.root)
        self.assertTrue((self.root/a['review']).is_file())
        (self.root/a['polishedJson']).unlink()
        self.assertFalse(pipeline.status(self.root)['outputsCurrent'])

    def test_pending_review_sheet_is_not_disposable(self):
        self.init();job=self.work('clean');u=job['source'][0]
        issue=self.review_issue(u['uid'])
        self.response(job,checks=sorted(core.CHECKS),edits=[],issues=[issue],mentions=[])
        job=self.work('polish');self.response(job,turns=job['draftTurns'])
        self.response(self.work('quality'),verdict='pass',findings=[],checks=['wording','punctuation','speaker_turns','uncertainty','boundary_continuity'],note='Words and turns are intact.')
        with core.lock(self.root):result=pipeline.export(self.root)
        (self.root/result['artifacts']['review']).unlink()
        result=pipeline.status(self.root)
        self.assertFalse(result['outputsCurrent']);self.assertEqual(result['pendingMaterialIssues'],1)

    def test_drafts_cannot_count_as_complete(self):
        self.init()
        s = pipeline.status(self.root)
        self.assertEqual(s['pending']['clean'], ['chunk-001'])
        with self.assertRaises(core.PipelineError): self.work('polish')
        with self.assertRaises(core.PipelineError): pipeline.export(self.root)

    def test_smoothing_and_removed_repetition_are_rejected(self):
        self.init(); self.clean(); job = self.work('polish')
        for text in ['Well, it got denser.', 'Well, well, it grew denser.', 'Well, well, it got denser and darker.']:
            turns = copy.deepcopy(job['draftTurns']); turns[0]['text'] = text
            with self.assertRaisesRegex(core.PipelineError, 'changed words'): self.response(job, turns=turns)
        turns = copy.deepcopy(job['draftTurns']); turns[1]['text'] = 'Anyway, I mean, are we going?'
        with self.assertRaises(core.PipelineError): self.response(job, turns=turns)

    def test_punctuation_case_and_curly_quotes_are_allowed(self):
        units = core.parse_units("[u0001 | 0-1 | DM] we're going anyways\n")
        turns = core.draft_turns(units, []); turns[0]['text'] = 'We’re going, anyways.'
        core.validate_turns(turns, units, [])

    def test_markers_annotations_numbers_and_symbols_survive(self):
        units = core.parse_units('[u0001 | 0-1 | DM] {{Zara}} [laughs] [[Tollen]] + 1,000\n')
        for replacement in ['Zara [laughs] [[Tollen]] + 1,000', '{{Zara}} laughs [[Tollen]] + 1,000', '{{Zara}} [laughs] [[Tollen]] 1,000', '{{Zara}} [laughs] [[Tollen]] + 1.000']:
            turns = core.draft_turns(units, []); turns[0]['text'] = replacement
            with self.assertRaises(core.PipelineError): core.validate_turns(turns, units, [])

    def test_no_missing_duplicate_reordered_source(self):
        self.init(); self.clean(); job = self.work('polish')
        for turns in [job['draftTurns'][:1], job['draftTurns']*2, list(reversed(job['draftTurns']))]:
            with self.assertRaises(core.PipelineError): self.response(job, turns=turns)

    def test_speaker_correction_and_within_uid_split(self):
        self.init(); job = self.work('clean'); u = job['source'][0]
        split = u['text'].index('it')
        attribution = {'uid': u['uid'], 'start': split, 'end': len(u['text']), 'speaker': 'Player', 'reason': 'Explicit correction supplied by the test user', 'evidence': ['human correction']}
        self.response(job, checks=sorted(core.CHECKS), edits=[], issues=[], mentions=[], attributions=[attribution])
        job = self.work('polish')
        self.assertEqual([t['speaker'] for t in job['draftTurns']], ['DM','Player','Player'])
        self.response(job, turns=job['draftTurns'])
        source = (self.root / pipeline.status(self.root)['artifacts']['cleaned']).read_text()
        self.assertIn('| DM]', source)
        with self.assertRaises(core.PipelineError):
            bad = copy.deepcopy(job['draftTurns']); bad[0]['speaker'] = 'Player'; core.validate_turns(bad, job['source'], job['attributions'])
        self.response(self.work('quality'), verdict='pass', findings=[], checks=['wording','punctuation','speaker_turns','uncertainty','boundary_continuity'], note='The recorded speaker correction is retained in the split turn.')
        with core.lock(self.root): exported = pipeline.export(self.root)
        polished = (self.root/exported['artifacts']['polishedMarkdown']).read_bytes()
        result = self.finalize()
        metadata = yaml.safe_load((self.root/result['artifacts']['sessionMetadata']).read_text())
        self.assertNotIn('speakerCorrections', metadata[finalization.KEY])
        self.assertEqual((self.root/result['artifacts']['polishedMarkdown']).read_bytes(), polished)
        self.assertIn(f'%% u0001:{split}-{len(u["text"])} %%\nPlayer:', polished.decode())
        self.assertEqual((self.root/result['artifacts']['cleaned']).read_text(), source)

    def test_unassessed_markers_block_and_material_acceptance_persists(self):
        self.init(); job=self.work('clean');u=job['source'][0]
        edit={'uid':u['uid'],'before':u['text'],'after':'Well, well, it got {{denser}}.','kind':'uncertainty','reason':'Meaning uncertain','evidence':[u['uid']]}
        with self.assertRaisesRegex(core.PipelineError,'Unassessed'):
            self.response(job,checks=sorted(core.CHECKS),edits=[edit],issues=[],mentions=[])
        issue=self.review_issue(u['uid'])
        issue['target']=dict(start=19,end=29,before='{{denser}}')
        self.response(job,checks=sorted(core.CHECKS),edits=[edit],issues=[issue],mentions=[])
        job=self.work('polish');self.response(job,turns=job['draftTurns'])
        self.response(self.work('quality'), verdict='pass',findings=[],checks=['wording','punctuation','speaker_turns','uncertainty','boundary_continuity'],note='Uncertainty is explicitly retained.')
        with core.lock(self.root): result=pipeline.export(self.root)
        self.assertEqual(result['status'],'needs_manual_review')
        with self.assertRaises(core.PipelineError): self.finalize()
        state,units=pipeline.load(self.root);issue_id=pipeline.all_issues(state,units)[0]['id']
        with core.lock(self.root): pipeline.accept(self.root,issue_id,'User explicitly accepted this uncertainty');result=pipeline.export(self.root)
        self.assertEqual(result['status'],'complete_with_uncertainty')
        self.assertEqual(pipeline.all_issues(*pipeline.load(self.root))[0]['disposition'],'accepted')
        finalized = self.finalize()
        self.assertEqual(finalized['status'], 'complete_with_uncertainty')
        self.assertIn('{{denser}}', (self.root/finalized['artifacts']['cleaned']).read_text())
        self.assertIn('{{denser}}', (self.root/finalized['artifacts']['polishedMarkdown']).read_text())

    def test_stale_response_and_output_detection(self):
        self.init();job=self.work('clean')
        state,units=pipeline.load(self.root);units[0]['text'] += ' Oh.'
        (self.root / state['artifacts']['cleaned']).write_bytes(core.render_units(units).encode('utf-8'))
        with self.assertRaisesRegex(core.PipelineError,'Stale'): self.response(job,checks=sorted(core.CHECKS),edits=[],issues=[],mentions=[])
        self.complete()
        state,units=pipeline.load(self.root)
        (self.root / state['artifacts']['polishedMarkdown']).write_text('human edit')
        self.assertFalse(pipeline.status(self.root)['outputsCurrent'])
        with self.assertRaisesRegex(core.PipelineError,'manual changes'): pipeline.export(self.root)
        self.assertEqual((self.root / state['artifacts']['polishedMarkdown']).read_text(),'human edit')

    def test_writes_cannot_escape_bundle(self):
        self.init()
        for path in ['../outside.txt', str(self.parent / 'absolute.txt')]:
            with self.assertRaises(core.PipelineError): core.commit(self.root,{path:b'bad'},'escape test')
        (self.root / 'linked').symlink_to(self.parent, target_is_directory=True)
        with self.assertRaises(core.PipelineError): core.commit(self.root,{'linked/escape.txt':b'bad'},'escape test')
        self.assertFalse((self.parent / 'outside.txt').exists())

    def test_interrupted_transaction_recovers_without_losing_work(self):
        self.init()
        atomic=core.atomic
        def fail(root,path,data):
            if path.endswith('second.json'): raise OSError('simulated interruption')
            return atomic(root,path,data)
        with core.lock(self.root):
            with patch.object(core,'atomic',side_effect=fail):
                with self.assertRaises(OSError):core.commit(self.root,{'cleaned/first.json':b'first','cleaned/second.json':b'second'},'test recovery')
            self.assertEqual((self.root/'cleaned/first.json').read_bytes(),b'first')
            self.assertEqual(len(core.recover(self.root)),1)
        self.assertEqual((self.root/'cleaned/second.json').read_bytes(),b'second')

    def test_recovery_refuses_conflicting_edits(self):
        self.init();atomic=core.atomic
        def fail(root,path,data):
            if path.endswith('second.json'):raise OSError('stop')
            return atomic(root,path,data)
        with core.lock(self.root):
            with patch.object(core,'atomic',side_effect=fail):
                with self.assertRaises(OSError):core.commit(self.root,{'cleaned/first.json':b'first','cleaned/second.json':b'second'},'test')
            (self.root/'cleaned/first.json').write_text('human changed')
            with self.assertRaises(core.PipelineError):core.recover(self.root)

    def test_old_absolute_paths_are_rebased_inside_copy(self):
        self.init();state,_=pipeline.load(self.root)
        p=pipeline.local_reference(self.root,'/some/other/live/session/sources/raw.vtt','sources')
        self.assertEqual(p,self.root/state['artifacts']['original'])
        for reference in (r'C:\some\other\session\sources\raw.vtt', r'\\server\share\session\sources\raw.vtt'):
            self.assertEqual(pipeline.local_reference(self.root,reference,'sources'),p)

    def test_independent_bundles_have_independent_locks(self):
        self.init();other=self.parent/'session-002';other.mkdir()
        with core.lock(self.root):
            with core.lock(other): pass
            with self.assertRaises(core.PipelineError):
                with core.lock(self.root): pass


    def test_acceptance_expires_when_relevant_context_changes(self):
        self.init(); job=self.work('clean'); u=job['source'][0]
        issue=self.review_issue(u['uid'])
        self.response(job,checks=sorted(core.CHECKS),edits=[],issues=[issue],mentions=[])
        state,units=pipeline.load(self.root); issue_id=pipeline.all_issues(state,units)[0]['id']
        with core.lock(self.root): pipeline.accept(self.root,issue_id,'Actual test user decision')
        job=self.work('clean','chunk-001');v=job['source'][1]
        edit=dict(uid=v['uid'],before=v['text'],after=v['text']+' No.',kind='asr',reason='User supplied the missing answer',evidence=['test user correction'])
        self.response(job,checks=sorted(core.CHECKS),edits=[edit],issues=[issue],mentions=[])
        current=pipeline.all_issues(*pipeline.load(self.root))[0]
        self.assertNotEqual(issue_id,current['id']); self.assertEqual(current['disposition'],'pending')

    def test_changing_neighbor_polish_invalidates_quality(self):
        self.init(chunk_words=1)
        while pipeline.status(self.root)['pending']['clean']:
            self.clean()
        for chunk in ['chunk-001','chunk-002']:
            job=self.work('polish',chunk);self.response(job,turns=job['draftTurns'])
        q=self.work('quality','chunk-001')
        self.response(q,verdict='pass',findings=[],checks=['wording','punctuation','speaker_turns','uncertainty','boundary_continuity'],note='Both turns and the boundary are intact.')
        job=self.work('polish','chunk-002');turns=job['draftTurns'];turns[0]['text']=turns[0]['text'].replace('—','...')
        self.response(job,turns=turns)
        self.assertIn('chunk-001',pipeline.status(self.root)['pending']['quality'])

    def test_chunk_join_preserves_continuation_and_all_source_spans(self):
        self.original.write_text('WEBVTT\n\n0 --> 1\nDM: He says,\n\n1 --> 2\nDM: maybe.\n')
        self.init(chunk_words=1)
        state,units=pipeline.load(self.root)
        # Explicitly exercise an older chunk boundary in the middle of a sentence.
        state['chunks']=[dict(id='chunk-001',startUid='u0001',endUid='u0001'),dict(id='chunk-002',startUid='u0002',endUid='u0002')]
        (self.root/core.STATE).write_bytes(core.encoded(state))
        while pipeline.status(self.root)['pending']['clean']:self.clean()
        for chunk in state['chunks']:
            job=self.work('polish',chunk['id']);turns=job['draftTurns']
            if chunk['id']=='chunk-002':turns[0]['joinPrevious']=True
            self.response(job,turns=turns)
        with core.lock(self.root):result=pipeline.export(self.root)
        data=core.read_json(self.root/result['artifacts']['polishedJson'])
        self.assertEqual(len(data['turns']),1);self.assertEqual(data['turns'][0]['text'],'He says, maybe.')
        self.assertEqual(len(data['turns'][0]['sources']),2)

    def test_recovery_checks_unmodified_inputs(self):
        self.init();atomic=core.atomic
        def stop(root,path,data):
            if path.endswith('second.json'):raise OSError('simulated interruption')
            return atomic(root,path,data)
        source='cleaned/source-dependency.txt';(self.root/source).write_text('reviewed input')
        with core.lock(self.root):
            with patch.object(core,'atomic',side_effect=stop):
                with self.assertRaises(OSError):core.commit(self.root,{'cleaned/first.json':b'1','cleaned/second.json':b'2'},'dependent operation',{source:core.sha('reviewed input')})
            (self.root/source).write_text('changed after crash')
            with self.assertRaisesRegex(core.PipelineError,'input changed'):core.recover(self.root)
        self.assertFalse((self.root/'cleaned/second.json').exists())

    def test_unprepared_and_partial_bundles_are_rejected_without_writes(self):
        args = argparse.Namespace(source=None, prepared=None, cleaned=None, chunk_words=1800)
        def snapshot():
            return {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        before = snapshot()
        with self.assertRaisesRegex(core.PipelineError, 'prepare-session-source'):
            pipeline.initialize(self.root, args)
        self.assertEqual(snapshot(), before)
        self.prepare_fixture()
        prepared = self.root/'cleaned/session-001-source-prepared.md'
        prepared.unlink()
        before = snapshot()
        with self.assertRaisesRegex(core.PipelineError, 'Missing prepared UID'):
            pipeline.initialize(self.root, args)
        self.assertEqual(snapshot(), before)
        self.assertFalse((self.root/core.WORK).exists())

    def test_initialization_preserves_prepared_bytes_metadata_and_original(self):
        self.prepare_fixture()
        prepared = self.root/'cleaned/session-001-source-prepared.md'
        prepared.write_bytes(b'\xef\xbb\xbf' + prepared.read_bytes().replace(b'\n', b'\r\n'))
        inputs = [prepared, self.root/'sources/raw.vtt', self.root/'cleaned/session-001-session.yaml']
        before = {p: p.read_bytes() for p in inputs}
        self.init()
        self.assertEqual(before, {p: p.read_bytes() for p in inputs})
        self.assertTrue(pipeline.status(self.root)['pending']['clean'])

    def test_processing_refuses_unregistered_bundle_before_writes(self):
        import subprocess
        self.prepare_fixture()
        unregistered = self.parent / 'session-001'
        shutil.copytree(self.root, unregistered)
        before = {p: p.read_bytes() for p in unregistered.rglob('*') if p.is_file()}
        args = argparse.Namespace(source=None, prepared=None, cleaned=None, chunk_words=1800)
        with self.assertRaisesRegex(core.PipelineError, 'registered numbered session bundle'):
            pipeline.initialize(unregistered, args)
        result = subprocess.run(
            [sys.executable, '-B', pipeline.__file__, 'init', '--bundle', str(unregistered)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn('registered numbered session bundle', result.stderr)
        self.assertEqual(before, {p: p.read_bytes() for p in unregistered.rglob('*') if p.is_file()})

    def test_completion_uses_only_the_unique_session_manifest(self):
        (self.root / 'legacy.yml').write_text('transcriptProcessing:\n  version: 1\n')
        self.assertIsNone(finalization.completion(self.root))
        self.prepare_fixture()
        self.assertIsNone(finalization.completion(self.root))
        (self.root / 'cleaned/extra-session.yaml').write_text('sourceType: transcript\n')
        with self.assertRaisesRegex(ValueError, 'Multiple session manifests'):
            finalization.completion(self.root)

    def test_external_original_cannot_be_imported_by_initialization(self):
        self.prepare_fixture()
        archived = self.root/'sources/raw.vtt'
        archived.unlink()
        before = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        with self.assertRaises(core.PipelineError):
            self.init(source=str(self.original))
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()})
        self.assertFalse(archived.exists())

    def test_cli_refuses_missing_bundle_and_removed_manifest_options(self):
        import subprocess
        helper = str(Path(pipeline.__file__))
        missing = self.parent/'not-created'
        result = subprocess.run([sys.executable, '-B', helper, 'init', '--bundle', str(missing)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('prepare-session-source', result.stderr)
        self.assertFalse(missing.exists())
        for option in ('--metadata', '--manifest'):
            with self.subTest(option=option):
                result = subprocess.run([sys.executable, '-B', helper, 'init', '--bundle', str(self.root),
                                         option, str(self.metadata)], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('unrecognized arguments', result.stderr)
        self.assertFalse((self.root/'cleaned').exists())

    def test_real_prepare_session_source_handoff(self):
        import subprocess
        source = self.parent/'identified.txt'
        source.write_text('[0-1] Referee: Well, well, it got denser.\n[1-2] Player: Are we going?\n')
        roster = self.parent/'participants.yaml'
        roster.write_text(yaml.safe_dump({'participants': [
            {'name': 'Example DM', 'gameRole': 'DM'}, {'name': 'Example Player', 'gameRole': 'Player'}]}))
        mappings = self.parent/'speakers.json'
        mappings.write_text(json.dumps({'DM': ['Referee'], 'Player': ['Player']}))
        intake = self.parent/'_sessions'/'intake'
        intake.mkdir(parents=True)
        (self.parent / '_tools/Config').mkdir(parents=True, exist_ok=True)
        (self.parent / '_tools/Config/campaign-registry.json').write_text('{"example":"Example.md"}')
        (self.parent/'Example.md').write_text(
            '---\nname: Example\nsessionBundleDirectory: _sessions/intake\n---\n')
        config = self.parent/'source-prep.yaml'
        config.write_text(yaml.safe_dump(dict(sourcePath=str(source), sourceType='transcript',
            campaign='example', sessionNumber=1,
            realWorldDate='2026-10-30', drStart=None, drEnd=None,
            participantsPath=str(roster), transcriptFormat='speaker_lines')))
        helper = Path(pipeline.__file__).resolve().parents[2]/'prepare-session-source/scripts/prepare_source.py'
        result = subprocess.run([sys.executable, '-B', str(helper), '--config', str(config),
                                 '--speaker-mappings', str(mappings), '--prefix', 'example'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        bundle = intake/'example-001'
        before = {p: p.read_bytes() for p in bundle.rglob('*') if p.is_file()}
        self.assertFalse((bundle/core.STATE).exists())
        self.assertFalse(list((bundle/'cleaned').glob('*-source-cleaned.md')))
        args = argparse.Namespace(source=None, prepared=None, cleaned=None, chunk_words=1800)
        with core.lock(bundle):
            result = pipeline.initialize(bundle, args)
        self.assertEqual(result['status'], 'needs_work')
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        state, units = pipeline.load(bundle)
        self.assertEqual([u['speaker'] for u in units], ['DM', 'Player'])
        self.assertEqual([u['uid'] for u in units], ['u0001', 'u0002'])
        self.assertIsNone(state['session']['drStart'])
        self.assertIsNone(state['session']['drEnd'])

    def test_percentage_and_annotation_characters_cannot_disappear(self):
        units=core.parse_units('[u0001 | 0-1 | DM] A 50% chance, +2, -2, 1/2, [laughs].\n')
        for removed in ['%', '-']:
            turns=core.draft_turns(units,[]);turns[0]['text']=turns[0]['text'].replace(removed,'')
            with self.assertRaises(core.PipelineError):core.validate_turns(turns,units,[])

    def test_changed_attribution_text_needs_rechecked_spans(self):
        self.init();job=self.work('clean');u=job['source'][0]
        attribution=dict(uid=u['uid'],start=0,end=len(u['text']),speaker='Player',reason='Explicit identification',evidence=['test user correction'])
        self.response(job,checks=sorted(core.CHECKS),edits=[],issues=[],mentions=[],attributions=[attribution])
        job=self.work('clean','chunk-001');u=job['source'][0]
        edit=dict(uid=u['uid'],before=u['text'],after=u['text']+' Yes.',kind='asr',reason='Explicit wording correction',evidence=['test user correction'])
        with self.assertRaisesRegex(core.PipelineError,'recheck'):
            self.response(job,checks=sorted(core.CHECKS),edits=[edit],issues=[],mentions=[])

    def test_unchanged_attributions_do_not_alternate_stale_neighbor_chunks(self):
        self.init(chunk_words=1)
        for chunk, speaker in [('chunk-001', 'Player'), ('chunk-002', 'DM')]:
            job = self.work('clean', chunk)
            unit = job['source'][0]
            attribution = dict(uid=unit['uid'], start=0, end=len(unit['text']),
                               speaker=speaker, reason='Explicit speaker correction',
                               evidence=['test user correction'])
            self.response(job, checks=sorted(core.CHECKS), edits=[], issues=[],
                          mentions=[], attributions=[attribution])
        # The second correction genuinely changes the first chunk's context.
        self.assertEqual(pipeline.status(self.root)['pending']['clean'], ['chunk-001'])
        # Re-submission moves a chunk's unchanged overlays to the end of storage.
        # That storage order must not repeatedly invalidate its neighbor.
        for chunk in ['chunk-001', 'chunk-002', 'chunk-001', 'chunk-002']:
            self.response(self.work('clean', chunk), checks=sorted(core.CHECKS),
                          edits=[], issues=[], mentions=[])
            self.assertEqual(pipeline.status(self.root)['pending']['clean'], [])
        self.assertEqual(self.work('polish')['stage'], 'polish')

    def test_attribution_signatures_ignore_order_but_preserve_content_changes(self):
        self.init()
        state, units = pipeline.load(self.root)
        state['attributions'] = [
            dict(uid=unit['uid'], start=0, end=len(unit['text']), speaker='Other',
                 reason='Explicit speaker correction', evidence=['test user correction'],
                 textSha256=core.sha(unit['text'])) for unit in units
        ]
        reordered = copy.deepcopy(state)
        reordered['attributions'].reverse()
        for stage in ['clean', 'polish', 'quality']:
            with self.subTest(stage=stage):
                chunk = state['chunks'][0]
                expected = pipeline.signature(state, units, chunk, stage)
                self.assertEqual(expected, pipeline.signature(reordered, units, chunk, stage))
                for field, value in [('speaker', 'Someone else'), ('start', 1),
                                     ('end', len(units[0]['text']) - 1),
                                     ('reason', 'Revised identification'),
                                     ('evidence', ['another user correction'])]:
                    changed = copy.deepcopy(state)
                    changed['attributions'][0][field] = value
                    self.assertNotEqual(expected, pipeline.signature(changed, units, chunk, stage))

    def test_real_runtime_writes_are_confined_to_bundle(self):
        import os, subprocess
        # An audit hook in a child process observes all Python file writes, not only helper calls.
        script=r'''
import os, sys
from pathlib import Path
sys.dont_write_bytecode=True
import test_pipeline as t
root=Path(sys.argv[1]).resolve(); original=Path(sys.argv[2]); metadata=root/'metadata.json'
def audit(event,args):
    if event=='open' and isinstance(args[0],(str,bytes)):
        mode,flags=args[1],args[2]
        if (isinstance(mode,str) and any(c in mode for c in 'wax+')) or (isinstance(flags,int) and flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC)):
            path=Path(os.fsdecode(args[0])).resolve()
            if not path.is_relative_to(root):raise AssertionError('Out-of-bundle write: '+str(path))
    if event in {'os.mkdir','os.remove','os.rmdir','os.rename'}:
        for value in args[:2] if event=='os.rename' else args[:1]:
            if isinstance(value,(str,bytes)) and not Path(os.fsdecode(value)).resolve().is_relative_to(root):raise AssertionError('Out-of-bundle mutation: '+str(value))
sys.addaudithook(audit)
test=t.PipelineTests();test.root=root;test.original=original;test.metadata=metadata
test.init();test.complete();test.finalize()
import transcript_review as review
import test_review
with t.core.lock(root):review.prepare(root,['u0001'])
review_test=test_review.ReviewTests();review_test.root=root
review_test.decide(['correction'],{0:'Well, well, it got darker.'},'Well, well, it got darker.')
with t.core.lock(root):review.apply(root);review.finalize(root)
'''
        env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(Path(__file__).parent),str(Path(core.__file__).parent)]),PYTHONDONTWRITEBYTECODE='1')
        result=subprocess.run([sys.executable,'-X','utf8','-B','-c',script,str(self.root),str(self.original)],env=env,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_polished_substitution_preserves_surrounding_words_and_source(self):
        units=core.parse_units('[u0001 | 0-1 | DM] Well, giant bald hammer, anyways.\n')
        turn=core.draft_turns(units,[])[0]
        start=units[0]['text'].index('giant');end=start+len('giant bald hammer')
        turn['substitutions']=[dict(uid='u0001',start=start,end=end,kind='garbled',reason='Unrecoverable incidental recognition debris.')]
        turn['text']='Well, [garbled], anyways.'
        core.validate_turns([turn],units,[])
        self.assertIn('giant bald hammer', units[0]['text'])
        for bad in ['[garbled], anyways.', 'Well, [garbled], anyway.', 'Well, [cross-talk], anyways.']:
            with self.subTest(text=bad), self.assertRaises(core.PipelineError):
                core.validate_turns([dict(turn,text=bad)],units,[])
        with self.assertRaises(core.PipelineError):
            core.validate_turns([dict(turn,substitutions=[])],units,[])

    def test_substitution_rejects_invalid_spans_labels_and_hidden_review(self):
        units=core.parse_units('[u0001 | 0-1 | DM] Ah, scrambled nonsense, {{Zara}} [laughs].\n')
        base=core.draft_turns(units,[])[0]
        r=dict(uid='u0001',start=4,end=22,kind='garbled',reason='Recognition debris.')
        base.update(text='Ah, [garbled], {{Zara}} [laughs].',substitutions=[r])
        core.validate_turns([base],units,[])
        for bad in [dict(r,uid='u0002'),dict(r,start=5),dict(r,end=200),dict(r,kind='omitted'),dict(r,reason=''),
                    dict(r,end=31),dict(r,start=32,end=40)]:
            with self.subTest(replacement=bad),self.assertRaises(core.PipelineError):
                core.validate_turns([dict(base,substitutions=[bad])],units,[])
        with self.assertRaisesRegex(core.PipelineError,'Overlapping'):
            core.validate_turns([dict(base,substitutions=[r,r])],units,[])

    def test_review_requires_concrete_decisions_and_excludes_incidental_appendix(self):
        self.init();job=self.work('clean');issue=self.review_issue()
        for key in ['target','replacement','recommendation','question']:
            bad=dict(issue);del bad[key]
            with self.assertRaisesRegex(core.PipelineError,key):
                self.response(job,checks=sorted(core.CHECKS),edits=[],issues=[bad],mentions=[])
        with self.assertRaisesRegex(core.PipelineError,'incidental'):
            self.response(job,checks=sorted(core.CHECKS),edits=[],issues=[dict(issue,importance='incidental')],mentions=[])
        self.response(job,checks=sorted(core.CHECKS),edits=[],issues=[issue],mentions=[])
        job=self.work('polish');self.response(job,turns=job['draftTurns'])
        with core.lock(self.root):result=pipeline.export(self.root)
        report=(self.root/result['artifacts']['review']).read_text()
        self.assertIn('Well, well, it got darker.',report);self.assertIn(issue['question'],report)
        self.assertIn(job['source'][0]['text'],report)
        self.assertNotIn('Incidental speech',report)

    def test_substitution_survives_join_export_and_finalization_without_altering_cleaned(self):
        self.original.write_text('WEBVTT\n\n0 --> 1\nDM: Hello.\n\n1 --> 2\nDM: scrambled nonsense\n')
        self.init(chunk_words=1)
        while pipeline.status(self.root)['pending']['clean']:self.clean()
        state,units=pipeline.load(self.root)
        baseline={k:(self.root/state['artifacts'][k]).read_bytes() for k in ['original','prepared','cleaned']}
        for chunk in state['chunks']:
            job=self.work('polish',chunk['id']);turns=job['draftTurns']
            if chunk['id']=='chunk-002':
                turns[0].update(text='[cross-talk]',joinPrevious=True,substitutions=[dict(uid='u0002',start=0,end=len(units[1]['text']),kind='cross-talk',reason='Clearly overlapping unintelligible voices.')])
            self.response(job,turns=turns)
        for chunk in state['chunks']:
            self.response(self.work('quality',chunk['id']),verdict='pass',findings=[],checks=['wording','punctuation','speaker_turns','uncertainty','boundary_continuity'],note='Both sides of the joined passage inspected, including the substitution.')
        with core.lock(self.root):result=pipeline.export(self.root)
        data=core.read_json(self.root/result['artifacts']['polishedJson'])
        self.assertEqual(data['turns'][0]['text'],'Hello. [cross-talk]')
        self.assertEqual(len(data['turns'][0]['substitutions']),1)
        self.assertEqual(result['displaySubstitutions'],1)
        self.assertEqual(result['status'],'complete_with_uncertainty')
        final=self.finalize()
        self.assertIn('[cross-talk]',(self.root/final['artifacts']['polishedMarkdown']).read_text())
        for k,v in baseline.items():self.assertEqual((self.root/final['artifacts'][k]).read_bytes(),v)

    def test_editorial_policy_change_invalidates_existing_reviews_without_reinitializing(self):
        self.init();self.complete()
        with patch.object(pipeline,'EDITORIAL_POLICY',pipeline.EDITORIAL_POLICY+1):
            result=pipeline.status(self.root)
            self.assertEqual(result['status'],'needs_work')
            self.assertFalse(result['outputsCurrent'])
            self.assertTrue(all(result['pending'].values()))
            job=self.work('clean')
            self.assertIsNotNone(job['previousReview'])


if __name__ == '__main__': unittest.main()
