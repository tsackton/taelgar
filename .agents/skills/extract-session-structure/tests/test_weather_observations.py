from copy import deepcopy
import json
from pathlib import PureWindowsPath
import unittest

from observation_fixture import ObservationFixture
import weather_observations as weather
import observation_io
import weather_ledger as ledger


class PlayedWeatherTest(ObservationFixture):
    transcript = (
            '%% u0001:0-8, u0002:0-2 %%\nDM: At the ferry inn on the 12th, you wake to sleet.\n\n'
            '%% u0002:2-5 %%\nPlayer: Here at the inn?\n\n'
            '%% u0003:0-8 %%\nDM: Sorry, cold rain. I used the 12th from the ferry forecast.\n')

    def setUp(self):
        super().setUp()
        self.row = dict(id='w01', date='The 12th, month uncertain', place='ferry inn',
                        weather='Cold rain fell at the inn.', review='proposed',
                        evidence=[dict(startUid='u0001', endUid='u0002', quote='you wake to sleet.'),
                                  dict(startUid='u0003', endUid='u0003', quote='Sorry, cold rain.')])
        self.doc = dict(schemaVersion=weather.VERSION, sessionNote='Session One.md',
                        provenance=observation_io.provenance(self.bundle), observations=[self.row])
        self.path = weather.output_path(self.manifest, self.manifest.parent)

    def test_windows_paths_use_the_registered_portable_fingerprints(self):
        windows = dict(self.bundle)
        for key in ('manifest', 'source', 'root', 'vault'):
            windows[key] = PureWindowsPath('C:/vault') / self.bundle[key].relative_to(self.vault)
        self.assertEqual(observation_io.provenance(windows), self.doc['provenance'])

    def save(self, draft, *review_args):
        self.draft_file.write_text(json.dumps(draft))
        self.cli(weather, ['--save', str(self.draft_file), *review_args])

    def prepare(self):
        return json.loads(self.cli(weather, ['--prepare']))

    def test_review_only_distinguishes_older_empty_partial_stale_and_played(self):
        self.ordinary_inputs()
        self.assertIn('has not been extracted', self.render())
        self.assertFalse(self.path.exists())
        draft = self.prepare()
        self.save(draft)
        self.assertIn('No played weather established', self.render())
        draft = self.prepare()
        draft['document']['limitations'] = 'Only the first hundred UIDs have been read.'
        self.save(draft)
        self.assertIn('in the covered passages', self.render())
        self.assertIn('Only the first hundred UIDs', self.render())
        draft = self.prepare()
        draft['document'] = self.doc
        self.save(draft)
        before = self.path.read_bytes()
        page = self.render()
        self.assertIn(weather.entry_line(self.bundle, self.doc, self.row), page)
        self.assertIn('w01 · proposed · u0001–u0002, u0003', page)
        self.assertEqual(before, self.path.read_bytes())
        self.doc['provenance']['transcriptSha256'] = 'old source'
        self.path.write_text(json.dumps(self.doc))
        page = self.render()
        self.assertIn('Stale source for weather-observations', page)
        self.assertNotIn(self.row['weather'], page)
        self.assertIn('## Entities', page)

    def test_whole_group_exact_quotes_session_binding_and_day_specific_prep(self):
        weather.validate(self.bundle, self.doc)
        cite = self.row['evidence'][0]
        cite['endUid'] = 'u0001'
        with self.assertRaisesRegex(ValueError, 'splits a polished turn or shared UID group'):
            weather.validate(self.bundle, self.doc)
        cite['endUid'] = 'u0002'
        cite['quote'] = 'elaborate paraphrase'
        with self.assertRaisesRegex(ValueError, 'quote missing'):
            weather.validate(self.bundle, self.doc)
        cite['quote'] = 'you wake to sleet.'
        self.session.write_text('---\ncampaign: dufr\nsessionNumber: 2\n---\n')
        with self.assertRaisesRegex(ValueError, 'different campaign or session'):
            weather.validate(self.bundle, self.doc)
        del self.doc['sessionNote']
        self.assertIn('cleaned/inn|inn]]', weather.entry_line(self.bundle, self.doc, self.row))
        path = self.vault / weather.PREP / 'Ferry.md'
        path.parent.mkdir(parents=True)
        path.write_text('# Ferry\n\n## 12 March DR 1749\n\nRain.\n')
        day = self.row['forecastDay'] = dict(path=path.relative_to(self.vault).as_posix(), heading='12 March DR 1749')
        with self.assertRaisesRegex(ValueError, 'Forecast use needs'):
            weather.validate(self.bundle, self.doc)
        day['evidence'] = [dict(startUid='u0003', endUid='u0003', quote='I used the 12th from the ferry forecast.')]
        weather.validate(self.bundle, self.doc)
        self.assertIn('Ferry#12 March DR 1749|12 March DR 1749]]', weather.entry_line(self.bundle, self.doc, self.row))
        day['heading'] = '13 March DR 1749'
        with self.assertRaisesRegex(ValueError, 'forecast day heading'):
            weather.validate(self.bundle, self.doc)

    def test_review_decisions_survive_reruns_and_concurrent_edits(self):
        self.save(dict(self.prepare(), document=self.doc))
        stale = self.prepare()
        for status in ('deferred', 'declined', 'accepted'):
            draft = self.prepare()
            draft['document']['observations'][0]['review'] = status
            with self.assertRaisesRegex(ValueError, 'human weather decision'):
                self.save(draft)
            self.save(draft, '--review', 'w01')
            before = self.path.read_bytes()
            for observations in ([], [dict(self.row, review=status, weather='Sleet.')]):
                rerun = self.prepare()
                rerun['document']['observations'] = observations
                with self.assertRaisesRegex(ValueError, 'human weather decision'):
                    self.save(rerun)
                self.assertEqual(self.path.read_bytes(), before)
        stale['document']['observations'].append(dict(self.row, id='w02'))
        with self.assertRaisesRegex(ValueError, 'changed. Inspect'):
            self.save(stale)
        self.assertEqual(weather.load_weather(self.manifest)[1]['observations'][0]['review'], 'accepted')

    def test_accepted_entry_transfers_once_with_real_bundle_and_review(self):
        self.ordinary_inputs()
        self.row['review'] = 'accepted'
        self.save(dict(self.prepare(), document=self.doc), '--review', 'w01')
        ledger_file = self.vault / ledger.LEDGER
        ledger_file.parent.mkdir(parents=True)
        ledger_file.write_text('# Weather in Play\n\n## Dunmari Frontier\n\n%%^povNotes:v1%%\n%%^End%%\n')
        heading, lines, token = ledger.transfer(self.manifest, ['w01'])
        self.assertEqual(heading, 'Dunmari Frontier')
        self.assertIn(weather.entry_line(self.bundle, self.doc, self.row), self.render())
        ledger.transfer(self.manifest, ['w01'], token)
        ledger.transfer(self.manifest, ['w01'], token)
        self.assertEqual(ledger_file.read_text().count(lines[0]), 1)


if __name__ == '__main__':
    unittest.main()
