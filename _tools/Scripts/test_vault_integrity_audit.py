"""CLI regression tests for writing audit reports alongside existing files."""

import json
from pathlib import Path
import subprocess
import sys


SCRIPT = Path(__file__).with_name("vault_integrity_audit.py")


def run_audit(vault, output, *extra):
    subprocess.run(
        [sys.executable, "-B", str(SCRIPT), str(vault), "--output-dir", str(output), *extra],
        check=True, capture_output=True, text=True,
    )


def test_output_directory_preserves_existing_contents(tmp_path):
    vault = tmp_path / "vault"
    notes = vault / "People"
    notes.mkdir(parents=True)
    source = notes / "Example.md"
    source.write_text("See [[Missing]].\n", encoding="utf-8")
    unrelated = tmp_path / "keep.bin"
    unrelated.write_bytes(b"unrelated\x00data")
    (vault / "broken.tsv").symlink_to(unrelated)

    run_audit(vault, vault)

    assert source.read_text(encoding="utf-8") == "See [[Missing]].\n"
    assert unrelated.read_bytes() == b"unrelated\x00data"
    assert not (vault / "broken.tsv").is_symlink()
    assert "Missing" in (vault / "broken.tsv").read_text(encoding="utf-8")
    assert json.loads((vault / "audit.json").read_text())["metadata"]["total_wikilinks"] == 1
    assert json.loads((vault / "comparison.json").read_text()) == {}


def test_compare_against_previous_audit_in_output_directory(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    source = vault / "Example.md"
    source.write_text("[[Before]]\n", encoding="utf-8")
    output = tmp_path / "reports"
    run_audit(vault, output)

    source.write_text("[[After]]\n", encoding="utf-8")
    run_audit(vault, output, "--compare", str(output / "audit.json"))

    compared = json.loads((output / "comparison.json").read_text())
    assert [r["target"] for r in compared["old_broken_now_absent"]] == ["Before"]
    assert [r["target"] for r in compared["new_broken"]] == ["After"]
    current = json.loads((output / "audit.json").read_text())
    assert [r["target"] for r in current["broken"]] == ["After"]
