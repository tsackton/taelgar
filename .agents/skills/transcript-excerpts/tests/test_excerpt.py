import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml

HELPER = Path(__file__).resolve().parents[1] / 'scripts' / 'excerpt.py'
TEXT = ('# Polished\n\n%% u0001:0-3 %%\nDM: Earlier.\n\n'
        '%% u0002:0-1, u0003:0-2 %%\nFaldrak: {{word?}}\n\n'
        '%% u0003:2-3, u0004:0-3 %%\nPlayer: Again?\n\n'
        '%% u0005:0-2 %%\nDM: Later.\n')
PASSAGE = TEXT[TEXT.index('%% u0002'):TEXT.index('%% u0005')]


class ExcerptTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cleaned = Path(temp.name) / 'cleaned'
        self.cleaned.mkdir()
        self.source = self.cleaned / 'polished.md'
        self.source.write_bytes(TEXT.encode())
        self.manifest = self.cleaned / 'demo-session.yaml'
        artifact = dict(path='cleaned/polished.md', sha256=hashlib.sha256(TEXT.encode()).hexdigest())
        self.manifest.write_text(yaml.safe_dump(dict(sourceType='transcript', transcriptProcessing={
            'artifacts': {'polishedMarkdown': artifact}})))

    def invoke(self, *args, success=True):
        result = subprocess.run([sys.executable, '-B', str(HELPER), *map(str, args)], capture_output=True)
        self.assertEqual(success, result.returncode == 0, result.stderr.decode())
        return result

    def test_bundle_and_standalone_preserve_shared_turns_without_a_recap(self):
        for flag, source in [('--session-yaml', self.manifest), ('--transcript', self.source)]:
            result = self.invoke(flag, source, '--uids', 'u0003', 'u0003')
            self.assertEqual(result.stdout, PASSAGE.encode())
            self.assertIn(b'u0002 through u0004', result.stderr)
        self.assertEqual(set(self.cleaned.iterdir()), {self.source, self.manifest})

    def test_standalone_preserves_windows_line_endings(self):
        self.source.write_bytes(TEXT.replace('\n', '\r\n').encode())
        result = self.invoke('--transcript', self.source, '--uids', 'u0003', 'u0003')
        self.assertEqual(result.stdout, PASSAGE.replace('\n', '\r\n').encode())

    def test_bounds_and_stale_registered_source(self):
        for start, end in [('u0004', 'u0003'), ('u0000', 'u0001')]:
            self.invoke('--session-yaml', self.manifest, '--uids', start, end, success=False)
        self.source.write_bytes(TEXT.replace('Earlier.', 'Previously.').encode())
        self.invoke('--session-yaml', self.manifest, '--save-as', 'passage', success=False)
        self.assertFalse((self.cleaned / 'transcript-excerpts').exists())

    def test_protect_existing_selections_and_refresh_only_the_requested_excerpt(self):
        recap = self.cleaned / 'demo-session-recap.md'
        recap.write_bytes(b'Human selection\n')
        args = ('--session-yaml', self.manifest, '--uids', 'u0003', 'u0003', '--save-as', 'exchange')
        self.invoke(*args)
        p = self.cleaned / 'transcript-excerpts' / 'exchange-transcript.md'
        original = p.read_bytes()
        self.assertTrue(original.endswith(PASSAGE.encode()))
        stamp = p.stat().st_mtime_ns
        self.invoke(*args)
        self.assertEqual(p.stat().st_mtime_ns, stamp)
        p.write_bytes(b'Edited')
        self.invoke(*args, success=False)
        self.invoke(*args, '--expect-sha256', 'stale', success=False)
        self.assertEqual(p.read_bytes(), b'Edited')
        self.invoke(*args, '--expect-sha256', hashlib.sha256(b'Edited').hexdigest())
        self.assertEqual(p.read_bytes(), original)
        self.assertEqual(recap.read_bytes(), b'Human selection\n')
        self.assertEqual(self.source.read_bytes(), TEXT.encode())
