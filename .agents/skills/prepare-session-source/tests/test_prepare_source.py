from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
import yaml
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from prepare_source import (  # noqa: E402
    SOURCE_TYPE_NARRATIVE,
    SOURCE_TYPE_TRANSCRIPT,
    infer_source_audio_path,
    resolve_source_audio_path,
    validate_config,
)


class PrepareSourceTest(unittest.TestCase):
    def test_preserves_incomplete_dr_dates_and_checks_complete_dates(self):
        config = dict(sourceType=SOURCE_TYPE_NARRATIVE, sourcePath="recap.md", participantsPath="party.yaml",
                      campaign="test", sessionNumber=1, realWorldDate="2024-02-29")
        for value in (None, "", "unknown", "1716-02", "1716-02-28"):
            self.assertEqual(validate_config(dict(config, drStart=value))["drStart"], value)
        for value in ("1716-02-29", "1716-13", "not a date"):
            with self.assertRaises(SystemExit):
                validate_config(dict(config, drEnd=value))

    def test_prepares_decimal_session_bundle_from_external_config(self) -> None:
        scratch = self.make_workspace()
        workspace = scratch / "vault"
        directory = workspace / "_sessions" / "cleenseau"
        directory.mkdir(parents=True)
        (workspace / "_tools/Config").mkdir(parents=True, exist_ok=True)
        (workspace / "_tools/Config/campaign-registry.json").write_text('{"clee":"Index.md"}')
        (workspace / "Index.md").write_text(
            "---\nname: Cleenseau\nsessionBundleDirectory: _sessions/cleenseau\n---\n"
        )
        # The external config resolves against the vault that owns the script.
        helper = workspace / ".agents/skills/prepare-session-source/scripts/prepare_source.py"
        helper.parent.mkdir(parents=True)
        shutil.copyfile(SKILL_ROOT / "scripts" / helper.name, helper)
        shared_scripts = workspace / "_tools/Scripts"
        shared_scripts.mkdir(parents=True, exist_ok=True)
        scripts = SKILL_ROOT.parents[2] / "_tools/Scripts"
        shutil.copytree(scripts / "taelgar", shared_scripts / "taelgar")
        shutil.copyfile(scripts / "tests/fixtures/dr-calendar.json", workspace / "_tools/Config/Calendar Definitions.json")
        shutil.copyfile(scripts / "participant_roster.py", shared_scripts / "participant_roster.py")
        source_path = workspace / "email.md"
        source_path.write_text("First turn.\n\nSecond turn.\n", encoding="utf-8")
        participants_path = workspace / "participants.yaml"
        participants_path.write_text(
            "participants:\n- name: Mike Sackton\n  gameRole: DM\n", encoding="utf-8"
        )
        config_path = scratch / "source-prep.yaml"
        config_path.write_text(
            f"sourcePath: {source_path.as_posix()}\n"
            "sourceType: narrative\n"
            "campaign: clee\n"
            "sessionNumber: '12.10'\n"
            "realWorldDate: '2024-02-16'\n"
            "drStart: '1749-09-16'\n"
            "drEnd: null\n"
            f"participantsPath: {participants_path.as_posix()}\n"
            "narrativeUnit: paragraph\n",
            encoding="utf-8",
        )

        result = subprocess.run(
            [sys.executable, str(helper),
             "--config", str(config_path), "--prefix", "cleenseau"],
            capture_output=True, text=True, check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        cleaned = directory / "cleenseau-012.10" / "cleaned"
        self.assertTrue((cleaned / "cleenseau-012.10-session.yaml").exists())
        manifest = yaml.safe_load((cleaned / "cleenseau-012.10-session.yaml").read_text())
        self.assertEqual(manifest["campaign"], "clee")
        self.assertEqual(manifest["sessionNumber"], "12.10")
        self.assertEqual(manifest["drStart"], "1749-09-16")
        self.assertIsNone(manifest["drEnd"])
        self.assertIn(
            "[u0002] Second turn.",
            (cleaned / "cleenseau-012.10-source-prepared.md").read_text(encoding="utf-8"),
        )

    def test_registered_id_preserves_existing_bundle_on_rerun(self) -> None:
        vault = self.make_workspace()
        directory = vault / "_sessions" / "long-directory"
        directory.mkdir(parents=True)
        (vault / "_tools/Config").mkdir(parents=True, exist_ok=True)
        (vault / "_tools/Config/campaign-registry.json").write_text('{"short":"Game.md"}')
        (vault / "Game.md").write_text("---\nname: Game\nsessionBundleDirectory: _sessions/long-directory\n---\n")
        (vault / "input.md").write_text("First turn.\n")
        (vault / "participants.yaml").write_text("participants:\n- name: Tim\n  gameRole: DM\n")
        old = directory / "old-game-012.1" / "cleaned"
        old.mkdir(parents=True)
        manifest = old / "historical-spelling-012.1-session.yaml"
        manifest.write_text("scope: session\ncampaign: Old Game\nsessionNumber: '12.1'\n")
        config = vault / "source.yaml"
        config.write_text(yaml.safe_dump({
            "sourcePath": str(vault / "input.md"), "sourceType": "narrative",
            "campaign": "short", "sessionNumber": "12.1", "narrativeUnit": "paragraph",
            "realWorldDate": "2024-02-16",
            "participantsPath": str(vault / "participants.yaml"),
        }))
        result = subprocess.run([sys.executable, str(SKILL_ROOT / "scripts" / "prepare_source.py"),
                                 "--config", str(config), "--force"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(yaml.safe_load(manifest.read_bytes())["campaign"], "short")
        self.assertFalse((directory / "short-012.1").exists())
        self.assertEqual(list(old.glob("*-session.yaml")), [manifest])
        self.assertTrue((old / "historical-spelling-012.1-source-prepared.md").is_file())

    def make_workspace(self) -> Path:
        tmpdir = Path(tempfile.mkdtemp(prefix="prepare-source-test."))
        self.addCleanup(lambda: shutil.rmtree(tmpdir, ignore_errors=True))
        return tmpdir

    def test_infers_source_audio_path_from_transcript_suffix(self) -> None:
        workspace = self.make_workspace()
        transcript_path = workspace / "GMT20260603-004350_Recording.transcript.vtt"
        audio_path = workspace / "GMT20260603-004350_Recording.m4a"
        transcript_path.write_text("WEBVTT\n", encoding="utf-8")
        audio_path.write_bytes(b"audio")

        self.assertEqual(infer_source_audio_path(transcript_path), audio_path.resolve())

    def test_infers_source_audio_path_from_matching_stem(self) -> None:
        workspace = self.make_workspace()
        transcript_path = workspace / "session-source.vtt"
        audio_path = workspace / "session-source.mp3"
        transcript_path.write_text("WEBVTT\n", encoding="utf-8")
        audio_path.write_bytes(b"audio")

        self.assertEqual(infer_source_audio_path(transcript_path), audio_path.resolve())

    def test_resolve_source_audio_path_uses_explicit_config_path(self) -> None:
        workspace = self.make_workspace()
        transcript_path = workspace / "session-source.vtt"
        audio_path = workspace / "recordings" / "session-audio.wav"
        audio_path.parent.mkdir()
        transcript_path.write_text("WEBVTT\n", encoding="utf-8")
        audio_path.write_bytes(b"audio")

        self.assertEqual(
            resolve_source_audio_path(
                source_path=transcript_path,
                configured_path=str(audio_path),
                source_type=SOURCE_TYPE_TRANSCRIPT,
            ),
            audio_path.resolve(),
        )

    def test_resolve_source_audio_path_skips_inference_for_non_transcripts(self) -> None:
        workspace = self.make_workspace()
        source_path = workspace / "session-notes.md"
        audio_path = workspace / "session-notes.m4a"
        source_path.write_text("Notes.\n", encoding="utf-8")
        audio_path.write_bytes(b"audio")

        self.assertIsNone(
            resolve_source_audio_path(
                source_path=source_path,
                configured_path=None,
                source_type=SOURCE_TYPE_NARRATIVE,
            )
        )


if __name__ == "__main__":
    unittest.main()
