#!/usr/bin/env python3
"""Run regression tests from a temporary copy of code and explicit fixtures only."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[3]
CODE_ROOTS = (
    "_tools/Scripts",
    "_review",
    ".agents/skills",
)
SOURCE_SUFFIXES = {".py", ".rb", ".js", ".mjs", ".swift", ".html"}
CODE_RESOURCES = {
    # Executable dashboard blocks exercised against synthetic notes and a simulated Dataview pane.
    Path("_review/AI Review.md"),
    Path("_review/Lint Review.md"),
    Path(".agents/skills/extract-entity-passages/references/interactions.schema.json"),
    Path("_tools/Scripts/taelgar_environment/Prediction circulation areas.svg"),
}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".pytest_cache", ".venv", "venv"}


def test_fixture(relative: Path) -> bool:
    parts = relative.parts
    return any(
        parts[index] == "tests" and parts[index + 1] in {"fixtures", "data"}
        for index in range(len(parts) - 1)
    )


def copy_test_tree(destination: Path) -> None:
    for relative_root in CODE_ROOTS:
        for directory, children, filenames in os.walk(ROOT / relative_root):
            children[:] = sorted(name for name in children if name not in SKIP_DIRS)
            for name in sorted(filenames):
                source = Path(directory) / name
                relative = source.relative_to(ROOT)
                if source.suffix not in SOURCE_SUFFIXES and relative not in CODE_RESOURCES and not test_fixture(relative):
                    continue
                if source.is_symlink():
                    raise ValueError(f"Test inputs must not link to working data: {relative}")
                target = destination / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
    config = destination / "_tools/Config"
    config.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(destination / "_tools/Scripts/tests/fixtures/dr-calendar.json",
                    config / "Calendar Definitions.json")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--ruby", default="ruby")
    parser.add_argument("--node", default="node")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="taelgar-regression-") as temporary:
        root = Path(temporary).resolve()
        # macOS can spell the same temporary directory with /var and /private/var.
        # Give child tests a consistent path for their own temporary vaults.
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(root.parent))
        copy_test_tree(root)
        python_tests = sorted(root.rglob("test_*.py"))
        ruby_tests = sorted(root.rglob("test_*.rb"))
        js_tests = sorted([*root.rglob("test_*.js"), *root.rglob("test-*.js"), *root.rglob("*.test.mjs")])
        count = len(python_tests) + len(ruby_tests) + len(js_tests)
        if not count:
            raise RuntimeError("No regression tests found")
        # Separate processes keep suites with same-named modules isolated.
        # Give pytest exact files so nested test directories run only once.
        python_groups = {}
        for test in python_tests:
            python_groups.setdefault(test.parent, []).append(str(test.relative_to(root)))
        commands = [
            [args.python, "-m", "pytest", "-q", *python_groups[directory]]
            for directory in sorted(python_groups)
        ]
        commands.extend([args.ruby, str(test.relative_to(root))] for test in ruby_tests)
        commands.extend(
            [args.node, *(["--test"] if test.name.endswith(".test.mjs") else []), str(test.relative_to(root))]
            for test in js_tests
        )
        print(f"Running {count} test files in a code-and-fixture-only tree: {root}", flush=True)
        failures = []
        for command in commands:
            print(f"\n>>> {' '.join(command)}", flush=True)
            result = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True)
            print(result.stdout + result.stderr, end="", flush=True)
            if result.returncode:
                failures.append(command)
        print(f"\n{len(commands) - len(failures)}/{len(commands)} test commands passed ({count} test files).")
        return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
