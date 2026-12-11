#!/usr/bin/env python3
"""Build and verify the lint catalog from the declarations in vault governance notes."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

import yaml

from lint_json import compact_json, pretty_json

SCHEMA_VERSION = 1
OUTPUT_PATH = "_vault/Reference Data/taelgar_lint_values.json"

VALUE_FIELDS = {
    "descriptiveTags": ("_vault/Note Categorization.md", "linterDescriptiveTags"),
    "campaignRecordTags": ("_vault/Note Categorization.md", "linterCampaignRecordTags"),
    "knownToRequiredTags": ("_vault/Note Categorization.md", "linterKnownToRequiredTags"),
    "nameStatuses": ("_vault/Name Metadata.md", "linterNameStatuses"),
    "openNameStatuses": ("_vault/Name Metadata.md", "linterOpenNameStatuses"),
    "commonNamedSubjectTags": ("_vault/Name Metadata.md", "linterCommonNamedSubjectTags"),
    "pronunciationPlaceholders": ("_vault/Name Metadata.md", "linterPronunciationPlaceholders"),
    "pronunciationPlaceholderPrefixes": ("_vault/Name Metadata.md", "linterPronunciationPlaceholderPrefixes"),
    "placeTypes": ("_vault/Data Categorization/Place Categories.md", "canonical"),
    "dmOwners": ("_vault/Note Status.md", "linterDmOwners"),
    "dmNotes": ("_vault/Note Status.md", "linterDmNotes"),
    "localDmReviewOwners": ("_vault/Note Status.md", "linterLocalDmReviewOwners"),
    "audienceSpecialValues": ("_vault/Campaign Registry.md", "linterAudienceSpecialValues"),
    "mapRequiredPlaceTypes": ("_vault/Note Categorization.md", "linterMapRequiredPlaceTypes"),
}

ALIAS_FIELDS = {
    "descriptiveTags": ("_vault/Note Categorization.md", "linterDescriptiveTagAliases"),
    "placeTypes": ("_vault/Data Categorization/Place Categories.md", "linterAliases"),
}

SUBSETS = {
    "openNameStatuses": "nameStatuses",
    "commonNamedSubjectTags": "descriptiveTags",
    "campaignRecordTags": "descriptiveTags",
    "knownToRequiredTags": "descriptiveTags",
    "localDmReviewOwners": "dmOwners",
    "mapRequiredPlaceTypes": "placeTypes",
}


class Error(ValueError):
    """A missing, malformed or outdated declaration or catalog."""


def source_fields():
    fields = {}
    for path, field in (*VALUE_FIELDS.values(), *ALIAS_FIELDS.values()):
        fields.setdefault(path, set()).add(field)
    return {path: sorted(fields[path]) for path in sorted(fields)}


def declaration(text, path, field):
    matches = re.findall(rf"^{re.escape(field)}::[ \t]*(.*)$", text, re.M)
    if len(matches) != 1:
        raise Error(f"{path} must contain exactly one {field}:: declaration.")
    return matches[0].strip()


def declaration_digest(text, path, fields):
    values = {name: declaration(text, path, name) for name in fields}
    return hashlib.sha256(compact_json(values).encode()).hexdigest()


def _string(value):
    return isinstance(value, str) and bool(value.strip())


def _parse(text, path, field, *, mapping):
    raw = declaration(text, path, field)
    source = raw if mapping else f"[{raw}]"
    try:
        if any(isinstance(token, yaml.tokens.AliasToken) for token in yaml.scan(source)):
            raise yaml.YAMLError("aliases are not allowed")
        parsed = yaml.safe_load(source)
    except yaml.YAMLError as exc:
        kind = "mapping" if mapping else "list"
        raise Error(f"{path} {field} is not valid {kind} data: {str(exc).splitlines()[0]}") from exc
    if mapping:
        if not isinstance(parsed, dict) or not all(_string(k) and _string(v) for k, v in parsed.items()):
            raise Error(f"{path} {field} must be a string-to-string mapping.")
    elif not isinstance(parsed, list) or not parsed or not all(map(_string, parsed)):
        raise Error(f"{path} {field} must be a nonempty comma-separated list of quoted strings.")
    return parsed


def build(root):
    sources, texts = [], {}
    for path, fields in source_fields().items():
        source = Path(root) / path
        if not source.is_file():
            raise Error(f"Lint value source is missing: {path}")
        texts[path] = source.read_text(encoding="utf-8")
        sources.append({"path": path, "fields": fields, "sha256": declaration_digest(texts[path], path, fields)})

    data = {"schemaVersion": SCHEMA_VERSION, "sources": sources}
    provenance = {}
    for section, fields in (("values", VALUE_FIELDS), ("aliases", ALIAS_FIELDS)):
        data[section] = {}
        for name, (path, field) in fields.items():
            data[section][name] = _parse(texts[path], path, field, mapping=section == "aliases")
            provenance[f"{section}.{name}"] = {"path": path, "field": field}
    data["provenance"] = provenance
    validate(data)
    return data


def validate(data):
    if not isinstance(data, dict) or data.get("schemaVersion") != SCHEMA_VERSION:
        raise Error("Lint value sidecar uses an unsupported schema.")
    values, aliases = data.get("values"), data.get("aliases")
    if not isinstance(values, dict) or not isinstance(aliases, dict):
        raise Error("Lint value sidecar must contain values and aliases objects.")
    for key in VALUE_FIELDS:
        items = values.get(key)
        if not isinstance(items, list) or not items or not all(_string(v) and v == v.strip() for v in items):
            raise Error(f"Lint value list {key} must contain nonempty strings.")
        if len(set(items)) != len(items):
            raise Error(f"Lint value list {key} contains duplicates.")
    for key in ALIAS_FIELDS:
        mapping = aliases.get(key)
        if not isinstance(mapping, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in mapping.items()
        ):
            raise Error(f"Lint alias map {key} must contain string pairs.")
        if any(v not in values[key] for v in mapping.values()):
            raise Error(f"Lint alias map {key} points to a value outside its accepted list.")
        if mapping.keys() & set(values[key]):
            raise Error(f"Lint alias map {key} repeats an already accepted value.")
    for subset, superset in SUBSETS.items():
        extras = [v for v in values[subset] if v not in values[superset]]
        if extras:
            raise Error(f"{subset} contains values absent from {superset}: {', '.join(extras)}")
    sources = data.get("sources")
    fields = source_fields()
    if not (isinstance(sources, list) and len(sources) == len(fields) and all(
        isinstance(entry, dict) and entry.get("path") == path and entry.get("fields") == names
        and re.fullmatch("[0-9a-f]{64}", str(entry.get("sha256", "")))
        for entry, (path, names) in zip(sources, fields.items())
    )):
        raise Error("Lint value sidecar source records are incomplete or unordered.")


def read(root):
    try:
        data = json.loads((Path(root) / OUTPUT_PATH).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise Error(f"{OUTPUT_PATH} is not valid JSON: {exc}") from exc
    validate(data)
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--check", action="store_false", dest="write", help="Verify the generated catalog (default)")
    parser.add_argument("--write", action="store_true", help="Regenerate the JSON catalog")
    parser.set_defaults(write=False)
    args = parser.parse_args(argv)
    try:
        expected = build(args.root)
        if args.write:
            (args.root / OUTPUT_PATH).write_text(pretty_json(expected), encoding="utf-8")
        elif read(args.root) != expected:
            raise Error(f"{OUTPUT_PATH} is stale; run with --write.")
    except (Error, OSError, UnicodeError) as exc:
        print(exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
