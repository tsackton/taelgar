"""Rank authored paths as Obsidian does, keeping alternatives for review tools."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from pathlib import PurePosixPath
import posixpath
import unicodedata


def key(value: str) -> str:
    # Only URL destinations are decoded, by the caller. Inventory paths are literal.
    return unicodedata.normalize("NFC", value).lower()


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

    def matches(self, target: str, source: str) -> list[str]:
        """Rank literal filenames. Retain duplicate bare names even for a root hit."""
        target = key(target.strip())
        folder = key(posixpath.dirname(source))
        rooted = target.startswith("/")
        if target.startswith("./../"):
            target = target[2:]
        if target.startswith(("./", "../")):
            if target.startswith("./"):
                target = target[2:]
            else:
                while target.startswith("../"):
                    folder = posixpath.dirname(folder)
                    target = target[3:]
            folder = folder + "/" if folder else ""
            target = folder + target
        target = target.removeprefix("/")
        exact = self.paths.get(target, [])
        if rooted or (exact and "/" in target):
            return exact
        candidates = self.names.get(posixpath.basename(target), [])
        # Obsidian compares path strings and keeps input order for equal lengths.
        return sorted((p for p in candidates if key(p).endswith(target)),
                      key=lambda p: (key(p) != target, not key(p).startswith(folder), len(p.encode("utf-16-le"))))

    def authored(self, target: str, source: str) -> list[str]:
        """Resolve a link path after syntax-specific handling of labels, URLs and fragments."""
        target = target.strip()
        if not target:
            return [source]
        name = key(posixpath.basename(target))
        if "." not in name or name not in self.names:
            target += ".md"
        return self.matches(target, source)

    def notes(self, target: str, source: str) -> list[str]:
        """Bare wikilinks resolve by filename. Names and aliases do not participate."""
        if not target:
            return [source]
        if not target.casefold().endswith(".md"):
            target += ".md"
        return self.matches(target, source)
