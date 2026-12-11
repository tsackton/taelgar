#!/usr/bin/env python3
"""Build and audit pronunciation guidance extracted from Background/Languages.md."""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

import yaml

from lint_json import pretty_json
from lint_note_common import scalar_text, yaml_load
from lint_note_model import ParsedNote
from taelgar.lint_yaml import yaml_error_message

SOURCE_PATH = "Background/Languages.md"
OUTPUT_PATH = "_vault/Reference Data/language_pronunciation_analogues.json"
SCHEMA_VERSION = 2
AUDIT_SCHEMA_VERSION = 1
MAPPING_STATUSES = {"defined", "provisional", "undetermined"}
AUDIT_IGNORED_VALUES = {"unknown"}

LANGUAGE_NAME_OVERRIDES = {"Illoria": "Illorian"}
FAMILY_NAME_OVERRIDES = {
    "Drankorian Language Family": "Drankorian",
    "Northros Language Family": "Northros",
    "Eastros Language Family": "Eastros",
}
FAMILY_LOOKUP_TERM_OVERRIDES = {
    "Drankorian": ["Drankorian Language Family"],
    "Northros": ["Northros", "Northos", "Northros Language Family"],
    "Eastros": ["Eastros Language Family"],
}
PARENT_LANGUAGE_OVERRIDES = {"Free Orcish": "Orcish"}
LOOKUP_TERM_OVERRIDES = {
    "Common": ["Common"],
    "Eastros": ["Eastros"],
    "Drankorian": ["Drankorian", "Drankor"],
    "Cymean": ["Cymean", "Cymea"],
    "Isinguese": ["Isinguese", "Isingue"],
    "Chardonian": ["Chardonian", "Chardonians", "Chardon"],
    "Illorian": ["Illorian", "Illoria"],
    "Old Northros": ["Old Northros"],
    "Old Zimkovan": ["Old Zimkovan"],
    "Mawaran": ["Mawaran", "Mawarian", "Mawakel"],
    "Deno'qai": ["Deno'qai"],
    "Vargaldi": ["Vargaldi"],
    "Ancient Eastros": ["Ancient Eastros"],
    "Skaegish": ["Skaegish", "Skaer"],
    "Urksan": ["Urksan", "Urskan", "Ursk"],
    "Old Tollish": ["Old Tollish"],
    "Zimkovan": ["Zimkovan", "Zimkova", "Zimka"],
    "Sembaran": ["Sembaran", "Sembara"],
    "Addermarian": ["Addermarian", "Addermarians", "Addermarch"],
    "Tollish": ["Tollish", "Tollen", "Tollender"],
    "Dunmari": ["Dunmari", "Dunmar"],
    "Vosic": ["Vosic", "Vos", "Vostok"],
    "Tyrwinghan": ["Tyrwinghan", "Tyrwinghans", "Tyrwingha"],
    "Hkaran": ["Hkaran", "Hkar"],
    "Dwarvish": ["Dwarvish", "Dwarven", "Dwarf", "Dwarves"],
    "Elvish": ["Elvish", "Elven", "Elf", "Elves"],
    "Lizardling": ["Lizardling", "Lizardfolk"],
    "Stoneborn": ["Stoneborn"],
    "Orcish": ["Orcish", "Orc", "Orcs"],
    "Free Orcish": ["Free Orcish", "Free Orcs", "People of the Rainbow"],
    "Goblin": ["Goblin", "Goblins", "Hobgoblin", "Hobgoblins", "Katonylev"],
    "Halfling": ["Halfling", "Halflings"],
    "Centaur": ["Centaur", "Centaurs"],
    "Giant": ["Giant", "Giants", "Titan", "Titans"],
    "Kenku": ["Kenku"],
    "Merfolk": ["Merfolk"],
    "Gnoll": ["Gnoll", "Gnolls"],
    "Sylvan": ["Sylvan", "Feywild", "Fey"],
    "Primordial": ["Primordial", "Aquan", "Auran", "Ignan", "Terran", "Elemental", "Elementals"],
}


class Error(Exception):
    """Invalid or stale pronunciation guidance."""


def build(root):
    source = Path(root) / SOURCE_PATH
    if not source.is_file():
        raise Error(f"Language source note is missing: {SOURCE_PATH}")
    source_bytes = source.read_bytes()
    catalog = extract_catalog(source_bytes.decode("utf-8"))
    resolve_fallback_guidance(catalog["families"], catalog["languages"])
    validate_catalog(catalog["families"], catalog["languages"])
    return {
        "schemaVersion": SCHEMA_VERSION,
        "sourcePath": SOURCE_PATH,
        "sourceSha256": hashlib.sha256(source_bytes).hexdigest(),
        **catalog,
    }


def extract_catalog(text):
    families = []
    languages = []
    current_family = None
    current_language = None
    for number, line in enumerate(text.split("\n"), 1):
        heading = re.fullmatch(r"(#+)\s+(.+?)\s*", line, re.ASCII)
        if heading:
            level = len(heading[1])
            title = heading[2].strip()
            current_language = None
            if level == 2:
                current_family = None
                family = FAMILY_NAME_OVERRIDES.get(title)
                if family:
                    current_family = {
                        "entryType": "family", "family": family,
                        "lookupTerms": FAMILY_LOOKUP_TERM_OVERRIDES.get(family, [title]),
                        "guidance": None, "sourceHeading": title, "sourceHeadingLine": number,
                    }
                    families.append(current_family)
            elif level == 5:
                language = LANGUAGE_NAME_OVERRIDES.get(title, title)
                entry = {
                    "entryType": "language", "language": language,
                    "lookupTerms": LOOKUP_TERM_OVERRIDES.get(language, list(dict.fromkeys((language, title)))),
                    "family": current_family and current_family["family"],
                    "parentLanguage": PARENT_LANGUAGE_OVERRIDES.get(language),
                    "fallbackGuidance": [], "sourceHeading": title, "sourceHeadingLine": number,
                }
                current_language = {key: value for key, value in entry.items() if value is not None}
                languages.append(current_language)
            continue

        analogue = extract_analogue_text(line)
        if not analogue:
            continue
        if current_language:
            if current_language.get("directGuidance"):
                raise Error(f"Multiple analogue lines found for {current_language['language']}.")
            current_language["directGuidance"] = guidance_record(
                kind="direct", analogue_text=analogue,
                source_heading=current_language["sourceHeading"], source_line=number,
            )
        elif current_family:
            if current_family["guidance"]:
                raise Error(f"Multiple analogue lines found for {current_family['family']} language family.")
            current_family["guidance"] = guidance_record(
                kind="family", analogue_text=analogue,
                source_heading=current_family["sourceHeading"], source_line=number,
            )
    return {"families": families, "languages": languages}


def extract_analogue_text(line):
    normalized = line.strip().replace("*", "").replace("_", "")
    match = re.fullmatch(r"Real world (?:analog|mapping)\s*:\s*(.+?)\s*", normalized, re.IGNORECASE | re.ASCII)
    return match[1].strip() if match else None


def guidance_record(*, kind, analogue_text, source_heading, source_line, source=None):
    record = {
        "kind": kind, "source": source, "mappingStatus": mapping_status(analogue_text),
        "analogueText": analogue_text, "sourceHeading": source_heading, "sourceLine": source_line,
    }
    return {key: value for key, value in record.items() if value is not None}


def resolve_fallback_guidance(families, languages):
    families_by_name = {entry["family"]: entry for entry in families}
    languages_by_name = {entry["language"]: entry for entry in languages}
    for language in languages:
        fallbacks = []
        if parent_name := language.get("parentLanguage"):
            parent = languages_by_name.get(parent_name)
            if parent is None:
                raise Error(f"Parent language is missing for {language['language']}: {parent_name}")
            source = parent.get("directGuidance") or next(iter(parent["fallbackGuidance"]), None)
            if source is None:
                raise Error(f"Parent language has no pronunciation guidance for {language['language']}: {parent_name}")
            fallbacks.append({**source, "kind": "parent_language", "source": parent_name})
        if family_name := language.get("family"):
            family = families_by_name.get(family_name)
            if family is None:
                raise Error(f"Language family is missing for {language['language']}: {family_name}")
            if not family["guidance"]:
                raise Error(f"Language family has no pronunciation guidance: {family_name}")
            fallbacks.append({**family["guidance"], "source": family_name})
        language["fallbackGuidance"] = fallbacks


def mapping_status(text):
    normalized = text.lower()
    if re.match(r"(?:not defined|undetermined|not determined|nothing specific|none\s*,?\s*specifically)", normalized):
        return "undetermined"
    if re.search(r"\b(?:likely|may change|might|possible|diverse)\b", normalized):
        return "provisional"
    return "defined"


def _positive_integer_prefix(value):
    match = re.match(r"[+-]?[0-9]+", scalar_text(value).lstrip())
    return match is not None and int(match[0]) > 0


def validate_catalog(families, languages):
    if not languages:
        raise Error(f"No language entries were found in {SOURCE_PATH}.")

    family_names, language_names, family_terms, language_terms = [], [], [], []
    for entry in families:
        validate_identity_entry(entry, "family", "family", family_names, family_terms)
        validate_guidance(entry.get("guidance"), f"language family {entry['family']}")
    for entry in languages:
        validate_identity_entry(entry, "language", "language", language_names, language_terms)
        direct = entry.get("directGuidance")
        fallbacks = entry.get("fallbackGuidance")
        if direct is not None and direct is not False:
            validate_guidance(direct, f"language {entry['language']}")
        if not isinstance(fallbacks, list):
            raise Error(f"fallbackGuidance must be a list: {entry['language']}")
        for guidance in fallbacks:
            validate_guidance(guidance, f"language {entry['language']} fallback")
        if direct is None and not fallbacks:
            raise Error(f"Every language needs direct or inherited pronunciation guidance: {entry['language']}")

    for label, values in (
        ("Language family names", family_names), ("Language names", language_names),
        ("Language family lookup terms", family_terms), ("Language lookup terms", language_terms),
    ):
        if len(set(values)) != len(values):
            raise Error(f"{label} must be unique.")


def validate_identity_entry(entry, expected_type, identity_key, names, lookup_terms):
    if not isinstance(entry, dict):
        raise Error(f"Invalid {expected_type} pronunciation-guidance entry.")
    identity = scalar_text(entry.get(identity_key)).strip()
    terms = entry.get("lookupTerms")
    if not (
        entry.get("entryType") == expected_type and identity and isinstance(terms, list) and terms
        and scalar_text(entry.get("sourceHeading")).strip() and _positive_integer_prefix(entry.get("sourceHeadingLine"))
    ):
        raise Error(f"Invalid {expected_type} pronunciation-guidance entry: {identity}")
    if not all(isinstance(term, str) and term.strip() for term in terms):
        raise Error(f"{expected_type} lookup terms must be nonempty strings: {identity}")
    names.append(identity.lower())
    lookup_terms.extend(term.lower() for term in terms)


def validate_guidance(guidance, label):
    if not (
        isinstance(guidance, dict) and guidance.get("kind") in ("direct", "family", "parent_language")
        and scalar_text(guidance.get("mappingStatus")) in MAPPING_STATUSES
        and scalar_text(guidance.get("analogueText")).strip() and scalar_text(guidance.get("sourceHeading")).strip()
        and _positive_integer_prefix(guidance.get("sourceLine"))
    ):
        raise Error(f"Invalid pronunciation guidance for {label}.")


def audit_name_languages(root, data):
    root = Path(root)
    values = defaultdict(list)
    parse_errors = []
    for path in sorted(root.rglob("*.md")):
        relative = path.relative_to(root)
        if excluded_note_path(relative) or path.name.startswith("."):
            continue
        text = path.read_bytes().decode("utf-8")
        if "%%^Metadata:names:v1%%" not in text:
            continue
        for payload in ParsedNote(relative.as_posix(), text).name_payloads:
            try:
                entries = yaml_load(payload)
            except yaml.YAMLError as error:
                parse_errors.append({"path": relative.as_posix(), "error": yaml_error_message(error)})
                continue
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if isinstance(entry, dict) and (language := scalar_text(entry.get("language")).strip()):
                    values[language].append(relative.as_posix())

    ignored, uncovered = [], []
    covered_value_count = covered_entry_count = 0
    for language, paths in sorted(values.items()):
        record = {"language": language, "count": len(paths), "paths": sorted(set(paths))}
        if language.lower() in AUDIT_IGNORED_VALUES:
            ignored.append(record)
        elif not matching_guidance_labels(data, language):
            uncovered.append(record)
        else:
            covered_value_count += 1
            covered_entry_count += len(paths)
    return {
        "schemaVersion": AUDIT_SCHEMA_VERSION, "sourcePath": SOURCE_PATH,
        "summary": {
            "languageValues": len(values), "nameEntries": sum(map(len, values.values())),
            "coveredLanguageValues": covered_value_count, "coveredNameEntries": covered_entry_count,
            "ignoredLanguageValues": len(ignored), "uncoveredLanguageValues": len(uncovered),
        },
        "ignored": ignored, "uncovered": uncovered, "parseErrors": parse_errors,
    }


def matching_guidance_labels(data, value):
    labels = []
    for entry in (data.get("languages") or []) + (data.get("families") or []):
        if any(lookup_match(value, term) for term in entry.get("lookupTerms") or []):
            kind = entry["entryType"]
            labels.append(f"{kind}:{scalar_text(entry.get(kind))}")
    return sorted(labels)


def lookup_match(value, term):
    return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", scalar_text(value), re.IGNORECASE) is not None


def excluded_note_path(relative):
    return any(segment == "Worldbuilding" or segment.startswith((".", "_")) for segment in relative.parts[:-1])


def stale(root):
    root = Path(root)
    output = root / OUTPUT_PATH
    return not output.is_file() or (root / SOURCE_PATH).stat().st_mtime_ns > output.stat().st_mtime_ns


def read_and_validate_sidecar(root):
    data = json.loads((Path(root) / OUTPUT_PATH).read_bytes())
    if not (
        isinstance(data, dict) and data.get("schemaVersion") == SCHEMA_VERSION
        and isinstance(data.get("families"), list) and isinstance(data.get("languages"), list)
    ):
        raise Error("Language pronunciation sidecar uses an unsupported schema.")
    validate_catalog(data["families"], data["languages"])
    return data


class CLI:
    def __init__(self, argv):
        self.argv = argv

    def run(self):
        parser = argparse.ArgumentParser(description=__doc__)
        parser.set_defaults(mode="check")
        parser.add_argument("--root", type=Path, default=Path.cwd(), help="Vault root")
        for mode, help_text in (
            ("check", "Verify sidecar freshness and schema"), ("write", "Regenerate the JSON sidecar"),
            ("audit", "Report name-block language values not covered by the sidecar"),
        ):
            parser.add_argument(f"--{mode}", dest="mode", action="store_const", const=mode, help=help_text)
        try:
            options = parser.parse_args(self.argv)
        except SystemExit as error:
            return error.code
        root = options.root.expanduser().absolute()
        try:
            if options.mode == "write":
                (root / OUTPUT_PATH).write_bytes(pretty_json(build(root)).encode("utf-8"))
            else:
                if stale(root):
                    raise Error(f"Language pronunciation sidecar is older than {SOURCE_PATH}; run with --write.")
                data = read_and_validate_sidecar(root)
                if options.mode == "audit":
                    sys.stdout.write(pretty_json(audit_name_languages(root, data)))
        except (Error, OSError, ValueError) as error:
            print(error, file=sys.stderr)
            return 2
        return 0


def main(argv=None):
    return CLI(argv).run()


if __name__ == "__main__":
    raise SystemExit(main())
