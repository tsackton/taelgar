#!/usr/bin/env python3

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


SCRIPT_PATH = Path(__file__).with_name("speaker_embeddings.py")
sys.path.insert(0, str(SCRIPT_PATH.parent))
SPEC = importlib.util.spec_from_file_location("speaker_embeddings", SCRIPT_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class SpeakerEmbeddingTests(unittest.TestCase):
    def test_review_plan_defaults_to_durable_cues(self) -> None:
        utterances = [
            {
                "id": "durable",
                "recordingId": "r1",
                "start": 1.0,
                "end": 3.0,
                "durationSeconds": 2.0,
                "wordCount": 5,
            },
            {
                "id": "short",
                "recordingId": "r1",
                "start": 4.0,
                "end": 4.8,
                "durationSeconds": 0.8,
                "wordCount": 2,
            },
        ]
        plan = MODULE.build_review_plan(
            utterances,
            minimum_duration_seconds=1.5,
            minimum_word_count=4,
        )
        self.assertEqual([item["id"] for item in plan], ["durable"])

    def test_reference_plan_uses_clip_hash_as_stable_id(self) -> None:
        manifest = {
            "schemaVersion": 1,
            "clips": [
                {"clipPath": "/tmp/one.m4a", "clipSha256": "abc"},
                {"clipPath": "/tmp/two.m4a", "clipSha256": "def"},
            ],
        }
        plan = MODULE.build_reference_plan(manifest)
        self.assertEqual([item["id"] for item in plan], ["abc", "def"])


class SpeakerEmbeddingCacheTests(unittest.TestCase):
    def setUp(self):
        try:
            self.np = MODULE.load_numpy_for_cache()
        except MODULE.SpeakerReviewError as exc:
            self.skipTest(str(exc))
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def checkpoint(self, command):
        np = self.np
        path = self.root / f"{command}.npz"
        source = path.with_suffix(".json")
        if command == "review":
            payload = {"schemaVersion": 1, "recordings": [{"id": "r"}],
                       "utterances": [{"id": "u", "recordingId": "r", "start": 0, "end": 2,
                                       "durationSeconds": 2, "wordCount": 4}]}
        else:
            payload = {"schemaVersion": 1, "clips": [{"clipPath": "unused", "clipSha256": "u"}]}
        source.write_text(json.dumps(payload))
        args = MODULE.build_parser().parse_args([command, str(source), "--output", str(path)])
        metadata = MODULE.base_metadata(
            source_type="speaker-review" if command == "review" else "reference-bank",
            source_path=source.resolve(), source_sha256=MODULE.sha256_file(source), model_name=args.model_name,
            model_source=args.model_source, planned_count=1,
        )
        if command == "review":
            metadata["selection"] = {"minimumDurationSeconds": args.minimum_duration_seconds,
                                     "minimumWordCount": args.minimum_word_count,
                                     "maximumDurationSeconds": args.maximum_duration_seconds,
                                     "contextSeconds": args.context_seconds}
        metadata.update(complete=False, completedCount=1, updatedAt="before")
        np.savez(path, ids=["u"], embeddings=np.array([[3, 4]], dtype=np.float32),
                 metadata_json=json.dumps(metadata))
        return args, path, metadata

    def test_resume_final_checkpoint_without_model_and_leave_complete_archive_untouched(self):
        for command in ("review", "reference-bank"):
            with self.subTest(command=command), patch.object(MODULE, "load_model") as model:
                args, path, before = self.checkpoint(command)
                run = MODULE.embed_review if command == "review" else MODULE.embed_reference_bank
                with patch.object(args, "model_name", "different"), self.assertRaisesRegex(
                        MODULE.SpeakerReviewError, "incompatible"):
                    run(args)
                self.assertEqual(run(args), 0)
                ids, vectors, repaired = MODULE.read_embedding_archive(self.np, path)
                self.assertEqual(repaired, {**before, "complete": True, "updatedAt": repaired["updatedAt"]})
                self.assertEqual(list(ids), ["u"])
                self.np.testing.assert_array_equal(vectors, [[3, 4]])
                self.assertEqual(vectors.dtype, self.np.float32)
                scored, _, _ = MODULE.load_embedding_cache(
                    self.np, path, source_type=before["sourceType"], source_sha256=before["sourceSha256"])
                self.np.testing.assert_allclose(scored["u"], [.6, .8])
                with patch.object(MODULE, "write_cache", side_effect=AssertionError("rewrote complete cache")):
                    self.assertEqual(run(args), 0)
                model.assert_not_called()

    def test_partial_checkpoint_keeps_only_missing_work_and_rejects_wrong_source(self):
        np = self.np
        args, path, metadata = self.checkpoint("reference-bank")
        plan = [{"id": "u"}, {"id": "missing"}]
        metadata["plannedCount"] = len(plan)
        MODULE.write_cache(np, path, plan, {"u": np.array([3, 4], dtype=np.float32)}, metadata)
        before = path.read_bytes()
        _, cached, pending = MODULE.prepare_output(args, metadata, plan)
        self.assertEqual(pending, [{"id": "missing"}])
        np.testing.assert_array_equal(cached["u"], [3, 4])
        self.assertFalse(MODULE.read_embedding_archive(np, path)[2]["complete"])
        with self.assertRaisesRegex(MODULE.SpeakerReviewError, "incompatible"):
            MODULE.prepare_output(args, dict(metadata, sourceSha256="different"), plan)
        with self.assertRaisesRegex(MODULE.SpeakerReviewError, "outside"):
            MODULE.prepare_output(args, metadata, [{"id": "other"}])
        self.assertEqual(path.read_bytes(), before)

    def test_scoring_and_resume_reject_invalid_vectors_before_use_or_repair(self):
        np = self.np
        args, path, metadata = self.checkpoint("reference-bank")
        for vector in ([0, 0], [np.nan, 0], [0, np.inf], [-np.inf, 0]):
            with self.subTest(vector=vector):
                np.savez(path, ids=["u"], embeddings=[vector], metadata_json=json.dumps(metadata))
                with patch.object(MODULE, "write_cache") as write, self.assertRaisesRegex(
                        MODULE.SpeakerReviewError, "zero|nonfinite"):
                    MODULE.prepare_output(args, metadata, [{"id": "u"}])
                write.assert_not_called()
                for entries in ({}, {"metadata_json": json.dumps(dict(metadata, complete=True))}):
                    np.savez(path, ids=["u"], embeddings=[vector], **entries)
                    with self.assertRaisesRegex(MODULE.SpeakerReviewError, "zero|nonfinite"):
                        MODULE.load_embedding_cache(np, path, source_type=metadata["sourceType"],
                                                    source_sha256=metadata["sourceSha256"], allow_legacy=True)

    def test_invalid_encoder_output_is_rejected_before_checkpoint(self):
        np = self.np
        torch, classifier = MagicMock(), MagicMock()
        output = classifier.encode_batch.return_value.detach.return_value.cpu.return_value
        signal = np.array([.1, .2], dtype=np.float32)
        for row in ([np.nan, 1], [np.inf, 2], [0, 0]):
            with self.subTest(row=row), self.assertRaisesRegex(MODULE.SpeakerReviewError, "zero|nonfinite"):
                output.numpy.return_value = np.array([row])
                MODULE.encode_signals(np, torch, classifier, [signal], "cpu")
        output.numpy.return_value = np.array([[3, 4]])
        encoded = MODULE.encode_signals(np, torch, classifier, [signal], "cpu")
        np.testing.assert_allclose(encoded, [[.6, .8]])
        self.assertEqual(encoded.dtype, np.float32)


if __name__ == "__main__":
    unittest.main()
