"""CLI regression tests for writing audit reports alongside existing files."""

import json
from pathlib import Path
import subprocess
import sys


SCRIPT = Path(__file__).resolve().parents[1] / "vault_integrity_audit.py"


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


def test_filenames_aliases_and_stale_paths_stay_distinct(tmp_path):
    vault = tmp_path / "vault"
    for area in ("East", "West"):
        (vault / area).mkdir(parents=True)
        (vault / area / "Port.md").write_text("# Town\n")
        (vault / area / "view.png").write_bytes(b"image")
    (vault / "East" / "Only Note.md").write_text('\ufeff--- \r\naliases: ["Field, Port"]\r\n---\r\n')
    (vault / "East" / "Source.md").write_text(
        "\ufeff---\nimage: '[[view.png]]'\n---\n"
        "[[Port]] [[West/Port#Town]] [[../West/Port.md]] [[./Only Note]]\n"
        "[[Old/Only Note]] [[Field, Port]] ![[Old/view.png]] ![[West/view.png]]\n"
        "<!-- [[Example]] -->\n> ~~~md\n> [[Example]]\n> ~~~\n"
    )
    output = tmp_path / "reports"
    run_audit(vault, output)
    report = json.loads((output / "audit.json").read_text())
    assert report["metadata"]["total_wikilinks"] == 9
    assert [(r["target"], r["status"]) for r in report["broken"]] == [
        ("Old/Only Note", "obsolete-path"), ("Field, Port", "alias-only"),
        ("Old/view.png", "missing-attachment"),
    ]
    assert report["broken"][0]["candidates"] == report["broken"][1]["candidates"] == ["East/Only Note.md"]
    assert [(r["target"], r["context"], r["line"]) for r in report["ambiguous"]] == [
        ("view.png", "frontmatter", 2), ("Port", "visible", 4),
    ]
    assert report["duplicate_note_stems"]["port"] == ["East/Port.md", "West/Port.md"]
    assert not report["fragment_issues"]


def test_only_markdown_decodes_urls_and_stale_paths_do_not_fall_back(tmp_path):
    vault = tmp_path / "vault"
    (vault / "West").mkdir(parents=True)
    (vault / "West/White Hart.md").write_text("---\naliases: [Stag]\n---\n")
    (vault / "Percent%20Sign.md").write_text("Literal percent")
    (vault / "Source.md").write_text(
        "[[White%20Hart]] [[Percent%20Sign]] [Literal](Percent%2520Sign.md)\n"
        "[Local](West/White%20Hart.md#A%20Heading) [Stale](Old/White%20Hart.md) [Alias](Stag.md)\n"
    )
    run_audit(vault, tmp_path / "reports")
    report = json.loads((tmp_path / "reports/audit.json").read_text())
    assert [r["raw_link"] for r in report["broken"]] == [
        "[[White%20Hart]]", "[Stale](Old/White%20Hart.md)", "[Alias](Stag.md)"
    ]
    assert report["status_counts"]["resolved-markdown-path"] == 2


def test_index_distinguishes_missing_aliases_from_literal_names(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "Empty.md").write_text("---\naliases: null\n---\n")
    (vault / "Named.md").write_text("---\naliases: [No, On, null, 'null']\n---\n")
    (vault / "Source.md").write_text("[[No]] [[On]] [[null]]\n")
    run_audit(vault, tmp_path / "reports")
    report = json.loads((tmp_path / "reports/audit.json").read_text())
    assert len(report["broken"]) == 3
    for record in report["broken"]:
        assert record["status"] == "alias-only"
        assert record["candidates"] == ["Named.md"]
