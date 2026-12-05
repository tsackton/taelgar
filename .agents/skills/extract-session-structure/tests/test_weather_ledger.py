import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from review_fixtures import registered_manifest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import weather_ledger as ledger
import observation_io


class WeatherLedgerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.vault = Path(temp.name).resolve()
        self.manifest = registered_manifest(self.vault, 'dunmari-frontier-001', 'fixture-001-session.yaml')
        (self.vault / 'Index.md').write_text(
            '---\nname: Dunmari Frontier Campaign\nsessionBundleDirectory: _sessions/dunmar-frontier\n---\n')
        self.file = self.vault / ledger.LEDGER
        self.file.parent.mkdir(parents=True)
        self.prefix = ('---\ntags: [meta, status/check/ai]\n---\n# Weather in Play\n\n'
                       '## Dunmari Frontier\n\n- **Earlier — ferry.** It froze. [[A]] · [[B]]\n')
        self.tail = '\n## Another campaign\n\nMore text.\n\n%%^povNotes:v1%%\nSource note.\n%%^End%%\n'
        self.file.write_text(self.prefix + self.tail)
        self.bundle = dict(vault=self.vault, sessionIdentity=('dufr', '1'))
        self.row = dict(id='w01', review='accepted')
        self.doc = dict(observations=[self.row])
        self.bullet = '- **Later — inn.** Snow covered the shutters. [[Session one]]'
        self.key = '%% weather:dufr/1/w01 %%'

    def transfer(self, ids=None, token=None):
        # Source and quotation validation have their own integration checks.
        with patch('weather_observations.load_weather', return_value=(self.bundle, self.doc)), \
             patch('weather_observations.entry_line', return_value=self.bullet):
            return ledger.transfer(self.manifest, ids or ['w01'], token)

    def test_preview_apply_and_retry_preserve_combined_rows_and_footer(self):
        before = self.file.read_bytes()
        heading, additions, token = self.transfer()
        self.assertEqual(heading, 'Dunmari Frontier')
        self.assertEqual(additions, [f'{self.bullet} {self.key}'])
        self.assertEqual(before, self.file.read_bytes())
        self.transfer(token=token)
        expected = self.prefix + self.bullet + ' ' + self.key + '\n' + self.tail
        self.assertEqual(self.file.read_text(), expected)
        self.assertEqual(self.transfer(token=token)[1], [])
        self.assertEqual(self.file.read_text(), expected)

    def test_validated_observation_renders_same_bullet_with_established_forecast_day(self):
        import weather_observations as weather
        root = self.manifest.parent.parent
        transcript = self.manifest.parent / 'fixture-transcript.md'
        transcript.write_text('DM: The shutters are covered in snow.')
        forecast = self.vault / weather.PREP / 'Winter crossing.md'
        forecast.parent.mkdir()
        forecast.write_text('# Winter crossing\n\n## Arrival day\n\nSnow.\n')
        bundle = dict(self.bundle, manifest=self.manifest, root=root, source=transcript,
                      sourceSha256=hashlib.sha256(transcript.read_bytes()).hexdigest(),
                      sessionYaml=str(self.manifest.relative_to(self.vault)),
                      fingerprints={str(self.manifest.relative_to(root)): hashlib.sha256(self.manifest.read_bytes()).hexdigest()},
                      positions={'u01': 0}, groupIndex={'u01': 0},
                      groups=[dict(startUid='u01', endUid='u01', turns=[dict(body=transcript.read_text())])])
        evidence = dict(startUid='u01', endUid='u01', quote='The shutters are covered in snow.')
        row = dict(self.row, date='Arrival day', place='inn', weather='Snow covered the shutters.',
                   evidence=[evidence], forecastDay=dict(path=forecast.relative_to(self.vault).as_posix(),
                       heading='Arrival day', dmConfirmation='The DM confirmed this forecast day was used.'))
        document = dict(schemaVersion=weather.VERSION, provenance=observation_io.provenance(bundle), observations=[row])
        weather.output_path(self.manifest, self.manifest.parent).write_text(json.dumps(document))
        with patch.object(observation_io, 'open_bundle', return_value=bundle):
            _, additions, token = ledger.transfer(self.manifest, ['w01'])
            ledger.transfer(self.manifest, ['w01'], token)
        self.assertIn(weather.entry_line(bundle, document, row), additions[0])
        self.assertIn('Winter crossing#Arrival day|Arrival day]]', self.file.read_text())
        self.assertIn('fixture-transcript|fixture-transcript]]', self.file.read_text())

    def test_concurrent_note_or_observation_change_requires_new_preview(self):
        token = self.transfer()[2]
        edited = self.file.read_text().replace('More text.', 'Human revision.')
        self.file.write_text(edited)
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.transfer(token=token)
        self.assertEqual(self.file.read_text(), edited)
        token = self.transfer()[2]
        self.bullet += ' A second storm followed.'
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.transfer(token=token)
        self.assertEqual(self.file.read_text(), edited)

    def test_accepted_selection_precedes_any_write(self):
        self.doc['observations'].append(dict(id='w02', review='proposed'))
        for status in ['proposed', 'declined']:
            self.doc['observations'][1]['review'] = status
            with self.subTest(status=status), self.assertRaisesRegex(ValueError, 'no accepted'):
                self.transfer(['w01', 'w02'], token='any')
        self.assertEqual(self.file.read_text(), self.prefix + self.tail)

    def test_changed_key_and_unkeyed_date_place_trigger_comparison(self):
        legacy = self.bullet.replace('Snow covered the shutters.', 'Snow had shut the inn.')
        for suffix in ('', ' ' + self.key):
            existing = self.prefix + legacy + suffix + '\n' + self.tail
            self.file.write_text(existing)
            with self.subTest(suffix=suffix), self.assertRaisesRegex(ValueError, '[Cc]ompare'):
                self.transfer()
            self.assertEqual(self.file.read_text(), existing)
        self.file.write_text(self.prefix + self.bullet + '\n' + self.tail)
        self.assertEqual(self.transfer()[1], [])

    def test_new_campaign_section_precedes_persistent_footer_and_preserves_crlf(self):
        original = self.file.read_text().replace('## Dunmari Frontier', '## Older campaign')
        raw = original.replace('\n', '\r\n').encode('utf-8')
        self.file.write_bytes(raw)
        self.transfer(token=self.transfer()[2])
        expected = original.replace('\n%%^povNotes:', f'\n## Dunmari Frontier\n\n{self.bullet} {self.key}\n\n%%^povNotes:')
        self.assertEqual(self.file.read_bytes(), expected.replace('\n', '\r\n').encode('utf-8'))


if __name__ == '__main__':
    unittest.main()
