from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from review_fixtures import registered_manifest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import render_review as review
import weather_observations as weather


class ObservationFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.vault = Path(temp.name).resolve()
        for target in (review, review.polished_source):
            setting = patch.object(target, 'VAULT', self.vault)
            setting.start()
            self.addCleanup(setting.stop)
        self.manifest = registered_manifest(self.vault, 'fixture-001', 'fixture-001-session.yaml')
        self.manifest.write_text('sourceType: transcript\ncampaign: Regression\nsessionNumber: 999\n'
                                 'transcriptProcessing:\n  artifacts:\n    polishedMarkdown:\n'
                                 '      path: cleaned/inn.md\n')
        self.manifest.with_name('inn.md').write_text(self.transcript)
        self.session = self.vault / 'Session One.md'
        self.session.write_text('---\ncampaign: dufr\nsessionNumber: 1\n---\n# Session One\n')
        self.bundle = weather.open_bundle(self.manifest)
        self.draft_file = self.vault / 'working.json'

    def cli(self, module, args):
        out = StringIO()
        with patch.object(sys, 'argv', ['script', str(self.manifest), *args]), redirect_stdout(out):
            module.main()
        return out.getvalue()

    def ordinary_inputs(self):
        # Minimal current, mutually bound extractions with no movement or clock readings.
        docs = {'time-markers': {'markers': []}, 'location-markers': {'places': {}, 'markers': []},
                'combat': {'combats': []}, 'segments': {'segments': []},
                'entity-map': {'entities': [], 'inputs': {'sessionInputs': self.bundle['inputs']}},
                'interactions': {'inputs': {'transcript': {'sha256': self.bundle['sourceSha256']}}}}
        bindings = {}
        for key in ('entity-map', 'segments', 'combat', 'interactions', 'time-markers', 'location-markers'):
            doc = docs[key]
            doc['schemaVersion'] = review.VERSIONS[key]
            if key in ('interactions', 'entity-map'):
                doc['sessionYaml'] = self.bundle['sessionYaml']
            else:
                doc['provenance'] = weather.provenance(self.bundle)
            if key == 'combat':
                doc['provenance']['segments'] = dict(bindings['segments'], schemaVersion=review.VERSIONS['segments'])
            elif key == 'interactions':
                doc['inputs']['entityMap'] = bindings['entity-map']
            path = self.manifest.with_name('fixture-001-' + key + '.json')
            path.write_text(json.dumps(doc))
            bindings[key] = dict(path=path.relative_to(self.vault).as_posix(), sha256=review.file_hash(path))

    def render(self):
        edit = json.loads(self.cli(review, ['--prepare']))
        self.draft_file.write_text(json.dumps(edit))
        self.cli(review, ['--editorial', str(self.draft_file)])
        return self.manifest.with_name('fixture-001-structured-data-review.md').read_text()
