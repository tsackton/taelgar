"""A registered polished source with a multi-UID turn and a shared speaker UID."""
from pathlib import Path
import tempfile
import unittest


class PolishedFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.vault = Path(self.temp.name)
        self.root = self.vault / '_sessions/dunmar-frontier/demo-001'
        (self.root / 'cleaned').mkdir(parents=True)
        self.yaml = self.root / 'cleaned/demo-session.yaml'
        self.source = self.root / 'cleaned/demo-transcript.md'
        self.source.write_text('# Demo\n\n'
            '%% u0001:0-10 %%\nDM: Last time Grash escaped.\n\n'
            '%% u0002:0-10, u0003:0-10 %%\nDM: Grash greets you at the gate.\n\n'
            '%% u0004:0-5 %%\nPC: I roll a 12.\n\n'
            '%% u0004:5-10 %%\nDM: He invites you inside.\n\n'
            '%% u0005:0-10 %%\nPC: We reach the mountain shrine.\n\n'
            '%% u0006:0-10 %%\nDM: Afterwards: the old king also used this hall.\n\n', encoding='utf-8', newline='\n')
        self.yaml.write_text('sourceType: transcript\nrealWorldDate: 2020-10-02\n'
            'drStart: 1748-04-12\ndrEnd: 1748-04-14\ntranscriptProcessing:\n  artifacts:\n'
            '    polishedMarkdown:\n      path: cleaned/demo-transcript.md\n', encoding='utf-8', newline='\n')
