#!/usr/bin/env python3
"""Index Worldbuilding mentions for canonical-note research."""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import inspect
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from lint_json import compact_json, pretty_json
from lint_note_common import mask_markdown_code, normalize, read_text, yaml_load
from lint_note_model import ParsedNote
from validate_taelgar_note import NoteIndex

SOURCE_ROOT = "Worldbuilding"
OUTPUT_PATH = "_tools/Cache/worldbuilding_discussion_index.json"
SCHEMA_VERSION = 2
EXCLUDED_DIRECTORY_SEGMENTS = ["Staging"]
EXCLUDED_SOURCE_ROOTS = ["Worldbuilding/Agentic Review"]
MATCH_KIND_ORDER = ("title", "link", "embed", "name")

WIKILINK = re.compile(r"(!?)\[\[([^\]\n]+)\]\]")
IDENTITY_TOKEN = re.compile(r"(?:[^\W_]|['’\-])+")
DISPLAY_IDENTITY = re.compile(rf"{IDENTITY_TOKEN.pattern}(?:\s+{IDENTITY_TOKEN.pattern})*")
NON_IDENTITY_PREFIX = re.compile(r"(?:The|This|That|Here|Source|Note)\b", re.IGNORECASE)
DATED_FILENAME = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2})(?: to ([0-9]{4}-[0-9]{2}-[0-9]{2}))? - (.+)")


class Error(Exception):
    """Invalid or stale Worldbuilding discussion index."""


def source_documents(root):
    root = Path(root)
    documents = []
    for absolute in discussion_source_paths(root):
        path = absolute.relative_to(root).as_posix()
        text = read_text(absolute)
        documents.append((path, text, {**source_metadata(path, text), "sha256": _text_sha256(text)}))
    return documents


def build(root, *, documents=None, subjects=None):
    root = Path(os.path.abspath(Path(root).expanduser()))
    if subjects is None:
        subjects = subject_notes(root)
    if documents is None:
        documents = source_documents(root)
    note_index = NoteIndex(root)
    subject_paths = {note.path for note in subjects}
    aliases = discover_link_aliases(documents, note_index, subject_paths)
    identity_targets = unique_targets_by_identity(subjects, aliases)
    targets_by_identity = {normalize(identity): target for identity, target in identity_targets.items()}
    matcher = build_identity_matcher(identity_targets)
    mentions_by_target = defaultdict(list)
    for path, text, metadata in documents:
        matches = scan_source(
            path=path,
            text=text,
            metadata={key: value for key, value in metadata.items() if key != "sha256"},
            note_index=note_index,
            subject_paths=subject_paths,
            targets_by_identity=targets_by_identity,
            identity_matcher=matcher,
        )
        for target, record in matches.items():
            mentions_by_target[target].append(record)

    sources = [metadata for _, _, metadata in documents]
    identities = {note.path: identity_sha256(note) for note in subjects}
    subject_records = []
    for note in subjects:
        mentions = sorted(mentions_by_target.get(note.path, ()), key=lambda record: record["path"])
        if mentions:
            subject_records.append(_subject_record(note, identities[note.path], mentions))

    return {
        "schemaVersion": SCHEMA_VERSION,
        "sourceRoot": SOURCE_ROOT,
        "excludedDirectorySegments": EXCLUDED_DIRECTORY_SEGMENTS,
        "excludedSourceRoots": EXCLUDED_SOURCE_ROOTS,
        "implementationSha256": implementation_sha256(),
        "sourceInventorySha256": inventory_sha256(sources),
        "sources": sources,
        "identityIndex": identities,
        "subjects": subject_records,
    }


def _subject_record(note, identity, mentions):
    name = note.data.get("name")
    if name is None or name is False:
        name = Path(note.path).stem
    return {
        "path": note.path, "name": name, "identitySha256": identity,
        "sourceCount": len(mentions), "threadCount": len({record["threadCluster"] for record in mentions}),
        "significant": len(mentions) >= 2, "sources": mentions,
    }


def discussion_source_paths(root):
    root = Path(root)
    paths = []
    excluded_segments = {segment.lower() for segment in EXCLUDED_DIRECTORY_SEGMENTS}
    excluded_prefixes = tuple(prefix.lower() + "/" for prefix in EXCLUDED_SOURCE_ROOTS)
    for path in (root / SOURCE_ROOT).rglob("*.md"):
        relative = path.relative_to(root)
        if any(part.startswith(".") for part in relative.parts):
            continue
        if relative.as_posix().lower().startswith(excluded_prefixes):
            continue
        if any(part.lower() in excluded_segments for part in relative.parts[:-1]):
            continue
        paths.append(path)
    # The stored inventory used Ruby Pathname ordering, where a separator sorts
    # before ordinary characters (for instance "Chats/" before "Chats and Emails.md").
    return sorted(paths, key=lambda path: path.parts)


def subject_notes(root):
    root = Path(root)
    notes = []
    for path in root.rglob("*.md"):
        relative = path.relative_to(root)
        if path.name == "AGENTS.md" or path.name.startswith("."):
            continue
        if any(part == SOURCE_ROOT or part.startswith((".", "_")) for part in relative.parts[:-1]):
            continue
        try:
            notes.append(ParsedNote(relative.as_posix(), read_text(path)))
        except (FileNotFoundError, PermissionError):
            continue
    return sorted(notes, key=lambda note: note.path)


def discover_link_aliases(documents, note_index, subject_paths):
    aliases = defaultdict(list)
    for path, text, _ in documents:
        for _, raw in WIKILINK.findall(mask_markdown_code(text)):
            _, _, display = raw.partition("|")
            if plausible_display_identity(display):
                for target in note_index.resolve(raw, path):
                    if target in subject_paths:
                        aliases[target].append(display.strip())
    return {path: list(dict.fromkeys(values)) for path, values in aliases.items()}


def plausible_display_identity(display):
    value = "" if display is None else str(display).strip()
    return bool(
        value and distinctive_plain_identity(value) and value[0].isupper()
        and DISPLAY_IDENTITY.fullmatch(value) and not NON_IDENTITY_PREFIX.match(value)
    )


def unique_targets_by_identity(subjects, link_aliases=None):
    link_aliases = link_aliases or {}
    owners = defaultdict(set)
    labels = {}
    for note in subjects:
        for identity in [*note.identity_names, *link_aliases.get(note.path, ())]:
            if distinctive_plain_identity(identity):
                normalized = normalize(identity)
                owners[normalized].add(note.path)
                labels.setdefault(normalized, identity)
    return {labels[normalized]: next(iter(paths)) for normalized, paths in owners.items() if len(paths) == 1}


def distinctive_plain_identity(identity):
    value = "" if identity is None else str(identity).strip()
    return len(value) >= 7 or re.search(r"[\s'’\-]", value) is not None


def build_identity_matcher(identities):
    buckets = defaultdict(list)
    patterns = {}
    for identity in identities:
        first_token = IDENTITY_TOKEN.search(identity)
        if first_token:
            buckets[normalize(first_token[0])].append(identity)
        patterns[identity] = re.compile(rf"(?<!\w){re.escape(identity)}(?!\w)", re.IGNORECASE)
    return {
        "buckets": {
            token: sorted(dict.fromkeys(values), key=lambda value: (-len(value), value.lower()))
            for token, values in buckets.items()
        },
        "patterns": patterns,
    }


def matched_identities(text, matcher):
    buckets = matcher["buckets"]
    patterns = matcher["patterns"]
    tokens = dict.fromkeys(normalize(token) for token in IDENTITY_TOKEN.findall(text))
    candidates = dict.fromkeys(identity for token in tokens for identity in buckets.get(token, ()))
    return [identity for identity in candidates if patterns[identity].search(text)]


def scan_source(*, path, text, metadata, note_index, subject_paths, targets_by_identity, identity_matcher):
    records = {}
    for identity in matched_identities(metadata["title"], identity_matcher):
        add_match(records, targets_by_identity.get(normalize(identity)), metadata, "title", identity=identity)

    for number, line in enumerate(mask_markdown_code(text).split("\n"), 1):
        links = WIKILINK.findall(line)
        # Process links before embeds to preserve stable order for ties.
        for embed, kind in (("", "link"), ("!", "embed")):
            for marker, raw in links:
                if marker != embed:
                    continue
                for target in note_index.resolve(raw, path):
                    if target in subject_paths:
                        add_match(records, target, metadata, kind, line=number, link=raw)

        plain_line = WIKILINK.sub(" ", line)
        for identity in matched_identities(plain_line, identity_matcher):
            add_match(records, targets_by_identity.get(normalize(identity)), metadata, "name", line=number, identity=identity)

    for record in records.values():
        record["matchKinds"] = [kind for kind in MATCH_KIND_ORDER if kind in record["matchKinds"]]
        for field in ("mentionLines", "matchedIdentities", "matchedLinks"):
            key = None if field == "mentionLines" else str.lower
            if record[field]:
                record[field] = sorted(dict.fromkeys(record[field]), key=key)
            else:
                del record[field]
    return records


def add_match(records, target, metadata, kind, *, line=None, identity=None, link=None):
    if target is None:
        return
    record = records.setdefault(target, {
        **metadata, "matchKinds": [], "mentionLines": [], "matchedIdentities": [], "matchedLinks": [],
    })
    record["matchKinds"].append(kind)
    if line is not None:
        record["mentionLines"].append(line)
    if identity is not None:
        record["matchedIdentities"].append(identity)
    if link is not None:
        record["matchedLinks"].append(link)


def source_metadata(path, _text=None):
    file = Path(path)
    dated = DATED_FILENAME.fullmatch(file.stem)
    title = dated[3].strip() if dated else file.stem
    folder = file.parent.as_posix()
    record = {
        "path": path, "title": title, "folder": folder,
        "sourceKind": file.parts[1] if len(file.parts) > 2 else SOURCE_ROOT,
    }
    if dated:
        thread_title = re.sub(r"\s+", "-", normalize(title))
        record.update(dateStart=dated[1], dateEnd=dated[2] or dated[1], threadCluster=f"{folder}:{thread_title}")
    else:
        record["threadCluster"] = re.sub(r"\.md\Z", "", path, flags=re.IGNORECASE)
    return record


def _text_sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def identity_sha256(note):
    payload = {"path": note.path, "name": note.data.get("name"), "identities": sorted(note.identity_names, key=str.lower)}
    return _text_sha256(compact_json(payload))


def inventory_sha256(sources):
    return _text_sha256(compact_json([[source["path"], source["sha256"]] for source in sources]))


def implementation_sha256():
    dependencies = (NoteIndex, ParsedNote, normalize, yaml_load, pretty_json)
    files = [Path(__file__), *(Path(inspect.getfile(item)) for item in dependencies)]
    return _text_sha256("\n".join(hashlib.sha256(file.read_bytes()).hexdigest() for file in files))


def read_and_validate(root):
    try:
        data = json.loads(read_text(Path(root) / OUTPUT_PATH))
    except json.JSONDecodeError as error:
        raise Error(f"Worldbuilding discussion cache is invalid JSON: {error}") from error
    if not (
        isinstance(data, dict) and data.get("schemaVersion") == SCHEMA_VERSION
        and data.get("sourceRoot") == SOURCE_ROOT
        and data.get("excludedDirectorySegments") == EXCLUDED_DIRECTORY_SEGMENTS
        and data.get("excludedSourceRoots") == EXCLUDED_SOURCE_ROOTS
        and isinstance(data.get("sources"), list) and isinstance(data.get("subjects"), list)
        and isinstance(data.get("identityIndex"), dict)
    ):
        raise Error("Worldbuilding discussion cache uses an unsupported schema.")
    sources, subjects = data["sources"], data["subjects"]
    if not (
        all(isinstance(row, dict) and isinstance(row.get("path"), str) and isinstance(row.get("sha256"), str) for row in sources)
        and all(isinstance(row, dict) and isinstance(row.get("path"), str) and isinstance(row.get("sources"), list) for row in subjects)
    ):
        raise Error("Worldbuilding discussion cache contains malformed records.")
    if len({row["path"] for row in sources}) != len(sources):
        raise Error("Worldbuilding discussion cache contains duplicate source paths.")
    return data


def exact_current(root, data):
    return build(root) == data


def load_or_build(root, *, persist=True):
    root = Path(os.path.abspath(Path(root).expanduser()))
    documents, subjects = source_documents(root), subject_notes(root)
    try:
        data = read_and_validate(root)
    except (FileNotFoundError, Error):
        data = None
    if (
        data and data.get("implementationSha256") == implementation_sha256()
        and data.get("sourceInventorySha256") == inventory_sha256(metadata for _, _, metadata in documents)
        and data["identityIndex"] == {note.path: identity_sha256(note) for note in subjects}
    ):
        return data
    data = build(root, documents=documents, subjects=subjects)
    if persist:
        write_cache(root, data)
    return data


def write_cache(root, data):
    output = Path(root) / OUTPUT_PATH
    payload = pretty_json(data).encode("utf-8")
    if output.is_file() and output.read_bytes() == payload:
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, prefix=".worldbuilding-discussion-", suffix=".json", delete=False) as stream:
        temp_path = Path(stream.name)
        try:
            stream.write(payload)
            stream.close()
            temp_path.replace(output)
        finally:
            temp_path.unlink(missing_ok=True)


class Sidecar:
    def __init__(self, root, *, persist=True):
        try:
            self._data = load_or_build(root, persist=persist)
        except OSError as error:
            raise Error(f"Cannot refresh the Worldbuilding discussion cache: {error}") from error
        self._subjects = {record["path"]: record for record in self._data["subjects"]}
        self.reference = {"path": OUTPUT_PATH, "schemaVersion": SCHEMA_VERSION, "sha256": _text_sha256(pretty_json(self._data))}

    def for_note(self, note):
        expected_identity = self._data["identityIndex"].get(note.path)
        if expected_identity != identity_sha256(note):
            raise Error(f"Worldbuilding discussion target changed during the query: {note.path}; retry with the current note.")
        record = self._subjects.get(note.path)
        return record if record is not None else _subject_record(note, expected_identity, [])


class _QueryAction(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        namespace.mode = "query"
        namespace.query = values


class CLI:
    def __init__(self, argv):
        self.argv = argv

    def run(self):
        parser = argparse.ArgumentParser(description=__doc__)
        parser.set_defaults(mode="check")
        parser.add_argument("--root", type=Path, default=Path.cwd(), help="Vault root")
        parser.add_argument("--check", dest="mode", action="store_const", const="check", help="Check cache without writing it")
        parser.add_argument("--write", dest="mode", action="store_const", const="write", help="Refresh the local JSON cache if needed")
        parser.add_argument("--query", type=Path, action=_QueryAction, help="Return the complete discussion record for one canonical note")
        parser.add_argument("--no-cache", action="store_true", help="Query fresh data in memory without writing the cache")
        try:
            options = parser.parse_args(self.argv)
        except SystemExit as error:
            return error.code
        if options.no_cache and options.mode != "query":
            print("--no-cache requires --query", file=sys.stderr)
            return 2
        root = Path(os.path.abspath(options.root.expanduser()))
        try:
            if options.mode == "write":
                write_cache(root, build(root))
            elif options.mode == "query":
                relative = options.query
                if relative.is_absolute():
                    relative = Path(os.path.relpath(relative, root))
                note = ParsedNote(relative.as_posix(), read_text(root / relative))
                sys.stdout.write(pretty_json(Sidecar(root, persist=not options.no_cache).for_note(note)))
            elif not exact_current(root, read_and_validate(root)):
                raise Error("Worldbuilding discussion cache is stale; the next query will refresh it automatically.")
        except (Error, OSError, ValueError) as error:
            print(error, file=sys.stderr)
            return 2
        return 0


def main(argv=None):
    return CLI(argv).run()


if __name__ == "__main__":
    raise SystemExit(main())
