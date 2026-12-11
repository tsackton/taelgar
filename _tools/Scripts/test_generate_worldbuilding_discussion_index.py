"""Regression tests for discussion matching and cache refresh."""

import hashlib
import json
import os
import time

import pytest

import generate_worldbuilding_discussion_index as index
from lint_fixture_vault import write_note
from validate_taelgar_note import ParsedNote, read_text

TARGET = "People/Archfey Ethlenn.md"
SOURCE = "Worldbuilding/Talk/One.md"
NAME = "Archfey Ethlenn"


def canonical_note(name, *, aliases=()):
    alias_line = f"aliases: [{', '.join(aliases)}]\n" if aliases else ""
    return f"---\ntags: [person]\nname: {name}\n{alias_line}---\n# {name}\n\n{name} is a fixture subject.\n"


def query(root, target=TARGET, *, persist=True):
    note = ParsedNote(target, read_text(root / target))
    return index.Sidecar(root, persist=persist).for_note(note)


@pytest.fixture
def vault(tmp_path):
    write_note(tmp_path, TARGET, canonical_note(NAME))
    write_note(tmp_path, SOURCE, "[[Archfey Ethlenn]] appears here.\n")
    return tmp_path


def test_index_keeps_every_matching_source_and_records_match_and_thread_metadata(tmp_path):
    write_note(tmp_path, TARGET, canonical_note(NAME, aliases=("Queen of the Evening Mist",)))
    write_note(tmp_path, "People/Dunmar.md", canonical_note("Dunmar"))
    write_note(tmp_path, "Worldbuilding/Chats and Emails/Chats/2024-01-01 - Ethlenn and Umbraeth.md",
               "# Conversation\n\n[[Archfey Ethlenn|Ethlenn]] is under discussion.\n")
    write_note(tmp_path, "Worldbuilding/Chats and Emails/Chats/2024-01-02 - Fey Bargains.md",
               "# Conversation\n\nEthlenn appears here without a link.\n")
    write_note(tmp_path, "Worldbuilding/Talk/Ethlenn Alternatives.md",
               "# Other questions\n\nThe body uses only a pronoun.\n")
    write_note(tmp_path, "Worldbuilding/Dunmar Notes.md", "# Dunmar Notes\n\n[[Dunmar]] is discussed here.\n")
    for folder in ("Staging", "staging", "Agentic Review", "agentic review/Nested"):
        write_note(tmp_path, f"Worldbuilding/{folder}/Ethlenn Draft.md", "[[Archfey Ethlenn]] must stay local.\n")

    data = index.build(tmp_path)
    assert data["schemaVersion"] == 2
    subject = next(record for record in data["subjects"] if record["path"] == TARGET)
    assert subject["sourceCount"] == 3
    assert subject["significant"]
    assert len(subject["sources"]) == 3
    assert "link" in subject["sources"][0]["matchKinds"]
    assert "name" in subject["sources"][1]["matchKinds"]
    assert "title" in subject["sources"][2]["matchKinds"]
    assert subject["sources"][0]["dateStart"] == "2024-01-01"
    assert subject["sources"][0]["threadCluster"] == "Worldbuilding/Chats and Emails/Chats:ethlenn-and-umbraeth"
    root_source = next(source for source in data["sources"] if source["path"] == "Worldbuilding/Dunmar Notes.md")
    assert root_source["sourceKind"] == "Worldbuilding"
    assert all("/staging/" not in source["path"].lower() for source in data["sources"])
    assert all("/agentic review/" not in source["path"].lower() for source in data["sources"])
    assert data["identityIndex"][TARGET] == index.identity_sha256(ParsedNote(TARGET, read_text(tmp_path / TARGET)))


def test_query_builds_missing_cache_and_refreshes_changed_target_identity(vault):
    write_note(vault, "Worldbuilding/Talk/Two.md", "# Two\n\nArchfey Ethlenn appears here.\n")
    write_note(vault, "Worldbuilding/Talk/Three.md", "# Three\n\nMist Queen appears here.\n")
    result = query(vault)
    assert result["significant"]
    assert result["sourceCount"] == 2
    assert (vault / index.OUTPUT_PATH).is_file()
    assert index.Sidecar(vault).reference["sha256"] == hashlib.sha256((vault / index.OUTPUT_PATH).read_bytes()).hexdigest()

    write_note(vault, TARGET, canonical_note(NAME, aliases=("Mist Queen",)))
    assert query(vault)["sourceCount"] == 3


def test_source_inventory_preserves_directory_order(vault):
    write_note(vault, "Worldbuilding/Talk Archive.md", "[[Archfey Ethlenn]]\n")
    data = index.build(vault)
    assert [source["path"] for source in data["sources"]] == [SOURCE, "Worldbuilding/Talk Archive.md"]


def test_content_changes_refresh_even_when_source_timestamp_is_preserved(vault):
    assert query(vault)["sourceCount"] == 1
    source = vault / SOURCE
    stamp = source.stat().st_mtime_ns
    write_note(vault, SOURCE, "# Unrelated discussion\n")
    os.utime(source, ns=(stamp, stamp))
    assert query(vault)["sourceCount"] == 0
    new = write_note(vault, "Worldbuilding/Talk/New.md", "[[Archfey Ethlenn]]\n")
    assert query(vault)["sourceCount"] == 1
    new.unlink()
    assert query(vault)["sourceCount"] == 0


def test_timestamps_body_edits_and_excluded_sources_do_not_refresh_cache(vault):
    expected = query(vault)
    output = vault / index.OUTPUT_PATH
    contents = output.read_bytes()
    stamp = 1_000_000
    os.utime(output, (stamp, stamp))
    future = time.time() + 3600
    os.utime(vault / SOURCE, (future, future))
    write_note(vault, TARGET, read_text(vault / TARGET) + "\nChanged biography without changing identity.\n")
    write_note(vault, "Worldbuilding/Agentic Review/New.md", "[[Archfey Ethlenn]]\n")
    write_note(vault, "Worldbuilding/Staging/New.md", "[[Archfey Ethlenn]]\n")

    assert query(vault) == expected
    assert output.read_bytes() == contents
    assert output.stat().st_mtime == stamp


def test_new_and_removed_identity_collisions_refresh_other_subjects(vault):
    write_note(vault, SOURCE, "The Mist Queen appears here.\n")
    write_note(vault, TARGET, canonical_note(NAME, aliases=("Mist Queen",)))
    assert query(vault)["sourceCount"] == 1
    other = write_note(vault, "People/Other Queen.md", canonical_note("Other Queen", aliases=("Mist Queen",)))
    assert query(vault)["sourceCount"] == 0
    other.unlink()
    assert query(vault)["sourceCount"] == 1


def test_primary_name_changes_refresh_even_when_identity_set_is_unchanged(vault):
    write_note(vault, TARGET, canonical_note(NAME, aliases=("Mist Queen",)))
    assert query(vault)["name"] == NAME
    write_note(vault, TARGET, canonical_note("Mist Queen", aliases=(NAME,)))
    assert query(vault)["name"] == "Mist Queen"


def test_missing_stale_and_malformed_cache_can_be_queried_without_writing(vault):
    output = vault / index.OUTPUT_PATH
    assert query(vault, persist=False)["sourceCount"] == 1
    assert not output.exists()
    query(vault)
    original = output.read_bytes()
    write_note(vault, SOURCE, "# No mention\n")
    assert query(vault, persist=False)["sourceCount"] == 0
    assert output.read_bytes() == original

    output.write_bytes(b"{invalid JSON")
    assert query(vault, persist=False)["sourceCount"] == 0
    assert output.read_bytes() == b"{invalid JSON"
    assert query(vault)["sourceCount"] == 0
    assert json.loads(output.read_bytes())["schemaVersion"] == 2


def test_unsupported_schema_and_changed_implementation_rebuild_automatically(vault):
    query(vault)
    output = vault / index.OUTPUT_PATH
    for key in ("schemaVersion", "implementationSha256"):
        data = json.loads(output.read_bytes())
        data[key] = "outdated"
        output.write_text(json.dumps(data), encoding="utf-8")
        assert query(vault)["sourceCount"] == 1
        assert json.loads(output.read_bytes())[key] != "outdated"


def test_cli_query_refreshes_cache_but_check_and_no_cache_are_read_only(vault, capsys):
    output = vault / index.OUTPUT_PATH
    root_args = ["--root", str(vault)]
    assert index.main([*root_args, "--query", TARGET, "--no-cache"]) == 0
    assert json.loads(capsys.readouterr().out)["sourceCount"] == 1
    assert not output.exists()
    assert index.main([*root_args, "--write", "--no-cache"]) == 2
    assert not output.exists()
    assert index.main([*root_args, "--query", str(vault / TARGET)]) == 0
    original = output.read_bytes()
    write_note(vault, SOURCE, "# No mention\n")
    assert index.main([*root_args, "--check"]) == 2
    assert "stale" in capsys.readouterr().err
    assert output.read_bytes() == original
