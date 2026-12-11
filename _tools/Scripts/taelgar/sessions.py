"""Locate numbered Taelgar bundles by registered directory and session suffix."""
from __future__ import annotations

import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from .campaigns import bundle_owner, campaign_bundle_directory, containing_vault

PREFIX = r"[a-z0-9]+(?:-[a-z0-9]+)*"
BUNDLE = re.compile(rf"({PREFIX})-([0-9]{{3}}|[1-9][0-9]{{3,}})(\.[0-9]+)?")


def session_number(value: str | int) -> str:
    whole, dot, fraction = str(value).partition(".")
    if not re.fullmatch(r"[0-9]+", whole) or (dot and not re.fullmatch(r"[0-9]+", fraction)):
        raise ValueError(f"Invalid session number: {value!r}")
    return str(int(whole)) + dot + fraction


def session_sort_key(value: str | int) -> tuple[int, int, int]:
    """Order the whole session before its parts, preserving distinct suffix widths."""
    whole, _, point = session_number(value).partition(".")
    return int(whole), int(point) if point else -1, len(point)


def bundle_parts(path: Path) -> tuple[str, str]:
    match = BUNDLE.fullmatch(path.name)
    if not match:
        raise ValueError(f"Expected a numbered bundle such as cleenseau-012.4: {path}")
    return match[1], session_number(match[2] + (match[3] or ""))


def _bundle_inventory(directory: Path) -> tuple[dict[str, list[Path]], list[Path]]:
    numbered: dict[str, list[Path]] = {}
    other = []
    for child in sorted(directory.iterdir()) if directory.exists() else ():
        if not child.is_dir():
            continue
        if not child.is_symlink() and BUNDLE.fullmatch(child.name):
            _, number = bundle_parts(child)
            numbered.setdefault(number, []).append(child)
        else:
            other.append(child)
    return numbered, other


def _unique_bundle(number: str, paths: list[Path]) -> Path | None:
    if len(paths) > 1:
        raise ValueError(f"Several bundles for session {number}: " + ", ".join(map(str, paths)))
    return paths[0] if paths else None


def registered_bundle_identity(
    bundle: Path, *, vault: Path | None = None, campaigns: dict | None = None
) -> tuple[str, str] | None:
    """Return the owner and textual session number of a registered bundle."""
    bundle = bundle.resolve()
    vault = vault or containing_vault(bundle)
    if vault is None or not (vault / "_tools/Config/campaign-registry.json").is_file():
        return None
    owner = bundle_owner(vault, bundle, campaigns=campaigns)
    if owner is not None and BUNDLE.fullmatch(bundle.name):
        _, number = bundle_parts(bundle)
        numbered, _ = _bundle_inventory(bundle.parent)
        if _unique_bundle(number, numbered.get(number, [])) == bundle:
            return owner, number
    return None


def numbered_bundles(directory: Path) -> Iterator[Path]:
    """Yield folders in session order after checking the directory for duplicates."""
    numbered, _ = _bundle_inventory(directory)
    for number, paths in numbered.items():
        _unique_bundle(number, paths)
    for number in sorted(numbered, key=session_sort_key):
        yield numbered[number][0]


def session_identity(
    manifest: Path, *, vault: Path | None = None, campaigns: dict | None = None
) -> tuple[str, str]:
    """Return the identity of the sole manifest in a registered numbered bundle."""
    if manifest.parent.name == "cleaned":
        bundle = manifest.parent.parent
        identity = registered_bundle_identity(bundle, vault=vault, campaigns=campaigns)
        if identity is not None:
            if session_manifest(bundle) != manifest:
                raise ValueError(f"Select the registered bundle manifest: {manifest}")
            return identity
    raise ValueError(f"Expected a session manifest in a registered numbered bundle: {manifest}")


def select_bundle(directory: Path, number: str, *, create=False, prefix=None, prompt=False) -> Path:
    """Select a destination without creating anything. Only immediate children count."""
    number = session_number(number)
    numbered, other = _bundle_inventory(directory)
    bundle = _unique_bundle(number, numbered.get(number, []))
    for child in other:
        suffix = re.search(r"-([0-9]+(?:\.[0-9]+)?)$", child.name)
        if suffix and session_number(suffix[1]) == number:
            if child.is_symlink() and BUNDLE.fullmatch(child.name):
                raise ValueError(f"Session bundle is a symbolic link: {child}")
            raise ValueError(f"Invalid numbered bundle name for session {number}: {child}")
    if bundle is not None:
        if prefix is not None and prefix != bundle_parts(bundle)[0]:
            raise ValueError(f"Session {number} already uses {bundle.name}")
        return bundle
    if not create:
        raise ValueError(f"No bundle for session {number} in {directory}")
    prefixes = {bundle_parts(path)[0] for paths in numbered.values() for path in paths}
    if len(prefixes) == 1:
        established = next(iter(prefixes))
        if prefix is not None and prefix != established:
            raise ValueError(f"Established prefix in {directory}: {established}")
        prefix = established
    if prefix is None:
        reason = "Existing prefixes: " + ", ".join(sorted(prefixes)) if prefixes else "First bundle"
        message = f"{reason} in {directory}. Choose a bundle prefix"
        if not prompt:
            raise ValueError(f"{message} with --prefix.")
        print(f"{message}: ", end="", file=sys.stderr, flush=True)
        prefix = input().strip()
    if not re.fullmatch(PREFIX, prefix):
        raise ValueError("Use a lowercase bundle prefix with letters, digits, and optional hyphens.")
    whole, dot, fraction = number.partition(".")
    return directory / f"{prefix}-{int(whole):03d}{dot}{fraction}"


def resolve_bundle(vault: Path, campaign: str, number: str, *, campaigns=None,
                   create=False, prefix=None, prompt=False) -> Path:
    """Look up a numbered bundle by campaign ID and session number."""
    directory = campaign_bundle_directory(vault, campaign, campaigns=campaigns)
    return select_bundle(directory, number, create=create, prefix=prefix, prompt=prompt)


def session_manifest(bundle: Path, *, required=True) -> Path | None:
    matches = sorted((bundle / "cleaned").glob("*-session.yaml"))
    if len(matches) > 1:
        raise ValueError("Multiple session manifests: " + ", ".join(map(str, matches)))
    if required and not matches:
        raise ValueError(f"No prepared session manifest in {bundle}")
    return matches[0] if matches else None


COMPONENT_SPECS = [
    ("01-session-info.md", "Session Info", "info"),
    ("02-technical-updates.md", "Technical Updates", "technical"),
    ("03-narrative.md", "Narrative", "narrative"),
]


@dataclass
class SlotRange:
    name: str
    start: int
    end: int


class ComponentSlotParseError(Exception):
    pass


def session_output_name(campaign_id: str, number: str) -> str:
    return f"{campaign_id}-session-{session_number(number)}"


def render_note_filename(pattern: str, session_number: str) -> str:
    whole, *point = session_number.split(".")
    padded = f"{int(whole):02d}" + (f".{point[0]}" if point else "")
    return pattern.format(session=session_number, session_padded=padded)


SLOT_START = r"\s*<!--\s*SLOT:\s*(?P<name>[A-Za-z0-9._-]+)\s*-->"
SLOT_END = r"<!--\s*/SLOT\s*-->\s*"
SLOT_START_RE = re.compile(SLOT_START + r"\s*$")
SLOT_END_RE = re.compile(r"\s*" + SLOT_END + "$")
SLOT_INLINE_RE = re.compile(SLOT_START + r"(?P<body>.*?)" + SLOT_END + "$")
SLOT_MARKER_RE = re.compile(r"<!--\s*/?SLOT\b")


def parse_component_slots(text: str, path: Path) -> Dict[str, SlotRange]:
    slots: Dict[str, SlotRange] = {}
    open_name: Optional[str] = None
    open_start: Optional[int] = None
    for index, raw_line in enumerate(text.splitlines(keepends=True)):
        line = raw_line.rstrip("\r\n")
        inline = SLOT_INLINE_RE.match(line)
        if inline and SLOT_MARKER_RE.search(inline["body"]):
            raise ComponentSlotParseError(f"malformed slot markers in {path} on line {index + 1}")
        start_match = inline or SLOT_START_RE.match(line)
        end_match = SLOT_END_RE.match(line)
        if start_match:
            if open_name is not None:
                raise ComponentSlotParseError(
                    f"malformed slot markers in {path}: slot '{open_name}' is not closed before line {index + 1}"
                )
            name = start_match.group("name").strip()
            if not name:
                raise ComponentSlotParseError(f"malformed slot marker in {path}: empty slot name on line {index + 1}")
            if name in slots:
                raise ComponentSlotParseError(f"duplicate slot '{name}' in {path}")
            if inline:
                slots[name] = SlotRange(name=name, start=index, end=index + 1)
                continue
            open_name = name
            open_start = index
            continue
        if end_match:
            if open_name is None or open_start is None:
                raise ComponentSlotParseError(
                    f"malformed slot markers in {path}: stray closing marker on line {index + 1}"
                )
            slots[open_name] = SlotRange(name=open_name, start=open_start, end=index + 1)
            open_name = None
            open_start = None
            continue
        if re.search(r"<!--\s*SLOT\b", line):
            raise ComponentSlotParseError(f"malformed slot start marker in {path} on line {index + 1}: {line.strip()}")
        if re.search(r"<!--\s*/SLOT\b", line):
            raise ComponentSlotParseError(f"malformed slot end marker in {path} on line {index + 1}: {line.strip()}")
    if open_name is not None:
        raise ComponentSlotParseError(f"malformed slot markers in {path}: slot '{open_name}' is missing a closing marker")
    return slots
