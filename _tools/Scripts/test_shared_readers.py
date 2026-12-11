"""Contracts shared by vault commands and session skills."""
from io import StringIO

import pytest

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
    assert index.notes("../../Port", source) == []
    assert index.notes("Former/Port", source) == []


def test_old_imports_use_the_current_implementations():
    assert campaign_registry.load_campaigns is campaigns.load_campaigns
    assert session_bundles.resolve_bundle is sessions.resolve_bundle
    assert session_bundles.session_identity is sessions.session_identity
