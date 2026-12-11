"""Source-preserving note parsing and conservative frontmatter formatting for lint."""
from __future__ import annotations

from datetime import date, datetime
from functools import cached_property
import json
import math
from pathlib import Path
import re

import yaml

import lint_note_common as common
from taelgar.blocks import mask_examples
from taelgar.lint_reports import read_report
from taelgar.lint_yaml import iso_timestamp, yaml_error_message


class ParsedNote:
    def __init__(self, path, text):
        self.path = str(path)
        self._valid_encoding = True
        if isinstance(text, bytes):
            try:
                text = text.decode("utf-8")
            except UnicodeDecodeError:
                self._valid_encoding = False
                text = text.decode("utf-8", errors="replace")
        self.text = self.body = text
        self.data = {}
        self.body_start_line = 1
        self.frontmatter_lines = []
        self.field_lines = {}
        self.field_order = []
        self.yaml_error = None
        self.frontmatter_state = "missing"
        self._parse()

    def _parse(self):
        lines = common.source_lines(self.text)
        if not lines or lines[0].removeprefix("\ufeff").strip() != "---":
            return
        for end in range(1, len(lines)):
            if lines[end].strip() == "---":
                break
        else:
            self.frontmatter_state = "unclosed"
            return

        self.frontmatter_state = "present"
        self.frontmatter_lines = lines[1:end]
        self.body_start_line = end + 2
        self.body = "".join(lines[end + 1:])
        for number, line in enumerate(self.frontmatter_lines, 2):
            if match := re.match(r"([A-Za-z][A-Za-z0-9_-]*):", line):
                self.field_order.append(match[1])
                self.field_lines.setdefault(match[1], number)
        try:
            data = common.yaml_load("".join(self.frontmatter_lines))
        except yaml.YAMLError as exc:
            self.yaml_error = yaml_error_message(exc)
            return
        if isinstance(data, dict):
            self.data = {common.scalar_text(k): v for k, v in data.items()}
        elif data is not None:
            self.yaml_error = "frontmatter must parse to a mapping"

    def is_valid_encoding(self):
        return self._valid_encoding

    @property
    def tags(self):
        tags = self.data.get("tags")
        return [common.scalar_text(v) for v in tags] if isinstance(tags, list) else []

    @property
    def primary_names(self):
        names = (Path(self.path).stem.strip(), common.scalar_text(self.data.get("name")).strip())
        return list(dict.fromkeys(name for name in names if name))

    @property
    def identity_names(self):
        names = self.primary_names
        aliases = self.data.get("aliases")
        if isinstance(aliases, list):
            names.extend(common.scalar_text(alias).strip() for alias in aliases)
        return list(dict.fromkeys(name for name in names if name))

    def field_line(self, field):
        return self.field_lines.get(field)

    @cached_property
    def masked_body(self):
        return mask_examples(self.body, mask_header=False)

    @cached_property
    def lint_report(self):
        return read_report(self.body, masked=self.masked_body)

    @property
    def body_without_lint(self):
        report = self.lint_report
        if not report or report.boundary_error:
            return self.body
        return report.remove(self.body)

    @property
    def text_without_lint(self):
        return self.text[:len(self.text) - len(self.body)] + self.body_without_lint

    @cached_property
    def persistent_spans(self):
        return sorted(match.span() for pattern in common.PERSISTENT_BLOCKS
                      for match in pattern.finditer(self.metadata_text))

    @property
    def article_body(self):
        body = self.body_without_lint
        offset = len(self.text) - len(self.body)
        for start, end in reversed(self.persistent_spans):
            body = body[:start - offset] + body[end - offset:]
        return body

    @cached_property
    def metadata_text(self):
        prefix = self.text[:len(self.text) - len(self.body)]
        body = self.masked_body
        report = self.lint_report
        if report and not report.boundary_error:
            body = body[:report.start] + common.blank_span(body[report.start:])
        return common.blank_span(prefix) + body

    @cached_property
    def metadata_blocks(self):
        blocks = {}
        for match in common.METADATA_BLOCK_PATTERN.finditer(self.metadata_text):
            # Locate the marker outside examples but parse the original, unmasked payload.
            payload = self.text[match.start(3):match.end(3)]
            line = common.line_number(self.metadata_text, match.start())
            blocks.setdefault(match[1], []).append((payload, line, match[2], match.start(), match.end()))
        return blocks

    @property
    def name_payloads(self):
        return [entry[0] for entry in self.metadata_blocks.get("names", []) if entry[2] == "1"]

    @cached_property
    def name_entries(self):
        payloads = self.name_payloads
        try:
            data = common.yaml_load(payloads[0]) if payloads else None
        except yaml.YAMLError:
            return []  # The validator and pronunciation audit report malformed YAML.
        return data if isinstance(data, list) else []


def _quoted(value):
    return json.dumps(value, ensure_ascii=False)


def _canonical_lint_value(field, value):
    if field == "lintedAt" and isinstance(value, datetime):
        return iso_timestamp(value)
    return common.scalar_text(value)


def _plain_string(text):
    if not text or text != text.strip() or "\n" in text or text.startswith(("-", "?", ":")):
        return False
    if re.fullmatch(r"null|true|false|yes|no|on|off|~", text, re.I):
        return False
    if re.fullmatch(r"[-+]?\d+(?:\.\d+)?|\d{4}-\d\d(?:-\d\d)?", text, re.A):
        return False
    if re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[-+]\d\d:\d\d)", text, re.A):
        return False
    return not re.search(r"""[\[\]{},#&*!|>'"%@\x60]|:\s""", text)


def _flow(value):
    if isinstance(value, dict):
        return "{" + ", ".join(f"{common.scalar_text(k)}: {_flow(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(map(_flow, value)) + "]"
    if value is None:
        return "null"
    if isinstance(value, datetime):
        return "!!timestamp " + _quoted(iso_timestamp(value))
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return _quoted("NaN" if math.isnan(value) else ("Infinity" if value > 0 else "-Infinity"))
    if isinstance(value, (bool, int, float)):
        return common.scalar_text(value)
    return value if _plain_string(value) else _quoted(value)


def _render_field(field, value):
    if field in ("lintedAt", "lintVersion"):
        return f"{field}: {_quoted(_canonical_lint_value(field, value))}"
    if isinstance(value, list) and any(isinstance(item, (dict, list)) for item in value):
        return f"{field}:\n" + "\n".join(f"  - {_flow(item)}" for item in value)
    return f"{field}: {_flow(value)}"


def _comparable(data):
    return {key: _canonical_lint_value(key, value) if key in ("lintedAt", "lintVersion") else value
            for key, value in data.items()}


class FrontmatterFormatter:
    class UnsafeFrontmatter(ValueError):
        pass

    def __init__(self, note):
        self.note = note

    def format_text(self):
        note = self.note
        if note.frontmatter_state != "present" or note.yaml_error:
            raise self.UnsafeFrontmatter("frontmatter is missing or invalid")
        if len(set(note.field_order)) != len(note.field_order):
            raise self.UnsafeFrontmatter("frontmatter has duplicate keys")
        if any("#" in line for line in note.frontmatter_lines):
            raise self.UnsafeFrontmatter("frontmatter contains comments that require preservation-aware handling")
        if any(re.search(r"^\s*<<:|[&*][A-Za-z0-9_-]+", line) for line in note.frontmatter_lines):
            raise self.UnsafeFrontmatter("frontmatter contains YAML anchors or merges")

        head = common.FRONTMATTER_HEAD_FIELDS + common.FRONTMATTER_CLASSIFICATION_FIELDS
        tail = (common.FRONTMATTER_IDENTITY_FIELDS + common.FRONTMATTER_RELATIONSHIP_FIELDS
                + common.FRONTMATTER_TAIL_FIELDS)
        other = [field for field in [*note.field_order, *note.data] if field not in head and field not in tail]
        ordered = dict.fromkeys(head + other + tail)
        header = "\n".join(_render_field(key, note.data[key]) for key in ordered if key in note.data)
        formatted = f"---\n{header}\n---\n{note.body}"
        reparsed = ParsedNote(note.path, formatted)
        if (reparsed.frontmatter_state != "present" or reparsed.yaml_error
                or _comparable(reparsed.data) != _comparable(note.data)):
            raise self.UnsafeFrontmatter("formatted frontmatter does not preserve parsed values")
        return formatted

    def changed(self):
        return self.format_text() != self.note.text
