"""Read a single opening YAML header. Keep body text and source offsets intact."""
from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

import yaml


_OPEN = r"\ufeff?---[ \t]*"
_CLOSE = r"(?:---|\.\.\.)[ \t]*"
HEADER = re.compile(rf"\A{_OPEN}\r?\n(?P<yaml>.*?)(?P<close>^{_CLOSE}(?:\r?\n|\Z))", re.S | re.M)


def _mapping(raw: str, loader, *, required: bool) -> dict:
    data = yaml.load(raw, Loader=loader)
    if data is None and not required:
        return {}
    if not isinstance(data, dict):
        raise ValueError("expected a frontmatter mapping")
    return data


def split_frontmatter(text: str, *, loader=yaml.SafeLoader) -> tuple[dict, str]:
    """For writers. An absent header is fine, a malformed header must stop the edit."""
    match = HEADER.match(text)
    if match:
        return _mapping(match["yaml"], loader, required=False), text[match.end():]
    if re.match(rf"\A{_OPEN}(?:\r?\n|\Z)", text):
        raise ValueError("missing closing frontmatter delimiter")
    return {}, text


def read_header(lines: Iterable[str], loader=yaml.SafeLoader, *, required=False, tolerant=False,
                max_chars: int | None = None) -> dict:
    """Stream only the header. Tolerant reads are for indexing, never for edits."""
    lines = iter(lines)
    if not re.fullmatch(_OPEN, next(lines, "").rstrip("\r\n")):
        if required:
            raise ValueError("missing opening frontmatter delimiter")
        return {}
    raw = []
    size = 0
    for line in lines:
        if re.fullmatch(_CLOSE, line.rstrip("\r\n")):
            try:
                return _mapping("".join(raw), loader, required=required)
            except (ValueError, yaml.YAMLError):
                if tolerant and not required:
                    return {}
                raise
        size += len(line)
        if max_chars is not None and size > max_chars:
            if tolerant and not required:
                return {}
            raise ValueError("frontmatter exceeds size limit")
        raw.append(line)
    if required or not tolerant:
        raise ValueError("missing closing frontmatter delimiter")
    return {}


def read_markdown_frontmatter(path: Path, **options) -> dict:
    with path.open(encoding="utf-8-sig") as note:
        return read_header(note, **options)
