import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import polished_source as reader


class PolishedSourceTests(unittest.TestCase):
    def test_real_world_leap_day_is_valid_but_dr_leap_day_is_not(self):
        data = dict(sourceType='transcript', realWorldDate='2024-02-29',
                    drStart='1716-02-29', drEnd='1716-03-01')
        with self.assertRaisesRegex(ValueError, 'Invalid drStart'):
            reader.load_transcript(dict(root=Path('.'), data=data))
        data['drStart'] = '1716-02-28'
        with self.assertRaisesRegex(ValueError, 'must register'):
            reader.load_transcript(dict(root=Path('.'), data=data))

    def test_incomplete_legacy_dates_only_work_for_readers_allowing_unknown_dates(self):
        data = dict(sourceType='transcript', realWorldDate='2024-02-29', drStart='1716-02', drEnd='unknown')
        bundle = dict(root=Path('.'), data=data)
        with self.assertRaisesRegex(ValueError, 'known drStart'):
            reader.load_transcript(bundle)
        with self.assertRaisesRegex(ValueError, 'must register'):
            reader.load_transcript(bundle, allow_unknown_dates=True)
        data['drStart'] = '1716-02-29'
        with self.assertRaisesRegex(ValueError, 'Invalid drStart'):
            reader.load_transcript(bundle, allow_unknown_dates=True)

    def test_reading_expands_shared_uids_while_evidence_requires_complete_groups(self):
        text = ('# Transcript\n\n%% u0001:0-1 %%\nDM: Before.\n\n'
                '%% u0002:0-3, u0004:0-2 %%\nNPC: First.\n\n'
                '%% u0004:2-8, u0007:0-3 %%\nPC: Reply.\n\n'
                '%% u0011:0-3 %%\nDM: Later.\n')
        source = reader.indexed_text(text)
        groups = reader.passage_groups(source, 'u0004', 'u0004')
        self.assertEqual([(g['startUid'], g['endUid']) for g in groups], [('u0002', 'u0007')])
        self.assertEqual([t['body'].strip() for t in groups[0]['turns']], ['NPC: First.', 'PC: Reply.'])
        self.assertEqual(source['lines']['u0004'], 6)
        self.assertEqual(source['lines']['u0007'], 9)
        self.assertEqual(reader.evidence_bounds(source, 'u0002', 'u0007', 'quote'), (1, 3))
        for first, last in [('u0004', 'u0007'), ('u0002', 'u0004')]:
            with self.assertRaisesRegex(ValueError, 'splits a polished turn or shared UID group'):
                reader.evidence_bounds(source, first, last, 'quote')
        for first, last in [('u0007', 'u0002'), ('u0003', 'u0007')]:
            with self.assertRaises(ValueError):
                reader.passage_groups(source, first, last)
            with self.assertRaises(ValueError):
                reader.evidence_bounds(source, first, last, 'quote')
