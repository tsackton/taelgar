import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import recording_manifest
import speaker_review
import transcription_io as file_io


class TranscriptionIOTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.path = Path(workspace.name) / "nested" / "output"

    def test_hash_and_replace_exact_binary_output(self):
        data = bytes(range(256)) * 5000
        file_io.atomic_write_bytes(self.path, data)
        self.assertEqual(file_io.sha256_file(self.path), hashlib.sha256(data).hexdigest())
        file_io.atomic_write_text(self.path, "é\n")
        self.assertEqual(self.path.read_bytes(), "é\n".encode("utf-8"))

    def test_manifest_and_speaker_output_keep_their_line_endings(self):
        with patch.object(recording_manifest.os, "linesep", "\r\n"):
            recording_manifest.atomic_write_text(self.path, "é\n")
            self.assertEqual(self.path.read_bytes(), "é\r\n".encode("utf-8"))
            speaker_review.atomic_write_json(self.path, {"label": "é"})
            self.assertEqual(self.path.read_bytes(), '{\n  "label": "é"\n}\n'.encode("utf-8"))

    def test_sync_or_replace_failure_preserves_previous_file_and_removes_temporary(self):
        file_io.atomic_write_text(self.path, "previous")
        for operation in ("fsync", "replace"):
            with self.subTest(operation=operation), patch.object(file_io.os, operation, side_effect=OSError):
                with self.assertRaises(OSError):
                    speaker_review.atomic_write_text(self.path, "changed")
                self.assertEqual(self.path.read_bytes(), b"previous")
                self.assertEqual(list(self.path.parent.iterdir()), [self.path])
