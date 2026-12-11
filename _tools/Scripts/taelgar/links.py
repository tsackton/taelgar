"""Resolve local links against an explicit file inventory, without guessing among matches."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from pathlib import PurePosixPath
import posixpath
import unicodedata
from urllib.parse import unquote


def key(value: str) -> str:
    return unicodedata.normalize("NFC", unquote(value)).casefold()


class PathIndex:
    """Index vault-relative paths. The caller chooses which files are in scope."""

    def __init__(self, files: Iterable[str]):
        self.paths = defaultdict(list)
        self.names = defaultdict(list)
        self.stems = defaultdict(list)
        for path in files:
            name = PurePosixPath(path)
            self.paths[key(path)].append(path)
            self.names[key(name.name)].append(path)
            self.stems[key(name.stem)].append(path)

    def matches(self, target: str, source: str, *, partial=True, extensionless=False) -> list[str]:
        """Prefer explicit paths. A stale path never becomes a bare filename here."""
        if "/" not in target:
            matches = self.names.get(key(target), [])
            if not matches and extensionless and not PurePosixPath(target).suffix:
                return self.stems.get(key(target), [])
            return matches

        relative = posixpath.normpath(posixpath.join(posixpath.dirname(source), target))
        if target.startswith(("./", "../")):
            return self.paths.get(key(relative), [])
        exact = self.paths.get(key(target.lstrip("/")), [])
        if exact or target.startswith("/"):
            return exact
        local = self.paths.get(key(relative), [])
        if local or not partial:
            return local
        # Obsidian also accepts a partial path. Keep every suffix match for ambiguity checks.
        suffix = "/" + key(target)
        return [p for p in self.names.get(key(posixpath.basename(target)), []) if key(p).endswith(suffix)]

    def notes(self, target: str, source: str) -> list[str]:
        """Bare wikilinks resolve by filename. Names and aliases do not participate."""
        if not target:
            return [source]
        if not target.casefold().endswith(".md"):
            target += ".md"
        return self.matches(target, source)
