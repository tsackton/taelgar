from copy import deepcopy
import json
import unittest

from observation_fixture import ObservationFixture
import environment_observations as environment


class EnvironmentObservationsTest(ObservationFixture):
    transcript = (
        '%% u0001:0-8, u0002:0-2 %%\nDM: At the ferry, you walk through rows of pollarded willows.\n\n'
        '%% u0002:2-5 %%\nPlayer: The willows are here at the ferry?\n\n'
        '%% u0003:0-8 %%\nDM: Beyond the ferry, birch grows on the north bank.\n\n'
        '%% u0004:0-8 %%\nDM: The ferryman says the road floods each spring.\n')

    def setUp(self):
        super().setUp()
        self.path = environment.output_path(self.manifest, self.manifest.parent)
        self.draft = self.prepare()
        self.doc = self.draft['document']
        self.doc['sessionNote'] = 'Session One.md'
        self.doc['observations'] = [
            dict(id='e01', place='Ferry', kind='human-use', basis='observed', date='On arrival',
                 description='The party walked through rows of pollarded willows.', review='proposed',
                 evidence=[dict(startUid='u0001', endUid='u0002', quote='rows of pollarded willows')]),
            dict(id='e02', place='North bank beyond the ferry', kind='biome', basis='usual',
                 description='Birch grows on the north bank.', review='proposed',
                 evidence=[dict(startUid='u0003', endUid='u0003', quote='birch grows on the north bank.')]),
            dict(id='e03', place='Ferry road', kind='climate', basis='reported', attribution='the ferryman',
                 description='The road floods each spring.', review='proposed',
                 evidence=[dict(startUid='u0004', endUid='u0004', quote='The ferryman says the road floods each spring.')])]

    def prepare(self):
        return json.loads(self.cli(environment, ['--prepare']))

    def save(self, draft, *review_args):
        self.draft_file.write_text(json.dumps(draft))
        self.cli(environment, ['--save', str(self.draft_file), *review_args])

    def test_evidence_and_destinations_stay_with_each_row(self):
        self.ordinary_inputs()
        self.assertIn('Environmental observations have not been extracted', self.render())
        self.assertFalse(self.path.exists())
        self.save(self.prepare())
        self.assertIn('No place-specific climate, biome or human-use evidence established', self.render())
        draft = self.prepare()
        draft['document']['limitations'] = 'Missing the approach to the ferry.'
        self.save(draft)
        page = self.render()
        self.assertIn('No environmental observations in the covered passages', page)
        self.assertEqual(page.count('Missing the approach to the ferry'), 1)
        self.save(dict(self.prepare(), document=self.doc))
        page = self.render()
        self.assertIn('e01 · proposed · human-use → [[Agriculture and Seasonal Landscapes]]', page)
        self.assertIn('e02 · proposed · biome → [[Climate by Place]]', page)
        self.assertIn('e03 · proposed · climate → [[Climate by Place]]', page)
        self.assertIn('u0001–u0002 · “rows of pollarded willows”', page)
        for row in self.doc['observations']:
            self.assertIn(environment.entry_line(self.bundle, self.doc, row), page)
        self.assertIn('Ferry, On arrival.** Seen in play.', page)
        self.assertIn('Described as typical. Birch grows', page)
        self.assertIn('Reported by the ferryman. The road floods', page)
        self.assertIn('[[Session One|Session One]] · [[_sessions/', page)
        self.assertIn('cleaned/inn|Transcript u0001–u0002]]', page)
        self.assertIn('Played weather has not been extracted', page)

    def test_partial_coverage_shown_for_all_review_outcomes(self):
        missing = 'The first leg of the ferry crossing is missing.'
        for rows in ([], self.doc['observations'], [dict(self.doc['observations'][0], review='declined')]):
            doc = dict(self.doc, limitations=missing, observations=rows)
            with self.subTest(rows=len(rows)):
                self.assertIn(missing, environment.review_section(self.bundle, doc))

    def test_exact_evidence_scopes_and_review(self):
        for field, value, error in [('kind', 'weather', 'needs climate'), ('kind', [], 'needs climate'), ('basis', 'likely', 'needs observed'),
                                    ('attribution', 'the player', 'reported claim'), ('place', 'a\nb', 'single-line'),
                                    ('description', 'a\nb', 'single-line')]:
            draft = deepcopy(self.doc)
            draft['observations'][0][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, error):
                environment.validate(self.bundle, draft)
        for field, value, error in [('endUid', 'u0001', 'splits a polished turn or shared UID group'),
                                    ('endUid', ['u0002'], 'endUid must be nonempty single-line text'),
                                    ('quote', 'barley', 'quote missing')]:
            draft = deepcopy(self.doc)
            draft['observations'][0]['evidence'][0][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, error):
                environment.validate(self.bundle, draft)
        draft = deepcopy(self.doc)
        del draft['observations'][2]['attribution']
        with self.assertRaisesRegex(ValueError, 'source of a reported claim'):
            environment.validate(self.bundle, draft)
        draft = deepcopy(self.doc)
        draft['observations'][1]['id'] = 'e01'
        with self.assertRaisesRegex(ValueError, 'unique e IDs'):
            environment.validate(self.bundle, draft)
        self.save(self.draft)
        updated = self.prepare()
        updated['document']['observations'][0]['review'] = 'accepted'
        with self.assertRaisesRegex(ValueError, 'human environment decision e01'):
            self.save(updated)
        self.save(updated, '--review', 'e01')
        self.assertEqual(environment.load_environment(self.manifest)[1], updated['document'])
        stale = deepcopy(updated)
        stale['document']['observations'][1]['place'] = 'Elsewhere'
        with self.assertRaisesRegex(ValueError, 'observations changed'):
            self.save(stale)
        changed = self.prepare()
        changed['document']['observations'][0]['date'] = 'Five days later'
        with self.assertRaisesRegex(ValueError, 'human environment decision'):
            self.save(changed)

    def test_unusable_environment_does_not_hide_other_review_sections(self):
        self.ordinary_inputs()
        self.doc['provenance']['transcriptSha256'] = 'stale'
        self.path.write_text(json.dumps(self.doc))
        page = self.render()
        self.assertIn('Stale source for environment-observations', page)
        self.assertNotIn('The road floods each spring', page)
        self.assertIn('## Entities', page)


if __name__ == '__main__':
    unittest.main()
