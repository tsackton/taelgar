"""Read the external participant rosters used for transcription, review and session preparation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable


def load_roster(
    path: Path, *, yaml_module, fallback: Callable | None = None, allow_empty: bool = False,
) -> list[dict[str, Any]]:
    """Return source-order participants with unique names, roles and transcript identifiers."""
    path = path.expanduser().resolve()
    try:
        text = path.read_text(encoding="utf-8")
        if path.suffix.lower() == ".json":
            payload = json.loads(text)
        elif yaml_module is not None:
            try:
                payload = yaml_module.safe_load(text)
            except yaml_module.YAMLError as exc:
                raise ValueError(str(exc)) from exc
        elif fallback is not None:
            payload = fallback(text)
        else:
            raise ValueError("PyYAML is required to read this roster")
        return _participants(payload, allow_empty)
    except (OSError, ValueError) as exc:
        raise ValueError(f"Could not read participant roster {path}: {exc}") from exc


def _participants(payload: Any, allow_empty: bool) -> list[dict[str, Any]]:
    rows = payload.get("participants") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or (not rows and not allow_empty):
        raise ValueError("expected a participants list" if allow_empty else "expected a non-empty participants list")

    participants = []
    seen = {"name": set(), "gameRole": set()}
    seen_ids = set()
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"participant {index} must be a mapping")
        person = {}
        for field in seen:
            raw = row.get(field)
            if not isinstance(raw, str) or not raw.strip():
                raise ValueError(f"participant {index} requires a non-empty {field}")
            value = raw.strip()
            # Review and transcription collapse internal whitespace for display.
            # Preserve the source spelling for the preparation index and manifest.
            key = " ".join(value.split())
            if key in seen[field]:
                raise ValueError(f"Duplicate participant {field}: {value}")
            seen[field].add(key)
            person[field] = value

        identifiers = row.get("transcriptIdentifiers", [])
        if isinstance(identifiers, str):
            identifiers = [identifiers]
        if not isinstance(identifiers, list):
            raise ValueError(f"participant {index} transcriptIdentifiers must be a string or list")
        # Source preparation accepts numeric labels as strings and ignores blank identifiers.
        if any(isinstance(x, bool) or not isinstance(x, (str, int, float)) for x in identifiers):
            raise ValueError(f"participant {index} has an invalid transcript identifier")
        identifiers = sorted({str(x).strip() for x in identifiers if str(x).strip()})
        for ident in identifiers:
            if ident in seen_ids:
                raise ValueError(f"Duplicate transcript identifier: {ident}")
            seen_ids.add(ident)
        participants.append({**person, "transcriptIdentifiers": identifiers})
    return participants
