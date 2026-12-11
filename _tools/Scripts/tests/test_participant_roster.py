"""Exercise the same roster through all three session workflows."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

SKILLS = Path(__file__).resolve().parents[3] / ".agents/skills"
sys.path[:0] = [str(SKILLS / skill / "scripts") for skill in ("prepare-session-source", "transcribe-session")]
import prepare_source
import speaker_review
import transcribe_session


class ParticipantRosterTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_each_stage_preserves_its_view_of_an_external_roster(self):
        rows = [{"name": "  Alex   Brooks ", "gameRole": " The   Captain ",
                 "transcriptIdentifiers": ["z", " a ", "z", ""]},
                {"name": "Sam", "gameRole": "DM", "transcriptIdentifiers": "Narrator"}]
        for name, text in [("people.json", json.dumps({"participants": rows})),
                           ("people.yaml", yaml.safe_dump({"participants": rows}))]:
            with self.subTest(format=name):
                path = self.root / name
                path.write_text(text, encoding="utf-8")
                prepared = prepare_source.load_participants(path)
                self.assertEqual(prepared, [
                    {"name": "Alex   Brooks", "gameRole": "The   Captain", "transcriptIdentifiers": ["a", "z"]},
                    {"name": "Sam", "gameRole": "DM", "transcriptIdentifiers": ["Narrator"]}])
                self.assertEqual(speaker_review.load_participants(path), [
                    {"id": "p01", "name": "Alex Brooks", "gameRole": "The Captain", "display": "Alex Brooks / The Captain"},
                    {"id": "p02", "name": "Sam", "gameRole": "DM", "display": "Sam / DM"}])
                self.assertEqual(transcribe_session.load_participant_terms(path),
                                 (["Alex Brooks", "Alex", "Brooks", "The Captain", "Sam", "Sam", "DM"], 2))

    def assert_roster_errors(self, label):
        # Each CLI translates a shared validation error into its own user-facing failure.
        with self.assertRaisesRegex(SystemExit, label):
            prepare_source.load_participants(self.root / "people.json")
        with self.assertRaisesRegex(speaker_review.SpeakerReviewError, label):
            speaker_review.load_participants(self.root / "people.json")
        with self.assertRaisesRegex(transcribe_session.TranscriptionError, label):
            transcribe_session.load_participant_terms(self.root / "people.json")

    def test_invalid_identity_fails_in_every_workflow(self):
        first = {"name": "A Person", "gameRole": "DM", "transcriptIdentifiers": "speaker_1"}
        for second, error in [
            ({"name": "A   Person", "gameRole": "Guest"}, "Duplicate participant name"),
            ({"name": "Guest", "gameRole": "DM"}, "Duplicate participant gameRole"),
            ({"name": "Guest", "gameRole": "G", "transcriptIdentifiers": ["speaker_1"]}, "Duplicate transcript identifier"),
            ({"name": None, "gameRole": "Guest"}, "non-empty name"),
            ({"name": "Guest", "gameRole": " "}, "non-empty gameRole"),
            ({"name": [], "gameRole": "Guest"}, "non-empty name"),
        ]:
            with self.subTest(second=second):
                (self.root / "people.json").write_text(json.dumps({"participants": [first, second]}))
                self.assert_roster_errors(error)

    def test_only_source_preparation_accepts_an_empty_roster(self):
        path = self.root / "roster.yaml"
        path.write_text("participants: []\n")
        self.assertEqual(prepare_source.load_participants(path), [])
        for loader, error in [(transcribe_session.load_participant_terms, transcribe_session.TranscriptionError),
                              (speaker_review.load_participants, speaker_review.SpeakerReviewError)]:
            with self.assertRaisesRegex(error, "non-empty participants list"):
                loader(path)

    def test_speaker_review_without_pyyaml_uses_the_simple_roster(self):
        path = self.root / "people.yaml"
        roster = "participants:\n- name: 'A Person'\n  gameRole: DM\n  transcriptIdentifiers: ['name, one', two]\n"
        with patch.object(speaker_review, "yaml", None):
            path.write_text(roster)
            self.assertEqual(speaker_review.load_participants(path)[0]["display"], "A Person / DM")
            path.write_text(roster + "- name: Guest\n  gameRole: Other\n  transcriptIdentifiers: 'name, one'\n")
            with self.assertRaisesRegex(speaker_review.SpeakerReviewError, "Duplicate transcript identifier"):
                speaker_review.load_participants(path)
            path.write_text("participants:\n- name: null\n  gameRole: DM\n")
            with self.assertRaisesRegex(speaker_review.SpeakerReviewError, "non-empty name"):
                speaker_review.load_participants(path)
