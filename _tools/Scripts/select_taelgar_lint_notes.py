#!/usr/bin/env python3
"""Select eligible Markdown notes for contextual linting without editing them."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import os
from pathlib import Path
import random
import secrets
import sys

from lint_json import pretty_json
from lint_note_common import VERSION, read_text
from lint_note_model import ParsedNote
from taelgar.lint_targets import (
    BatchError, canonical_state_value, lint_target_exclusion, objectively_lintable_note,
    relative_note_path, valid_completion_pair, write_private_bytes,
)

STATES = ("unlinted", "linted", "stale", "current", "all")
ORDERS = ("alphabetical", "random")


class SelectionError(ValueError):
    pass


def _sample_generator(seed):
    """Preserve samples requested with a seed from a previous selector run.

    Ruby and Python both use MT19937. Ruby starts a single-word seed with the
    original recurrence. Python always uses the multi-word initialization.
    """
    seed = abs(seed)
    if seed >= 2**32:
        words = min(624, (seed.bit_length() + 31) // 32)
        seed &= (1 << (32 * words)) - 1
        high = (words - 1) * 32
        if seed >> high == 1:
            # Ruby drops the leading guard word, preserving any zero words below it.
            seed -= 1 << high
            words -= 1
        if words > 1 and seed.bit_length() <= (words - 1) * 32:
            seed = _preserve_zero_words(seed, words)
        return random.Random(seed)
    state = [seed]
    for index in range(1, 624):
        previous = state[-1]
        state.append((1812433253 * (previous ^ (previous >> 30)) + index) & 0xFFFFFFFF)
    generator = random.Random(0)
    generator.setstate((3, (*state, 624), None))
    return generator


def _preserve_zero_words(seed, words):
    """Keep leading zeros that Python would discard from a multi-word seed.

    The MT19937 initialization adds key[j] + j on each of 624 rounds,
    cycling j through the key. Expand the cycle and compensate for the new
    index so Python sees the same sequence of 32-bit additions.
    """
    key = seed.to_bytes(4 * words, "little")
    expanded = bytearray()
    for index in range(624):
        position = index % words
        word = int.from_bytes(key[4 * position:4 * position + 4], "little")
        expanded.extend(((word + position - index) & 0xFFFFFFFF).to_bytes(4, "little"))
    return int.from_bytes(expanded, "little")


def _shuffle(paths, seed):
    generator = _sample_generator(seed)
    for last in range(len(paths) - 1, 0, -1):
        mask = (1 << last.bit_length()) - 1
        pick = generator.getrandbits(32) & mask
        while pick > last:
            pick = generator.getrandbits(32) & mask
        paths[pick], paths[last] = paths[last], paths[pick]


class Selector:
    def __init__(self, root, *, state="unlinted", re_lint=False, order="alphabetical", limit=None, seed=None):
        self.root = Path(os.path.abspath(Path(root).expanduser()))
        self.real_root = self.root.resolve()
        self.state = state
        self.re_lint = re_lint
        self.order = order
        try:
            self.limit = int(limit) if limit is not None else None
            self.seed = int(seed) if seed is not None else None
        except (TypeError, ValueError) as exc:
            raise SelectionError("--limit and --seed must be integers.") from exc
        if not self.root.exists():
            raise SelectionError(f"Vault root does not exist: {root}")
        if not self.root.is_dir():
            raise SelectionError(f"Vault root is not a directory: {self.root}")
        if state not in STATES:
            raise SelectionError(f'Unknown state "{state}"; choose {", ".join(STATES)}.')
        if order not in ORDERS:
            raise SelectionError(f'Unknown order "{order}"; choose {", ".join(ORDERS)}.')
        if self.limit is not None and self.limit <= 0:
            raise SelectionError("--limit must be a positive integer.")
        if order != "random" and seed is not None:
            raise SelectionError("--seed requires --order random.")
        if state != "unlinted" and not re_lint:
            raise SelectionError(f"--state {state} can select completed notes and therefore requires explicit --re-lint authorization.")

    def _discover(self, scopes):
        paths = set()
        canonical_scopes = []
        for scope in scopes or ["."]:
            path = Path(os.path.abspath(self.root / scope))
            if not path.is_relative_to(self.root):
                raise SelectionError(f"Scope is outside the vault: {scope}")
            if not path.exists():
                raise SelectionError(f"Scope does not exist: {scope}")
            if not path.resolve().is_relative_to(self.real_root):
                raise SelectionError(f"Scope resolves outside the vault: {scope}")
            canonical_scopes.append(path.relative_to(self.root).as_posix())
            if path.is_file():
                paths.add(relative_note_path(self.root, path))
            elif path.is_dir():
                for child in path.rglob("*.md"):
                    if child.is_file():
                        paths.add(relative_note_path(self.root, child))
            else:
                raise SelectionError(f"Scope is neither a file nor a directory: {scope}")
        return sorted(paths, key=lambda path: (path.lower(), path)), canonical_scopes

    def select(self, scopes=()):
        discovered, canonical = self._discover(scopes)
        exclusions = Counter()
        no_prose = 0
        states = dict.fromkeys(("unlinted", "current", "stale"), 0)
        matched = []
        for path in discovered:
            reason = "AGENTS.md" if Path(path).name == "AGENTS.md" else lint_target_exclusion(path)
            if reason:
                exclusions[reason] += 1
                continue
            note = ParsedNote(path, read_text(self.root / path))
            if not objectively_lintable_note(note):
                no_prose += 1
                continue
            state = "unlinted"
            if valid_completion_pair(note):
                state = "current" if canonical_state_value(note.data["lintVersion"]) == VERSION else "stale"
            states[state] += 1
            if self.state in (state, "all") or (self.state == "linted" and state != "unlinted"):
                matched.append(path)

        seed = self.seed
        if self.order == "random":
            if seed is None:
                seed = secrets.randbits(128)
            _shuffle(matched, seed)
        selected = matched[:self.limit]
        eligible = sum(states.values())
        return {
            "schemaVersion": 1,
            "validatorVersion": VERSION,
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "root": str(self.root),
            "scopes": canonical,
            "selection": {"state": self.state, "reLint": self.re_lint, "order": self.order,
                          "limit": self.limit, "seed": seed},
            "selectionSummary": {
                "discovered": len(discovered),
                "skippedIneligiblePaths": sum(exclusions.values()),
                "ineligiblePathReasons": dict(sorted(exclusions.items())),
                "skippedNoReviewableProse": no_prose,
                "eligible": eligible,
                "stateCounts": {**states, "linted": states["current"] + states["stale"]},
                "matchedState": len(matched),
                "omittedByState": eligible - len(matched),
                "omittedByCap": len(matched) - len(selected),
                "selected": len(selected),
            },
            "paths": selected,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=Path.cwd(), type=Path)
    parser.add_argument("--state", choices=STATES)
    parser.add_argument("--re-lint", action="store_true", help="Authorize selection of previously linted notes")
    parser.add_argument("--order", default="alphabetical", choices=ORDERS)
    parser.add_argument("--random", action="store_const", const="random", dest="order")
    parser.add_argument("--limit", "--cap", type=int)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--format", choices=("json", "paths"), default="json")
    parser.add_argument("--output", type=Path)
    parser.add_argument("scopes", nargs="*", metavar="FILE_OR_DIRECTORY")
    args = parser.parse_intermixed_args(argv)
    try:
        state = args.state or ("all" if args.re_lint else "unlinted")
        result = Selector(args.root, state=state, re_lint=args.re_lint, order=args.order,
                          limit=args.limit, seed=args.seed).select(args.scopes)
        text = pretty_json(result) if args.format == "json" else "".join(p + "\n" for p in result["paths"])
        if args.output:
            write_private_bytes(args.output, text.encode("utf-8"))
        else:
            sys.stdout.write(text)
    except (BatchError, SelectionError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
