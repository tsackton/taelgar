"""Regression tests for the pronunciation guidance sidecar and its audit."""

import json
from pathlib import Path
import os
import sys
from textwrap import dedent
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import generate_language_pronunciation_analogues as analogues
from lint_fixture_vault import write_note


def test_generator_extracts_direct_family_and_parent_guidance_and_checks_staleness(tmp_path, capsys):
    write_note(tmp_path, analogues.SOURCE_PATH, dedent("""\
        # Languages

        ## Northros Language Family
        _Real world analog_: Semitic languages generally

        ##### Vargaldi
        _Real world analog_: Not defined, although many names are Slavic.

        ## Non-Human Languages
        ##### Orcish
        _Real world analog_: Turkic

        ##### Free Orcish
        A dialect of Orcish.

        ##### Addermarian
        _Real world analog_: Fixture guidance for a lookup alias.

        ##### Mawaran
        _Real world analog_: Fixture guidance for another lookup alias.
        """))
    output = write_note(tmp_path, analogues.OUTPUT_PATH, "{}\n")
    data = analogues.build(tmp_path)
    assert data["schemaVersion"] == 2
    assert len(data["families"]) == 1
    assert len(data["languages"]) == 5
    assert "Northos" in data["families"][0]["lookupTerms"]
    assert analogues.matching_guidance_labels(data, "Northros") == ["family:Northros"]
    assert analogues.matching_guidance_labels(data, "Addermarch") == ["language:Addermarian"]
    assert analogues.matching_guidance_labels(data, "Mawarian") == ["language:Mawaran"]
    entries = {entry["language"]: entry for entry in data["languages"]}
    vargaldi = entries["Vargaldi"]
    free_orcish = entries["Free Orcish"]
    assert vargaldi["directGuidance"]["mappingStatus"] == "undetermined"
    assert vargaldi["fallbackGuidance"][0]["analogueText"] == "Semitic languages generally"
    assert "directGuidance" not in free_orcish
    assert free_orcish["parentLanguage"] == "Orcish"
    assert free_orcish["fallbackGuidance"][0]["kind"] == "parent_language"
    assert free_orcish["fallbackGuidance"][0]["analogueText"] == "Turkic"

    assert analogues.main(["--root", str(tmp_path), "--write"]) == 0
    assert analogues.read_and_validate_sidecar(tmp_path) == data
    assert b'"fallbackGuidance": [\n\n      ]' in output.read_bytes()

    older = time.time() - 60
    os.utime(output, (older, older))
    assert analogues.stale(tmp_path)
    assert analogues.main(["--root", str(tmp_path), "--check"]) == 2
    assert "run with --write" in capsys.readouterr().err

    newer = time.time() + 60
    os.utime(output, (newer, newer))
    assert not analogues.stale(tmp_path)
    assert analogues.main(["--root", str(tmp_path), "--check"]) == 0
    assert analogues.main(["--root", str(tmp_path), "--audit"]) == 0
    assert json.loads(capsys.readouterr().out)["summary"]["languageValues"] == 0


def test_coverage_audit_reports_unmatched_values_without_guessing(tmp_path):
    write_note(tmp_path, "People/Names.md", dedent("""\
        # Names

        %%^Metadata:names:v1%%
        - {name: Covered, language: Northros}
        - {name: Unknown, language: unknown}
        - {name: Uncovered, language: Amani}
        %%^End%%
        """))
    data = {"families": [{"entryType": "family", "family": "Northros", "lookupTerms": ["Northros"]}], "languages": []}
    audit = analogues.audit_name_languages(tmp_path, data)
    assert audit["parseErrors"] == []
    assert audit["summary"]["coveredLanguageValues"] == 1
    assert [record["language"] for record in audit["ignored"]] == ["unknown"]
    assert [record["language"] for record in audit["uncovered"]] == ["Amani"]


def test_audit_reads_all_authored_blocks_and_reports_their_yaml_errors(tmp_path):
    write_note(tmp_path, "Names.md", dedent("""\
        ```yaml
        %%^Metadata:names:v1%%
        - {language: Fenced}
        %%^End%%
        ```
        %%^Metadata:names:v1%%
        - {language: First}
        %%^End%%
        %%^Metadata:names:v1%%
        - {language: [
        %%^End%%
        %%^Metadata:names:v1%%
        - {language: Second}
        %%^End%%
        %%^Lint%%
        Suggested examples:
        %%^Metadata:names:v1%%
        - {language: Report}
        %%^End%%
        %%^Metadata:names:v1%%
        - {language: Another example}
        %%^End%%
        %%^End%%
        """))
    audit = analogues.audit_name_languages(tmp_path, {"families": [], "languages": []})
    assert [record["language"] for record in audit["uncovered"]] == ["First", "Second"]
    assert [record["path"] for record in audit["parseErrors"]] == ["Names.md"]
