import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from review_fixtures import registered_manifest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import environment_ledger as ledger
import environment_observations as environment
import observation_io


class EnvironmentLedgerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        vault = Path(temp.name).resolve()
        self.manifest = registered_manifest(vault, 'dunmari-frontier-001', 'fixture-001-session.yaml')
        self.climate = vault / environment.destination('climate')
        self.agriculture = vault / environment.destination('human-use')
        self.climate.parent.mkdir(parents=True)
        self.initial = '# Evidence\n\n## Valley\n\nExisting evidence.\n\n### Uplands\n\nMore prose.\n'
        for note in (self.climate, self.agriculture):
            note.write_text(self.initial)
        transcript = self.manifest.parent / 'fixture-transcript.md'
        narration = 'In the valley, the villagers coppice willow. Beyond the fields the marsh starts.'
        transcript.write_text(narration)
        root = self.manifest.parent.parent
        self.bundle = dict(vault=vault, sessionIdentity=('dufr', '1'), manifest=self.manifest,
                           root=root, source=transcript, sourceSha256=hashlib.sha256(transcript.read_bytes()).hexdigest(),
                           sessionYaml=str(self.manifest.relative_to(vault)),
                           fingerprints={str(self.manifest.relative_to(root)): hashlib.sha256(self.manifest.read_bytes()).hexdigest()},
                           positions={'u01': 0}, groupIndex={'u01': 0},
                           groups=[dict(startUid='u01', endUid='u01', turns=[dict(body=narration)])])
        evidence = dict(startUid='u01', endUid='u01', quote=narration)
        common = dict(place='Valley', basis='observed', evidence=[evidence], review='accepted')
        self.rows = [dict(common, id='e01', kind='human-use', description='The villagers coppice willow.'),
                     dict(common, id='e02', kind='biome', description='A marsh borders the fields.')]
        self.document = dict(schemaVersion=environment.VERSION, provenance=observation_io.provenance(self.bundle),
                             observations=self.rows)
        self.save()

    def save(self):
        environment.output_path(self.manifest, self.manifest.parent).write_text(json.dumps(self.document))

    def transfer(self, ids, token=None):
        with patch.object(observation_io, 'open_bundle', return_value=self.bundle):
            return ledger.transfer(self.manifest, ids, 'Valley', token)

    def test_files_to_correct_region_once_with_citation(self):
        relative, _, added, token = self.transfer(['e01'])
        self.assertEqual(relative, environment.destination('human-use'))
        self.assertEqual(self.agriculture.read_text(), self.initial)
        self.assertIn('Transcript u01]]', added[0])
        self.transfer(['e01'], token)
        text = self.agriculture.read_text()
        self.assertLess(text.index('villagers coppice'), text.index('### Uplands'))
        self.assertEqual(self.transfer(['e01'], token)[2], [])
        self.assertEqual(self.climate.read_text(), self.initial)
        self.transfer(['e02'], self.transfer(['e02'])[3])
        self.assertIn('A marsh borders the fields.', self.climate.read_text())
        self.assertEqual(self.agriculture.read_text(), text)

    def test_mixed_or_unaccepted_rows_cannot_be_filed(self):
        with self.assertRaisesRegex(ValueError, 'Group'):
            self.transfer(['e01', 'e02'])
        self.rows[0]['review'] = 'deferred'
        self.save()
        with self.assertRaisesRegex(ValueError, 'accepted'):
            self.transfer(['e01'], 'arbitrary')
        self.assertEqual(self.agriculture.read_text(), self.initial)

    def test_changed_target_or_rerouted_record_requires_comparison(self):
        token = self.transfer(['e01'])[3]
        self.agriculture.write_text(self.initial + 'Later human edit.\n')
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.transfer(['e01'], token)
        self.transfer(['e01'], self.transfer(['e01'])[3])
        self.rows[0]['kind'] = 'biome'
        self.save()
        with self.assertRaisesRegex(ValueError, 'already filed'):
            self.transfer(['e01'])
        self.assertEqual(self.climate.read_text(), self.initial)
