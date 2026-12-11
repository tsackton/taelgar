"""Shared target eligibility and completion state for selection and batch lint."""
from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import tempfile

from lint_note_common import authored_body_candidate as objectively_lintable_note
from .lint_yaml import iso_timestamp, is_version, parse_timestamp


class BatchError(ValueError):
    """An invalid request, input or result that must stop the batch."""


def write_private_bytes(path, data):
    """Publish a complete selection, review packet or candidate with owner-only access."""
    with tempfile.TemporaryDirectory(dir=path.parent) as directory:
        candidate = Path(directory) / path.name
        candidate.write_bytes(data)
        candidate.chmod(0o600)
        candidate.replace(path)


def relative_note_path(root, path):
    root = Path(root).absolute()
    target = Path(os.path.abspath(root / path))
    if not target.is_relative_to(root) or not target.name.endswith(".md"):
        raise BatchError(f"Target is not a Markdown note inside the vault: {path}")
    if not target.resolve().is_relative_to(root.resolve()):
        raise BatchError(f"Target resolves outside the vault: {path}")
    return target.relative_to(root).as_posix()


def lint_target_exclusion(path):
    directories = Path(path).parts[:-1]
    if "Worldbuilding" in directories:
        return "Worldbuilding"
    if any(part.startswith(".") for part in directories):
        return "dot directory"
    if any(part.startswith("_") for part in directories):
        return "underscore directory"
    return None


def canonical_state_value(value):
    if isinstance(value, datetime):
        return iso_timestamp(value)
    if value is None:
        return None
    return str(value).lower() if isinstance(value, bool) else str(value)


def valid_completion_pair(note):
    timestamp = canonical_state_value(note.data.get("lintedAt"))
    version = canonical_state_value(note.data.get("lintVersion"))
    if not timestamp or not version or not is_version(version):
        return False
    try:
        parse_timestamp(timestamp)
    except ValueError:
        return False
    return True
