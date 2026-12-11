"""Primitives and vocabulary shared by the Taelgar lint commands."""
from __future__ import annotations

import os
from pathlib import Path
import re

from taelgar.lint_yaml import safe_load as yaml_load

# Human-controlled. Change these versions only at explicit human direction.
VERSION = "3.5"
SCHEMA_VERSION = 5
DM_NOTES_REVIEW_VERSION = "3.4"
NAME_REVIEW_VERSION = "3.4"
POV_REVIEW_VERSION = "3.4"

FRONTMATTER_HEAD_FIELDS = "lintedAt lintVersion displayDefaults".split()
FRONTMATTER_CLASSIFICATION_FIELDS = (
    "tags typeOf subTypeOf typeOfAlias subTypeOfAlias species subspecies speciesAlias ancestry".split()
)
FRONTMATTER_IDENTITY_FIELDS = "name aliases pronunciation".split()
FRONTMATTER_RELATIONSHIP_FIELDS = "affiliations whereabouts".split()
FRONTMATTER_TAIL_FIELDS = "knownTo excludePublish audience dm_owner dm_notes POV".split()
METADATA_VERSIONS = {"names": ("1",), "map": ("1", "2"), "article": ("1",)}
METADATA_BLOCK_PATTERN = re.compile(r"%%\^Metadata:(names|map)(?::v(\d+))?%%(.*?)%%\^End%%", re.S)
POV_NOTES_BLOCK_PATTERN = re.compile(r"%%\^povNotes(?::v(\d+))?%%\s*(.*?)\s*%%\^End%%", re.S)
LEGACY_ARTICLE_BLOCK_PATTERN = re.compile(r"%%\^Metadata:article(?::v(\d+))?%%\s*(.*?)\s*%%\^End%%", re.S)
SCOPED_CONTENT_BLOCK_PATTERN = re.compile(r"%%\^(?:Campaign|Date):[^%\n]+%%.*?%%\^End%%", re.S)
LINT_BLOCK_PATTERN = re.compile(r"%%\^Lint%%\s*(.*)\s*%%\^End%%", re.S)
LINT_OWNED_BODY_PATTERNS = (
    METADATA_BLOCK_PATTERN, POV_NOTES_BLOCK_PATTERN, LEGACY_ARTICLE_BLOCK_PATTERN, LINT_BLOCK_PATTERN,
)
SOURCE_PRIORITIES = dict(zip(
    ("beat-facts", "dm-note", "session-note", "campaign-note", "vault-note", "development-note"), range(6),
))


def scalar_text(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    return str(value)


def normalize(value):
    return re.sub(r"\s+", " ", scalar_text(value).strip().lower(), flags=re.A)


def blank_span(text):
    return re.sub(r"[^\r\n]", " ", text)


def source_lines(text):
    """Match Ruby's newline-based line enumeration, including the final partial line."""
    return re.findall(r"[^\n]*\n|[^\n]+$", text)


def mask_markdown_code(text):
    fence = None
    masked = []
    for line in source_lines(text):
        if fence:
            if re.fullmatch(r" {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}[ \t]*(?:\r?\n)?", line):
                fence = None
            masked.append(blank_span(line))
        elif match := re.match(r" {0,3}(`{3,}|~{3,})", line):
            fence = match[1]
            masked.append(blank_span(line))
        else:
            masked.append(line)
    return re.sub(r"(`+)[^\r\n]*?\1", lambda m: blank_span(m[0]), "".join(masked))


def text_without_lint_payload(text):
    # The report can contain copy-ready replacement blocks with nested End markers.
    depth = 0
    lines = []
    for line in source_lines(text):
        if depth:
            if re.fullmatch(r"\s*%%\^End%%\s*", line):
                depth -= 1
                if not depth:
                    lines.append(line)
                    continue
            elif re.fullmatch(r"\s*%%\^[^%\n]+%%\s*", line):
                depth += 1
            lines.append(blank_span(line))
        else:
            if re.fullmatch(r"\s*%%\^Lint%%\s*", line):
                depth = 1
            lines.append(line)
    return "".join(lines)


def mask_block_examples(text):
    return re.sub(r"<!--.*?(?:-->|\Z)", lambda m: blank_span(m[0]), mask_markdown_code(text), flags=re.S)


def known_metadata_marker(value):
    kind, separator, version = value.partition(":v")
    return kind in METADATA_VERSIONS and (not separator or version in METADATA_VERSIONS[kind])


def authored_body_candidate_text(note):
    text = note.body
    for pattern in LINT_OWNED_BODY_PATTERNS:
        text = pattern.sub("", text)
    for pattern in (r"!\[\[[^\]\n]+\]\]", r"!\[[^\]\n]*\]\([^\n)]*\)", r"!\[[^\]\n]*\]\[[^\]\n]*\]", r"<img\b[^>]*>"):
        text = re.sub(pattern, " ", text, flags=re.I)
    lines = source_lines(text)
    selected = []
    for index, line in enumerate(lines):
        content = line.strip()
        if not content or re.fullmatch(r"#{1,6}(?:\s+.*)?|=+|-+|%%\^[^%\n]+%%|>\s*\[![^\]]+\][+-]?(?:\s+.*)?|(?:[-*_]\s*){3,}", content):
            continue
        if index + 1 < len(lines) and re.fullmatch(r"=+|-+", lines[index + 1].strip()):
            continue
        selected.append(line)
    return re.sub(r"<!--|-->|%%", " ", "".join(selected))


def authored_body_candidate(note):
    return any(char.isalnum() for char in authored_body_candidate_text(note))


def line_number(text, offset):
    return text.count("\n", 0, offset) + 1


def relative_path(root, path):
    return os.path.relpath(os.path.abspath(Path(path).expanduser()), Path(root).expanduser())


def read_text(path):
    return Path(path).read_bytes().decode("utf-8", errors="replace")


def world_square(locator):
    if not isinstance(locator, str):
        return False
    if match := re.fullmatch(r"(\d{3})\.(\d{3})(?:/[0-3]{2})?", locator, re.A):
        return all(1 <= int(axis) <= 360 for axis in match.groups())
    match = re.fullmatch(r"(\d{2})\.(\d{2})\.\d{2}(?:/[0-3]{2})?", locator, re.A)
    return bool(match and all(1 <= int(axis) <= 36 for axis in match.groups()))


def map_block_template(type_of):
    if type_of not in {"settlement", "road", "waterway"}:
        return None
    extra = {
        "road": ["    endpoints:", "      - {}", "      - {}"],
        "waterway": ["    endpoints:", "      - {role: source}", "      - {role: outlet}"],
    }
    return "\n".join(["%%^Metadata:map:v2%%", "locations:", "  - map: world", *extra.get(type_of, []), "%%^End%%"])
