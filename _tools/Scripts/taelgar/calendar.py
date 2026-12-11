"""Validate complete DR dates against the vault's fixed civil calendar."""
from __future__ import annotations

from datetime import date
from functools import lru_cache
import json
from pathlib import Path
import re


DEFINITIONS = Path(__file__).resolve().parents[2] / "Config" / "Calendar Definitions.json"


@lru_cache(maxsize=1)
def _month_lengths(path: Path) -> tuple[int, ...]:
    calendar = json.loads(path.read_text(encoding="utf-8"))["calendars"]["DR"]
    lengths = calendar["monthLengths"]
    if (calendar["type"] != "fixed" or len(lengths) != 12
            or not all(type(days) is int and days > 0 for days in lengths)):
        raise ValueError(f"Expected a fixed twelve-month DR calendar in {path}")
    return tuple(lengths)


def dr_date(value: str, *, definitions: Path = DEFINITIONS) -> date:
    """Return a sortable date for display and comparison. Gregorian arithmetic is unsuitable for DR."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError(f"Expected YYYY-MM-DD for DR date: {value}")
    day = date.fromisoformat(value)
    if day.day > _month_lengths(definitions)[day.month - 1]:
        raise ValueError(f"Invalid DR date: {value}")
    return day


def date_block_cutoff(value: str) -> date:
    """Resolve a canonical Date marker to the start of its stated day, month or year."""
    match = re.fullmatch(r"([0-9]{4})(?:-([0-9]{2})(?:-([0-9]{2}))?)?b?", value)
    if not match:
        raise ValueError(f"Invalid Date block: {value}")
    year, month, day = match.groups("01")
    return dr_date(f"{year}-{month}-{day}")


def source_dr_date(value: object) -> date | None:
    """Validate a source date without inventing a day for an incomplete legacy record."""
    if value is None or value == "" or value == "unknown":
        return None
    text = str(value)
    if re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])", text):
        return None
    return dr_date(text)
