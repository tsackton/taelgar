#!/usr/bin/env python3
"""Check and format Taelgar notes and report candidate evidence for contextual review."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from functools import cached_property
import json
import math
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
import sys

import yaml

import generate_taelgar_lint_values as lint_values
from lint_note_common import (
    DM_NOTES_REVIEW_VERSION, FRONTMATTER_CLASSIFICATION_FIELDS, FRONTMATTER_HEAD_FIELDS,
    FRONTMATTER_IDENTITY_FIELDS, FRONTMATTER_RELATIONSHIP_FIELDS, FRONTMATTER_TAIL_FIELDS,
    LEGACY_ARTICLE_BLOCK_PATTERN, LINT_BLOCK_PATTERN, LINT_OWNED_BODY_PATTERNS, METADATA_BLOCK_PATTERN,
    METADATA_VERSIONS, NAME_REVIEW_VERSION, POV_NOTES_BLOCK_PATTERN, POV_REVIEW_VERSION, SCHEMA_VERSION,
    SCOPED_CONTENT_BLOCK_PATTERN, SOURCE_PRIORITIES, VERSION, authored_body_candidate,
    authored_body_candidate_text, blank_span, known_metadata_marker, line_number, map_block_template,
    mask_block_examples, mask_markdown_code, normalize, read_text, relative_path, scalar_text,
    source_lines, text_without_lint_payload, world_square, yaml_load,
)
from lint_note_model import FrontmatterFormatter, ParsedNote
from taelgar.lint_yaml import parse_timestamp, version_key


def unique(values):
    return list(dict.fromkeys(values))


def file_mtime(path):
    seconds, nanos = divmod(path.stat().st_mtime_ns, 10 ** 9)
    instant = datetime.fromtimestamp(seconds, timezone.utc).astimezone().replace(microsecond=nanos // 1000)
    return instant.isoformat(timespec="microseconds")


class CampaignRegistry:
    """Resolve lint campaign IDs and names, with no session-bundle requirement."""
    def __init__(self, root):
        root = Path(root).absolute()
        path = root / "_tools/Config/campaign-registry.json"
        if not path.is_file():
            raise ValueError(f"Campaign registry not found: {path}")
        try:
            entries = json.loads(read_text(path))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Campaign registry is invalid JSON: {exc}") from exc
        if not isinstance(entries, dict) or not entries:
            raise ValueError(f"{path}: expected a nonempty mapping of IDs to index notes")
        self.campaigns = []
        self._lookup = {}
        owners = set()
        for code, target in entries.items():
            if (not re.fullmatch(r"[a-z][a-z0-9]*", code)
                    or not isinstance(target, str) or not target.endswith(".md") or Path(target).is_absolute()):
                raise ValueError(f"{path}: invalid campaign entry {code}: {target!r}")
            note_path = root / target
            resolved = note_path.resolve()
            if not note_path.is_file() or root.resolve() not in resolved.parents:
                raise ValueError(f"{code}: missing or external index note {target}")
            if resolved in owners:
                raise ValueError(f"{code}: duplicate index note {target}")
            owners.add(resolved)
            note = ParsedNote(target, read_text(note_path))
            name = note.data.get("name")
            if note.yaml_error or not isinstance(name, str) or not name.strip():
                raise ValueError(f"{code}: invalid index frontmatter or missing name in {target}")
            entry = {**note.data, "code": code}
            self.campaigns.append(entry)
            for value in (code, name):
                key = normalize(value)
                if key in self._lookup and self._lookup[key] != entry:
                    raise ValueError(f"{code}: ambiguous campaign value {value}")
                self._lookup[key] = entry

    def resolve(self, value):
        return (self.resolve_entry(value) or {}).get("code")

    def resolve_entry(self, value):
        return self._lookup.get(normalize(value))

    def canonical_name(self, value):
        return (self.resolve_entry(value) or {}).get("name")

    def campaign_for_path(self, path):
        path = str(path).replace("\\", "/")
        matches = (
            row for row in self.campaigns if (directory := row.get("campaignDirectory"))
            and (path == directory or path.startswith(directory + "/"))
        )
        return max(matches, key=lambda row: len(row["campaignDirectory"]), default=None)


class LintValueCatalog:
    def __init__(self, root):
        self._root = Path(root).absolute()
        self._data = lint_values.read(self._root)
        for source in self._data["sources"]:
            path = self._root / source["path"]
            if not path.is_file():
                raise lint_values.Error(f"Lint value source is missing: {source['path']}")
            actual = lint_values.declaration_digest(read_text(path), source["path"], source["fields"])
            if actual != source["sha256"]:
                raise lint_values.Error(
                    f"{lint_values.OUTPUT_PATH} is stale for {source['path']}; regenerate it with "
                    "python3 _tools/Scripts/generate_taelgar_lint_values.py --write."
                )

    def values(self, key):
        return self._data["values"][key]

    def aliases(self, key):
        return self._data["aliases"].get(key, {})

    def canonical_value(self, key, value):
        raw = scalar_text(value)
        return raw if raw in self.values(key) else self.aliases(key).get(raw)


class NoteIndex:
    """Index all vault link targets and keep filename resolution separate from identity."""
    IMAGE_EXTENSIONS = set(".png .jpg .jpeg .gif .webp .svg .avif .bmp .tif .tiff .heic".split())

    def __init__(self, root, *, notes=None):
        self._root = Path(root).absolute()
        notes = notes or {}
        self._by_filename = defaultdict(list)
        self._by_identity = defaultdict(list)
        self._by_path = {}
        for path in sorted(self._root.rglob("*.md")):
            rel = path.relative_to(self._root)
            if path.name == "AGENTS.md" or any(part.startswith(".") for part in rel.parts[:-1]):
                continue
            key = rel.as_posix()
            self._by_path[normalize(rel.with_suffix("").as_posix())] = key
            self._by_filename[normalize(path.stem)].append(key)
            try:
                parsed = notes[key] if key in notes else ParsedNote(key, read_text(path))
                for name in parsed.identity_names:
                    self._by_identity[normalize(name)].append(key)
            except (FileNotFoundError, PermissionError, IsADirectoryError):
                continue

    @staticmethod
    def _link_target(target):
        return re.split(r"\\?\|", scalar_text(target), maxsplit=1)[0]

    @classmethod
    def _clean_target(cls, target):
        clean = cls._link_target(target).split("#", 1)[0].split("^", 1)[0].strip()
        return re.sub(r"\.md$", "", clean, flags=re.I).replace("\\", "/").removeprefix("./")

    def resolve(self, target, source_path=None):
        clean = self._clean_target(target)
        if not clean:
            return []
        if "/" in clean:
            hit = self._by_path.get(normalize(clean))
            return [hit] if hit else []
        candidates = self._by_filename.get(normalize(clean), [])
        if candidates or not source_path:
            return unique(candidates)
        path = posixpath.normpath(posixpath.join(posixpath.dirname(str(source_path)), clean))
        hit = self._by_path.get(normalize(path))
        return [hit] if hit else []

    def resolve_identity(self, target, source_path=None):
        clean = self._clean_target(target)
        if not clean:
            return []
        return self.resolve(clean, source_path) if "/" in clean else unique(self._by_identity.get(normalize(clean), []))

    @cached_property
    def _image_index(self):
        by_path = defaultdict(list)
        by_filename = defaultdict(list)
        for path in sorted(self._root.rglob("*")):
            if path.suffix.lower() not in self.IMAGE_EXTENSIONS or not path.is_file() or path.is_symlink():
                continue
            rel = path.relative_to(self._root)
            if any(part.startswith(".") for part in rel.parts[:-1]):
                continue
            by_path[normalize(rel.as_posix())].append(rel.as_posix())
            by_filename[normalize(path.name)].append(rel.as_posix())
        return by_path, by_filename

    def resolve_wikilink(self, target, source_path=None):
        raw = self._link_target(target).strip()
        if source_path and raw.startswith("#"):
            hit = self._by_path.get(normalize(re.sub(r"\.md$", "", str(source_path), flags=re.I).replace("\\", "/")))
            return [hit] if hit else []
        clean = raw.split("#", 1)[0].strip().replace("\\", "/")
        if Path(clean).suffix.lower() not in self.IMAGE_EXTENSIONS:
            return self.resolve(target, source_path)
        by_path, by_filename = self._image_index
        key = normalize(clean)
        if "/" not in clean:
            return unique(by_filename.get(key, []))
        paths = [clean.removeprefix("/")]
        if source_path:
            paths.append(posixpath.normpath(posixpath.join(posixpath.dirname(str(source_path)), clean)))
        if clean.startswith(("./", "../")):
            paths.reverse()
        for path in paths:
            if hits := by_path.get(normalize(path)):
                return unique(hits)
        if clean.startswith(("/", "./", "../")):
            return []
        return unique(match for path, matches in by_path.items() if path.endswith("/" + key) for match in matches)


class DMNoteScanner:
    def __init__(self, *, root, index):
        self._root = Path(root).absolute()
        self._index = index
        self._documents = []
        for path in sorted((self._root / "_DM_").rglob("*.md")):
            if any(part.startswith(".") for part in path.relative_to(self._root).parts):
                continue
            try:
                self._documents.append((path.relative_to(self._root).as_posix(), read_text(path), file_mtime(path)))
            except (FileNotFoundError, PermissionError, IsADirectoryError):
                continue
        self._mention_cache = {}

    def mentions(self, note):
        if note.path not in self._mention_cache:
            self.preload([note])
        return self._mention_cache[note.path]

    def preload(self, notes):
        pending = {note.path: note for note in notes if note.path not in self._mention_cache}
        if not pending:
            return
        targets_by_name = defaultdict(list)
        names = []
        for target, note in pending.items():
            for name in note.identity_names:
                if self._index.resolve_identity(name, target) == [target]:
                    targets_by_name[normalize(name)].append(target)
                    names.append(name)
        alternatives = "|".join(re.escape(name) for name in sorted(unique(names), key=len, reverse=True))
        pattern = re.compile(r"(?<!\w)(?:" + alternatives + r")(?!\w)", re.I) if alternatives else None
        matches_by_target = defaultdict(list)
        for path, original_text, modified_at in self._documents:
            lines_by_target = defaultdict(list)
            kinds_by_target = defaultdict(list)
            for line_number_, line in enumerate(source_lines(mask_markdown_code(original_text)), 1):
                linked = unique(target for raw in re.findall(r"(?<!!)\[\[([^\]\n]+)\]\]", line)
                                for target in self._index.resolve(raw, path) if target in pending)
                for target in linked:
                    lines_by_target[target].append(line_number_)
                    kinds_by_target[target].append("link")
                if pattern:
                    for name in pattern.findall(line):
                        for target in targets_by_name[normalize(name)]:
                            lines_by_target[target].append(line_number_)
                            kinds_by_target[target].append("name")
            for target, lines in lines_by_target.items():
                matches_by_target[target].append({
                    "path": path, "lines": unique(lines), "matchKinds": unique(kinds_by_target[target]),
                    "modifiedAt": modified_at,
                })
        self._mention_cache.update((target, matches_by_target[target]) for target in pending)


class Validator:
    def __init__(self, *, root, check_links=True, index=None, force_dm_notes_review=False):
        self._root = Path(root).absolute()
        self._lint_values = LintValueCatalog(self._root)
        self.registry = CampaignRegistry(self._root)
        self._check_links = check_links
        self._force_dm_notes_review = force_dm_notes_review
        self._index = index if index is not None else NoteIndex(self._root) if check_links else None
        self._dm_scanner = DMNoteScanner(root=self._root, index=self._index) if check_links else None

    def validate_path(self, path):
        absolute = self._root / path
        return self.validate_text(relative_path(self._root, absolute), absolute.read_bytes())

    def validate_text(self, path, text):
        return self.validate_note(ParsedNote(str(path), text))

    def validate_note(self, note):
        findings = []
        if not note.is_valid_encoding():
            self.add(findings, "file.invalid_utf8", "error", "required",
                     "The Markdown file contains bytes that are not valid UTF-8.", line=1)
        dm_sources = self.dm_sources(note) if self.local_dm_review_applicable(note) else []
        self.validate_frontmatter(note, findings)
        target_eligibility = self.validate_target_eligibility(note, findings)
        if note.frontmatter_state == "present" and not note.yaml_error:
            self.validate_identity_and_classification(note, findings)
            self.validate_campaign_metadata(note, findings)
            self.validate_dm_metadata(note, findings, dm_sources)
            self.validate_content_blocks(note, findings)
            self.validate_editorial_mechanics(note, findings)
            if self._check_links:
                self.validate_links(note, findings)
                self.validate_relationships(note, findings)
        statuses = [tag for tag in note.tags if tag.startswith("status/") and tag != "status/check/name"]
        return {
            "schemaVersion": SCHEMA_VERSION,
            "validatorVersion": VERSION,
            "note": {
                "path": note.path, "name": note.data.get("name") if note.data.get("name") is not None
                else PurePosixPath(note.path).name.removesuffix(".md"),
                "profile": self.profile_for(note), "authority": self.source_authority(note),
                "statuses": statuses,
            },
            "targetEligibility": target_eligibility,
            "reviewGates": self.contextual_review_gates(note, dm_sources),
            "findings": sorted(findings, key=self.finding_sort_key),
            "summary": self.summarize(findings),
        }

    def preload_dm_notes(self, notes):
        if self._dm_scanner is not None:
            self._dm_scanner.preload(notes)

    def dm_sources(self, note):
        return self._dm_scanner.mentions(note) if self._dm_scanner is not None else []

    def value_list(self, key):
        return self._lint_values.values(key)

    def alias_map(self, key):
        return self._lint_values.aliases(key)

    def profile_for(self, note):
        return next((value for tag in note.tags if (value := self._lint_values.canonical_value("descriptiveTags", tag))), None)

    def campaign_record(self, note):
        return self.profile_for(note) in self.value_list("campaignRecordTags")

    def local_dm_review_applicable(self, note):
        return scalar_text(note.data.get("dm_owner")) in self.value_list("localDmReviewOwners")

    @staticmethod
    def add(findings, rule_id, severity, rule_class, message, *, line=None, provisional=False, details=None):
        finding = {"ruleId": rule_id, "severity": severity, "class": rule_class, "message": message}
        if line is not None:
            finding["line"] = line
        if provisional:
            finding["provisional"] = True
        if details is not None:
            finding["details"] = details
        findings.append(finding)

    def source_authority(self, note):
        return {"session-note": "session-source", "story": "campaign-story", "source": "primary-source"}.get(
            self.profile_for(note), "reference",
        )

    def validate_target_eligibility(self, note, findings):
        if note.frontmatter_state != "present" or note.yaml_error:
            return {"status": "undetermined", "reason": "frontmatter_invalid"}
        if authored_body_candidate(note):
            return {"status": "agent_confirmation_required", "reason": "authored_text_candidate_present"}
        self.add(findings, "lint.target_no_reviewable_prose", "error", "required",
                 "The note has no authored body candidate after headings, images or embeds, and linter-owned "
                 "blocks are excluded; it is not a lint target.", line=note.body_start_line)
        return {"status": "ineligible", "reason": "no_authored_body_candidate"}

    def validate_frontmatter(self, note, findings):
        add = self.add
        if note.frontmatter_state == "missing":
            add(findings, "frontmatter.missing", "error", "required",
                "The note must begin with YAML frontmatter.", line=1)
            return
        if note.frontmatter_state == "unclosed":
            add(findings, "frontmatter.unclosed", "error", "required",
                "The opening frontmatter delimiter has no closing delimiter.", line=1)
            return
        if note.yaml_error:
            add(findings, "frontmatter.invalid_yaml", "error", "required",
                f"YAML frontmatter could not be parsed: {note.yaml_error}", line=1)
            return
        if "tags" not in note.field_order:
            add(findings, "frontmatter.tags_missing", "error", "required",
                "A content note must declare tags.", line=1)
        elif not isinstance(note.data.get("tags"), list):
            add(findings, "frontmatter.tags_shape", "error", "required",
                "tags must be a YAML list.", line=note.field_line("tags"))

        try:
            if FrontmatterFormatter(note).changed():
                add(findings, "frontmatter.noncanonical_format", "warning", "required",
                    "Frontmatter field order or collection formatting differs from the linter's canonical form.", line=1)
        except FrontmatterFormatter.UnsafeFrontmatter as exc:
            add(findings, "frontmatter.format_unsafe", "warning", "required",
                f"Frontmatter cannot be safely normalized automatically: {exc}.", line=1)

        linted_at = note.data.get("lintedAt")
        lint_version = note.data.get("lintVersion")
        if linted_at is not None or lint_version is not None:
            if not scalar_text(linted_at).strip() or lint_version is None:
                add(findings, "lint.state_incomplete", "error", "required",
                    "lintedAt and lintVersion must be written together.",
                    line=note.field_line("lintedAt") or note.field_line("lintVersion") or 1)
            else:
                try:
                    parse_timestamp(scalar_text(linted_at))
                except ValueError:
                    add(findings, "lint.timestamp_invalid", "error", "required",
                        "lintedAt must be an ISO 8601 timestamp with an explicit offset.",
                        line=note.field_line("lintedAt"))
                if not isinstance(lint_version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+", lint_version):
                    add(findings, "lint.version_invalid", "error", "required",
                        'lintVersion must be a quoted major.minor version such as "2.1".',
                        line=note.field_line("lintVersion"))
                elif lint_version != VERSION:
                    add(findings, "lint.version_outdated", "suggestion", "recommended",
                        f"The note was checked with linter {lint_version}; current version is {VERSION}.",
                        line=note.field_line("lintVersion"), provisional=True)

        if "POV" in note.data:
            pov = note.data["POV"]
            if not ((isinstance(pov, str) and pov.strip()) or type(pov) is int):
                add(findings, "metadata.pov_shape", "error", "required",
                    "POV must be a nonempty string or integer scalar.", line=note.field_line("POV"))
        elif linted_at is not None and lint_version is not None:
            add(findings, "metadata.pov_missing", "error", "required",
                "Completed lints require a frontmatter POV value.", line=note.field_line("lintVersion") or 1)

    def validate_identity_and_classification(self, note, findings):
        add = self.add
        raw_profile = next((tag for tag in note.tags
                            if tag in self.value_list("descriptiveTags") or tag in self.alias_map("descriptiveTags")), None)
        profile = self.profile_for(note)
        if raw_profile and raw_profile != profile:
            add(findings, "classification.descriptive_tag_noncanonical", "suggestion", "recommended",
                f"Descriptive tag {raw_profile} is a documented alias; use {profile}.",
                line=note.field_line("tags"), provisional=True, details={"value": raw_profile, "canonical": profile})
        if not profile:
            add(findings, "classification.descriptive_tag_missing", "error", "required",
                "No recognized descriptive tag identifies the note profile.", line=note.field_line("tags"))
            return
        review_names = self.name_review_required(note)
        if review_names and not scalar_text(note.data.get("name")).strip() and not self.valid_name_block_present(note):
            add(findings, "identity.implicit_name", "suggestion", "recommended",
                "The filename supplies the name, but the full target metadata profile prefers an explicit name.",
                line=1, provisional=True)
        pronunciation = scalar_text(note.data.get("pronunciation")).strip()
        if self.placeholder_pronunciation(pronunciation):
            add(findings, "pronunciation.placeholder_value", "error", "required",
                "pronunciation must contain an actual human-readable pronunciation, not an exemption label; "
                "omit the field when the name is exempt.", line=note.field_line("pronunciation"))
        if (review_names and profile in self.value_list("commonNamedSubjectTags") and not pronunciation
                and not self.name_block_has_pronunciation(note) and not self.unresolved_name_block_present(note)):
            add(findings, "pronunciation.missing_or_exception", "warning", "conditional",
                "This named in-world subject needs an actual pronunciation unless contextual judgment confirms "
                "that the name is an obvious ordinary name or plain-English title; exemptions are represented "
                "by omitting pronunciation.", line=note.field_line("name") or 1, provisional=True)

        type_of = scalar_text(note.data.get("typeOf")).strip()
        if profile == "person" and not scalar_text(note.data.get("species")).strip():
            add(findings, "classification.person_species_missing", "warning", "conditional",
                "Person notes normally require species.", line=note.field_line("tags"))
        elif profile == "place":
            if not type_of:
                add(findings, "classification.place_type_missing", "error", "required",
                    "Place notes require typeOf.", line=note.field_line("tags"))
            elif canonical := self.alias_map("placeTypes").get(type_of):
                add(findings, "classification.place_type_noncanonical", "suggestion", "recommended",
                    f"Place typeOf value {type_of} is a documented alias; use {canonical}.",
                    line=note.field_line("typeOf"), provisional=True, details={"value": type_of, "canonical": canonical})
            elif type_of not in self.value_list("placeTypes"):
                add(findings, "classification.place_type_unknown", "warning", "required",
                    f"Unknown place typeOf value: {type_of}.", line=note.field_line("typeOf"),
                    details={"allowed": self.value_list("placeTypes")})
        elif profile == "object" and not type_of:
            add(findings, "classification.object_type_missing", "error", "required",
                "Object notes require typeOf.", line=note.field_line("tags"))

    def validate_campaign_metadata(self, note, findings):
        add = self.add
        known_codes = self.validate_campaign_values(note, findings, "knownTo", self.string_list(note.data.get("knownTo")))
        profile = self.profile_for(note)
        known_to_profile = profile in self.value_list("knownToRequiredTags")
        if known_to_profile and "knownTo" not in note.data:
            add(findings, "campaign.known_to_missing", "error", "required",
                "Person and object notes must declare knownTo, using an empty list when no campaign is recorded.",
                line=note.field_line("tags"))

        campaign_value = scalar_text(note.data.get("campaign"))
        campaign_code = None
        campaign_applicable = self.campaign_field_applicable(note)
        if campaign_value.strip():
            campaign_code = self.registry.resolve(campaign_value)
            if campaign_code is None:
                add(findings, "campaign.unknown_code", "error", "required",
                    f"Unknown campaign value: {campaign_value}.", line=note.field_line("campaign"))
            elif campaign_value != campaign_code:
                add(findings, "campaign.noncanonical_code", "suggestion", "recommended",
                    f"Use campaign ID {campaign_code} in frontmatter.", line=note.field_line("campaign"), provisional=True)
            if not campaign_applicable:
                add(findings, "campaign.unexpected_entity_field", "warning", "conditional",
                    "campaign identifies session notes, campaign stories, meta pages, and source material; "
                    "use knownTo and audience for an in-world entity regardless of its directory.",
                    line=note.field_line("campaign"), provisional=True)

        info_codes = []
        info = note.data.get("campaignInfo")
        if info is not None and info is not False:
            if not isinstance(info, list) or not all(isinstance(entry, dict) for entry in info):
                add(findings, "campaign.info_shape", "error", "required",
                    "campaignInfo must be a list of dictionaries.", line=note.field_line("campaignInfo"))
            else:
                for entry in info:
                    value = scalar_text(entry.get("campaign"))
                    if not value.strip():
                        continue
                    if resolved := self.registry.resolve(value):
                        info_codes.append(resolved)
                        if value != resolved:
                            add(findings, "campaign.noncanonical_code", "suggestion", "recommended",
                                f"Use campaign ID {resolved} in campaignInfo.",
                                line=note.field_line("campaignInfo"), provisional=True)
                    else:
                        add(findings, "campaign.info_unknown_code", "error", "required",
                            f"campaignInfo contains an unknown campaign value: {value}.",
                            line=note.field_line("campaignInfo"))
        missing = [code for code in unique(info_codes) if code not in known_codes] if known_to_profile else []
        if missing:
            add(findings, "campaign.missing_known_to", "warning", "conditional",
                f"campaignInfo normally requires matching knownTo values: {', '.join(missing)}.",
                line=note.field_line("campaignInfo"), provisional=True, details={"campaigns": missing})

        owner = self.registry.campaign_for_path(note.path)
        if campaign_applicable:
            if not campaign_value.strip() and profile == "session-note":
                add(findings, "campaign.session_missing", "error", "required",
                    "Session notes require campaign identity.", line=1,
                    details={"campaign": owner["code"]} if owner else None)
            elif owner and not campaign_value.strip():
                add(findings, "campaign.document_missing", "warning", "conditional",
                    f"This campaign document should identify campaign {owner['name']}.",
                    line=1, provisional=True, details={"campaign": owner["code"]})
            elif owner and campaign_code and campaign_code != owner["code"]:
                add(findings, "campaign.directory_mismatch", "error", "conditional",
                    f"The campaign field resolves to {campaign_code}, but the directory belongs to {owner['code']}.",
                    line=note.field_line("campaign"), provisional=True)
        self.validate_audience(note, findings, self.string_list(note.data.get("audience")))

    def campaign_field_applicable(self, note):
        return self.campaign_record(note)

    def validate_campaign_values(self, note, findings, field, values):
        codes = []
        for value in values:
            resolved = self.registry.resolve(value)
            if resolved is None:
                self.add(findings, "campaign.unknown_code", "error", "required",
                         f"{field} contains an unknown campaign value: {value}.", line=note.field_line(field))
            else:
                codes.append(resolved)
                if value != resolved:
                    self.add(findings, "campaign.noncanonical_code", "suggestion", "recommended",
                             f"{field} value {value} resolves to {resolved}; use the canonical lowercase code.",
                             line=note.field_line(field), provisional=True)
        return unique(codes)

    def validate_audience(self, note, findings, values):
        add = self.add
        normalized = [normalize(value) for value in values]
        line = note.field_line("audience")
        if "none" in normalized and len(normalized) > 1:
            add(findings, "campaign.audience_none_combined", "error", "required",
                "audience: none cannot be combined with other values.", line=line, provisional=True)
        positives = []
        for raw in values:
            if normalize(raw) in self.value_list("audienceSpecialValues"):
                continue
            negated = raw.startswith("!")
            resolved = self.registry.resolve(raw[1:] if negated else raw)
            if resolved is None:
                add(findings, "campaign.audience_unknown_code", "error", "required",
                    f"audience contains an unknown campaign value: {raw}.", line=line, provisional=True)
                continue
            canonical = "!" + resolved if negated else resolved
            if raw != canonical:
                add(findings, "campaign.audience_noncanonical_code", "suggestion", "recommended",
                    f"audience value {raw} resolves to {canonical}; use the canonical lowercase code.",
                    line=line, provisional=True)
            if not negated:
                positives.append(resolved)
        if "all" in normalized:
            positives.append("all")
        return unique(positives)

    def validate_dm_metadata(self, note, findings, sources):
        add = self.add
        for field, rule, catalog in (("dm_owner", "owner", "dmOwners"), ("dm_notes", "notes", "dmNotes")):
            value = scalar_text(note.data.get(field))
            if field in note.data and value not in self.value_list(catalog):
                add(findings, f"dm.{rule}_unknown", "error", "required",
                    f"Unknown {field} value: {value}.", line=note.field_line(field),
                    details={"allowed": self.value_list(catalog)})
        if not self.local_dm_review_applicable(note) or self._dm_scanner is None:
            return
        if not self.dm_notes_review_required(note, sources):
            return

        attestation = scalar_text(note.data.get("dm_notes"))
        if sources and attestation in ("", "none"):
            add(findings, "dm.notes_private_evidence_review", "info", "judgment",
                "Review the mechanically prepared local-only _DM_ evidence clusters. Surface plausible recoverable "
                "material in the private handoff; retain dm_notes: none unless a human changes the attestation.",
                line=note.field_line("dm_notes") or note.field_line("dm_owner"), provisional=True,
                details={"sources": sources})
        elif sources:
            add(findings, "dm.notes_private_evidence_found", "info", "judgment",
                "Local-only _DM_ candidates are available to validate the current positive dm_notes attestation. "
                "Confirmed source links are reported mechanically in the Lint block when the note is open, "
                "or in the private handoff when it is clean.",
                line=note.field_line("dm_notes"), provisional=True, details={"sources": sources})
        elif attestation in self.value_list("dmNotes") and attestation != "none":
            add(findings, "dm.notes_no_local_evidence", "suggestion", "judgment",
                "No local-only _DM_ notes found; verify dm_notes. The positive attestation may still represent "
                "remembered information or another off-vault source, so never remove it automatically.",
                line=note.field_line("dm_notes"), provisional=True)

    def dm_notes_review_required(self, note, sources):
        if self._force_dm_notes_review:
            return True
        linted_at = scalar_text(note.data.get("lintedAt"))
        lint_version = scalar_text(note.data.get("lintVersion"))
        if not linted_at.strip() or not lint_version.strip():
            return True
        try:
            lint_time = parse_timestamp(linted_at)
            if version_key(lint_version) < version_key(DM_NOTES_REVIEW_VERSION):
                return True
            return any(not row.get("modifiedAt") or parse_timestamp(row["modifiedAt"]) > lint_time for row in sources)
        except ValueError:
            return True

    def validate_content_blocks(self, note, findings):
        add = self.add
        masked = mask_block_examples(note.text)
        self.validate_lint_report_state(note, findings, masked)
        text = text_without_lint_payload(masked)
        if "%%SECRET" in text:
            add(findings, "privacy.secret_block", "info", "required",
                "A valid local-only SECRET block is present; its contents must remain excluded from GitHub and public artifacts.",
                line=line_number(text, text.index("%%SECRET")), provisional=True)
        shared = next((match for match in re.finditer(r"%%(.*?)%%", text, flags=re.S)
                       if not match[1].strip().startswith(("^", "SECRET"))), None)
        if shared:
            add(findings, "privacy.shared_comment", "info", "required",
                "A Git-shared, nonpublic Obsidian comment is present; it does not imply a dm_notes value.",
                line=line_number(text, shared.start()), provisional=True)
        if text.count("%%") % 2:
            add(findings, "syntax.unbalanced_comment", "error", "required",
                "Obsidian comment delimiters are unbalanced.", line=1)

        stack = []
        for match in re.finditer(r"%%\^([A-Za-z]+)(?::([^%]+))?%%", text):
            line = line_number(text, match.start())
            kind = match[1]
            value = (match[2] or "").strip()
            if kind == "End":
                if stack:
                    stack.pop()
                else:
                    add(findings, "syntax.orphan_block_end", "error", "required",
                        "Content-block end marker has no matching opener.", line=line)
                continue

            stack.append((kind, value, line))
            if kind not in ("Campaign", "Date", "Lint", "Metadata", "povNotes"):
                add(findings, "syntax.unknown_content_marker", "error", "required",
                    f"Unknown structured content marker: {kind}.", line=line)
            elif kind == "Campaign":
                self.validate_campaign_marker(value, findings, line)
            elif kind == "Date" and not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?b?", value, re.A):
                add(findings, "syntax.invalid_date_block", "error", "required",
                    f"Date block value is not in an accepted Taelgar date form: {value}.", line=line)
            elif kind == "Lint" and value:
                add(findings, "syntax.invalid_lint_marker", "error", "required",
                    "The Lint marker does not take a value.", line=line)
            elif kind == "Metadata" and not known_metadata_marker(value):
                add(findings, "syntax.unknown_metadata_block", "error", "required",
                    f"Unknown Metadata block type: {value}.", line=line)
            elif kind == "povNotes" and value and not re.fullmatch(r"v\d+", value, re.A):
                add(findings, "metadata.invalid_pov_notes_version", "error", "required",
                    "The povNotes block must use %%^povNotes:v1%%.", line=line)
        for kind, value, line in stack:
            add(findings, "syntax.unclosed_content_block", "error", "required",
                f"{kind}:{value} block has no matching End marker.", line=line)

        if pov := re.search(r"\(POV::\s*[^)]+\)", text):
            if self.pov_notes_applicable(note):
                message = ("A legacy inline POV field is present; move its scalar viewpoint to frontmatter "
                           "POV and preserve any qualification in the povNotes:v1 text block.")
            else:
                message = ("A legacy inline POV field is present; move its scalar viewpoint to frontmatter "
                           "POV. Campaigns notes tagged session-note, meta, or source do not use povNotes.")
            add(findings, "temporal.inline_pov", "suggestion", "recommended",
                message, line=line_number(text, pov.start()), provisional=True)
        self.validate_metadata_blocks(note, findings)
        self.validate_meta_comment_positions(note, findings)

    def validate_campaign_marker(self, value, findings, line):
        if value.lower() == "none":
            if value != "none":
                self.add(findings, "syntax.noncanonical_campaign_block", "suggestion", "recommended",
                         "Campaign:none is the canonical private-block sentinel.", line=line, provisional=True)
            return
        resolved = self.registry.resolve(value)
        if resolved is None:
            self.add(findings, "syntax.unknown_campaign_block", "error", "required",
                     f"Campaign block uses unknown campaign value: {value}.", line=line)
        elif value != resolved:
            self.add(findings, "syntax.noncanonical_campaign_block", "suggestion", "recommended",
                     f"Campaign block value {value} resolves to {resolved}; use the canonical code.",
                     line=line, provisional=True)

    def validate_lint_report_state(self, note, findings, searchable):
        add = self.add
        lint_match = LINT_BLOCK_PATTERN.search(searchable)
        tagged = "status/check/lint" in note.tags
        if lint_match and not tagged:
            add(findings, "lint.report_without_status", "error", "required",
                "A Lint block with open work requires status/check/lint.",
                line=line_number(searchable, lint_match.start()))
        elif tagged and not lint_match:
            add(findings, "lint.status_without_report", "error", "required",
                "status/check/lint requires a Lint block with at least one open finding.",
                line=note.field_line("tags") or 1)
        if lint_match and not re.search(r"^\s*-\s+\[ \]\s+", lint_match[1], flags=re.M):
            add(findings, "lint.report_without_open_findings", "error", "required",
                "A Lint block must contain at least one unchecked error, warning, or suggestion; "
                "remove the block and status/check/lint after a clean lint.",
                line=line_number(searchable, lint_match.start()))

    def validate_metadata_blocks(self, note, findings):
        add = self.add
        blocks = note.metadata_blocks
        searchable = note.metadata_text
        for kind, entries in blocks.items():
            if len(entries) > 1:
                add(findings, f"metadata.duplicate_{kind}_block", "error", "required",
                    f"Only one Metadata:{kind} block is allowed.", line=entries[1][1])
            payload, line, version, *_ = entries[0]
            if version is None:
                add(findings, f"metadata.legacy_{kind}_marker", "suggestion", "recommended",
                    f"Move the metadata version into the opener: %%^Metadata:{kind}:v1%%.",
                    line=line, provisional=True)
            elif version not in METADATA_VERSIONS[kind]:
                add(findings, f"metadata.invalid_{kind}_version", "error", "required",
                    f"Metadata:{kind} uses unsupported schema version v{version}.", line=line)
            try:
                if kind == "map" and version == "2":
                    data, map_node = self.read_map_yaml_v2(payload)
                else:
                    data = yaml_load(payload)
            except yaml.YAMLError as exc:
                add(findings, f"metadata.invalid_{kind}_yaml", "error", "required",
                    f"Metadata:{kind} block is not valid YAML: {self.yaml_error_text(exc)}", line=line)
                continue
            if version is None:
                data = self.convert_legacy_metadata(kind, data)
            if kind == "names":
                self.validate_name_block(note, data, findings, line)
            elif version == "2":
                self.validate_map_block_v2(note, data, map_node, findings, line)
            elif version in (None, "1"):
                self.validate_map_block(note, data, findings, line)

        pov_blocks = self.block_entries(POV_NOTES_BLOCK_PATTERN, searchable)
        if len(pov_blocks) > 1:
            add(findings, "metadata.duplicate_pov_notes_block", "error", "required",
                "Only one povNotes:v1 block is allowed.", line=pov_blocks[1][1])
        if pov_blocks:
            payload, line, version, *_ = pov_blocks[0]
            if not self.pov_notes_applicable(note):
                add(findings, "metadata.pov_notes_not_applicable", "error", "required",
                    "Campaigns notes tagged session-note, meta, or source require frontmatter POV "
                    "but must not contain a povNotes block.", line=line)
            if version != "1":
                add(findings, "metadata.invalid_pov_notes_version", "error", "required",
                    "The povNotes block must use %%^povNotes:v1%%.", line=line)
            if not payload.strip():
                add(findings, "metadata.pov_notes_empty", "error", "required",
                    "The povNotes:v1 block requires nonempty plain text.", line=line)
        articles = self.block_entries(LEGACY_ARTICLE_BLOCK_PATTERN, searchable)
        for payload, line, *_ in articles:
            self.validate_legacy_article_block(note, payload, findings, line)

        if note.data.get("lintedAt") and self.pov_notes_applicable(note) and not pov_blocks and self.pov_review_required(note):
            add(findings, "metadata.pov_notes_missing", "error", "required",
                "Temporal POV review requires a persistent %%^povNotes:v1%% text block.", line=1)
        if self.map_required(note) and "map" not in blocks:
            add(findings, "metadata.map_missing", "error", "required",
                "Waterways, roads, and settlements require a Metadata:map block. "
                "Use the v2 skeleton and fill only supported positions.",
                line=note.field_line("typeOf") or 1, details=self.map_template_details(note))
        positions = [entry for entries in blocks.values() for entry in entries] + pov_blocks + articles
        self.validate_metadata_block_positions(searchable, positions, findings)

    @staticmethod
    def block_entries(pattern, text):
        return [(m[2], line_number(text, m.start()), m[1], m.start(), m.end()) for m in pattern.finditer(text)]

    @staticmethod
    def yaml_error_text(error):
        from taelgar.lint_yaml import yaml_error_message

        return yaml_error_message(error)

    def validate_metadata_block_positions(self, searchable, entries, findings):
        if not entries:
            return
        first_start = min(entry[3] for entry in entries)
        last_end = max(entry[4] for entry in entries)
        lint_match = LINT_BLOCK_PATTERN.search(searchable)
        residue = searchable[first_start:]
        for pattern in LINT_OWNED_BODY_PATTERNS:
            residue = pattern.sub("", residue)
        if residue.strip() or (lint_match and lint_match.start() < last_end):
            self.add(findings, "metadata.position", "error", "required",
                     "Persistent metadata and povNotes blocks belong at the end of the note after article "
                     "text and comments, immediately before the Lint block when present.",
                     line=line_number(searchable, first_start))

    def validate_name_block(self, note, data, findings, line):
        add = self.add
        if not isinstance(data, list) or not data or not all(isinstance(entry, dict) for entry in data):
            add(findings, "metadata.names_shape", "error", "required",
                "Metadata:names:v1 requires a nonempty YAML list of dictionaries.", line=line)
            return
        frontmatter = normalize(note.data.get("pronunciation"))
        for entry in data:
            missing = [field for field in ("name", "language") if not scalar_text(entry.get(field)).strip()]
            if missing:
                add(findings, "metadata.names_required_field", "error", "required",
                    f"A name entry is missing: {', '.join(missing)}.", line=line)
            status = scalar_text(entry.get("status"))
            if status and status not in self.value_list("nameStatuses"):
                add(findings, "metadata.names_status", "error", "required", f"Unknown name status: {status}.",
                    line=line, details={"allowed": self.value_list("nameStatuses")})
            if status in self.value_list("openNameStatuses"):
                name = json.dumps(scalar_text(entry.get("name")), ensure_ascii=False)
                add(findings, "metadata.names_unresolved_status", "warning", "conditional",
                    f"Name entry {name} remains status: {status}; preserve the entry without recalculating it "
                    "and keep a human-review task open.", line=line, details={"name": entry.get("name"), "status": status})
            pronunciation = scalar_text(entry.get("pronunciation")).strip()
            if self.placeholder_pronunciation(pronunciation):
                add(findings, "metadata.names_pronunciation_placeholder", "error", "required",
                    "A name entry's pronunciation must be an actual human-readable pronunciation, not an "
                    "exemption label; omit the key when no separate pronunciation is needed.", line=line)
            elif pronunciation and normalize(pronunciation) != frontmatter and not scalar_text(entry.get("notes")).strip():
                add(findings, "metadata.names_pronunciation_notes_missing", "warning", "conditional",
                    "A name-block pronunciation that does not match frontmatter must use notes to record its source or derivation.",
                    line=line, details={"name": entry.get("name"), "pronunciation": pronunciation})

    def contextual_review_gates(self, note, dm_sources):
        dm_applicable = self.local_dm_review_applicable(note)
        return {
            "names": {"minimumVersion": NAME_REVIEW_VERSION, "required": self.name_review_required(note)},
            "pov": {"minimumVersion": POV_REVIEW_VERSION, "required": self.pov_review_required(note),
                    "povNotesApplicable": self.pov_notes_applicable(note)},
            "dmNotes": {"minimumVersion": DM_NOTES_REVIEW_VERSION,
                        "required": dm_applicable and self.dm_notes_review_required(note, dm_sources),
                        "evidenceComplete": not dm_applicable or self._dm_scanner is not None},
        }

    def review_version_required(self, note, minimum_version):
        linted_at = scalar_text(note.data.get("lintedAt"))
        lint_version = scalar_text(note.data.get("lintVersion"))
        if not linted_at.strip() or not lint_version.strip():
            return True
        try:
            parse_timestamp(linted_at)
            return version_key(lint_version) < version_key(minimum_version)
        except ValueError:
            return True

    def name_review_required(self, note):
        return self.review_version_required(note, NAME_REVIEW_VERSION)

    def pov_review_required(self, note):
        return self.pov_notes_present(note) or self.review_version_required(note, POV_REVIEW_VERSION)

    @staticmethod
    def pov_notes_present(note):
        return bool(re.search(r"%%\^povNotes(?::[^%\n]+)?%%", note.metadata_text))

    def pov_notes_applicable(self, note):
        parts = PurePosixPath(note.path).parts
        return not parts or parts[0] != "Campaigns" or not self.campaign_record(note)

    @staticmethod
    def valid_name_block_present(note):
        return bool(note.name_entries) and all(
            isinstance(row, dict) and all(scalar_text(row.get(field)).strip() for field in ("name", "language"))
            for row in note.name_entries
        )

    @staticmethod
    def name_block_has_pronunciation(note):
        return any(isinstance(row, dict) and scalar_text(row.get("pronunciation")).strip() for row in note.name_entries)

    def unresolved_name_block_present(self, note):
        return any(isinstance(row, dict) and scalar_text(row.get("status")) in self.value_list("openNameStatuses")
                   for row in note.name_entries)

    def placeholder_pronunciation(self, value):
        pronunciation = scalar_text(value).strip().lower()
        return (pronunciation in self.value_list("pronunciationPlaceholders")
                or pronunciation.startswith(tuple(self.value_list("pronunciationPlaceholderPrefixes"))))

    @staticmethod
    def read_map_yaml_v2(payload):
        from taelgar.maps import _MapV2Loader

        if len(payload) > 262_144:
            raise yaml.YAMLError("(<unknown>): map metadata block is too large  at line 1 column 1")
        loader = _MapV2Loader(payload)
        try:
            node = loader.get_single_node()
            if node is None:
                return None, None
            return loader.construct_document(node), node
        except yaml.YAMLError as exc:
            # Keep the lint diagnostic stable for authored v2 schema errors.
            raw = str(exc)
            translations = {
                "Duplicate map metadata key": "use distinct mapping keys",
                "Aliases are not supported in map metadata": "YAML aliases are unsupported",
                "Explicit YAML tags are unsupported in map metadata v2": "explicit YAML tags are unsupported",
                "YAML directives are unsupported in map metadata v2": "YAML directives are unsupported",
            }
            message = translations.get(raw)
            if raw == "YAML directives are unsupported in map metadata v2":
                version = re.search(r"(?m)^%YAML[ \t]+([0-9]+)\.([0-9]+)(?=[ \t\r\n]|$)", payload)
                if version and tuple(map(int, version.groups())) != (1, 1):
                    raise yaml.YAMLError("(<unknown>): found incompatible YAML document at line 1 column 1") from exc
            elif raw.startswith("expected a single document in the stream"):
                message = "use one YAML document"
            elif "found unhashable key" in raw:
                message = "use scalar mapping keys"
            if message is not None:
                raise yaml.YAMLError(f"(<unknown>): {message}  at line 1 column 1") from exc
            raise
        finally:
            loader.dispose()

    @staticmethod
    def map_field_node(node, key):
        if isinstance(node, yaml.MappingNode):
            return next((value for field, value in node.value if isinstance(field, yaml.ScalarNode) and field.value == key), None)
        return None

    @staticmethod
    def map_fields(value, fields):
        return isinstance(value, dict) and all(key in fields for key in value)

    @staticmethod
    def map_v2_locator_kind(value, node, map_id):
        if isinstance(value, dict) and set(value) == {"x", "y"}:
            if (all(type(axis) in (int, float) and 0 <= axis < math.inf for axis in value.values())
                    and (map_id != "world" or all(axis < 14_400 for axis in value.values()))):
                return "point"
        elif map_id == "world" and isinstance(node, yaml.ScalarNode) and node.style in ("'", '"') and world_square(value):
            return "square"
        return None

    def validate_map_block_v2(self, note, data, node, findings, line):
        from taelgar.maps import _MAP_FIELDS

        add = self.add
        if not self.map_fields(data, ("locations",)) or not isinstance(data.get("locations"), list) or not data["locations"]:
            add(findings, "metadata.map_shape", "error", "required",
                "Metadata:map:v2 requires a nonempty locations list.", line=line)
            return
        nodes = self.map_field_node(node, "locations").value
        seen = set()
        for index, (entry, entry_node) in enumerate(zip(data["locations"], nodes), 1):
            if not self.map_fields(entry, _MAP_FIELDS):
                add(findings, "metadata.map_shape", "error", "required",
                    f"Map location {index} must be a dictionary of supported fields.", line=line)
                continue
            map_id = entry.get("map")
            if not isinstance(map_id, str) or not map_id or map_id != map_id.strip():
                add(findings, "metadata.map_required_field", "error", "required",
                    f"Map location {index} requires a map name.", line=line)
                continue
            if map_id in seen:
                display = json.dumps(map_id, ensure_ascii=False)
                add(findings, "metadata.map_duplicate_map", "error", "required",
                    f"Only one location entry is allowed for {display}.", line=line)
            seen.add(map_id)
            self.validate_map_entry_v2(note, entry, entry_node, findings, line)

    def validate_map_entry_v2(self, note, entry, node, findings, line):
        from taelgar.maps import _MAP_SYMBOLS

        add = self.add
        map_id = entry["map"]
        locator = entry.get("locator")
        kind = self.map_v2_locator_kind(locator, self.map_field_node(node, "locator"), map_id)
        if locator is not None and not kind:
            display = json.dumps(map_id, ensure_ascii=False)
            add(findings, "metadata.map_world_locator", "error", "required",
                f"Use a finite on-map x/y point or a quoted world square for {display}.", line=line)
        if "importance" in entry and entry["importance"] not in ("world", "continent", "regional", "realm", "local", "detail"):
            add(findings, "metadata.map_importance", "error", "required",
                "Map importance must be world, continent, regional, realm, local, or detail.", line=line)
        if "symbol" in entry and (entry["symbol"] not in _MAP_SYMBOLS or kind != "point"):
            add(findings, "metadata.map_symbol", "error", "required",
                "A map symbol needs a known symbol name or auto and an exact locator.", line=line)
        if "label" in entry:
            label = entry["label"]
            label_node = self.map_field_node(node, "label")
            valid = (label is True and kind) or (
                self.map_fields(label, ("at", "angle"))
                and self.map_v2_locator_kind(label.get("at"), self.map_field_node(label_node, "at"), map_id)
            )
            if valid and isinstance(label, dict) and "angle" in label:
                angle = label["angle"]
                if type(angle) not in (int, float) or not -90 <= angle <= 90:
                    add(findings, "metadata.map_label", "error", "required",
                        "Label angle must be a number between -90 and 90 degrees.", line=line)
            if not valid:
                add(findings, "metadata.map_label", "error", "required",
                    "A map label needs a locator or its own label.at position.", line=line)
        if "endpoints" in entry:
            self.validate_map_endpoints_v2(note, entry["endpoints"], self.map_field_node(node, "endpoints"),
                                           map_id, findings, line)

    def validate_map_endpoints_v2(self, note, endpoints, node, map_id, findings, line):
        add = self.add
        if (not isinstance(endpoints, list) or len(endpoints) != 2
                or not all(self.map_fields(item, ("role", "feature", "locator")) for item in endpoints)):
            add(findings, "metadata.map_profile_shape", "error", "required",
                "Use two map endpoint dictionaries.", line=line)
            return
        roles = [endpoint.get("role") for endpoint in endpoints]
        road = all("role" not in endpoint for endpoint in endpoints)
        river = "source" in roles and "outlet" in roles
        type_of = note.data.get("typeOf")
        if not (road or river) or (type_of == "road" and not road) or (type_of == "waterway" and not river):
            add(findings, "metadata.map_profile_shape", "error", "required",
                "Use unordered road endpoints or one source and one outlet for a waterway.", line=line)
        for endpoint, endpoint_node in zip(endpoints, node.value):
            feature = endpoint.get("feature")
            if "feature" in endpoint and (not isinstance(feature, str) or not feature.strip()):
                add(findings, "metadata.map_endpoint_feature", "error", "required",
                    "An endpoint feature must name a place.", line=line)
            locator = endpoint.get("locator")
            if locator is not None and not self.map_v2_locator_kind(locator, self.map_field_node(endpoint_node, "locator"), map_id):
                add(findings, "metadata.map_endpoint_locator", "error", "required",
                    "An endpoint locator needs a finite on-map x/y point or a quoted world square.", line=line)

    def validate_map_block(self, note, data, findings, line):
        add = self.add
        if not isinstance(data, dict):
            add(findings, "metadata.map_shape", "error", "required",
                "Metadata:map:v1 requires a YAML dictionary.", line=line)
            return
        locations = data.get("locations")
        if not isinstance(locations, list) or not all(isinstance(entry, dict) for entry in locations):
            add(findings, "metadata.map_shape", "error", "required",
                "Metadata:map:v1 requires a locations list of dictionaries.", line=line)
            return
        if not locations:
            if data.get("status") != "missing":
                add(findings, "metadata.map_empty_without_status", "error", "required",
                    "An empty map locations list must be replaced with the typed map skeleton.",
                    line=line, details=self.map_template_details(note))
            else:
                add(findings, "metadata.map_location_missing", "warning", "conditional",
                    "Replace status: missing and the empty locations list with the v2 map skeleton, "
                    "and fill only supported positions.", line=line, provisional=True, details=self.map_template_details(note))
            return
        for index, entry in enumerate(locations, 1):
            map_id = entry.get("map")
            if not scalar_text(map_id).strip():
                add(findings, "metadata.map_required_field", "error", "required",
                    f"Map location {index} is missing map.", line=line)
            locator = entry.get("locator")
            if locator is None or locator == "":
                continue
            if map_id == "world" and not world_square(locator):
                add(findings, "metadata.map_world_locator", "error", "required",
                    'Use a quoted world square such as "002.002" or "01.01.11", optionally followed by /rc (digits 0–3).',
                    line=line)
            elif map_id != "world" and world_square(locator):
                add(findings, "metadata.map_world_grid_mismatch", "error", "required",
                    "World square addresses belong to map: world.", line=line)

        self.validate_map_profile_shape(note, locations, findings, line)
        if missing := self.map_position_gaps(note, locations):
            add(findings, "metadata.map_location_missing", "warning", "conditional",
                f"Map position fields remain incomplete: {', '.join(missing)}.", line=line, provisional=True,
                details={"missingFields": missing})

    @staticmethod
    def map_template_details(note):
        candidate = map_block_template(scalar_text(note.data.get("typeOf")))
        return {"candidate": candidate} if candidate else None

    @staticmethod
    def map_position_gaps(note, locations):
        type_of = note.data.get("typeOf")
        if type_of == "settlement":
            return [] if locations and scalar_text(locations[0].get("locator")).strip() else ["locator"]
        if type_of == "road":
            return [f"endpoint {i + 1}.locator" for i in range(2)
                    if i >= len(locations) or not scalar_text(locations[i].get("locator")).strip()]
        if type_of == "waterway":
            gaps = []
            for role in ("source", "outlet"):
                entry = next((item for item in locations if item.get("role") == role), None)
                if entry is None:
                    gaps.append(f"{role} entry")
                elif not scalar_text(entry.get("locator")).strip():
                    gaps.append(f"{role}.locator")
            return gaps
        return [f"location {i}.locator" for i, entry in enumerate(locations, 1)
                if not scalar_text(entry.get("locator")).strip()]

    def validate_map_profile_shape(self, note, locations, findings, line):
        type_of = note.data.get("typeOf")
        if type_of == "settlement" and len(locations) != 1:
            message = "A settlement map block requires exactly one location entry."
        elif type_of == "road" and len(locations) != 2:
            message = "A road map block requires exactly two unordered endpoint entries."
        elif type_of == "waterway" and sorted(scalar_text(row.get("role")) for row in locations) != ["outlet", "source"]:
            message = "A waterway map block requires exactly one source entry and one outlet entry."
        else:
            return
        self.add(findings, "metadata.map_profile_shape", "error", "required",
                 message, line=line, details=self.map_template_details(note))

    def validate_legacy_article_block(self, note, payload, findings, line):
        details = None
        applicable = self.pov_notes_applicable(note)
        try:
            data = yaml_load(payload)
            if applicable and isinstance(data, dict) and (old_notes := scalar_text(data.get("povNotes")).strip()):
                details = {"candidate": f"%%^povNotes:v1%%\n{old_notes}\n%%^End%%"}
        except yaml.YAMLError as exc:
            self.add(findings, "metadata.invalid_legacy_article_yaml", "error", "required",
                     f"The legacy Metadata:article block is not valid YAML: {self.yaml_error_text(exc)}", line=line)
        if applicable:
            message = ("Replace the legacy Metadata:article block with %%^povNotes:v1%% plain text, use its "
                       "povNotes text as evidence when contextual POV review applies, and discard mode, "
                       "profile, and other obsolete keys.")
        else:
            message = ("Remove the legacy Metadata:article block after preserving its scalar viewpoint in "
                       "frontmatter POV. Campaigns notes tagged session-note, meta, or source do not use "
                       "povNotes; discard mode, profile, and other obsolete keys.")
        self.add(findings, "metadata.legacy_article_block", "suggestion", "recommended",
                 message, line=line, provisional=True, details=details)

    def convert_legacy_metadata(self, kind, data):
        if not isinstance(data, dict) or data.get("version") != 1 or data.get("version") is True:
            return data
        if kind == "names":
            names = data.get("names")
            entries = names if isinstance(names, list) else list(names.items()) if isinstance(names, dict) else (
                [] if names is None else [names]
            )
            result = []
            for entry in entries:
                if not isinstance(entry, dict):
                    result.append(entry)
                    continue
                converted = {"name": entry.get("form"), "language": entry.get("language")}
                if entry.get("role") is not None and entry.get("role") is not False:
                    converted["role"] = entry["role"]
                if (entry.get("pronunciation") is not None and entry.get("pronunciation") is not False
                        and not self.placeholder_pronunciation(entry["pronunciation"])):
                    converted["pronunciation"] = entry["pronunciation"]
                result.append({key: value for key, value in converted.items() if value is not None})
            return result
        if kind == "map":
            return {key: value for key, value in data.items() if key != "version"}
        return data

    def map_required(self, note):
        return (self.profile_for(note) == "place"
                and scalar_text(note.data.get("typeOf")) in self.value_list("mapRequiredPlaceTypes"))

    def validate_meta_comment_positions(self, note, findings):
        body = mask_markdown_code(note.body)
        header_end = self.header_block_end(body)
        if header_end is None:
            return
        prefix = body[:header_end]
        for pattern in (METADATA_BLOCK_PATTERN, POV_NOTES_BLOCK_PATTERN, LEGACY_ARTICLE_BLOCK_PATTERN,
                        SCOPED_CONTENT_BLOCK_PATTERN):
            prefix = pattern.sub("", prefix)
        for match in re.finditer(r"%%(?!\^)(.*?)%%", prefix, flags=re.S):
            self.add(findings, "comment.before_header", "suggestion", "recommended",
                     "Comments belong below the title and its immediately following information/header callout.",
                     line=note.body_start_line + body.count("\n", 0, match.start()), provisional=True)

    @staticmethod
    def header_block_end(body):
        title = re.search(r"^#\s+.*(?:\n|\Z)", body, flags=re.M)
        if not title:
            return None
        offset = title.end()
        lines = source_lines(body[offset:])
        index = 0
        while index < len(lines) and not lines[index].strip():
            index += 1
        if index < len(lines) and lines[index].lstrip().startswith(">"):
            while index < len(lines) and lines[index].lstrip().startswith(">"):
                index += 1
            while index < len(lines) and not lines[index].strip():
                index += 1
        return offset + sum(map(len, lines[:index]))

    def validate_editorial_mechanics(self, note, findings):
        for line_no, line in self.visible_lines(note):
            repeated = re.search(r"\b([A-Za-z][A-Za-z'-]*)\s+\1\b", line, flags=re.I | re.A)
            word = repeated[1] if repeated else None
            if not repeated:
                link = re.search(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]\s+([A-Za-z][A-Za-z'-]*)", line)
                if link:
                    displayed = (link[2] or PurePosixPath(link[1]).name).split()
                    if displayed and displayed[-1].casefold() == link[3].casefold():
                        word = link[3]
            if word:
                self.add(findings, "editorial.repeated_word", "suggestion", "recommended",
                         f"Repeated word: {word} {word}.", line=line_no)

    def validate_links(self, note, findings):
        searchable = self.text_without_review_blocks(mask_markdown_code(note.text))
        for match in re.finditer(r"(?<!!)\[\[([^\]\n]+)\]\]", searchable):
            raw = match[1]
            candidates = self._index.resolve_wikilink(raw, note.path)
            line = line_number(note.text, match.start())
            if not candidates:
                self.add(findings, "link.unresolved", "error", "required",
                         f"Unresolved wikilink: [[{raw}]].", line=line)
            elif len(candidates) > 1:
                self.add(findings, "link.ambiguous", "warning", "required",
                         f"Ambiguous wikilink: [[{raw}]].", line=line, details={"candidates": candidates})

    def validate_relationships(self, note, findings):
        relationships = []
        whereabouts = note.data.get("whereabouts")
        if (isinstance(whereabouts, list) and not all(isinstance(row, dict) for row in whereabouts)
                or not isinstance(whereabouts, (str, list)) and whereabouts is not None and whereabouts is not False):
            self.add(findings, "relationship.whereabouts_shape", "error", "required",
                     "whereabouts must be a string or list of dictionaries.", line=note.field_line("whereabouts"))

        affiliations = note.data.get("affiliations")
        if isinstance(affiliations, list):
            relationships.extend(("affiliations", row.get("org"), note.field_line("affiliations"))
                                 for row in affiliations if isinstance(row, dict))
        elif affiliations is not None and affiliations is not False:
            self.add(findings, "relationship.affiliations_shape", "error", "required",
                     "affiliations must be a list of dictionaries.", line=note.field_line("affiliations"))

        for field in ("partOf", "pcOwner"):
            relationships.extend((field, item, note.field_line(field)) for item in self.string_list(note.data.get(field)))

        for field, target, line in relationships:
            raw = scalar_text(target)
            if not raw.strip() or normalize(target) == "none":
                continue
            candidates = self._index.resolve_identity(raw, note.path)
            if not candidates:
                self.add(findings, "relationship.unresolved", "warning", "required",
                         f"{field} target does not resolve: {raw}.", line=line,
                         details={"field": field, "target": target})
            elif len(candidates) > 1:
                self.add(findings, "relationship.ambiguous", "warning", "required",
                         f"{field} target is ambiguous: {raw}.", line=line,
                         details={"field": field, "target": target, "candidates": candidates})

    def visible_lines(self, note):
        result = []
        in_comment = in_fence = in_hidden_block = False
        for line_no, original in enumerate(source_lines(note.body), note.body_start_line):
            if in_hidden_block:
                if self.structured_block_end(original):
                    in_hidden_block = False
                continue
            if self.hidden_structured_block_start(original):
                in_hidden_block = True
                continue
            if re.match(r"\s*(```|~~~)", original):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            visible = []
            for index, part in enumerate(original.split("%%")):
                if index:
                    in_comment = not in_comment
                if not in_comment:
                    visible.append(part)
            combined = "".join(visible)
            if combined.strip():
                result.append((line_no, combined))
        return result

    def text_without_review_blocks(self, text):
        hidden = False
        lines = []
        for line in source_lines(text):
            if hidden:
                if self.structured_block_end(line):
                    hidden = False
            elif self.review_block_start(line):
                hidden = True
            else:
                lines.append(line)
                continue
            lines.append("\n" if line.endswith("\n") else "")
        return "".join(lines)

    @staticmethod
    def hidden_structured_block_start(line):
        return bool(re.fullmatch(r"\s*%%\^(?:Lint|Metadata(?::[^%]+)?|povNotes:v1|Campaign:none)%%\s*", line))

    @staticmethod
    def review_block_start(line):
        return bool(re.fullmatch(r"\s*%%\^(?:Lint|Metadata(?::[^%]+)?|povNotes:v1)%%\s*", line))

    @staticmethod
    def structured_block_end(line):
        return bool(re.fullmatch(r"\s*%%\^End%%\s*", line))

    @staticmethod
    def string_list(value):
        values = value if isinstance(value, list) else [value]
        return [text for raw in values if (text := scalar_text(raw).strip())]

    @staticmethod
    def finding_sort_key(finding):
        severity = {"error": 0, "warning": 1, "suggestion": 2, "info": 3}
        return severity.get(finding["severity"], 9), finding.get("line", 0), finding["ruleId"]

    @staticmethod
    def summarize(findings):
        counts = Counter(finding["severity"] for finding in findings)
        return {"errors": counts["error"], "warnings": counts["warning"], "suggestions": counts["suggestion"],
                "info": counts["info"]}


class FreshnessScanner:
    """List newer external-source candidates linked to an individual note."""
    def __init__(self, *, root, index, baseline_ref=None, linted_at=None):
        self._root = Path(root).absolute()
        self._index = index
        self.baseline_ref = baseline_ref if baseline_ref is not None else self.resolve_time_ref(linted_at)
        self._default_linted_at = linted_at
        self._diff_cache = {}
        self._log_cache = {}
        self._numstat_cache = {}
        self._working_tree_cache = {}

    def scan(self, note_report, *, linted_at=None, target=None):
        if self.baseline_ref is None:
            return {"baselineRef": None, "candidates": [], "skipped": "No Git baseline supplied."}
        freshness_time = linted_at if linted_at is not None else self._default_linted_at
        target_path = note_report["note"]["path"]
        if target is None:
            target = ParsedNote(target_path, read_text(self._root / target_path))
        target_names = target.identity_names
        plain_names = target.primary_names
        candidates = []
        for path in self.changed_paths:
            if path == target_path or not self.invention_source(path):
                continue
            absolute = self._root / path
            if not absolute.is_file():
                continue
            mentions = self.mention_lines(path, read_text(absolute), target_path, target_names, plain_names)
            if not mentions:
                continue
            candidate = self.build_candidate(path, mentions, target_path, target_names, plain_names)
            if self.source_newer_than(candidate, path, freshness_time):
                candidates.append(candidate)
        candidates.sort(key=lambda row: (SOURCE_PRIORITIES.get(row["sourceKind"], 9), row["path"]))
        return {"baselineRef": self.baseline_ref, "candidates": candidates}

    def resolve_time_ref(self, linted_at):
        return self.git("rev-list", "-1", f"--before={linted_at}", "HEAD").strip() or None if linted_at else None

    @cached_property
    def _untracked_paths(self):
        return [path for path in self.git("ls-files", "--others", "--exclude-standard", "-z", "--").split("\0") if path]

    @cached_property
    def changed_paths(self):
        tracked = self.git("diff", "--name-only", "-z", self.baseline_ref, "--").split("\0")
        return unique(path for path in [*tracked, *self._untracked_paths] if path)

    @staticmethod
    def invention_source(path):
        return path.endswith("beat-facts.json") or (path.endswith(".md") and PurePosixPath(path).name != "AGENTS.md")

    def mention_lines(self, path, text, target_path, target_names, target_plain_names):
        lines = source_lines(text)
        if path.endswith("beat-facts.json"):
            lowered = [normalize(name) for name in target_names]
            return [i for i, line in enumerate(lines, 1) if any(name in normalize(line) for name in lowered)]
        return [index for index, line in enumerate(lines, 1)
                if self.markdown_mentions(line, path, target_path, target_plain_names)]

    def markdown_mentions(self, line, path, target_path, names):
        return (any(target_path in self._index.resolve(raw, path)
                    for raw in re.findall(r"(?<!!)\[\[([^\]\n]+)\]\]", line))
                or any(self.exact_name_match(line, name) for name in names))

    def exact_name_match(self, text, name):
        return bool(self.distinctive_plain_name(name) and re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text))

    @staticmethod
    def distinctive_plain_name(name):
        return len(name) >= 7 or bool(re.search(r"[\s'’\-]", name))

    def build_candidate(self, path, mentions, target_path, target_names, plain_names):
        additions, deletions = self.numstat(path)
        if self.untracked(path):
            added_lines = ["+" + line for line in source_lines(read_text(self._root / path))]
        else:
            if path not in self._diff_cache:
                self._diff_cache[path] = self.git("diff", "--unified=0", self.baseline_ref, "--", path)
            added_lines = [line for line in source_lines(self._diff_cache[path])
                           if line.startswith("+") and not line.startswith("+++")]
        mention_changed = bool(self.mention_lines(path, "".join(added_lines), target_path, target_names, plain_names))
        if path not in self._log_cache:
            self._log_cache[path] = self.git("log", "-1", "--format=%H%x09%cI%x09%s", "--", path)
        log = self._log_cache[path].strip().split("\t", 2) if self._log_cache[path].strip() else []
        commit, timestamp, subject = (log + [None] * 3)[:3]
        return {
            "path": path, "sourceKind": self.source_kind(path), "mentionLines": mentions,
            "mentionChanged": mention_changed, "changedLines": {"added": additions, "deleted": deletions},
            "modifiedAt": file_mtime(self._root / path), "workingTreeChanged": self.working_tree_changed(path),
            "lastCommit": commit, "lastCommitAt": timestamp, "lastCommitSubject": subject,
        }

    def numstat(self, path):
        if path not in self._numstat_cache:
            if self.untracked(path):
                self._numstat_cache[path] = (len(source_lines(read_text(self._root / path))), 0)
            else:
                fields = self.git("diff", "--numstat", self.baseline_ref, "--", path).strip().split(None, 2)
                self._numstat_cache[path] = tuple(self.integer_or_zero(value) for value in (fields + [0, 0])[:2])
        return self._numstat_cache[path]

    def source_newer_than(self, candidate, path, linted_at):
        if not scalar_text(linted_at):
            return True
        try:
            lint_time = parse_timestamp(scalar_text(linted_at))
            if candidate["lastCommitAt"] and parse_timestamp(candidate["lastCommitAt"]) > lint_time:
                return True
            return self.working_tree_changed(path) and parse_timestamp(candidate["modifiedAt"]) > lint_time
        except ValueError:
            return True

    def untracked(self, path):
        return path in self._untracked_paths

    def working_tree_changed(self, path):
        if self.untracked(path):
            return True
        if path not in self._working_tree_cache:
            completed = self.git_result("diff", "--quiet", "HEAD", "--", path)
            if completed.returncode not in (0, 1):
                raise RuntimeError(f"Git command failed: {completed.stderr.strip()}")
            self._working_tree_cache[path] = completed.returncode == 1
        return self._working_tree_cache[path]

    @staticmethod
    def integer_or_zero(value):
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0

    @staticmethod
    def source_kind(path):
        parts = PurePosixPath(path).parts
        if path.endswith("beat-facts.json"):
            return "beat-facts"
        if parts[0] in ("_DM_", "_dm_notes"):
            return "dm-note"
        if "Session Notes" in parts or "Sessions" in parts:
            return "session-note"
        if "Worldbuilding" in parts:
            return "development-note"
        if parts[0] == "Campaigns":
            return "campaign-note"
        return "vault-note"

    def git_result(self, *arguments):
        return subprocess.run(["git", *arguments], cwd=self._root, capture_output=True,
                              encoding="utf-8", errors="replace", check=False)

    def git(self, *arguments):
        completed = self.git_result(*arguments)
        if completed.returncode:
            raise RuntimeError(f"Git command failed: {completed.stderr.strip()}")
        return completed.stdout


class CLI:
    def __init__(self, argv=None):
        self.argv = argv

    @staticmethod
    def parser():
        parser = argparse.ArgumentParser(
            description=__doc__,
            usage="%(prog)s [options] NOTE [NOTE ...]",
        )
        parser.add_argument("--root", type=Path, default=Path.cwd(), help="Vault root (default: current directory)")
        parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
        parser.add_argument("--fix-frontmatter", action="store_true",
                            help="Rewrite safe frontmatter into the current canonical form")
        parser.add_argument("--since-ref", help="Git commit/ref used as the freshness baseline")
        parser.add_argument("--linted-at", help="Resolve the last commit at or before this lint timestamp")
        parser.add_argument("--no-links", action="store_true", help="Skip link and relationship resolution")
        parser.add_argument("notes", metavar="NOTE", nargs="+")
        return parser

    def run(self):
        from lint_json import pretty_json

        parser = self.parser()
        try:
            options = parser.parse_args(self.argv)
        except SystemExit as exc:
            return exc.code
        root = options.root.expanduser().absolute()
        fixes = {}
        try:
            if options.fix_frontmatter:
                for path in options.notes:
                    absolute = root / path
                    note = ParsedNote(path, absolute.read_bytes())
                    if not authored_body_candidate(note):
                        continue
                    try:
                        formatted = FrontmatterFormatter(note).format_text()
                    except FrontmatterFormatter.UnsafeFrontmatter:
                        continue
                    if formatted != note.text:
                        absolute.write_text(formatted, encoding="utf-8", newline="")
                        fixes[relative_path(root, absolute)] = ["Normalized frontmatter order and collection formatting."]
            check_links = not options.no_links
            scan_freshness = options.since_ref is not None or options.linted_at is not None
            index = NoteIndex(root) if check_links or scan_freshness else None
            validator = Validator(root=root, check_links=check_links, index=index)
            reports = [validator.validate_path(path) for path in options.notes]
            for report in reports:
                report["fixes"] = fixes.get(report["note"]["path"], [])
            if scan_freshness:
                scanner = FreshnessScanner(root=root, index=index, baseline_ref=options.since_ref, linted_at=options.linted_at)
                for report in reports:
                    report["freshness"] = scanner.scan(report)
            if options.format == "json":
                sys.stdout.write(pretty_json(json.loads(json.dumps(reports, default=str))))
            else:
                print(self.markdown(reports))
            return 1 if any(report["summary"]["errors"] > 0 for report in reports) else 0
        except (OSError, ValueError, RuntimeError) as exc:
            print(exc, file=sys.stderr)
            return 2

    def markdown(self, reports):
        lines = []
        for report in reports:
            note = report["note"]
            summary = report["summary"]
            statuses = ", ".join(f"`{tag}`" for tag in note["statuses"]) or "none"
            lines.extend([
                f"# Deterministic lint: {note['name']}", "",
                f"- Path: `{note['path']}`", f"- Profile: `{note['profile'] or 'unresolved'}`",
                f"- Authority: `{note['authority']}`", f"- Existing status: {statuses}",
                f"- Findings: {summary['errors']} errors, {summary['warnings']} warnings, "
                f"{summary['suggestions']} suggestions, {summary['info']} informational",
                "",
            ])
            if fixes := report.get("fixes"):
                lines.extend(["## Applied deterministic fixes", "", *(f"- {fix}" for fix in fixes), ""])
            lines.extend(["## Findings", ""])
            if not report["findings"]:
                lines.append("No deterministic findings.")
            for finding in report["findings"]:
                location = f" (line {finding['line']})" if finding.get("line") else ""
                provisional = " [provisional]" if finding.get("provisional") else ""
                lines.append(f"- **{finding['severity']}** `{finding['ruleId']}`{location}{provisional}: {finding['message']}")
                details = finding.get("details", {})
                for source in details.get("sources", []):
                    source_lines_ = ", ".join(map(str, source.get("lines", [])))
                    location_text = f" (lines {source_lines_})" if source_lines_ else ""
                    lines.append("  - " + self.markdown_note_reference(source["path"]) + location_text)
                if candidate := details.get("candidate"):
                    lines.extend(["", "  ```yaml", *("  " + line.rstrip("\r\n") for line in source_lines(candidate)), "  ```"])
            if freshness := report.get("freshness"):
                lines.extend(["", "## Newer external-source candidates", "",
                              f"Baseline: `{freshness['baselineRef'] or 'none'}`"])
                if not freshness["candidates"]:
                    lines.extend(["", "No newer invention-bearing source currently links or names this note."])
                for candidate in freshness["candidates"]:
                    changed = "mention changed" if candidate["mentionChanged"] else "mention unchanged; source changed"
                    mentions = ", ".join(map(str, candidate["mentionLines"]))
                    lines.append(f"- {self.markdown_note_reference(candidate['path'])} ({candidate['sourceKind']}; "
                                 f"{changed}; lines {mentions})")
            lines.append("")
        return "\n".join(lines).rstrip()

    @staticmethod
    def markdown_note_reference(path):
        path = str(path)
        return f"[[{path[:-3]}]]" if path.endswith(".md") else f"`{path}`"


if __name__ == "__main__":
    raise SystemExit(CLI().run())
