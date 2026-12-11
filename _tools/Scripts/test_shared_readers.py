"""Contracts shared by vault commands and session skills."""
from io import StringIO
import json
from pathlib import Path
from urllib.parse import unquote

import pytest
import yaml

import campaign_registry
import session_bundles
from taelgar import campaigns, sessions
from taelgar.frontmatter import read_header, split_frontmatter
from taelgar.links import PathIndex


def test_header_reader_stops_before_body_and_preserves_offsets():
    header = "\ufeff--- \r\nnote: |\r\n  ---\r\n...\t\r\n"
    body = "First line\r\n---\r\n"
    stream = StringIO(header + body)
    metadata = read_header(stream, required=True)
    assert metadata == {"note": "---\n"}
    assert stream.read() == body
    assert split_frontmatter(header + body) == (metadata, body)


@pytest.mark.parametrize("source", ["---\n- invalid\n---\n", "---\nname: Unclosed\n"])
def test_only_indexing_can_ignore_invalid_frontmatter(source):
    assert read_header(StringIO(source), tolerant=True) == {}
    with pytest.raises(ValueError):
        read_header(StringIO(source), required=True)
    with pytest.raises(ValueError):
        split_frontmatter(source)


def test_paths_are_resolved_inside_the_supplied_inventory():
    index = PathIndex(["Port.md", "East/Port.md", "East/Docks/Pier.md", "West/Docks/Pier.md"])
    source = "East/Journal.md"
    assert index.notes("Port", source) == ["Port.md", "East/Port.md"]
    assert index.notes("/Port", source) == ["Port.md"]
    assert index.notes("./Port", source) == ["East/Port.md"]
    assert index.notes("../West/Docks/Pier", source) == ["West/Docks/Pier.md"]
    assert index.notes("Docks/Pier", "Journal.md") == ["East/Docks/Pier.md", "West/Docks/Pier.md"]
    assert index.notes("../../Port", source)[0] == "Port.md"
    assert index.notes("Former/Port", source) == []


LINKS = json.loads((Path(__file__).parent / "tests/fixtures/obsidian-links.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("style,raw,expected", LINKS["cases"])
def test_obsidian_destinations(style, raw, expected):
    index = PathIndex(LINKS["files"])
    target = raw.removeprefix("[[").removesuffix("]]").split("|")[0].split("#")[0]
    if style == "markdown":
        target = unquote(target)
    choices = index.authored(target, LINKS["source"])
    assert next(iter(choices), None) == expected


def test_review_keeps_alternatives_in_native_priority_order():
    index = PathIndex(LINKS["files"])
    assert index.authored("Port", LINKS["source"]) == ["Port.md", "East/Port.md", "West/Port.md"]
    assert index.authored("Docks/Pier", LINKS["source"]) == ["East/Docks/Pier.md", "West/Docks/Pier.md"]
    assert index.authored("/Port", LINKS["source"]) == ["Port.md"]
    assert index.authored("", LINKS["source"]) == [LINKS["source"]]


def test_old_imports_use_the_current_implementations():
    assert campaign_registry.load_campaigns is campaigns.load_campaigns
    assert session_bundles.resolve_bundle is sessions.resolve_bundle
    assert session_bundles.session_identity is sessions.session_identity


REGISTRIES = json.loads((Path(__file__).parent / "tests/fixtures/campaign-registry.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", REGISTRIES, ids=lambda case: case["name"])
def test_campaign_registry_contract(tmp_path, case):
    registry = tmp_path / "_tools/Config/campaign-registry.json"
    registry.parent.mkdir(parents=True)
    registry.write_text(case["raw"], encoding="utf-8")
    for name in ("One", "Two"):
        fields = {"name": name, **case.get(name.lower(), {})}
        (tmp_path / f"{name}.md").write_text("---\n" + yaml.safe_dump(fields) + "---\n", encoding="utf-8")
    if case["valid"]:
        assert list(campaigns.load_campaigns(tmp_path)) == ["one", "two"]
    else:
        with pytest.raises(ValueError):
            campaigns.read_campaign_indexes(tmp_path)
