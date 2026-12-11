#!/usr/bin/env python3
"""Prepare evidence packets and finalize prevalidated Taelgar lint batches."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
from hashlib import sha256 as _sha256
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

import generate_language_pronunciation_analogues as pronunciation
import generate_worldbuilding_discussion_index as discussion
from lint_json import pretty_json
from lint_note_common import scalar_text as _text
from taelgar import lint_reports
from taelgar.lint_targets import (
    BatchError,
    canonical_state_value,
    lint_target_exclusion,
    objectively_lintable_note,
    relative_note_path,
    valid_completion_pair,
    write_private_bytes,
)
from taelgar.lint_yaml import parse_timestamp
import validate_taelgar_note as lint


SCHEMA_VERSION = 4
DECISION_SCHEMA_VERSION = 6
WORKSPACE_SCHEMA_VERSION = 2
DEFAULT_MAX_TOKENS = 40_000
ESTIMATED_CHARACTERS_PER_TOKEN = 3
DM_DOSSIER_SCHEMA_VERSION = 1
LANGUAGE_GUIDANCE_SCHEMA_VERSION = pronunciation.SCHEMA_VERSION
LANGUAGE_GUIDANCE_PATH = pronunciation.OUTPUT_PATH
SELF_REVIEW_KEYS = ("evidenceAndVerdict", "privacySanity", "candidateValidation")
EDITORIAL_VERDICTS = ("Sufficient", "Sufficient, worth expanding", "Underdeveloped")
COMPLETION_FIELDS = ("lintedAt", "lintVersion")
PRIVACY_VISIBILITY_FIELDS = ("knownTo", "excludePublish", "audience", "dm_owner", "dm_notes")
REVIEW_CATEGORIES = (
    "completion_lifecycle", "frontmatter_formatting", "metadata", "persistent_metadata",
    "body_prose", "private_or_visibility_sensitive", "non_lint_status", "custom_syntax",
)
TARGETED_REVIEW_CATEGORIES = frozenset(REVIEW_CATEGORIES[2:])
BODY_EDIT_BASES = {
    "objective_typo", "objective_punctuation", "objective_duplication", "objective_grammar",
    "source_correction",
}
SHARED_NONPUBLIC_DISPOSITIONS = {
    "redundant_with_public", "public_adoption_candidate", "dm_only", "speculative_or_unresolved",
    "source_pointer", "no_useful_material",
}
DM_SOURCE_DISPOSITIONS = {"matching", "not_matching"}
DM_RECOVERY_DISPOSITIONS = {
    "not_applicable", "no_recoverable_material", "public_candidate", "private_candidate",
}
SECRET_RECOVERY_DISPOSITIONS = {
    "no_recoverable_material", "public_candidate", "private_candidate", "speculative_or_unresolved",
}
RECOVERY_CANDIDATES = {"public_candidate", "private_candidate"}
POSITIVE_DM_NOTES = {"color", "important"}
OPEN_SHARED_NONPUBLIC_RULES = {
    "redundant_with_public": "editorial.shared_material_redundant",
    "public_adoption_candidate": "editorial.public_material_candidate",
}
EXPANSION_CERTAINTIES = {"established", "reported", "assumed", "provisional", "uninvented"}
DISCUSSION_RESEARCH_ROUTE = (
    "- Discussion research: multiple indexed Worldbuilding notes discuss this subject. "
    "Use `_tools/Scripts/generate_worldbuilding_discussion_index.py --query` with this note's "
    "path before developing the missing material."
)
LEGACY_DISCUSSION_RESEARCH_ROUTE = DISCUSSION_RESEARCH_ROUTE.replace("index.py", "index.rb")


def sha256(text: str | bytes) -> str:
    return _sha256(text.encode("utf-8") if isinstance(text, str) else text).hexdigest()


def file_sha256(path: Path) -> str:
    digest = _sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _list(value) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return list(value.items())
    return [value]


def _dig(value, *keys):
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _ordered_unique(values):
    return list(dict.fromkeys(values))


def _normalize_newlines(text: str) -> str:
    return text.rstrip("\n") + "\n"


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _read_json(path: Path) -> dict:
    return json.loads(lint.read_text(path))


def _write_private_json(path: Path, document: dict) -> None:
    write_private_bytes(path, pretty_json(document).encode("utf-8"))


def canonical_review_value(value):
    if isinstance(value, dict):
        fields = {str(key): item for key, item in value.items()}
        return {key: canonical_review_value(fields[key]) for key in sorted(fields)}
    if isinstance(value, list):
        return [canonical_review_value(item) for item in value]
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def review_frontmatter(note):
    data = {key: value for key, value in note.data.items() if key not in COMPLETION_FIELDS}
    data["tags"] = [tag for tag in _list(data.get("tags")) if _text(tag) != "status/check/lint"]
    return canonical_review_value(data)


def non_lint_statuses(note) -> list[str]:
    return sorted(tag for tag in note.tags if tag.startswith("status/") and tag != "status/check/lint")


def body_without_lint(note) -> str:
    return _normalize_newlines(note.body_without_lint)


def body_without_persistent_lint_metadata(note) -> str:
    return _normalize_newlines(note.article_body)


def persistent_lint_metadata(note) -> list[str]:
    return [note.text[start:end] for start, end in note.persistent_spans]


def sensitive_content(note) -> tuple[list[str], list[str]]:
    body = body_without_lint(note)
    scoped = [match[0] for match in lint.SCOPED_CONTENT_BLOCK_PATTERN.finditer(body)]
    comments = [
        segment for segment in re.findall(r"%%(.*?)%%", body, re.S)
        if not re.match(r"\^(?:Lint|Metadata|povNotes|End)(?::|$)", segment.strip())
    ]
    return scoped, comments


def shared_nonpublic_units(note) -> list[dict]:
    body = body_without_persistent_lint_metadata(note)
    units = [
        shared_nonpublic_unit("Campaign:none", match[0])
        for match in lint.SCOPED_CONTENT_BLOCK_PATTERN.finditer(body)
        if match[0].startswith("%%^Campaign:none%%")
    ]
    without_private = lint.SCOPED_CONTENT_BLOCK_PATTERN.sub(
        lambda match: "" if match[0].startswith("%%^Campaign:none%%") else match[0], body,
    )
    for match in re.finditer(r"%%(.*?)%%", without_private, re.S):
        payload = match[1].strip()
        if payload and not payload.startswith(("SECRET", "^")) and any(c.isalnum() for c in payload):
            units.append(shared_nonpublic_unit("comment", match[0]))
    return units


def shared_nonpublic_unit(kind: str, text: str) -> dict:
    return {"kind": kind, "contentSha256": sha256(text)}


def shared_nonpublic_review_template(note) -> list[dict]:
    return [dict(unit, disposition="review_required", summary=None) for unit in shared_nonpublic_units(note)]


def secret_units(note) -> list[dict]:
    body = body_without_persistent_lint_metadata(note)
    return [
        {"kind": "SECRET", "ordinal": ordinal, "contentSha256": sha256(match[0])}
        for ordinal, match in enumerate(re.finditer(r"%%SECRET\b.*?%%", body, re.S), 1)
    ]


def secret_review_template(note) -> list[dict]:
    return [dict(unit, disposition="review_required", summary=None, candidate=None) for unit in secret_units(note)]


def dm_notes_review_template(record: dict) -> dict:
    required = _dig(record, "deterministic", "reviewGates", "dmNotes", "required") is True
    clusters = _list(_dig(record, "dmEvidence", "clusters")) if required else []
    return {
        "required": required,
        "clusterReviews": [
            {
                "clusterId": cluster["id"], "disposition": "review_required", "summary": None,
                "recovery": "review_required", "chatSummary": None, "candidate": None,
            }
            for cluster in clusters
        ],
    }


def self_review_template() -> dict:
    return {"complete": False, **dict.fromkeys(SELF_REVIEW_KEYS, False), "notes": None}


def dm_cluster_sources(record: dict, cluster_id: str) -> list[str]:
    clusters = _list(_dig(record, "dmEvidence", "clusters"))
    cluster = next((item for item in clusters if item.get("id") == cluster_id), None)
    return sorted(_list(cluster.get("sourcePaths"))) if cluster else []


def dm_note_wikilink(path: str) -> str:
    return f"[[{path.removesuffix('.md')}]]"


def dm_note_wikilink_pattern(path: str) -> str:
    return r"\[\[" + re.escape(path.removesuffix(".md")) + r"(?:\.md)?(?:\|[^\]\r\n]+)?\]\]"


def markdown_list_contains_wikilink(text: str, path: str) -> bool:
    pattern = re.compile(r"\s*-\s+" + dm_note_wikilink_pattern(path) + r"(?:\s.*)?")
    return any(pattern.fullmatch(line.rstrip("\n")) for line in lint.source_lines(_text(text)))


def recovery_destination_marker(disposition: str) -> str:
    return "Destination: public" if disposition == "public_candidate" else "Destination: private"


def populated_documented_value(value) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return bool(value)
    return True


def documented_name_identity(entry: dict) -> list:
    return [canonical_review_value(entry.get(key)) for key in ("name", "role")]


def semantic_body_for_edit_declaration(note) -> str:
    return _normalize_newlines(re.sub(r"[ \t]+(?=\r?$)", "", body_without_persistent_lint_metadata(note), flags=re.M))


def custom_syntax_lines(note) -> list[str]:
    ignored = re.compile(r"%%\^(?:Lint|Metadata|povNotes|End)(?::|%%|$)")
    syntax = re.compile(r"%%\^(?:Campaign|Date):|%%SECRET|!\[\[|>\s*\[!|^```|^~~~|\$=|\((?:DR|POV)::")
    return [
        line for line in lint.source_lines(body_without_lint(note))
        if not ignored.match(line.strip()) and syntax.search(line.strip())
    ]


def classify_change(before_text: str, after_text: str) -> dict:
    before = lint.ParsedNote("before.md", before_text)
    after = lint.ParsedNote("after.md", after_text)
    categories = []
    if completion_state(before) != completion_state(after):
        categories.append("completion_lifecycle")
    if review_frontmatter(before) != review_frontmatter(after):
        categories.append("metadata")
    elif before.frontmatter_lines != after.frontmatter_lines:
        categories.append("frontmatter_formatting")
    if persistent_lint_metadata(before) != persistent_lint_metadata(after):
        categories.append("persistent_metadata")
    if body_without_persistent_lint_metadata(before) != body_without_persistent_lint_metadata(after):
        categories.append("body_prose")
    privacy_changed = any(
        canonical_review_value(before.data.get(field)) != canonical_review_value(after.data.get(field))
        for field in PRIVACY_VISIBILITY_FIELDS
    )
    if privacy_changed or sensitive_content(before) != sensitive_content(after):
        categories.append("private_or_visibility_sensitive")
    if non_lint_statuses(before) != non_lint_statuses(after):
        categories.append("non_lint_status")
    if custom_syntax_lines(before) != custom_syntax_lines(after):
        categories.append("custom_syntax")
    if not categories and before_text != after_text:
        categories.append("completion_lifecycle")
    return {
        "level": "targeted" if TARGETED_REVIEW_CATEGORIES.intersection(categories) else "mechanical",
        "categories": categories,
    }


def introduced_whitespace_errors(before_text: str, after_text: str) -> list[str]:
    # Compare outside the vault so Git cannot apply the vault's Markdown filter.
    with tempfile.TemporaryDirectory(prefix="taelgar-lint-whitespace-") as location:
        directory = Path(location)
        before = directory / "before.md"
        after = directory / "after.md"
        before.write_bytes(before_text.encode("utf-8"))
        after.write_bytes(after_text.encode("utf-8"))
        process = subprocess.run(
            ["git", "diff", "--no-index", "--check", "--no-ext-diff", "--", str(before), str(after)],
            cwd=directory, capture_output=True, encoding="utf-8", errors="replace", check=False,
        )
    if process.returncode not in (0, 1) and (not process.stdout or process.stderr):
        raise BatchError(f"Whitespace preflight failed: {process.stderr.strip()}")
    diagnostic = re.compile(r":\d+: (?:trailing whitespace|space before tab|new blank line at EOF)")
    return [line for line in process.stdout.splitlines(keepends=True) if diagnostic.search(line)]


def completion_state(note) -> dict:
    report = note.lint_report
    if report and report.boundary_error:
        raise BatchError(f"Cannot safely replace Lint report in {note.path}: {report.boundary_error}")
    return {
        **completion_identity(note),
        "lintTagged": "status/check/lint" in note.tags,
        "lintBlockCount": int(report is not None),
        "lintBlockSha256": sha256(note.body[report.start:report.end]) if report else None,
    }


def completion_identity(note) -> dict:
    return {field: canonical_state_value(note.data.get(field)) for field in COMPLETION_FIELDS}


def lintable_path(path: str) -> bool:
    return lint_target_exclusion(path) is None


def ensure_lintable_path(path: str) -> None:
    exclusion = lint_target_exclusion(path)
    if exclusion:
        raise BatchError(
            "Notes under dot directories, underscore directories, or Worldbuilding are outside "
            f"Taelgar Note Linter scope (matched {exclusion}): {path}"
        )


def ensure_objectively_lintable_note(note) -> None:
    if not objectively_lintable_note(note):
        raise BatchError(
            f"Note has no authored body candidate after objective blank-stub screening and is not lintable: {note.path}"
        )


def estimated_input_tokens(record: dict) -> int:
    size = int(_dig(record, "file", "bytes") or 0)
    packet = {**record, "candidateRelativePath": f"candidates/{record['path']}", "estimatedInputTokens": 0}
    packet_size = len(pretty_json(packet).encode("utf-8")) - 1 + 256
    serialized = math.ceil((size + packet_size) / ESTIMATED_CHARACTERS_PER_TOKEN)
    return (
        serialized + len(_list(_dig(record, "dmEvidence", "clusters"))) * 300
        + len(_list(_dig(record, "freshness", "candidates"))) * 150
        + len(_list(_dig(record, "deterministic", "findings"))) * 40
    )


def _absolute_path(path: Path) -> Path:
    return Path(os.path.abspath(Path(path).expanduser()))


def ensure_external_review_dir(root: Path, path: Path) -> Path:
    expanded = _absolute_path(path)
    if expanded.resolve().is_relative_to(Path(root).resolve()):
        raise BatchError(f"Review workspace must be outside the vault: {expanded}")
    return expanded


class GitBaselineResolver:
    def __init__(self, root: Path):
        self.root = _absolute_path(root)
        self._cache = {}

    def resolve(self, note) -> dict:
        value = canonical_state_value(note.data.get("lintedAt"))
        if value:
            try:
                parse_timestamp(value)
            except ValueError:
                pass
            else:
                state = completion_identity(note)
                key = (note.path, *state.values())
                if key not in self._cache:
                    self._cache[key] = self._completion_state_commit(note.path, value, state)
                completion_ref = self._cache[key]
                if completion_ref:
                    return {"ref": completion_ref, "kind": "lint_state_commit"}
                if value not in self._cache:
                    self._cache[value] = self._git("rev-list", "-1", f"--before={value}", "HEAD").strip() or None
                time_ref = self._cache[value]
                return {"ref": time_ref, "kind": "timestamp_commit" if time_ref else None}
        return {"ref": None, "kind": None}

    def _completion_state_commit(self, path: str, linted_at: str, state: dict):
        commits = self._git("log", "--format=%H", "--reverse", f"--since={linted_at}", "--", path)
        for commit in lint.source_lines(commits):
            text = self._git("show", f"{commit.strip()}:{path}")
            if completion_identity(lint.ParsedNote(path, text)) == state:
                return commit.strip()
        return None

    def _git(self, *arguments: str) -> str:
        process = subprocess.run(
            ["git", *arguments], cwd=self.root, capture_output=True,
            encoding="utf-8", errors="replace", check=False,
        )
        if process.returncode:
            raise BatchError(f"Git command failed: {process.stderr.strip()}")
        return process.stdout


class DMEvidenceDossier:
    CONTEXT_RADIUS = 2
    NEAR_DUPLICATE_THRESHOLD = 0.8

    def __init__(self, root: Path):
        self.root = _absolute_path(root)

    def build(self, sources) -> dict:
        records = [self._build_source(source) for source in sorted(_list(sources), key=lambda source: source["path"])]
        matches = Counter(kind for source in records for kind in source["matchKinds"])
        contexts = [context for source in records for context in source["contexts"]]
        return {
            "schemaVersion": DM_DOSSIER_SCHEMA_VERSION,
            "generatedBy": "mechanical",
            "sourceCount": len(records),
            "matchCount": sum(len(source["matchedLines"]) for source in records),
            "matchTypeCounts": dict(sorted(matches.items())),
            "sources": records,
            "clusters": self._cluster_contexts(contexts),
        }

    def _build_source(self, source: dict) -> dict:
        path = source["path"]
        lines = lint.source_lines(lint.read_text(self.root / path))
        matched_lines = sorted({int(line) for line in _list(source.get("lines")) if int(line) > 0})
        merged = []
        for line in matched_lines:
            start = max(1, line - self.CONTEXT_RADIUS)
            end = min(len(lines), line + self.CONTEXT_RADIUS)
            if merged and start <= merged[-1][1] + 1:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        contexts = []
        for ordinal, (start, end) in enumerate(merged, 1):
            text = "".join(lines[start - 1:end])
            contexts.append({
                "id": sha256(f"{path}:{start}:{end}")[:12],
                "path": path, "ordinal": ordinal, "startLine": start, "endLine": end,
                "text": text, "contentSha256": sha256(text),
                "normalizedSha256": sha256(self._normalize_context(text)),
            })
        return {
            "path": path, "sourceFamily": Path(path).parent.as_posix(),
            "modifiedAt": source.get("modifiedAt"), "matchKinds": sorted(set(_list(source.get("matchKinds")))),
            "matchedLines": matched_lines, "contexts": contexts,
        }

    def _cluster_contexts(self, contexts: list[dict]) -> list[dict]:
        groups = []
        for context in sorted(contexts, key=lambda item: (item["path"], item["startLine"])):
            normalized = self._normalize_context(context["text"])
            tokens = set(re.findall(r"[^\W_]+", normalized))
            for group in groups:
                if group["normalized"] == normalized or self._jaccard(group["tokens"], tokens) >= self.NEAR_DUPLICATE_THRESHOLD:
                    group["contexts"].append(context)
                    break
            else:
                groups.append({"normalized": normalized, "tokens": tokens, "contexts": [context]})
        output = []
        fields = ("id", "path", "ordinal", "startLine", "endLine", "contentSha256")
        for ordinal, group in enumerate(groups, 1):
            items = group["contexts"]
            distinct = {self._normalize_context(context["text"]) for context in items}
            kind = "single" if len(items) == 1 else "exact" if len(distinct) == 1 else "near"
            output.append({
                "id": f"dm-cluster-{ordinal:03d}",
                "duplicateKind": kind,
                "sourcePaths": sorted({context["path"] for context in items}),
                "contextCount": len(items),
                "contexts": [{field: context[field] for field in fields} for context in items],
            })
        return output

    @staticmethod
    def _normalize_context(text: str) -> str:
        unlinked = re.sub(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]", r"\1", text)
        return " ".join(re.sub(r"[^\w'\s]|_", " ", unlinked).lower().split())

    @staticmethod
    def _jaccard(left: set, right: set) -> float:
        union = left | right
        return len(left & right) / len(union) if union else 0.0


class LanguageGuidance:
    def __init__(self, root: Path):
        root = _absolute_path(root)
        path = root / LANGUAGE_GUIDANCE_PATH
        if not path.is_file():
            raise BatchError(f"Generated language guidance is missing: {LANGUAGE_GUIDANCE_PATH}")
        try:
            self.data = _read_json(path)
        except json.JSONDecodeError as error:
            raise BatchError(f"Generated language guidance is invalid JSON: {error}") from error
        if (
            self.data.get("schemaVersion") != LANGUAGE_GUIDANCE_SCHEMA_VERSION
            or not isinstance(self.data.get("families"), list)
            or not isinstance(self.data.get("languages"), list)
        ):
            raise BatchError("Generated language guidance uses an unsupported schema.")
        source_path = self.data["sourcePath"]
        source = root / source_path
        if not source.is_file():
            raise BatchError(f"Language guidance source is missing: {source_path}")
        if source.stat().st_mtime_ns > path.stat().st_mtime_ns:
            raise BatchError(f"Generated language guidance is stale; regenerate it because {source_path} is newer.")
        self.reference = {
            "path": LANGUAGE_GUIDANCE_PATH, "schemaVersion": LANGUAGE_GUIDANCE_SCHEMA_VERSION,
            "sha256": file_sha256(path), "sourcePath": source_path,
            "sourceSha256": self.data["sourceSha256"],
        }

    def for_note(self, note) -> dict:
        values = [
            note.path, note.data.get("name"), *_list(note.data.get("aliases")),
            note.data.get("ancestry"), note.data.get("species"),
        ]
        values.extend(entry.get("language") for entry in note.name_entries if isinstance(entry, dict))
        haystack = "\n".join(_text(value) for value in values if value is not None)
        selected = []
        for entry in self.data["languages"] + self.data["families"]:
            matches = [term for term in entry["lookupTerms"] if pronunciation.lookup_match(haystack, term)]
            if matches:
                selected.append(dict(entry, matchedLookupTerms=matches))
        return {"sidecar": self.reference, "entries": selected}


class PreparationNote(lint.ParsedNote):
    """Keep the original byte hash even when invalid UTF-8 must be scrubbed."""

    def __init__(self, path: str, data: bytes, mtime: datetime):
        self.file_info = {
            "sha256": sha256(data), "bytes": len(data), "modifiedAt": mtime.isoformat(timespec="microseconds"),
        }
        super().__init__(path, data)

    @classmethod
    def read(cls, root: Path, path: str) -> PreparationNote:
        absolute = Path(root) / path
        if not absolute.is_file():
            raise BatchError(f"Note does not exist: {path}")
        try:
            with absolute.open("rb") as stream:
                data = stream.read()
                seconds, nanoseconds = divmod(os.fstat(stream.fileno()).st_mtime_ns, 1_000_000_000)
                mtime = datetime.fromtimestamp(seconds).astimezone().replace(microsecond=nanoseconds // 1_000)
        except (FileNotFoundError, IsADirectoryError) as error:
            raise BatchError(f"Note does not exist: {path}") from error
        return cls(path, data, mtime)

    @classmethod
    def read_paths(cls, root: Path, paths) -> list[PreparationNote]:
        notes = []
        for path in sorted({relative_note_path(root, path) for path in paths}):
            ensure_lintable_path(path)
            notes.append(cls.read(root, path))
        return notes


class Preparer:
    def __init__(self, *, root: Path, force_dm_notes_review: bool = False):
        self.root = _absolute_path(root)
        self.force_dm_notes_review = force_dm_notes_review
        self._baselines = GitBaselineResolver(self.root)
        self._dm_dossiers = DMEvidenceDossier(self.root)
        self._language_guidance = LanguageGuidance(self.root)

    def prepare(self, paths) -> dict:
        return self.prepare_notes(PreparationNote.read_paths(self.root, paths))

    def prepare_notes(self, notes: list[PreparationNote]) -> dict:
        if not notes:
            raise BatchError("No notes were selected.")
        for note in notes:
            ensure_objectively_lintable_note(note)
        self._index = lint.NoteIndex(self.root, notes={note.path: note for note in notes})
        self._validator = lint.Validator(
            root=self.root, check_links=True, index=self._index,
            force_dm_notes_review=self.force_dm_notes_review,
        )
        self._freshness_scanners = {}
        self._validator.preload_dm_notes(notes)
        return {
            "schemaVersion": SCHEMA_VERSION, "validatorVersion": lint.VERSION,
            "forcedReviewGates": ["dmNotes"] if self.force_dm_notes_review else [],
            "generatedAt": _now(), "root": str(self.root),
            "languageGuidance": self._language_guidance.reference,
            "notes": [self._prepare_note(note) for note in notes],
        }

    def _prepare_note(self, note) -> dict:
        report = self._validator.validate_note(note)
        freshness = self._freshness_for(note, report)
        sources = self._validator.dm_sources(note)
        evidence = self._dm_dossiers.build(sources)
        guidance = self._language_guidance.for_note(note)
        dm_freshness = self._dm_freshness_for(note, sources)
        return {
            "path": note.path, "file": note.file_info, "priorCompletionState": completion_state(note),
            "routing": self._routing_for(note, freshness, dm_freshness, report), "deterministic": report,
            "freshness": freshness, "dmFreshness": dm_freshness, "dmEvidence": evidence,
            "languageGuidance": guidance,
            "evidenceSummary": {
                "freshnessCandidates": len(_list(freshness.get("candidates"))), "dmSources": len(sources),
                "dmClusters": len(evidence["clusters"]), "languageEntries": len(guidance["entries"]),
            },
        }

    def _freshness_for(self, note, report: dict) -> dict:
        linted_at = note.data.get("lintedAt")
        if linted_at is None or linted_at is False:
            return {"baselineRef": None, "candidates": [], "skipped": "The note has no prior lint timestamp."}
        baseline = self._baselines.resolve(note)
        ref = baseline["ref"]
        if not ref:
            return {
                "baselineRef": None, "baselineKind": None, "candidates": [],
                "skipped": "The prior lint timestamp is invalid or predates Git history.",
            }
        if ref not in self._freshness_scanners:
            self._freshness_scanners[ref] = lint.FreshnessScanner(root=self.root, index=self._index, baseline_ref=ref)
        evidence = self._freshness_scanners[ref].scan(report, linted_at=canonical_state_value(linted_at), target=note)
        return dict(evidence, baselineKind=baseline["kind"])

    @staticmethod
    def _dm_freshness_for(note, sources) -> dict:
        linted_at = canonical_state_value(note.data.get("lintedAt"))
        candidates = []
        outcome = {"basis": "filesystem_mtime", "candidates": candidates}
        if not linted_at:
            return outcome
        try:
            lint_time = parse_timestamp(linted_at)
            for source in sources:
                path = _text(source.get("path"))
                modified_at = _text(source.get("modifiedAt"))
                if path.startswith("_DM_/") and parse_timestamp(modified_at) > lint_time:
                    candidates.append({
                        "path": path, "modifiedAt": modified_at,
                        "matchKinds": _ordered_unique(_list(source.get("matchKinds"))),
                    })
        except ValueError:
            return dict(outcome, candidates=[], skipped="The prior lint timestamp is invalid.")
        return dict(outcome, candidates=sorted(candidates, key=lambda item: item["path"]))

    @staticmethod
    def _routing_for(note, freshness: dict, dm_freshness: dict, report: dict) -> dict:
        prior_version = canonical_state_value(note.data.get("lintVersion"))
        candidates = freshness.get("candidates", [])
        if note.data.get("lintedAt") is None or prior_version is None:
            reason = "unlinted"
        elif prior_version != lint.VERSION:
            reason = "stale_linter_version"
        elif int(_dig(report, "summary", "errors") or 0) > 0:
            reason = "deterministic_error"
        elif dm_freshness.get("candidates"):
            reason = "newer_private_dm_evidence"
        elif any(candidate.get("mentionChanged") for candidate in candidates):
            reason = "newer_mention_changed"
        elif candidates:
            reason = "newer_source_mentions_subject"
        else:
            reason = "current_with_no_newer_invention_candidate"
        return {
            "reviewRecommended": reason != "current_with_no_newer_invention_candidate",
            "reason": reason, "previousLintVersion": prior_version, "currentLintVersion": lint.VERSION,
        }


def _decision_template(record: dict, note, candidate_sha: str, eligibility: str, expected_sha=None) -> dict:
    decision = {"path": record["path"]}
    if expected_sha is not None:
        decision["expectedSha256"] = expected_sha
    return {
        **decision,
        "candidateSha256": candidate_sha, "eligibility": eligibility, "eligibilityReason": None,
        "editorialVerdict": None, "outcome": "review_required", "lintReport": None, "handoff": None,
        "bodyEdits": [], "dmNotesReview": dm_notes_review_template(record),
        "secretReview": secret_review_template(note), "sharedNonpublicReview": shared_nonpublic_review_template(note),
        "editorialAssessment": None, "expansionCandidate": None, "selfReview": self_review_template(),
    }


def _validate_manifest_version(manifest: dict, *, check_paths: bool = False) -> None:
    if manifest.get("schemaVersion") != SCHEMA_VERSION:
        raise BatchError(f"Unsupported batch manifest schema: {_inspect(manifest.get('schemaVersion'))}")
    if check_paths:
        for record in manifest["notes"]:
            ensure_lintable_path(record["path"])
    if _text(manifest.get("validatorVersion")) != lint.VERSION:
        previous = _inspect(manifest.get("validatorVersion"))
        raise BatchError(f"Manifest validator version {previous} does not match {lint.VERSION}.")


def _inspect(value) -> str:
    return "nil" if value is None else json.dumps(value, ensure_ascii=False)


class Snapshotter:
    def __init__(self, *, root: Path, manifest: dict, manifest_sha256: str):
        self.root = _absolute_path(root)
        self.manifest = manifest
        self.manifest_sha256 = manifest_sha256

    def snapshot(self) -> dict:
        _validate_manifest_version(self.manifest, check_paths=True)
        decisions = []
        for record in self.manifest["notes"]:
            path = record["path"]
            if relative_note_path(self.root, path) != path:
                raise BatchError(f"Manifest contains a noncanonical note path: {path}")
            absolute = self.root / path
            data = absolute.read_bytes()
            note = lint.ParsedNote(path, data)
            ensure_objectively_lintable_note(note)
            if completion_state(note) != record["priorCompletionState"]:
                raise BatchError(f"Lint completion state changed after preparation: {path}")
            checksum = sha256(data)
            decisions.append(_decision_template(record, note, checksum, "eligible", expected_sha=checksum))
        return {
            "schemaVersion": DECISION_SCHEMA_VERSION, "validatorVersion": lint.VERSION,
            "manifestSha256": self.manifest_sha256, "snapshottedAt": _now(), "notes": decisions,
        }


class WorkspaceBuilder:
    def __init__(
        self, *, root: Path, manifest: dict, manifest_sha256: str,
        output_dir: Path, max_tokens: int = DEFAULT_MAX_TOKENS,
    ):
        self.root = _absolute_path(root)
        self.manifest = manifest
        self.manifest_sha256 = manifest_sha256
        self.output_dir = ensure_external_review_dir(self.root, output_dir)
        try:
            self.max_tokens = int(max_tokens)
        except (ValueError, TypeError) as error:
            raise BatchError("Shard token limit must be a positive integer.") from error
        if self.max_tokens <= 0:
            raise BatchError("Shard token limit must be positive.")

    def build(self) -> dict:
        records = self._validate_manifest()
        self._prepare_output_dir()
        shards = self._build_shards(records)
        workspace = {
            "schemaVersion": WORKSPACE_SCHEMA_VERSION, "decisionSchemaVersion": DECISION_SCHEMA_VERSION,
            "validatorVersion": lint.VERSION, "manifestSha256": self.manifest_sha256, "createdAt": _now(),
            "maxEstimatedInputTokens": self.max_tokens,
            "shardingStrategy": "largest-estimate-first balanced bins with soft path locality",
            "shards": [self._write_shard(shard, number) for number, shard in enumerate(shards, 1)],
        }
        _write_private_json(self.output_dir / "workspace.json", workspace)
        return workspace

    def _validate_manifest(self) -> list[dict]:
        _validate_manifest_version(self.manifest)
        records = sorted(self.manifest["notes"], key=lambda record: record["path"])
        paths = [record["path"] for record in records]
        if len(set(paths)) != len(paths):
            raise BatchError("Manifest contains duplicate note paths.")
        for record in records:
            path = record["path"]
            ensure_lintable_path(path)
            if relative_note_path(self.root, path) != path:
                raise BatchError(f"Manifest contains a noncanonical note path: {path}")
            absolute = self.root / path
            if not absolute.is_file():
                raise BatchError(f"Note does not exist: {path}")
            self._read_live_record(record)
        return records

    def _read_live_record(self, record: dict) -> tuple[bytes, lint.ParsedNote]:
        path = record["path"]
        data = (self.root / path).read_bytes()
        expected = _text(_dig(record, "file", "sha256"))
        if not expected or sha256(data) != expected:
            raise BatchError(f"Live note changed after preparation: {path}")
        note = lint.ParsedNote(path, data)
        ensure_objectively_lintable_note(note)
        if completion_state(note) != record["priorCompletionState"]:
            raise BatchError(f"Lint completion state changed after preparation: {path}")
        return data, note

    def _prepare_output_dir(self) -> None:
        if self.output_dir.exists() and (not self.output_dir.is_dir() or any(self.output_dir.iterdir())):
            raise BatchError(f"Review workspace must be absent or empty: {self.output_dir}")
        self.output_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.output_dir.chmod(0o700)
        for name in ("candidates", "packets", "results"):
            (self.output_dir / name).mkdir(mode=0o700)

    def _build_shards(self, records: list[dict]) -> list:
        weighted = [(record, estimated_input_tokens(record)) for record in records]
        oversize = [item for item in weighted if item[1] > self.max_tokens]
        ordinary = [item for item in weighted if item[1] <= self.max_tokens]
        desired_bins = math.ceil(sum(tokens for _, tokens in ordinary) / self.max_tokens)
        bins = [[] for _ in range(desired_bins)]
        for item in sorted(ordinary, key=lambda pair: (-pair[1], pair[0]["path"])):
            record, estimate = item
            parent = Path(record["path"]).parent
            candidates = []
            for index, group in enumerate(bins):
                tokens = sum(value for _, value in group)
                if tokens + estimate <= self.max_tokens:
                    same_parent = sum(Path(existing["path"]).parent == parent for existing, _ in group)
                    candidates.append((tokens, -same_parent, index))
            if candidates:
                bins[min(candidates)[2]].append(item)
            else:
                bins.append([item])
        shards = [sorted(shard, key=lambda pair: pair[0]["path"]) for shard in bins + [[item] for item in oversize] if shard]
        return sorted(shards, key=lambda shard: shard[0][0]["path"])

    def _write_shard(self, shard, number: int) -> dict:
        shard_id = f"shard-{number:03d}"
        packet_path = f"packets/{shard_id}.json"
        result_path = f"results/{shard_id}.json"
        estimate_total = sum(value for _, value in shard)
        packet_notes, result_notes = [], []
        for record, estimate in shard:
            path = record["path"]
            relative = f"candidates/{shard_id}/{path}"
            data, note = self._read_live_record(record)
            self._copy_candidate(relative, data)
            packet_notes.append(dict(record, candidateRelativePath=relative, estimatedInputTokens=estimate))
            result_notes.append(_decision_template(record, note, record["file"]["sha256"], "review_required"))
        packet = {
            "schemaVersion": SCHEMA_VERSION, "validatorVersion": lint.VERSION,
            "manifestSha256": self.manifest_sha256, "shardId": shard_id,
            "estimatedInputTokens": estimate_total, "notes": packet_notes,
        }
        result = {
            "schemaVersion": DECISION_SCHEMA_VERSION, "validatorVersion": lint.VERSION,
            "manifestSha256": self.manifest_sha256, "shardId": shard_id, "notes": result_notes,
        }
        _write_private_json(self.output_dir / packet_path, packet)
        _write_private_json(self.output_dir / result_path, result)
        return {
            "id": shard_id, "packet": packet_path, "result": result_path,
            "noteCount": len(shard), "estimatedInputTokens": estimate_total,
            "paths": [record["path"] for record, _ in shard],
        }

    def _copy_candidate(self, relative: str, data: bytes) -> None:
        destination = self.output_dir / relative
        for directory in reversed(destination.parents):
            if directory != self.output_dir and directory.is_relative_to(self.output_dir):
                directory.mkdir(mode=0o700, exist_ok=True)
        write_private_bytes(destination, data)


class WorkspaceLoader:
    def __init__(self, *, root: Path, manifest: dict, manifest_sha256: str, review_dir: Path):
        self.manifest = manifest
        self.manifest_sha256 = manifest_sha256
        self.review_dir = ensure_external_review_dir(root, review_dir)

    def decisions(self) -> dict:
        workspace = _read_json(self._safe_workspace_path("workspace.json"))
        self._validate_workspace(workspace)
        expected_paths = sorted(record["path"] for record in self.manifest["notes"])
        assigned = [path for shard in workspace["shards"] for path in shard["paths"]]
        if len(set(assigned)) != len(assigned):
            raise BatchError("Review workspace assigns a note more than once.")
        if sorted(assigned) != expected_paths:
            raise BatchError("Review workspace must assign every manifest note exactly once.")
        notes = [
            note for shard in sorted(workspace["shards"], key=lambda shard: shard["id"])
            for note in self._load_shard_result(shard)
        ]
        paths = [note["path"] for note in notes]
        if len(set(paths)) != len(paths):
            raise BatchError("Shard results contain duplicate note paths.")
        if sorted(paths) != expected_paths:
            raise BatchError("Shard results must contain exactly one result for every manifest note.")
        return {
            "schemaVersion": DECISION_SCHEMA_VERSION, "validatorVersion": lint.VERSION,
            "manifestSha256": self.manifest_sha256, "workspaceMode": True,
            "notes": sorted(notes, key=lambda note: note["path"]),
        }

    def _validate_workspace(self, workspace: dict) -> None:
        if (
            workspace.get("schemaVersion") != WORKSPACE_SCHEMA_VERSION
            or workspace.get("decisionSchemaVersion") != DECISION_SCHEMA_VERSION
        ):
            raise BatchError("Unsupported review workspace schema.")
        if (
            _text(workspace.get("validatorVersion")) != lint.VERSION
            or workspace.get("manifestSha256") != self.manifest_sha256
        ):
            raise BatchError("Review workspace does not match the manifest or validator version.")

    def _load_shard_result(self, shard: dict) -> list[dict]:
        shard_id = shard["id"]
        result = _read_json(self._safe_workspace_path(shard["result"]))
        if (
            result.get("schemaVersion") != DECISION_SCHEMA_VERSION
            or _text(result.get("validatorVersion")) != lint.VERSION
            or result.get("manifestSha256") != self.manifest_sha256
            or result.get("shardId") != shard_id
        ):
            raise BatchError(f"Shard result does not match its workspace assignment: {shard_id}")
        expected = sorted(shard["paths"])
        actual = sorted(note["path"] for note in result["notes"])
        if actual != expected or len(set(actual)) != len(actual):
            raise BatchError(f"Shard result paths do not match its assignment: {shard_id}")
        decisions = []
        for decision in result["notes"]:
            path = decision["path"]
            candidate = self._safe_candidate_path(shard_id, path)
            if not candidate.is_file():
                raise BatchError(f"Staged candidate is missing: {path}")
            decisions.append(dict(decision, _candidatePath=str(candidate)))
        return decisions

    def _safe_workspace_path(self, relative: str) -> Path:
        return self._safe_path(self.review_dir, relative, f"Review workspace contains an unsafe path: {relative}")

    def _safe_candidate_path(self, shard_id: str, note_path: str) -> Path:
        candidates = self._safe_workspace_path("candidates")
        message = f"Review workspace contains an unsafe candidate path: {note_path}"
        shard = self._safe_path(candidates, shard_id, message)
        return self._safe_path(shard, note_path, message)

    @staticmethod
    def _safe_path(base: Path, relative: str, message: str) -> Path:
        path = Path(os.path.abspath(base / relative))
        resolved = path.resolve()
        base_resolved = base.resolve()
        if (
            path == base or not path.is_relative_to(base)
            or resolved == base_resolved or not resolved.is_relative_to(base_resolved)
        ):
            raise BatchError(message)
        return path


class HandoffRenderer:
    def __init__(self, *, decisions: list[dict], records: dict, candidates: list[dict]):
        self.decisions = decisions
        self.records = records
        self.candidates = {candidate["path"]: candidate for candidate in candidates}

    def render(self) -> str:
        eligible = [decision for decision in self.decisions if decision.get("eligibility") == "eligible"]
        opened = sum(decision.get("outcome") == "open" for decision in eligible)
        lines = [
            "## Taelgar lint review handoff", "",
            f"Reviewed {len(eligible)} eligible notes: {opened} open and {len(eligible) - opened} clean.",
        ]
        self._render_note_outcomes(lines)
        self._render_expansions(lines, eligible)
        self._render_dm_recoveries(lines, eligible)
        self._render_secret_recoveries(lines, eligible)
        self._render_worker_notes(lines, eligible)
        return _normalize_newlines("\n".join(lines))

    def _render_note_outcomes(self, lines: list[str]) -> None:
        if not self.decisions:
            return
        lines.extend(["", "### Note outcomes", ""])
        for decision in sorted(self.decisions, key=lambda item: item["path"]):
            link = dm_note_wikilink(decision["path"])
            if decision["eligibility"] == "ineligible":
                lines.append(f"- {link} — ineligible: {decision['eligibilityReason']}")
                continue
            rules = _ordered_unique(report_rule_ids(decision.get("lintReport")))
            suffix = f" — {', '.join(rules)}" if rules else ""
            lines.append(f"- {link} — {decision['outcome']}; {decision['editorialVerdict']}{suffix}")

    @staticmethod
    def _render_expansions(lines: list[str], decisions: list[dict]) -> None:
        expansions = [decision for decision in decisions if isinstance(decision.get("expansionCandidate"), dict)]
        if not expansions:
            return
        lines.extend(["", "### Bounded expansion candidates"])
        for decision in sorted(expansions, key=lambda item: item["path"]):
            expansion = decision["expansionCandidate"]
            lines.extend([
                "", f"#### {dm_note_wikilink(decision['path'])}", "", f"Benefit: {expansion['benefit']}",
                "", "Copy-paste-ready statement:", "", _blockquote(expansion["addition"]), "", "Sources:",
            ])
            for source in expansion["sources"]:
                lines.append(f"- {dm_note_wikilink(source['path'])} — {source['certainty']}: {source['evidence']}")

    def _render_dm_recoveries(self, lines: list[str], decisions: list[dict]) -> None:
        sections = []
        for decision in sorted(decisions, key=lambda item: item["path"]):
            path = decision["path"]
            note = lint.ParsedNote(path, self.candidates[path]["text"])
            dm_notes = _text(note.data.get("dm_notes"))
            for review in _list(_dig(decision, "dmNotesReview", "clusterReviews")):
                if review.get("disposition") != "matching":
                    continue
                sources = dm_cluster_sources(self.records[path], review["clusterId"])
                if review.get("recovery") in RECOVERY_CANDIDATES:
                    sections.append((decision, review, sources, True))
                elif dm_notes in POSITIVE_DM_NOTES and decision["outcome"] == "clean":
                    sections.append((decision, review, sources, False))
        if not sections:
            return
        lines.extend(["", "### DM evidence and recoveries"])
        for decision, review, sources, is_recovery in sections:
            lines.extend(["", f"#### {dm_note_wikilink(decision['path'])}", ""])
            if is_recovery:
                lines.extend([
                    recovery_destination_marker(review["recovery"]), "", review["chatSummary"], "",
                    "Copy-paste-ready statement:", "", _blockquote(review["candidate"]),
                ])
            else:
                lines.append("Confirmed local-only evidence supports the positive `dm_notes` attestation.")
            if decision["outcome"] == "open":
                lines.extend(["", "Sources: recorded in the note's Lint block."])
            else:
                lines.extend(["", "Sources:"])
                lines.extend(f"- {dm_note_wikilink(source)}" for source in sources)

    @staticmethod
    def _render_secret_recoveries(lines: list[str], decisions: list[dict]) -> None:
        recoveries = [
            (decision, review) for decision in decisions for review in _list(decision.get("secretReview"))
            if review.get("disposition") in RECOVERY_CANDIDATES
        ]
        if not recoveries:
            return
        lines.extend(["", "### SECRET recoveries"])
        for decision, review in recoveries:
            lines.extend([
                "", f"#### {dm_note_wikilink(decision['path'])}", "",
                recovery_destination_marker(review["disposition"]), "", review["summary"], "",
                "Copy-paste-ready statement:", "", _blockquote(review["candidate"]),
            ])

    @staticmethod
    def _render_worker_notes(lines: list[str], decisions: list[dict]) -> None:
        notes = [decision for decision in decisions if _text(decision.get("handoff")).strip()]
        if not notes:
            return
        lines.extend(["", "### Additional worker notes"])
        for decision in sorted(notes, key=lambda item: item["path"]):
            lines.extend(["", f"#### {dm_note_wikilink(decision['path'])}", "", decision["handoff"].strip()])


def _blockquote(text: str) -> str:
    return "\n".join("> " + line.removesuffix("\n").removesuffix("\r") for line in lint.source_lines(_text(text)))


def report_rule_ids(report: str | None) -> list[str]:
    parsed = lint_reports.read_report(_text(report))
    return parsed.rules if parsed else []


class Finalizer:
    def __init__(
        self, *, root: Path, manifest: dict, manifest_sha256: str,
        decisions: dict, completed_at: str | None = None,
    ):
        self.root = _absolute_path(root)
        self.manifest = manifest
        self.manifest_sha256 = manifest_sha256
        self.decisions = decisions
        try:
            self.completed_at = parse_timestamp(completed_at).isoformat(timespec="seconds") if completed_at is not None else _now()
            if completed_at and completed_at.rstrip().upper().endswith("Z"):
                self.completed_at = self.completed_at.removesuffix("+00:00") + "Z"
        except ValueError as error:
            raise BatchError("--at must be an ISO 8601 timestamp with an offset.") from error

    def finalize(self, *, write: bool = False) -> dict:
        self._persist_discussion_cache = write
        self._discussion_index = None
        self._validate_documents()
        records = {record["path"]: record for record in self.manifest["notes"]}
        decisions = self.decisions["notes"]
        self._ensure_complete_decisions(records, decisions)
        index = lint.NoteIndex(self.root)
        validator = lint.Validator(root=self.root, check_links=True, index=index)
        current_notes = [
            lint.ParsedNote(path, (self.root / path).read_bytes())
            for path in (decision["path"] for decision in decisions)
        ]
        validator.preload_dm_notes(current_notes)
        candidates = [
            self._build_candidate(decision, records[decision["path"]], validator) for decision in decisions
        ]
        review_summary = self._review_summary(candidates)
        handoff = HandoffRenderer(decisions=decisions, records=records, candidates=candidates).render()
        if write:
            self._commit([candidate for candidate in candidates if not candidate.get("skipWrite")])
        return {
            "schemaVersion": DECISION_SCHEMA_VERSION, "validatorVersion": lint.VERSION,
            "completedAt": self.completed_at, "wrote": write, "reviewSummary": review_summary,
            "handoff": handoff,
            "notes": [
                {
                    "path": candidate["path"], "eligibility": candidate["eligibility"],
                    "editorialVerdict": candidate.get("editorialVerdict"), "outcome": candidate["outcome"],
                    "sha256": sha256(candidate["text"]), "review": candidate["review"],
                }
                for candidate in candidates
            ],
        }

    def _validate_documents(self) -> None:
        if (
            self.manifest.get("schemaVersion") != SCHEMA_VERSION
            or self.decisions.get("schemaVersion") != DECISION_SCHEMA_VERSION
        ):
            raise BatchError("Unsupported batch manifest or decision schema.")
        if (
            _text(self.manifest.get("validatorVersion")) != lint.VERSION
            or _text(self.decisions.get("validatorVersion")) != lint.VERSION
        ):
            raise BatchError(f"Batch files do not match validator version {lint.VERSION}.")
        for document in (self.manifest, self.decisions):
            for record in document["notes"]:
                path = record["path"]
                ensure_lintable_path(path)
                if relative_note_path(self.root, path) != path:
                    raise BatchError(f"Batch contains a noncanonical note path: {path}")
        if self.decisions.get("manifestSha256") != self.manifest_sha256:
            raise BatchError("Decision file was created from a different manifest.")

    @staticmethod
    def _ensure_complete_decisions(records: dict, decisions: list[dict]) -> None:
        paths = [decision.get("path") for decision in decisions]
        if len(set(paths)) != len(paths):
            raise BatchError("Decision file contains duplicate note paths.")
        if sorted(paths) != sorted(records):
            raise BatchError("Decision file must contain exactly one result for every manifest note.")
        for decision in decisions:
            validate_completed_decision(decision)

    def _build_candidate(self, decision: dict, record: dict, validator) -> dict:
        path = decision["path"]
        absolute = self.root / path
        workspace_mode = self.decisions.get("workspaceMode")
        expected_sha = _text(_dig(record, "file", "sha256")) if workspace_mode else decision["expectedSha256"]
        live_data = absolute.read_bytes()
        if sha256(live_data) != expected_sha:
            boundary = "preparation" if workspace_mode else "snapshot"
            raise BatchError(f"Reviewed file changed after {boundary}: {path}")
        live_note = lint.ParsedNote(path, live_data)
        live_text = live_note.text
        ensure_objectively_lintable_note(live_note)
        if completion_state(live_note) != record["priorCompletionState"]:
            raise BatchError(f"Lint completion state changed before finalization: {path}")

        staged_path = decision.get("_candidatePath") if workspace_mode else None
        staged_data = Path(staged_path).read_bytes() if staged_path else live_data
        staged_note = lint.ParsedNote(path, staged_data)
        staged_text = staged_note.text
        candidate_sha = _text(decision.get("candidateSha256"))
        if not candidate_sha and not workspace_mode:
            candidate_sha = _text(decision.get("expectedSha256"))
        if not re.fullmatch(r"[0-9a-f]{64}", candidate_sha) or sha256(staged_text) != candidate_sha:
            raise BatchError(f"Staged candidate changed after its review result was completed: {path}")
        if decision["eligibility"] == "ineligible":
            if staged_text != live_text:
                raise BatchError(f"A semantically ineligible staged candidate must remain unchanged: {path}")
            return {
                "path": path, "eligibility": "ineligible", "editorialVerdict": None, "outcome": "ineligible",
                "expectedSha256": expected_sha, "text": live_text,
                "review": {"level": "mechanical", "categories": []}, "skipWrite": True,
            }

        ensure_objectively_lintable_note(staged_note)
        if completion_state(staged_note) != record["priorCompletionState"]:
            raise BatchError(f"Staged lint completion state changed before finalization: {path}")
        outcome = decision["outcome"]
        report = self._add_worldbuilding_discussion_route(decision.get("lintReport"), decision, live_note)
        report = add_dm_evidence_links(report, decision, record, staged_note, outcome)
        report = validate_report(report, outcome, path)
        validate_editorial_consistency(decision, report)
        validate_declared_body_edits(decision, live_note, staged_note, path)
        dm_required = _dig(record, "deterministic", "reviewGates", "dmNotes", "required") is True
        if live_note.yaml_error and not staged_note.yaml_error:
            # Missing owner information in invalid YAML must never bypass the review gate.
            repaired = validator.validate_text(path, staged_text)
            dm_required = dm_required or _dig(repaired, "reviewGates", "dmNotes", "required") is True
        validate_dm_notes_review(decision, record, staged_note, report, outcome, path, required=dm_required)
        validate_secret_review(decision, staged_note, report, path)
        validate_shared_nonpublic_review(decision, staged_note, report, outcome, path)
        validate_documented_names_preserved(live_note, staged_note, path)

        note = lint.ParsedNote(path, staged_note.text_without_lint)
        if note.frontmatter_state != "present" or note.yaml_error:
            raise BatchError(f"Cannot finalize invalid frontmatter in {path}: {note.yaml_error or note.frontmatter_state}")
        tags = [tag for tag in note.tags if tag != "status/check/lint"]
        if outcome == "open":
            tags.append("status/check/lint")
        note.data.update(tags=_ordered_unique(tags), lintedAt=self.completed_at, lintVersion=lint.VERSION)
        try:
            formatted = _normalize_newlines(lint.FrontmatterFormatter(note).format_text())
        except lint.FrontmatterFormatter.UnsafeFrontmatter as error:
            raise BatchError(f"Cannot safely format {path}: {error}") from error
        if report:
            formatted += f"\n{report}\n"

        validation = validator.validate_text(path, formatted)
        errors = [finding["ruleId"] for finding in validation["findings"] if finding.get("severity") == "error"]
        if errors:
            raise BatchError(f"Final deterministic validation failed for {path}: {', '.join(_ordered_unique(errors))}")
        whitespace_errors = introduced_whitespace_errors(live_text, formatted)
        if whitespace_errors:
            details = "; ".join(line.strip() for line in whitespace_errors[:5])
            raise BatchError(f"Final candidate introduces whitespace errors in {path}: {details}")
        return {
            "path": path, "eligibility": "eligible", "editorialVerdict": decision["editorialVerdict"],
            "outcome": outcome, "expectedSha256": expected_sha, "text": formatted,
            "review": classify_change(live_text, formatted),
        }

    def _add_worldbuilding_discussion_route(self, report, decision: dict, live_note):
        if decision.get("editorialVerdict") != "Underdeveloped":
            return report
        try:
            if self._discussion_index is None:
                self._discussion_index = discussion.Sidecar(self.root, persist=self._persist_discussion_cache)
            subject = self._discussion_index.for_note(live_note)
        except discussion.Error as error:
            raise BatchError(str(error)) from error
        if subject.get("significant") is not True:
            return report
        text = _text(report).strip()
        parsed = lint_reports.read_report(text)
        if not parsed or lint_reports.EDITORIAL not in parsed.offsets:
            return report
        start = parsed.offsets[lint_reports.EDITORIAL]
        end = parsed.offsets[lint_reports.OPEN]
        section = text[start:end].replace(LEGACY_DISCUSSION_RESEARCH_ROUTE, DISCUSSION_RESEARCH_ROUTE)
        if DISCUSSION_RESEARCH_ROUTE not in section:
            section += f"{DISCUSSION_RESEARCH_ROUTE}\n\n"
        return text[:start] + section + text[end:]

    def _review_summary(self, candidates: list[dict]) -> dict:
        changed = [
            candidate for candidate in candidates
            if candidate["text"] != lint.read_text(self.root / candidate["path"])
        ]
        categories = {}
        for category in REVIEW_CATEGORIES:
            paths = [candidate["path"] for candidate in changed if category in candidate["review"]["categories"]]
            if paths:
                categories[category] = paths
        return {
            "changedPaths": [candidate["path"] for candidate in changed],
            "mechanicalOnlyPaths": [candidate["path"] for candidate in changed if candidate["review"]["level"] != "targeted"],
            "targetedReviewPaths": [candidate["path"] for candidate in changed if candidate["review"]["level"] == "targeted"],
            "categories": categories,
        }

    def _commit(self, candidates: list[dict]) -> None:
        staged, committed = [], []
        retained = set()
        for candidate in candidates:
            self._check_current_hash(candidate)
        try:
            for candidate in candidates:
                staged.append(self._stage_candidate(candidate))
            try:
                for entry in staged:
                    entry["stagedSha256"] = file_sha256(entry["new_file"])
                    self._check_current_hash(entry["candidate"])
                    os.replace(entry["new_file"], entry["target"])
                    committed.append(entry)
                for entry in staged:
                    if file_sha256(entry["target"]) != entry["expectedSha256"]:
                        raise BatchError(f"Written file checksum mismatch: {entry['path']}")
            except Exception as error:
                for entry in reversed(committed):
                    # A later edit belongs to the other writer. Retain the original
                    # for recovery if the target changed or a restore fails.
                    try:
                        if file_sha256(entry["target"]) != entry["stagedSha256"]:
                            retained.add(entry["rollback_file"])
                            continue
                        os.replace(entry["rollback_file"], entry["target"])
                    except OSError:
                        retained.add(entry["rollback_file"])
                if retained:
                    backups = ", ".join(f"{entry['path']} at {entry['rollback_file']}"
                                        for entry in committed if entry["rollback_file"] in retained)
                    raise BatchError(f"Batch commit failed: {error}. Incomplete rollback, originals: {backups}") from error
                raise BatchError(f"Batch commit failed and was rolled back: {error}") from error
        finally:
            for entry in staged:
                entry["new_file"].unlink(missing_ok=True)
                if entry["rollback_file"] not in retained:
                    entry["rollback_file"].unlink(missing_ok=True)

    def _check_current_hash(self, candidate: dict) -> None:
        path = candidate["path"]
        if file_sha256(self.root / path) != candidate["expectedSha256"]:
            raise BatchError(f"Reviewed file changed during finalization: {path}")

    def _stage_candidate(self, candidate: dict) -> dict:
        path = candidate["path"]
        target = self.root / path
        with target.open("rb") as stream:
            original = stream.read()
            mode = stat.S_IMODE(os.fstat(stream.fileno()).st_mode)
        if sha256(original) != candidate["expectedSha256"]:
            raise BatchError(f"Reviewed file changed during finalization: {path}")
        updated = candidate["text"].encode("utf-8")
        new_file = self._write_tempfile(target.parent, ".taelgar-lint-new-", updated, mode)
        try:
            rollback_file = self._write_tempfile(target.parent, ".taelgar-lint-old-", original, mode)
        except Exception:
            new_file.unlink(missing_ok=True)
            raise
        return {
            "path": path, "target": target, "expectedSha256": sha256(updated), "candidate": candidate,
            "new_file": new_file, "rollback_file": rollback_file,
        }

    @staticmethod
    def _write_tempfile(directory: Path, prefix: str, data: bytes, mode: int) -> Path:
        descriptor, name = tempfile.mkstemp(prefix=prefix, suffix=".md", dir=directory)
        path = Path(name)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
                os.fchmod(stream.fileno(), mode)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return path


def validate_report(value, outcome: str, path: str) -> str | None:
    if outcome == "clean":
        if _text(value).strip():
            raise BatchError(f"A clean outcome cannot retain a Lint report: {path}")
        return None
    report = _text(value).strip()
    parsed = lint_reports.read_report(report)
    if (not parsed or parsed.start or parsed.boundary_error or parsed.end != len(report)
            or not report.startswith("%%^Lint%%") or not report.endswith("%%^End%%")):
        raise BatchError(f"An open outcome requires one complete Lint block with an unchecked task: {path}")
    if parsed.format_error:
        raise BatchError(f"Invalid Lint report in {path}: {parsed.format_error}")
    if parsed.has_checked:
        raise BatchError(f"New Lint reports must omit checked tasks: {path}")
    dm_link = re.compile(r"\[\[_DM_/[^\]]+\]\]")
    list_item = re.compile(r"\s*-\s+" + dm_link.pattern + r"(?:\s.*)?")
    for line in lint.source_lines(report):
        links = dm_link.findall(line)
        if links and (len(links) != 1 or not list_item.fullmatch(line.rstrip("\r\n"))):
            raise BatchError(f"Every _DM_ wikilink in a Lint report must be its own Markdown list item: {path}")
    return report


def validate_completed_decision(decision: dict) -> None:
    path = decision["path"]
    validate_self_review(decision, path)
    eligibility = decision.get("eligibility")
    if eligibility == "ineligible":
        if not _text(decision.get("eligibilityReason")).strip():
            raise BatchError(f"A semantically ineligible result requires a concise reason: {path}")
        null_keys = ("editorialVerdict", "outcome", "dmNotesReview", "expansionCandidate")
        text_keys = ("lintReport", "handoff", "editorialAssessment")
        list_keys = ("bodyEdits", "secretReview", "sharedNonpublicReview")
        if (
            any(decision.get(key) is not None for key in null_keys)
            or any(_text(decision.get(key)).strip() for key in text_keys)
            or any(_list(decision.get(key)) for key in list_keys)
        ):
            raise BatchError(
                f"A semantically ineligible result cannot carry a verdict, outcome, report, handoff, or review payload: {path}"
            )
        return
    if eligibility != "eligible":
        raise BatchError(f"Every note needs completed semantic eligibility review: {path}")
    verdict, outcome = decision.get("editorialVerdict"), decision.get("outcome")
    if verdict not in EDITORIAL_VERDICTS or outcome not in ("clean", "open"):
        raise BatchError(f"Every eligible note needs an editorial verdict and clean or open outcome: {path}")
    if verdict == "Underdeveloped" and outcome != "open":
        raise BatchError(f"An Underdeveloped verdict must remain open: {path}")
    if not isinstance(decision.get("dmNotesReview"), dict):
        raise BatchError(f"Every eligible note needs a structured dm_notes review result: {path}")
    if not isinstance(decision.get("secretReview"), list):
        raise BatchError(f"Every eligible note needs a structured SECRET review result: {path}")
    validate_expansion_candidate(decision, path)
    validate_editorial_assessment(decision, path)


def validate_self_review(decision: dict, path: str) -> None:
    review = decision.get("selfReview")
    if not isinstance(review, dict) or not all(review.get(key) is True for key in ("complete", *SELF_REVIEW_KEYS)):
        raise BatchError(f"Every worker result requires completed evidence, privacy-sanity, and candidate self-review: {path}")


def validate_editorial_consistency(decision: dict, report: str | None) -> None:
    path, verdict = decision["path"], decision["editorialVerdict"]
    rule_ids = report_rule_ids(report)
    if any("worth_expanding" in rule for rule in rule_ids):
        raise BatchError(f"Worth expanding cannot be represented as a persistent lint finding: {path}")
    if "editorial.note_underdeveloped" in rule_ids and verdict != "Underdeveloped":
        raise BatchError(f"editorial.note_underdeveloped requires an Underdeveloped verdict: {path}")
    parsed = lint_reports.read_report(_text(report))
    assessment = parsed.sections.get(lint_reports.EDITORIAL) if parsed else None
    if verdict != "Underdeveloped":
        if assessment is not None:
            raise BatchError(f"Only an Underdeveloped report may include an editorial assessment: {path}")
        return
    if not assessment or "**Underdeveloped**" not in assessment:
        raise BatchError(f"An Underdeveloped report must include an explicit editorial assessment: {path}")
    if "editorial.note_underdeveloped" not in rule_ids and not any(rule.startswith("coverage.") for rule in rule_ids):
        raise BatchError(f"An Underdeveloped verdict requires a coverage or editorial.note_underdeveloped finding: {path}")


def validate_expansion_candidate(decision: dict, path: str) -> None:
    expansion = decision.get("expansionCandidate")
    if decision.get("editorialVerdict") != "Sufficient, worth expanding":
        if expansion is not None:
            raise BatchError(f"Only a Sufficient, worth expanding verdict may carry an expansion candidate: {path}")
        return
    if (
        not isinstance(expansion, dict) or not _text(expansion.get("addition")).strip()
        or not _text(expansion.get("benefit")).strip()
        or not isinstance(expansion.get("sources"), list) or not expansion["sources"]
    ):
        raise BatchError(f"Sufficient, worth expanding requires a concrete structured expansion candidate: {path}")
    for source in expansion["sources"]:
        if (
            not isinstance(source, dict) or not _text(source.get("path")).strip()
            or not _text(source.get("evidence")).strip() or _text(source.get("certainty")) not in EXPANSION_CERTAINTIES
        ):
            raise BatchError(f"Every expansion source needs path, evidence, and supported certainty: {path}")


def validate_editorial_assessment(decision: dict, path: str) -> None:
    assessment = decision.get("editorialAssessment")
    if decision.get("editorialVerdict") == "Underdeveloped":
        if not _text(assessment).strip():
            raise BatchError(f"An Underdeveloped verdict requires an explicit editorial assessment: {path}")
    elif assessment is not None:
        raise BatchError(f"Only an Underdeveloped verdict may carry an editorial assessment: {path}")


def validate_declared_body_edits(decision: dict, live_note, staged_note, path: str) -> None:
    before, after = map(semantic_body_for_edit_declaration, (live_note, staged_note))
    edits = _list(decision.get("bodyEdits"))
    if before == after:
        if edits:
            raise BatchError(f"A result without body prose changes cannot declare body edits: {path}")
        return
    if not edits:
        raise BatchError(f"Every body prose change requires a declared objective edit: {path}")
    for edit in edits:
        if (
            not isinstance(edit, dict) or not _text(edit.get("original")) or not _text(edit.get("replacement"))
            or _text(edit.get("basis")) not in BODY_EDIT_BASES
        ):
            raise BatchError(f"Every body edit needs original, replacement, and an objective basis: {path}")
        if _text(edit["original"]) not in before or _text(edit["replacement"]) not in after:
            raise BatchError(f"A declared body edit does not match the staged prose: {path}")
        if edit["basis"] == "source_correction" and not _text(edit.get("sourcePath")).strip():
            raise BatchError(f"A source correction body edit needs sourcePath: {path}")


def _reportable_dm_paths(cluster_reviews, record: dict, dm_notes: str) -> list[str]:
    return sorted({
        source for cluster in cluster_reviews
        if cluster.get("disposition") == "matching"
        and (dm_notes in POSITIVE_DM_NOTES or cluster.get("recovery") in RECOVERY_CANDIDATES)
        for source in dm_cluster_sources(record, cluster["clusterId"])
    })


def validate_dm_notes_review(decision: dict, record: dict, staged_note, report, outcome: str, path: str, *, required: bool) -> None:
    review = decision["dmNotesReview"]
    if review.get("required") is not required:
        raise BatchError(f"The dm_notes review result does not match the required review gate: {path}")
    cluster_reviews = _list(review.get("clusterReviews"))
    if not required:
        if cluster_reviews:
            raise BatchError(f"A skipped dm_notes review cannot carry cluster dispositions: {path}")
        return
    expected_clusters = _list(_dig(record, "dmEvidence", "clusters"))
    expected_ids = sorted(cluster["id"] for cluster in expected_clusters)
    actual_ids = [_text(cluster.get("clusterId")) for cluster in cluster_reviews]
    if sorted(actual_ids) != expected_ids or len(set(actual_ids)) != len(actual_ids):
        raise BatchError(f"The dm_notes review must disposition every evidence cluster exactly once: {path}")
    dm_notes = _text(staged_note.data.get("dm_notes"))
    for cluster in cluster_reviews:
        disposition, recovery = _text(cluster.get("disposition")), _text(cluster.get("recovery"))
        summary, candidate = (_text(cluster.get(field)).strip() for field in ("chatSummary", "candidate"))
        if disposition not in DM_SOURCE_DISPOSITIONS or not _text(cluster.get("summary")).strip():
            raise BatchError(f"Every dm_notes cluster needs matching or not_matching disposition and a summary: {path}")
        if disposition != "matching" or dm_notes not in ("", "none"):
            if recovery != "not_applicable" or summary or candidate:
                raise BatchError(f"Only a confirmed match for dm_notes: none may carry private recovery content: {path}")
            continue
        if recovery not in DM_RECOVERY_DISPOSITIONS or recovery == "not_applicable":
            raise BatchError(f"Every confirmed dm_notes cluster for dm_notes: none needs a recovery disposition: {path}")
        if recovery in RECOVERY_CANDIDATES:
            if not summary or not candidate:
                raise BatchError(f"Every recoverable dm_notes cluster needs a chat summary and copy-ready candidate: {path}")
        elif summary or candidate:
            raise BatchError(f"A dm_notes cluster without recoverable material cannot carry recovery content: {path}")
    if outcome == "open" and any(
        not markdown_list_contains_wikilink(report, source)
        for source in _reportable_dm_paths(cluster_reviews, record, dm_notes)
    ):
        raise BatchError(f"Reportable _DM_ links in an open note must be Markdown list items in the Lint report: {path}")
    if (
        dm_notes in POSITIVE_DM_NOTES
        and not any(cluster.get("disposition") == "matching" for cluster in cluster_reviews)
        and not (outcome == "open" and "dm.notes_no_local_evidence" in report_rule_ids(report))
    ):
        raise BatchError(f"A positive dm_notes attestation without a confirmed match requires open dm.notes_no_local_evidence: {path}")


def add_dm_evidence_links(report, decision: dict, record: dict, staged_note, outcome: str):
    if outcome != "open":
        return report
    reviews = _list(_dig(decision, "dmNotesReview", "clusterReviews"))
    paths = _reportable_dm_paths(reviews, record, _text(staged_note.data.get("dm_notes")))
    text = _text(report).strip()
    parsed = lint_reports.read_report(text)
    if not parsed or parsed.boundary_error:
        return report
    evidence = parsed.sections.get(lint_reports.DM, "")
    missing = [path for path in paths if not markdown_list_contains_wikilink(evidence, path)]
    if not missing:
        return report
    prefix = text.removesuffix("%%^End%%").rstrip()
    if lint_reports.DM not in parsed.sections:
        prefix += f"\n\n{lint_reports.DM}"
    links = "\n".join(f"- {dm_note_wikilink(path)}" for path in missing)
    return f"{prefix}\n{links}\n%%^End%%"


def _review_keys(units, keys):
    return Counter(tuple(unit.get(key) for key in keys) for unit in units)


def validate_secret_review(decision: dict, staged_note, report, path: str) -> None:
    reviews = _list(decision.get("secretReview"))
    keys = ("kind", "ordinal", "contentSha256")
    if _review_keys(secret_units(staged_note), keys) != _review_keys(reviews, keys):
        raise BatchError(f"SECRET review must disposition every current SECRET block exactly once: {path}")
    for review in reviews:
        disposition = _text(review.get("disposition"))
        if disposition not in SECRET_RECOVERY_DISPOSITIONS or not _text(review.get("summary")).strip():
            raise BatchError(f"Every SECRET block needs a supported recovery disposition and summary: {path}")
        candidate = _text(review.get("candidate")).strip()
        if disposition in RECOVERY_CANDIDATES:
            if not candidate:
                raise BatchError(f"Every recoverable SECRET block needs a copy-ready candidate: {path}")
        elif candidate:
            raise BatchError(f"A SECRET block without recoverable material cannot carry a candidate addition: {path}")


def validate_shared_nonpublic_review(decision: dict, staged_note, report, outcome: str, path: str) -> None:
    reviews = _list(decision.get("sharedNonpublicReview"))
    keys = ("kind", "contentSha256")
    if _review_keys(shared_nonpublic_units(staged_note), keys) != _review_keys(reviews, keys):
        raise BatchError(f"Shared nonpublic review must disposition every current comment and Campaign:none block exactly once: {path}")
    rule_ids = report_rule_ids(report)
    dispositions = set()
    for review in reviews:
        disposition = _text(review.get("disposition"))
        if disposition not in SHARED_NONPUBLIC_DISPOSITIONS or not _text(review.get("summary")).strip():
            raise BatchError(f"Every shared nonpublic unit needs a supported disposition and summary: {path}")
        dispositions.add(disposition)
        rule = OPEN_SHARED_NONPUBLIC_RULES.get(disposition)
        if rule and not (outcome == "open" and rule in rule_ids):
            raise BatchError(f"{disposition} requires open {rule}: {path}")
    for disposition, rule_id in OPEN_SHARED_NONPUBLIC_RULES.items():
        if rule_id in rule_ids and disposition not in dispositions:
            raise BatchError(f"{rule_id} requires a matching shared nonpublic disposition: {path}")


def validate_documented_names_preserved(live_note, staged_note, path: str) -> None:
    before = [entry for entry in live_note.name_entries if isinstance(entry, dict) and entry.get("status") == "documented"]
    after = [entry for entry in staged_note.name_entries if isinstance(entry, dict)]
    for original in before:
        identity = documented_name_identity(original)
        candidate = next((entry for entry in after if documented_name_identity(entry) == identity), None)
        if candidate is None or candidate.get("status") != "documented":
            raise BatchError(f"A documented name entry was removed or downgraded: {path}")
        for key, value in original.items():
            if populated_documented_value(value) and canonical_review_value(candidate.get(key)) != canonical_review_value(value):
                raise BatchError(f"A populated documented name value changed ({key}): {path}")


def _cli_integer(value: str) -> int:
    if re.fullmatch(r"[+-]?0[0-7_]+", value):
        return int(value, 8)
    try:
        return int(value, 0)
    except ValueError as error:
        raise argparse.ArgumentTypeError(value) from error


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        if message.startswith("unrecognized arguments: "):
            option = message.removeprefix("unrecognized arguments: ").split()[0]
            raise BatchError(f"invalid option: {option}")
        if match := re.fullmatch(r"argument (.+): expected one argument", message):
            raise BatchError(f"missing argument: {match[1]}")
        if match := re.fullmatch(r"argument (--max-tokens): (.*)", message):
            raise BatchError(f"invalid argument: {match[1]} {match[2]}")
        if match := re.match(r"ambiguous option: (\S+)", message):
            raise BatchError(f"ambiguous option: {match[1]}")
        raise BatchError(message)


class CLI:
    def __init__(self, argv: list[str]):
        self.argv = list(argv)

    def run(self) -> int:
        command = self.argv.pop(0) if self.argv else None
        commands = {
            "prepare": self.prepare, "workspace": self.workspace,
            "snapshot": self.snapshot, "finalize": self.finalize,
        }
        if command not in commands:
            print(self.usage(), file=sys.stderr, end="")
            return 2
        try:
            return commands[command]()
        except (OSError, KeyError, ValueError) as error:
            message = f'key not found: "{error.args[0]}"' if isinstance(error, KeyError) else str(error)
            print(message, file=sys.stderr)
            return 2

    @staticmethod
    def _parser(command: str, usage: str) -> argparse.ArgumentParser:
        parser = _ArgumentParser(prog=f"lint_taelgar_notes.py {command}", usage=f"%(prog)s {usage}")
        parser.add_argument("--root", type=Path, default=Path.cwd(), help="Vault root")
        parser.add_argument("--output", type=Path, help="Write JSON to a file instead of stdout")
        return parser

    def _parse_legacy_options(self, parser: argparse.ArgumentParser) -> argparse.Namespace:
        # OptionParser left unused positional arguments untouched for these commands.
        parser.add_argument("_unused", nargs="*", help=argparse.SUPPRESS)
        return parser.parse_intermixed_args(self.argv)

    def prepare(self) -> int:
        parser = self._parser("prepare", "[options] [NOTE ...]")
        parser.add_argument("--re-lint", action="store_true", help="Include notes with valid prior lint completion state")
        parser.add_argument("--force-dm-review", action="store_true", help="Re-run dm_notes evidence review for named re-lint targets")
        parser.add_argument("--all-linted", action="store_true", help="Select every note with lint completion state")
        parser.add_argument("--stale", action="store_true", help="Select notes whose lintVersion is not current")
        parser.add_argument("--only-needs-review", action="store_true", help="Exclude current notes with no freshness candidates")
        parser.add_argument("notes", nargs="*", metavar="NOTE")
        options = parser.parse_intermixed_args(self.argv)
        discovery = options.all_linted or options.stale
        if discovery and not options.re_lint:
            raise BatchError("--all-linted and --stale require --re-lint because completed notes are excluded by default.")
        if options.force_dm_review and not options.re_lint:
            raise BatchError("--force-dm-review requires --re-lint.")
        if options.force_dm_review and not options.notes:
            raise BatchError("--force-dm-review requires explicitly named targets.")
        if discovery and options.notes:
            raise BatchError("Broad linted-note discovery cannot be combined with named targets; resolve the user's scope first.")
        root = _absolute_path(options.root)
        selected = self.discover_notes(root, options) if discovery else PreparationNote.read_paths(root, options.notes)
        notes, skipped = [], []
        for note in selected:
            if objectively_lintable_note(note):
                notes.append(note)
            else:
                skipped.append(note.path)
        lintable_count = len(notes)
        if not options.re_lint:
            notes = [note for note in notes if not valid_completion_pair(note)]
        if notes:
            manifest = Preparer(root=root, force_dm_notes_review=options.force_dm_review).prepare_notes(notes)
        else:
            manifest = {
                "schemaVersion": SCHEMA_VERSION, "validatorVersion": lint.VERSION, "generatedAt": _now(),
                "root": str(root), "notes": [],
            }
        selected_count = len(manifest["notes"])
        recommended = [record for record in manifest["notes"] if _dig(record, "routing", "reviewRecommended")]
        if options.only_needs_review:
            manifest["notes"] = recommended
        manifest["selectionSummary"] = {
            "requested": len(selected), "skippedNoReviewableProse": len(skipped),
            "skippedNoReviewableProsePaths": skipped, "skippedAlreadyLinted": lintable_count - len(notes),
            "selected": selected_count, "reviewRecommended": len(recommended),
            "noOpEligible": selected_count - len(recommended), "included": len(manifest["notes"]),
        }
        self.write_json(manifest, options.output)
        return 0

    def snapshot(self) -> int:
        parser = self._parser("snapshot", "--manifest FILE [options]")
        parser.add_argument("--manifest", type=Path, help="Prepared batch manifest")
        options = self._parse_legacy_options(parser)
        if options.manifest is None:
            raise BatchError("--manifest is required.")
        manifest, manifest_sha = self._read_manifest(options.manifest)
        document = Snapshotter(root=options.root, manifest=manifest, manifest_sha256=manifest_sha).snapshot()
        self.write_json(document, options.output)
        return 0

    def workspace(self) -> int:
        parser = self._parser("workspace", "--manifest FILE --review-dir DIR [options]")
        parser.add_argument("--manifest", type=Path, help="Prepared batch manifest")
        parser.add_argument("--review-dir", type=Path, help="Temporary staged review workspace")
        parser.add_argument(
            "--max-tokens", type=_cli_integer, default=DEFAULT_MAX_TOKENS,
            help=f"Maximum estimated input tokens per shard (default {DEFAULT_MAX_TOKENS})",
        )
        options = self._parse_legacy_options(parser)
        if options.manifest is None or options.review_dir is None:
            raise BatchError("--manifest and --review-dir are required.")
        manifest, manifest_sha = self._read_manifest(options.manifest)
        document = WorkspaceBuilder(
            root=options.root, manifest=manifest, manifest_sha256=manifest_sha,
            output_dir=options.review_dir, max_tokens=options.max_tokens,
        ).build()
        self.write_json(document, options.output)
        return 0

    def finalize(self) -> int:
        parser = self._parser("finalize", "--manifest FILE --decisions FILE [options]")
        parser.add_argument("--manifest", type=Path, help="Prepared batch manifest")
        parser.add_argument("--decisions", type=Path, help="Completed batch decisions")
        parser.add_argument("--review-dir", type=Path, help="Completed staged review workspace")
        parser.add_argument("--at", help="Completion timestamp; defaults to now")
        parser.add_argument("--write", action="store_true", help="Commit the prevalidated lint states")
        options = self._parse_legacy_options(parser)
        if options.manifest is None:
            raise BatchError("--manifest is required.")
        if (options.decisions is None) == (options.review_dir is None):
            raise BatchError("Provide exactly one of --decisions or --review-dir.")
        manifest, manifest_sha = self._read_manifest(options.manifest)
        if options.review_dir is not None:
            decisions = WorkspaceLoader(
                root=options.root, manifest=manifest, manifest_sha256=manifest_sha, review_dir=options.review_dir,
            ).decisions()
        else:
            decisions = _read_json(options.decisions)
        result = Finalizer(
            root=options.root, manifest=manifest, manifest_sha256=manifest_sha,
            decisions=decisions, completed_at=options.at,
        ).finalize(write=options.write)
        self.write_json(result, options.output)
        return 0

    @staticmethod
    def discover_notes(root: Path, options) -> list[PreparationNote]:
        notes = []
        for absolute in sorted(root.rglob("*.md")):
            relative = lint.relative_path(root, absolute)
            if absolute.name == "AGENTS.md" or not lintable_path(relative):
                continue
            note = PreparationNote.read(root, relative)
            if not {"lintedAt", "lintVersion"}.intersection(note.data):
                continue
            if options.stale and canonical_state_value(note.data.get("lintVersion")) == lint.VERSION:
                continue
            notes.append(note)
        return notes

    @staticmethod
    def _read_manifest(path: Path) -> tuple[dict, str]:
        text = lint.read_text(path)
        return json.loads(text), sha256(text)

    @staticmethod
    def write_json(document: dict, path: Path | None) -> None:
        if path is None:
            sys.stdout.write(pretty_json(document))
        else:
            _write_private_json(path, document)

    @staticmethod
    def usage() -> str:
        return (
            "Usage: lint_taelgar_notes.py COMMAND [options]\n"
            "  prepare   Build shared deterministic and freshness evidence packets\n"
            "  workspace Create bounded shards and staged candidate copies\n"
            "  snapshot  Compatibility mode for a legacy live-note review\n"
            "  finalize  Preflight and optionally write all lint completion states\n"
        )


def main(argv: list[str] | None = None) -> int:
    return CLI(sys.argv[1:] if argv is None else argv).run()


if __name__ == "__main__":
    raise SystemExit(main())
