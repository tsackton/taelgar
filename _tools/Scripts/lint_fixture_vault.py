"""Synthetic inputs for lint regression tests, independent of working notes and catalogs."""
import json
from pathlib import Path
import shutil

import generate_taelgar_lint_values as catalog
from lint_json import pretty_json


def write_note(root, relative_path, text):
    path = Path(root) / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def write_catalog(root):
    fixture = Path(__file__).parent / "tests/fixtures/lint-governance/_vault"
    shutil.copytree(fixture, root / "_vault", dirs_exist_ok=True)
    write_note(root, catalog.OUTPUT_PATH, pretty_json(catalog.build(root)))


def make_vault(root):
    root = Path(root)
    (root / "_tools/Scripts").mkdir(parents=True, exist_ok=True)
    write_catalog(root)
    campaign = "Campaigns/_Index/Library.md"
    write_note(root, "_tools/Config/campaign-registry.json", json.dumps({"grli": campaign}))
    write_note(root, campaign, "---\nname: Great Library Campaign\ncampaignDirectory: Campaigns/Great Library Campaign\n---\n")
    (root / ".obsidian").mkdir(exist_ok=True)
    write_note(root, "_tools/Config/metadata.json", pretty_json({"campaigns": [{
        "code": "GL",
        "sessionNoteFolder": "Campaigns/Great Library Campaign/Session Notes",
        "aliases": ["gl", "Great Library", "Great Library Campaign"],
    }]}))
    return root
