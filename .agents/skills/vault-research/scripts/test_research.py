"""Run from the vault root with python3 -B .agents/skills/vault-research/scripts/test_research.py."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import yaml

import research


class ResearchTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.write("_tools/Config/campaign-registry.json", '{"test":"Campaigns/_Index/Test.md"}')
        self.write("Campaigns/_Index/Test.md", "---\nname: Test\ncampaignDirectory: Campaigns/Test\n"
                   "sessionBundleDirectory: _sessions/test\ndmNotesPaths: [_DM_/Test]\n---\n")
        self.recap = "Campaigns/Test/Session 1.md"
        self.write(self.recap, "---\ntags: [session-note]\nsessionNumber: 1\nrealWorldDate: 2025-03-09\n"
                   "---\n# Report\nA shield fell.\n")
        self.bundle = "_sessions/test/test-001/cleaned/"
        self.manifest = self.bundle + "test-001-session.yaml"
        self.polished = self.bundle + "test-001-transcript.md"
        speech = ("# Session\n%% u0001:0-4 %%\nDM: Why?\n\n%% u0002:0-4 %%\nPlayer: A shield!\n\n"
                  "%% u0002:4-7 %%\nUnknown: Wait.\n\n%% u0003:0-2 %%\nDM: Yes.\n")
        self.write(self.polished, speech)
        self.write(self.manifest, yaml.safe_dump({
            "sourceType": "transcript", "sessionNumber": 1, "realWorldDate": "2025-03-09",
            "transcriptProcessing": {"artifacts": {"polishedMarkdown": {
                "path": "cleaned/test-001-transcript.md", "sha256": hashlib.sha256(speech.encode()).hexdigest()}}}}))
        self.write(self.bundle + "test-001-source-cleaned.md", "shield derivative")

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def run_query(self, *args, audience="dm", term="shield"):
        return research.search(self.root, research.arguments([term, "--audience", audience, *args]))

    def test_four_sources_and_one_play_event(self):
        self.write("_DM_/Test/Plan.md", "shield plan")
        self.write("_dm_notes/Ideas.md", "another shield")
        self.write("Worldbuilding/Chats/One.md", "[2025-03-01 11:03 AM] A: Why?\n"
                   "[2025-03-01 11:04 AM] B: shield\n[2025-03-01 11:05 AM] A: No.\n")
        self.write("People/One.md", "shield lore")
        result = self.run_query()["results"]
        self.assertEqual({k: len(v["passages"]) for k, v in result.items()},
                         {"dm": 2, "discussion": 1, "play": 2, "vault": 1})
        chat = result["discussion"]["passages"][0]
        self.assertIn("Why?", chat["text"])
        self.assertIn("No.", chat["text"])
        play = result["play"]["passages"]
        self.assertEqual({r["type"] for r in play}, {"recap", "transcript"})
        self.assertEqual({(r["cite"]["campaign"], r["cite"]["session"]) for r in play}, {("test", "1")})
        turn = next(r for r in play if r["type"] == "transcript")
        self.assertEqual(turn["cite"]["uids"], ["u0001", "u0003"])
        self.assertEqual(turn["cite"]["lines"], [2, 12])
        self.assertIn("Unknown: Wait.", turn["text"])
        self.assertNotIn("derivative", json.dumps(result))

    def test_recap_survives_stale_or_absent_transcript(self):
        self.write(self.polished, "shield stale")
        report = self.run_query()
        self.assertTrue(report["scope"]["skipped"])
        self.assertEqual([r["type"] for r in report["results"]["play"]["passages"]], ["recap"])
        (self.root / self.manifest).unlink()
        self.assertEqual(self.run_query()["results"]["play"]["matchedUnits"], 1)

    def test_visibility_before_lookup_and_context(self):
        self.write("People/One.md", "---\ntags: [person]\n---\n# One\nshield outside\n"
                   "%%SECRET\n# concealed heading\nshield local [[Two|shield]]\n%%\n"
                   "%%^Campaign:none%%\nshield prep\n%%^End%%\n%% shield comment %%\n"
                   "%%^Campaign:other%%\nshield spoiler\n%%^End%%\n"
                   "%%^Campaign:test%%\nshield shared\n%%^End%%\n"
                   "%%^Lint%%\nshield proposed\n%%^End%%\n")
        self.write("People/Two.md", "---\ntags: [person]\n---\nTwo\n")
        for path in ["_DM_/Test/Secret.md", "_dm_notes/Secret.md", "Worldbuilding/Secret.md",
                     "Campaigns/Test/Chats/Secret.md", "People/Secret/Back.md"]:
            self.write(path, "---\ntags: [source]\n---\nshield forbidden\n")
        self.write("People/Secret/.nopublish", "")
        for n, flag in enumerate(["noPublish: true", "aliases: [shield] ##secret", "audience: [dm]"]):
            self.write(f"People/Hidden{n}.md", f"---\ntags: [person]\n{flag}\n---\nshield forbidden")
        self.write("People/Stub.md", "---\ntags: [status/stub]\n---\nshield forbidden")
        self.write("People/Broken.md", "---\ntags: [person]\n---\n%%SECRET\nshield forbidden")
        report = self.run_query("--campaign", "test", "--context", "20", audience="player")
        self.assertFalse(report["identities"])
        text = json.dumps(report)
        for word in ["forbidden", "concealed", "spoiler", "proposed", "shield local", "shield prep",
                     "shield comment", "Player: A shield", "Hidden1"]:
            self.assertNotIn(word, text)
        for word in ["shield shared", "shield outside", "A shield fell"]:
            self.assertIn(word, text)
        general = json.dumps(self.run_query(audience="player"))
        self.assertNotIn("shield shared", general)
        self.assertNotIn("A shield fell", general)
        dm = self.run_query("--limit", "20")["results"]
        self.assertIn("shield local", json.dumps(dm["dm"]))
        self.assertIn("shield prep", json.dumps(dm["dm"]))
        self.assertIn("shield comment", json.dumps(dm["discussion"]))
        self.assertNotIn("shield proposed", json.dumps(dm))

    def test_identity_ambiguity_fallback_and_display_text(self):
        self.write("People/A.md", "---\nname: Éanna\naliases: [Lantern]\n---\n")
        self.write("People/B.md", "---\naliases: [Lantern]\n---\n")
        self.write("People/Other.md", "Found [[A#Origin|Beacon]]\nEanna returned")
        report = self.run_query(term="Lantern")
        self.assertEqual(len(report["identities"]), 2)
        self.assertIsNone(report["anchor"])
        self.assertEqual(report["scope"]["terms"], ["lantern"])
        report = self.run_query("--folder", "People/Other.md", term="Beacon")
        self.assertEqual(report["anchor"], "People/A.md")
        self.assertEqual(report["results"]["vault"]["matchedUnits"], 2)
        self.assertEqual(self.run_query(term="Eanna")["anchor"], "People/A.md")

    def test_copies_qualifications_and_budget(self):
        self.write("_DM_/Test/First.md", "shield plan")
        self.write("People/Twin.md", "%%SECRET\nshield plan\n%%")
        self.write("_DM_/Test/Later.md", "shield plan rejected")
        rows = self.run_query("--source", "dm", "--focus", "rejected")["results"]["dm"]
        self.assertEqual(rows["matchedUnits"], 3)
        self.assertEqual(len(rows["passages"]), 2)
        self.assertIn("rejected", rows["passages"][0]["text"])
        self.assertEqual(len(rows["passages"][1]["copies"]), 1)
        tiny = self.run_query("--budget", "1")
        self.assertEqual(tiny["passageChars"], 0)
        for group in tiny["results"].values():
            self.assertEqual(group["matchedUnits"], group["omittedUnits"])

    def test_preserve_quoted_markers_in_chat(self):
        quote = "[2025-03-01 11:03 AM] A: `%%` shield idea `%%`"
        self.write("Worldbuilding/Chats/Thread.md", quote)
        rows = self.run_query("--source", "discussion")["results"]["discussion"]["passages"]
        self.assertEqual([r["text"] for r in rows], [quote])

    def test_source_and_campaign_scope(self):
        self.write("Campaigns/Test/Chats/Chat.md", "shield")
        self.write("Campaigns/Test/Story.md", "---\ntags: [story]\n---\nshield")
        self.write("Campaigns/Test/Other.md", "---\ntags: [session-note]\ncampaign: other\n---\nshield")
        report = self.run_query("--campaign", "test")["results"]
        self.assertEqual(report["discussion"]["passages"][0]["type"], "chat")
        self.assertEqual(report["vault"]["passages"][0]["type"], "authored story")
        self.assertEqual(report["play"]["matchedUnits"], 2)
        self.assertEqual(self.run_query("--only", "transcript")["results"]["play"]["matchedUnits"], 1)
        self.assertEqual(self.run_query("--folder", self.recap)["results"]["play"]["matchedUnits"], 1)


if __name__ == "__main__":
    unittest.main()

