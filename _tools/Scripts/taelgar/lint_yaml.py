"""YAML scalars, completion timestamps and version comparisons used by the lint tools."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re

import yaml


class LintLoader(getattr(yaml, "CSafeLoader", yaml.SafeLoader)):
    """Keep invalid civil dates as text, as in the original note parser."""

    @staticmethod
    def _check_flow_scalars(nodes):
        # The old scanner rejected unquoted colons within flow scalars. In
        # particular, {start:1673} must not turn into a null "start:1673" key.
        for node in nodes:
            if isinstance(node, yaml.ScalarNode) and not node.style and ":" in node.value:
                raise yaml.scanner.ScannerError(
                    "while scanning a plain scalar", node.start_mark, "found unexpected ':'", node.start_mark,
                )

    def construct_mapping(self, node, deep=False):
        if node.flow_style:
            self._check_flow_scalars(item for pair in node.value for item in pair)
        return super().construct_mapping(node, deep=deep)

    def construct_sequence(self, node, deep=False):
        if node.flow_style:
            self._check_flow_scalars(node.value)
        return super().construct_sequence(node, deep=deep)


def yaml_error_message(error):
    """Use the same location and message order as the original libyaml diagnostics."""
    mark = getattr(error, "context_mark", None) or getattr(error, "problem_mark", None)
    if mark is None or not getattr(error, "problem", None):
        return str(error).splitlines()[0].strip()
    context = f" {error.context}" if error.context else ""
    return f"(<unknown>): {error.problem}{context} at line {mark.line + 1} column {mark.column + 1}"


# Preserve the original distinction between a UTC designator and a numeric zero offset.
_ZULU = timezone(timedelta(0), "Z")


def iso_timestamp(value: datetime) -> str:
    text = value.isoformat(timespec="seconds")
    return text.removesuffix("+00:00") + "Z" if value.tzinfo is _ZULU else text


def _timestamp(loader, node):
    try:
        value = yaml.constructor.SafeConstructor.construct_yaml_timestamp(loader, node)
    except (ValueError, OverflowError, AttributeError):
        return node.value
    if isinstance(value, datetime) and node.value.endswith("Z"):
        return value.replace(tzinfo=_ZULU)
    if isinstance(value, datetime) and value.tzinfo is None:
        # An unzoned YAML timestamp represents UTC in the original parser.
        return value.replace(tzinfo=timezone.utc).astimezone()
    return value


def _number(loader, node):
    # The original parser reads H:MM as hours and minutes, including the implied seconds.
    value = node.value
    if value.count(":") == 1:
        sign = -1 if value.startswith("-") else 1
        hours, minutes = value.lstrip("+-").split(":")
        return sign * (int(hours) * 3600 + int(minutes) * 60)
    return yaml.constructor.SafeConstructor.construct_yaml_int(loader, node)


LintLoader.add_constructor("tag:yaml.org,2002:timestamp", _timestamp)
LintLoader.add_constructor("tag:yaml.org,2002:int", _number)


def safe_load(text):
    return yaml.load(text, Loader=LintLoader)


_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d(?::?\d\d)?)?", re.I | re.A)
_VERSION = re.compile(r"[0-9]+(?:\.[0-9a-zA-Z]+)*(?:-[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*)?")


def parse_timestamp(value) -> datetime:
    """Return an offset-aware datetime for comparing lint state with file and commit times."""
    text = str(value).strip()
    if not _TIME.fullmatch(text):
        raise ValueError(f"Invalid ISO 8601 timestamp: {value}")
    parsed = datetime.fromisoformat(text.upper().replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.astimezone()


def is_version(value) -> bool:
    return _VERSION.fullmatch(str(value).strip()) is not None


def version_key(value) -> tuple:
    """Compare numeric version segments with prereleases sorting before their release."""
    if not is_version(value):
        raise ValueError(f"Malformed version number string {value}")
    parts = re.findall(r"[0-9]+|[a-zA-Z]+", str(value).replace("-", ".pre."))
    release = []
    while parts and parts[0].isdigit():
        release.append(int(parts.pop(0)))
    while release and release[-1] == 0:
        release.pop()
    suffix = [(1, int(p)) if p.isdigit() else (0, p) for p in parts]
    while suffix and suffix[-1] == (1, 0):
        suffix.pop()
    return tuple(release), not suffix, tuple(suffix)
