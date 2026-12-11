"""Note metadata and identity lookup. Aliases identify entities but are never link targets."""
from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, Iterable, List, Optional
import unicodedata

import yaml

from .frontmatter import read_markdown_frontmatter


class NameLoader(yaml.SafeLoader):
    """Keep names such as On and No as text, while respecting unquoted YAML null."""
    yaml_implicit_resolvers = {
        key: [rule for rule in rules if rule[0] == "tag:yaml.org,2002:null"]
        for key, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }


def get_page_type(metadata: Dict[str, Any]) -> str:
    tags = normalize_tag_list(metadata.get("tags"))
    for tag in tags:
        for page_type in ("person", "place", "object", "event", "group", "power", "ancestry", "creature"):
            if tag.startswith(page_type):
                return page_type
    return "unknown"


def normalize_tag_list(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(item).strip().lstrip("#") for item in value if str(item).strip()]
    if isinstance(value, str):
        return [value.strip().lstrip("#")] if value.strip() else []
    return []


def dedupe_notes(notes: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen: set[Path] = set()
    result: List[Dict[str, Any]] = []
    for note in notes:
        path = note["path"]
        if path in seen:
            continue
        seen.add(path)
        result.append(note)
    return result


def normalize_aliases(value: Any) -> List[str]:
    values = value if isinstance(value, list) else [value]
    return [alias.strip() for alias in values if isinstance(alias, str) and alias.strip()]


def note_names(metadata: dict) -> list[str]:
    """Display names and aliases for identity searches, excluding empty/non-string fields."""
    return normalize_aliases(metadata.get("name")) + normalize_aliases(metadata.get("aliases"))


def should_index_path(path: Path, vault_root: Path, generated_root: Path) -> bool:
    if path.is_relative_to(generated_root):
        return False
    relative = path.relative_to(vault_root)
    for part in relative.parts:
        if part.startswith((".", "_")):
            return False
    return True


def normalize_name(value: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", value).strip().casefold())


class ResolutionResult:
    def __init__(self, name: str, note: Optional[Dict[str, Any]], warning: Optional[str] = None) -> None:
        self.name = name
        self.note = note
        self.warning = warning

    def link(self, display_name: str) -> str:
        if self.note is None:
            return display_name
        target = self.note.get("target", self.note["path"].stem)
        if target == display_name:
            return f"[[{target}]]"
        return f"[[{target}|{display_name}]]"

    def simple_whereabouts(self) -> Optional[str]:
        if self.note is None:
            return None
        frontmatter = self.note.get("frontmatter", {})
        where = frontmatter.get("whereabouts")
        if isinstance(where, str):
            return where.strip() or None
        return None


class NoteIndex:
    def __init__(self, vault_root: Path, generated_root: Path) -> None:
        self.vault_root = vault_root
        self.generated_root = generated_root
        self.by_basename: Dict[str, List[Dict[str, Any]]] = {}
        self.by_alias: Dict[str, List[Dict[str, Any]]] = {}
        self._load()

    def _load(self) -> None:
        for path in self.vault_root.rglob("*.md"):
            if not should_index_path(path, self.vault_root, self.generated_root):
                continue
            note = {"path": path, "frontmatter": read_markdown_frontmatter(path, loader=NameLoader, tolerant=True)}
            self.by_basename.setdefault(normalize_name(path.stem), []).append(note)
            aliases = note["frontmatter"].get("aliases")
            for alias in normalize_aliases(aliases):
                self.by_alias.setdefault(normalize_name(alias), []).append(note)

        # A unique alias may refer to a file whose basename alone is ambiguous.
        for matches in self.by_basename.values():
            if len(matches) > 1:
                for note in matches:
                    note["target"] = note["path"].relative_to(self.vault_root).with_suffix("").as_posix()

    def resolve(self, name: str) -> ResolutionResult:
        key = normalize_name(name)
        candidates = dedupe_notes([*self.by_basename.get(key, []), *self.by_alias.get(key, [])])
        if not candidates:
            return ResolutionResult(name, None, "no matching note found in the vault index")
        if len(candidates) > 1:
            paths = ", ".join(str(note["path"].relative_to(self.vault_root)) for note in candidates[:5])
            return ResolutionResult(name, None, f"multiple matching notes found ({paths})")
        return ResolutionResult(name, candidates[0])
