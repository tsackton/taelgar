"""Deterministic lint, formatting and freshness checks against synthetic vaults."""
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import generate_taelgar_lint_values as catalog
from lint_fixture_vault import make_vault, write_note
import validate_taelgar_note as lint

FIXTURES = Path(__file__).parent / "fixtures"


def rule_ids(report):
    return [item["ruleId"] for item in report["findings"]]


def finding_for(report, rule_id):
    return next((item for item in report["findings"] if item["ruleId"] == rule_id), None)


def git(root, *arguments):
    return subprocess.check_output(["git", *arguments], cwd=root, text=True)


def git_commit(root, message):
    git(root, "-c", "user.name=Taelgar Lint Test", "-c", "user.email=lint-test@example.invalid",
        "commit", "-q", "-m", message)



def test_status_check_name_is_omitted_from_lint_status_summary(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "Meta/Status Summary.md",
        """\
---
tags: [meta, status/check/name, status/check/ai, status/stub]
---
# Status Summary

This note has substantive fixture prose.
"""
    )

    assert report["note"]["statuses"] == ["status/check/ai", "status/stub"]


def test_all_contextual_review_gates_reopen_for_pre_3_4_lints(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "People/Previous Review.md",
        """\
---
lintedAt: "2026-08-20T09:00:00-04:00"
lintVersion: "3.3"
tags: [person]
species: human
knownTo: []
dm_owner: tim
dm_notes: none
POV: modern
---
# Previous Review

A person recorded in the current campaign era.
"""
    )

    assert report["reviewGates"]["names"]["required"]
    assert report["reviewGates"]["pov"]["required"]
    assert report["reviewGates"]["dmNotes"]["required"]


def test_six_note_trial_fixtures_preserve_expected_deterministic_findings(tmp_path):
    fixture = json.loads((FIXTURES / "taelgar_note_lint_trial.json").read_text())
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    for case in fixture["cases"]:
        path = write_note(root, case["path"], case["note"])
        before = path.read_bytes()
        report = validator.validate_path(path)
        assert set(case["expectedRuleIds"]) <= set(rule_ids(report)), case["id"]
        assert before == path.read_bytes()
        assert report["summary"]["errors"] == 0, case["id"]


def test_place_vocabulary_comes_from_moc_and_distinguishes_aliases_from_unknown_values(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    building = validator.validate_text(
        "Gazetteer/Tower.md",
        "---\nheaderVersion: 1\ntags: [place]\nname: Tower\ntypeOf: building\naudience: [all]\n---\n# Tower\n"
    )
    battlefield = validator.validate_text(
        "Gazetteer/Battlefield.md",
        "---\nheaderVersion: 1\ntags: [place]\nname: Battlefield\ntypeOf: battlefield\naudience: [all]\n---\n# Battlefield\n"
    )
    legacy_alias = validator.validate_text(
        "Gazetteer/Tower.md",
        "---\nheaderVersion: 1\ntags: [place]\nname: Tower\ntypeOf: buliding\naudience: [all]\n---\n# Tower\n"
    )
    unknown = validator.validate_text(
        "Gazetteer/Sky Island.md",
        "---\nheaderVersion: 1\ntags: [place]\nname: Sky Island\ntypeOf: sky island\naudience: [all]\n---\n# Sky Island\n"
    )

    assert "classification.place_type_unknown" not in rule_ids(building)
    assert "classification.place_type_unknown" not in rule_ids(battlefield)
    assert "classification.place_type_noncanonical" in rule_ids(legacy_alias)
    assert "classification.place_type_unknown" not in rule_ids(legacy_alias)
    assert "classification.place_type_unknown" in rule_ids(unknown)


def test_dm_owner_vocabulary_comes_from_moc(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    accepted = validator.validate_text(
        "People/Schwartz Subject.md",
        "---\ntags: [person]\nspecies: human\nknownTo: []\ndm_owner: schwartz\ndm_notes: none\n---\n# Schwartz Subject\n"
    )
    unknown = validator.validate_text(
        "People/New Owner.md",
        "---\ntags: [person]\nspecies: human\nknownTo: []\ndm_owner: new-human\ndm_notes: none\n---\n# New Owner\n"
    )

    assert "dm.owner_unknown" not in rule_ids(accepted)
    assert "dm.owner_unknown" in rule_ids(unknown)


def test_generated_lint_value_sidecar_checks_fixture_declarations(tmp_path):
    root = make_vault(tmp_path)
    subprocess.run([sys.executable, catalog.__file__, "--check", "--root", root], check=True)


def test_validator_rejects_a_stale_lint_value_sidecar(tmp_path):
    root = make_vault(tmp_path)
    path = root / "_vault/Note Status.md"
    with path.open("a") as stream:
        stream.write("\nUnrelated prose after generation.\n")
    lint.Validator(root=root, check_links=False)
    path.write_text(re.sub(r"^linterDmOwners::.*$", lambda m: m[0] + ', "new-owner"', path.read_text(), flags=re.M))
    with pytest.raises(catalog.Error, match="taelgar_lint_values.json is stale"):
        lint.Validator(root=root, check_links=False)


def test_validator_reports_a_deleted_governance_source(tmp_path):
    root = make_vault(tmp_path)
    (root / "_vault/Note Status.md").unlink()
    with pytest.raises(catalog.Error, match="Lint value source is missing: _vault/Note Status.md"):
        lint.Validator(root=root, check_links=False)


def test_lint_catalog_accepts_rewritten_fixture_declarations_after_regeneration(tmp_path):
    root = make_vault(tmp_path)
    path = root / "_vault/Note Status.md"
    path.write_text(path.read_text().replace('"fixture-owner"', '"new-owner"'))
    (root / catalog.OUTPUT_PATH).write_text(json.dumps(catalog.build(root)))
    values = lint.LintValueCatalog(root)
    assert "new-owner" in values.values("dmOwners")
    assert "fixture-owner" not in values.values("dmOwners")


def test_validator_has_no_hand_authored_editorial_replacement_dictionary(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "Background/Marked Prose.md",
        "---\ntags: [background]\n---\n# Marked Prose\n\nA climatic victory may accomodate unusual prose.\n"
    )

    assert not hasattr(lint, "EDITORIAL_PATTERNS")
    assert "editorial.common_typo" not in rule_ids(report)


def test_link_and_relationship_resolution_are_scoped_to_the_target_note(tmp_path):
    root = make_vault(tmp_path)
    write_note(root, "Gazetteer/Voltara.md", "---\ntags: [place]\nname: Voltara\ntypeOf: settlement\naudience: [all]\n---\n# Voltara\n")
    write_note(
        root,
        "People/Julius.md",
        "---\ntags: [person]\nname: Julius\nspecies: human\nwhereabouts: Voltara\nknownTo: [grli]\n---\n# Julius\n\nSee [[Voltara]] and [[Missing Manor]].\n"
    )
    index = lint.NoteIndex(root)
    validator = lint.Validator(root=root, check_links=True, index=index)
    report = validator.validate_path("People/Julius.md")

    assert rule_ids(report).count("link.unresolved") == 1
    assert not any(
            finding["ruleId"] == "relationship.unresolved" and finding["details"]["target"] == "Voltara"
            for finding in report["findings"]
    )


def test_same_note_heading_and_block_links_resolve_the_source_path(tmp_path):
    root = make_vault(tmp_path)
    path = "Meta/Index.md"
    write_note(root, "Other/Index.md", "# Index\n\nA different index.\n")
    write_note(root, path, """\
---
tags: [meta]
---
# Index

This index organizes reference notes.
See [[#Review]], [[#Review|review list]], [[#^details]], and [[Missing#Review]].

## Review

Review the reference notes. ^details
""")
    index = lint.NoteIndex(root)
    validator = lint.Validator(root=root, check_links=True, index=index)
    report = validator.validate_path(path)

    for target in ["#Review", "#Review|review list", "#^details"]:
        assert index.resolve_wikilink(target, path) == [path]
        assert not index.resolve_wikilink(target)

    assert not index.resolve_identity("#Review", path)
    unresolved = [item for item in report["findings"] if item["ruleId"] == "link.unresolved"]
    assert len(unresolved) == 1
    assert "[[Missing#Review]]" in unresolved[0]["message"]
    assert "link.ambiguous" not in rule_ids(report)


def test_escaped_table_aliases_resolve_without_changing_authored_links(tmp_path):
    root = make_vault(tmp_path)
    path = "Meta/Index.md"
    target = "Creatures/Species/Humans.md"
    write_note(root, target, "---\ntags: [species]\naliases: [Humankind]\n---\n# Humans\n\nHumans live here.\n")
    write_note(root, "assets/human.png", "image fixture")
    text = "---\ntags: [meta]\n---\n# Index\n\nThis table lists playable species.\n\n| Subject | Reference |\n| --- | --- |\n| Humans | [[Humans\\|Human]] |\n| Path | [[Creatures\\Species\\Humans\\|Human]] |\n| Heading | [[Humans#Culture\\|Culture]] |\n| Local | [[#Review\\|Review]] |\n| Picture | [[assets/human.png\\|Portrait]] |\n| Missing | [[Missing\\|Missing subject]] |\n"
    write_note(root, path, text)
    index = lint.NoteIndex(root)
    report = lint.Validator(root=root, index=index).validate_path(path)

    assert index.resolve(r'Humans\|Human', path) == [target]
    assert index.resolve_identity(r'Humankind\|Human', path) == [target]
    unresolved = [item for item in report["findings"] if item["ruleId"] == "link.unresolved"]
    assert len(unresolved) == 1
    assert r'[[Missing\|Missing subject]]' in unresolved[0]["message"]
    assert "link.ambiguous" not in rule_ids(report)
    assert (root / path).read_text() == text


def test_image_wikilinks_resolve_assets_without_becoming_note_identities(tmp_path):
    root = make_vault(tmp_path)
    write_note(root, "assets/portraits/keeper.png", "image fixture")
    write_note(root, ".backups/keeper.png", "hidden duplicate")
    path = "People/Keeper.md"
    text = "---\ntags: [person]\nspecies: human\nknownTo: []\nimage: \"[[keeper.png]]\"\n---\n# Keeper\n\nKeeper guards the gate.\n"
    write_note(root, path, text)
    index = lint.NoteIndex(root)
    validator = lint.Validator(root=root, index=index)

    for target in ["keeper.png", "assets/portraits/keeper.png", "../assets/portraits/keeper.png", "portraits/keeper.png|Portrait"]:
        report = validator.validate_text(path, text.replace("[[keeper.png]]", f"[[{target}]]"))
        assert "link.unresolved" not in rule_ids(report), target
        assert "link.ambiguous" not in rule_ids(report), target

    assert not index.resolve("keeper.png", path)
    assert not index.resolve_identity("keeper.png", path)
    assert (root / path).read_text() == text


def test_image_wikilinks_report_missing_and_ambiguous_targets(tmp_path):
    root = make_vault(tmp_path)
    write_note(root, "assets/one/keeper.png", "first image")
    write_note(root, "assets/two/keeper.png", "second image")
    path = "People/Keeper.md"
    text = "---\ntags: [person]\nspecies: human\nknownTo: []\nimage: \"[[keeper.png]]\"\n---\n# Keeper\n\nKeeper guards the gate.\n"
    validator = lint.Validator(root=root)

    report = validator.validate_text(path, text)
    finding = finding_for(report, "link.ambiguous")
    assert finding is not None
    assert finding["details"]["candidates"] == ["assets/one/keeper.png", "assets/two/keeper.png"]
    for target in ["missing.png", "old/path/keeper.png"]:
        report = validator.validate_text(path, text.replace("[[keeper.png]]", f"[[{target}]]"))
        assert "link.unresolved" in rule_ids(report), target

    report = validator.validate_text(path, text.replace("[[keeper.png]]", "[[assets/one/keeper.png]]"))
    assert "link.unresolved" not in rule_ids(report)
    assert "link.ambiguous" not in rule_ids(report)


def test_pdf_wikilinks_resolve_attachments_without_becoming_note_identities(tmp_path):
    root = make_vault(tmp_path)
    write_note(root, "_dm_notes/Old Hall/notes.pdf", "notes fixture")
    write_note(root, ".backups/notes.pdf", "hidden duplicate")
    write_note(root, "_dm_notes/Old Hall/map.pdf", "old map")
    write_note(root, "_dm_notes/New Hall/map.pdf", "new map")
    path = "Gazetteer/Hall.md"
    text = "---\ntags: [place]\ntypeOf: building\n---\n# Hall\n\nA ruined hall.\n\n%%^Campaign:none%%\n[[notes.pdf]]\n%%^End%%\n"
    index = lint.NoteIndex(root)
    validator = lint.Validator(root=root, index=index)

    for target in ["notes.pdf", "notes.pdf#page=2|Notes", "_dm_notes/Old Hall/map.pdf", "../_dm_notes/New Hall/map.pdf"]:
        report = validator.validate_text(path, text.replace("notes.pdf", target))
        assert "link.unresolved" not in rule_ids(report), target
        assert "link.ambiguous" not in rule_ids(report), target

    assert not index.resolve_identity("notes.pdf", path)
    missing = validator.validate_text(path, text.replace("notes.pdf", "missing.pdf"))
    assert "link.unresolved" in rule_ids(missing)
    ambiguous = validator.validate_text(path, text.replace("notes.pdf", "map.pdf"))
    assert finding_for(ambiguous, "link.ambiguous")["details"]["candidates"] == [
        "_dm_notes/New Hall/map.pdf", "_dm_notes/Old Hall/map.pdf"
    ]


def test_wikilinks_resolve_filenames_not_frontmatter_aliases(tmp_path):
    root = make_vault(tmp_path)
    write_note(root, "Gazetteer/Drankor.md", "---\ntags: [place]\nname: City of Drankor\ntypeOf: settlement\n---\n# Drankor\n")
    write_note(
        root,
        "History/Drankorian Empire.md",
        "---\ntags: [place]\nname: Drankorian Empire\naliases: [Drankor, Old Drankor]\ntypeOf: realm\n---\n# Drankorian Empire\n"
    )
    write_note(
        root,
        "People/Apollyon.md",
        "---\ntags: [person]\nspecies: human\nknownTo: []\naffiliations: [{org: Old Drankor}]\nwhereabouts: traveling east to Tokra\n---\n# Apollyon\n\nImprisoned in [[Drankor]], not [[Old Drankor]].\n"
    )
    validator = lint.Validator(root=root, check_links=True)
    report = validator.validate_path("People/Apollyon.md")

    assert "link.ambiguous" not in rule_ids(report)
    assert rule_ids(report).count("link.unresolved") == 1
    assert not any(
            finding["ruleId"] == "relationship.unresolved" and finding["details"]["target"] == "Old Drankor"
            for finding in report["findings"]
    )
    assert not any(
            finding["ruleId"].startswith("relationship.") and finding["details"]["target"] == "traveling east to Tokra"
            for finding in report["findings"]
    )


def test_dot_directory_notes_do_not_create_link_or_relationship_ambiguity(tmp_path):
    root = make_vault(tmp_path)
    canonical_path = "Gazetteer/Old Chardon Canal.md"
    write_note(
        root,
        canonical_path,
        "---\ntags: [place]\nname: Old Chardon Canal\ntypeOf: waterway\n---\n# Old Chardon Canal\n"
    )
    write_note(
        root,
        ".backups/snapshot/Old Chardon Canal.md",
        "---\ntags: [place]\nname: Old Chardon Canal\ntypeOf: waterway\n---\n# Old Chardon Canal\n"
    )
    write_note(
        root,
        "People/Canal Keeper.md",
        "---\ntags: [person]\nspecies: human\nknownTo: []\nwhereabouts: Old Chardon Canal\n---\n# Canal Keeper\n\nSee [[Old Chardon Canal]].\n"
    )

    index = lint.NoteIndex(root)
    report = lint.Validator(root=root, check_links=True, index=index).validate_path("People/Canal Keeper.md")

    assert index.resolve("Old Chardon Canal", "People/Canal Keeper.md") == [canonical_path]
    assert index.resolve_identity("Old Chardon Canal", "People/Canal Keeper.md") == [canonical_path]
    assert "link.ambiguous" not in rule_ids(report)
    assert "relationship.ambiguous" not in rule_ids(report)


def test_invalid_utf8_in_markdown_is_reported_without_aborting_the_index(tmp_path):
    root = make_vault(tmp_path)
    path = (root / "People" / "Broken Encoding.md")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"---\ntags: [person]\nspecies: human\nknownTo: []\naudience: [all]\n---\n# Broken \xFF\n\nThis record contains a complete sentence despite its damaged title.\n")

    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_path(path)

    assert "file.invalid_utf8" in rule_ids(report)
    assert report["summary"]["errors"] == 1

    damaged = path.read_bytes().replace(b"tags: [person]", b"tags:\n  - person")
    path.write_bytes(damaged)
    assert lint.CLI(["--root", str(root), "--no-links", "--fix-frontmatter", str(path)]).run() == 1
    assert path.read_bytes() == damaged


@pytest.mark.parametrize("zone", ["Z", "+00:00", "-04:00"])
def test_formatter_preserves_unquoted_timestamp_zone(zone):
    timestamp = "2026-08-20T09:00:00" + zone
    note = lint.ParsedNote("Meta/Time.md", f"---\nlintedAt: {timestamp}\ntags: [meta]\n---\n")
    assert f'lintedAt: "{timestamp}"' in lint.FrontmatterFormatter(note).format_text()


def test_target_eligibility_rejects_only_objectively_blank_or_generated_bodies(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    prefix = "---\ntags: [meta]\n---\n"
    ineligible_bodies = {
        "frontmatter only": "",
        "heading only": "# Heading Only\n",
        "setext heading only": "Heading Only\n============\n",
        "image only": "![[map.png]]\n",
        "markdown image only": "![Map of the route](map.png)\n",
        "lint output only": """\
# Generated Only

%%^povNotes:v1%%
Temporal coverage: this generated sentence does not make the note lintable.
%%^End%%

%%^Lint%%
- [ ] **Suggestion — test.generated:** This generated report also does not count.
%%^End%%
"""
    }

    for label, body in ineligible_bodies.items():
        report = validator.validate_text(f"Meta/{label}.md", f"{prefix}{body}")

        assert "lint.target_no_reviewable_prose" in rule_ids(report), label
        assert report["targetEligibility"]["status"] == "ineligible", label

    complete_comment = validator.validate_text(
        "Creatures/Goblins.md",
        f"{prefix}# Goblins\n\n%% Goblins often live under hobgoblin rule. %%\n"
    )
    fragment_comment = validator.validate_text(
        "Creatures/Dragonet.md",
        f"{prefix}# Dragonet\n\n%% dragonet on circular island %%\n"
    )
    title_dependent_definition = validator.validate_text(
        "Gazetteer/Northern Peak.md",
        f"{prefix}# Northern Peak\n\nA large, prominent peak in the northern mountains.\n"
    )

    assert "lint.target_no_reviewable_prose" not in rule_ids(complete_comment)
    assert complete_comment["targetEligibility"]["status"] == "agent_confirmation_required"
    assert "lint.target_no_reviewable_prose" not in rule_ids(fragment_comment)
    assert fragment_comment["targetEligibility"]["status"] == "agent_confirmation_required"
    assert "lint.target_no_reviewable_prose" not in rule_ids(title_dependent_definition)
    assert title_dependent_definition["targetEligibility"]["status"] == "agent_confirmation_required"


def test_fix_frontmatter_leaves_an_objectively_ineligible_note_unchanged(tmp_path):
    root = make_vault(tmp_path)
    path = "Meta/Heading Only.md"
    original = "---\ntags:\n  - meta\nheaderVersion: 1\n---\n# Heading Only\n"
    write_note(root, path, original)
    result = subprocess.run(
        [sys.executable, lint.__file__, "--root", root, "--format", "json", "--no-links", "--fix-frontmatter", path],
        capture_output=True, text=True,
    )
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)[0]
    assert original == (root / path).read_text()
    assert "lint.target_no_reviewable_prose" in rule_ids(report)
    assert not report["fixes"]


def test_unknown_structured_content_marker_is_an_error(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "Campaigns/Great Library Campaign/Typo.md",
        "---\ntags: [meta]\ncampaign: Great Library Campaign\n---\n%%^Campagin:GL%%\nHidden text\n%%^End%%\n"
    )

    assert "syntax.unknown_content_marker" in rule_ids(report)
    assert report["summary"]["errors"] == 1


def test_date_blocks_use_the_fixed_dr_calendar_and_documented_before_suffix(tmp_path):
    from taelgar.calendar import date_block_cutoff

    validator = lint.Validator(root=make_vault(tmp_path), check_links=False)
    cases = Path(__file__).parent / "fixtures/date-blocks.json"
    for case in json.loads(cases.read_text(encoding="utf-8")):
        for suffix in ("", "b", "a"):
            value = case["value"] + suffix
            report = validator.validate_text(
                "Meta/Dated Account.md",
                f"---\ntags: [meta]\n---\n# Dated Account\n\n%%^Date:{value}%%\nA substantive dated account.\n%%^End%%\n"
            )
            valid = "cutoff" in case and suffix != "a"
            assert ("syntax.invalid_date_block" not in rule_ids(report)) == valid, value
            if valid:
                assert date_block_cutoff(value).isoformat() == case["cutoff"]
    # The renderer tolerates legacy widths. Lint still requires the documented spelling.
    for value in ("1", "1721-1", "1721-01-2", "1721B"):
        with pytest.raises(ValueError):
            date_block_cutoff(value)


def test_campaign_identity_applies_to_documents_not_entities_in_campaign_directories(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)

    entity = validator.validate_text(
        "Campaigns/Great Library Campaign/Treasure/Hammer.md",
        "---\ntags: [object]\ntypeOf: weapon\nknownTo: [grli]\n---\n# Hammer\n"
    )
    assert "campaign.document_missing" not in rule_ids(entity)
    assert "campaign.directory_missing" not in rule_ids(entity)
    assert "campaign.session_missing" not in rule_ids(entity)

    source = validator.validate_text(
        "Campaigns/Great Library Campaign/Handouts/Letter.md",
        "---\ntags: [source]\naudience: [all]\n---\n# Letter\n"
    )
    assert "campaign.document_missing" in rule_ids(source)
    assert "classification.descriptive_tag_missing" not in rule_ids(source)

    session = validator.validate_text(
        "Campaigns/Great Library Campaign/Session Notes/Session 2.md",
        "---\ntags: [session-note]\n---\n# Session 2\n"
    )
    assert "campaign.session_missing" in rule_ids(session)

    misplaced = validator.validate_text(
        "Campaigns/Great Library Campaign/Treasure/Hammer.md",
        "---\ntags: [object]\ntypeOf: weapon\ncampaign: grli\n---\n# Hammer\n"
    )
    assert "campaign.unexpected_entity_field" in rule_ids(misplaced)
    assert "campaign.audience_unclassified" not in rule_ids(misplaced)


def test_known_to_is_required_for_people_and_objects_but_audience_is_not_universal(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)

    person = validator.validate_text(
        "People/Julius.md",
        "---\ntags: [person]\nspecies: human\ncampaignInfo: [{campaign: grli, date: 1748}]\n---\n# Julius\n"
    )
    object = validator.validate_text(
        "Campaigns/Great Library Campaign/Treasure/Hammer.md",
        "---\ntags: [object]\ntypeOf: weapon\ncampaignInfo: [{campaign: grli, date: 1748}]\n---\n# Hammer\n"
    )

    assert "campaign.missing_known_to" in rule_ids(person)
    assert "campaign.missing_known_to" in rule_ids(object)
    assert "campaign.known_to_missing" in rule_ids(person)
    assert "campaign.known_to_missing" in rule_ids(object)
    assert "campaign.audience_unclassified" not in rule_ids(person)
    assert "campaign.audience_unclassified" not in rule_ids(object)


def test_pronunciation_requires_an_actual_value_and_uses_absence_for_contextual_exemptions(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    missing = validator.validate_text(
        "People/Julius.md",
        "---\ntags: [person]\nspecies: human\n---\n# Julius\n"
    )
    present = validator.validate_text(
        "People/Julius.md",
        "---\ntags: [person]\nspecies: human\npronunciation: JOO-lee-us\n---\n# Julius\n"
    )
    source = validator.validate_text(
        "Campaigns/Great Library Campaign/Handouts/Letter.md",
        "---\ntags: [source]\ncampaign: grli\n---\n# Letter\n"
    )
    placeholder = validator.validate_text(
        "People/Thomas Hawke.md",
        "---\ntags: [person]\nspecies: human\nknownTo: []\n---\n# Thomas Hawke\n\n%%^Metadata:names:v1%%\n- {name: Thomas Hawke, language: Common, pronunciation: obvious}\n%%^End%%\n"
    )

    assert "pronunciation.missing_or_exception" in rule_ids(missing)
    assert "pronunciation.missing_or_exception" not in rule_ids(present)
    assert "pronunciation.missing_or_exception" not in rule_ids(source)
    assert "pronunciation.missing_or_exception" not in rule_ids(placeholder)
    assert "metadata.names_pronunciation_placeholder" in rule_ids(placeholder)


def test_name_block_applicability_is_not_inferred_from_meta_or_background_tags(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    block = "%%^Metadata:names:v1%%\n- {name: Example, language: Common}\n%%^End%%\n"
    meta = validator.validate_text("Meta/Example.md", f"---\ntags: [meta]\n---\n# Example\n\n{block}")
    background = validator.validate_text("Background/Example.md", f"---\ntags: [background]\n---\n# Example\n\n{block}")
    religion = validator.validate_text("Religion/Example.md", f"---\ntags: [background, religion/example]\n---\n# Example\n\n{block}")

    assert "metadata.names_forbidden_for_meta" not in rule_ids(meta)
    assert "metadata.names_unnecessary_for_background" not in rule_ids(background)
    assert "metadata.names_unnecessary_for_background" not in rule_ids(religion)


def test_name_review_gate_skips_contextual_findings_after_threshold(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    current = validator.validate_text(
        "People/Reviewed Person.md",
        f"""\
---
lintedAt: "2026-08-20T09:00:00-04:00"
lintVersion: "{lint.NAME_REVIEW_VERSION}"
tags: [person]
species: human
---
# Reviewed Person
"""
    )
    stale = validator.validate_text(
        "People/Stale Person.md",
        """\
---
lintedAt: "2026-08-20T09:00:00-04:00"
lintVersion: "2.10"
tags: [person]
species: human
---
# Stale Person
"""
    )

    assert "identity.implicit_name" not in rule_ids(current)
    assert "pronunciation.missing_or_exception" not in rule_ids(current)
    assert "identity.implicit_name" in rule_ids(stale)
    assert "pronunciation.missing_or_exception" in rule_ids(stale)
    assert not current["reviewGates"]["names"]["required"]
    assert stale["reviewGates"]["names"]["required"]


def test_unresolved_name_entries_remain_deterministic_open_work_without_recalculation(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "People/Reviewed Names.md",
        f"""\
---
lintedAt: "2026-08-20T09:00:00-04:00"
lintVersion: "{lint.NAME_REVIEW_VERSION}"
tags: [person]
species: human
name: Reviewed Names
---
# Reviewed Names

%%^Metadata:names:v1%%
- {{name: Reviewed Names, language: Common, pronunciation: ree-VYOOD, status: proposed, notes: Spelling-based proposal}}
- {{name: Older Name, language: Common, status: disputed}}
- {{name: Hidden Name, language: unknown, status: unresolved}}
%%^End%%
"""
    )

    assert rule_ids(report).count("metadata.names_unresolved_status") == 3
    assert "pronunciation.missing_or_exception" not in rule_ids(report)


def test_name_block_pronunciation_requires_notes_only_when_frontmatter_does_not_match(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    matching = validator.validate_text(
        "People/Matching.md",
        "---\ntags: [person]\nspecies: human\npronunciation: MATCH-ing\n---\n# Matching\n\n%%^Metadata:names:v1%%\n- {name: Matching, language: Common, pronunciation: MATCH-ing, status: documented}\n%%^End%%\n"
    )
    unexplained = validator.validate_text(
        "People/Unexplained.md",
        "---\ntags: [person]\nspecies: human\n---\n# Unexplained\n\n%%^Metadata:names:v1%%\n- {name: Unexplained, language: Common, pronunciation: un-PLAYND, status: documented}\n%%^End%%\n"
    )
    explained = validator.validate_text(
        "People/Explained.md",
        "---\ntags: [person]\nspecies: human\n---\n# Explained\n\n%%^Metadata:names:v1%%\n- {name: Explained, language: Common, pronunciation: ex-PLAYND, status: documented, notes: Recorded in [[Pronunciation Source]]}\n%%^End%%\n"
    )

    assert "metadata.names_pronunciation_notes_missing" not in rule_ids(matching)
    assert "metadata.names_pronunciation_notes_missing" in rule_ids(unexplained)
    assert "metadata.names_pronunciation_notes_missing" not in rule_ids(explained)


def test_trial_metadata_and_lint_blocks_are_recognized_and_validated(tmp_path):
    root = make_vault(tmp_path)
    index = lint.NoteIndex(root)
    validator = lint.Validator(root=root, check_links=True, index=index)
    report = validator.validate_text(
        "Gazetteer/River.md",
        f"""\
---
lintedAt: "2026-08-19T00:00:00-04:00"
lintVersion: "{lint.VERSION}"
tags: [place]
typeOf: waterway
pronunciation: RIH-ver
POV: 1750
---
# River

%%^povNotes:v1%%
Temporal coverage: modern; the geographic prose has no narrower campaign-relative limitation.
%%^End%%

%%^Metadata:names:v1%%
- {{name: River, language: Common, pronunciation: RIH-ver}}
%%^End%%

%%^Metadata:map:v1%%
locations:
  - {{role: source, feature: , map: world, locator: "01.01.A01"}}
  - {{role: outlet, feature: , map: world, locator: "01.01.B02"}}
%%^End%%

%%^Lint%%
- [ ] **Suggestion — trial.open:** Review this trial finding.
Trial report quotes a fixed typo: climatic victory.
It may also mention a deliberately unresolved report-only link: [[Missing Review Source]].
Copy candidate: %% (POV:: 1748) %%
%%^End%%
"""
    )

    assert "syntax.unknown_content_marker" not in rule_ids(report)
    assert not any(name.startswith(("metadata.invalid_",)) for name in rule_ids(report))
    assert "lint.state_incomplete" not in rule_ids(report)
    assert "identity.implicit_name" not in rule_ids(report)
    assert "editorial.common_typo" not in rule_ids(report)
    assert "link.unresolved" not in rule_ids(report)
    assert "privacy.shared_comment" not in rule_ids(report)
    assert "temporal.inline_pov" not in rule_ids(report)
    assert "metadata.position" not in rule_ids(report)
    assert "metadata.pov_notes_empty" not in rule_ids(report)


def test_clean_lint_has_no_report_or_status(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "Campaigns/Great Library Campaign/Session Notes/Session 1.md",
        f"""\
---
lintedAt: "2026-08-19T09:00:00-04:00"
lintVersion: "{lint.VERSION}"
tags: [session-note]
campaign: Great Library
POV: 1748
---
# Session 1

The party crossed the river during this session.
"""
    )

    assert "lint.report_without_status" not in rule_ids(report)
    assert "lint.status_without_report" not in rule_ids(report)
    assert "lint.report_without_open_findings" not in rule_ids(report)
    assert "metadata.pov_notes_not_applicable" not in rule_ids(report)


def test_lint_report_and_status_require_each_other_and_open_work(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report_without_status = validator.validate_text(
        "Meta.md",
        "---\ntags: [meta]\n---\n# Meta\n\n%%^Lint%%\n- [ ] **Suggestion — test.open:** Review.\n%%^End%%\n"
    )
    status_without_report = validator.validate_text(
        "Meta.md",
        "---\ntags: [meta, status/check/lint]\n---\n# Meta\n"
    )
    closed_report = validator.validate_text(
        "Meta.md",
        "---\ntags: [meta, status/check/lint]\n---\n# Meta\n\n%%^Lint%%\n- [x] **Suggestion — test.closed:** Reviewed.\n%%^End%%\n"
    )

    assert "lint.report_without_status" in rule_ids(report_without_status)
    assert "lint.status_without_report" in rule_ids(status_without_report)
    assert "lint.report_without_open_findings" in rule_ids(closed_report)


def test_lint_state_fields_must_be_written_together(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "People/Julius.md",
        "---\ntags: [person]\nspecies: human\npronunciation: JOO-lee-us\nlintedAt: invalid\n---\n# Julius\n"
    )

    assert "lint.state_incomplete" in rule_ids(report)


def test_stale_lint_version_is_reported_against_the_current_version(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "Meta.md",
        """\
---
lintedAt: "2026-08-19T09:00:00-04:00"
lintVersion: "2.2"
tags: [meta]
name: Meta
POV: timeless
---
# Meta

%%^povNotes:v1%%
Temporal coverage: this note describes the current vault workflow.
%%^End%%
"""
    )

    assert "lint.version_outdated" in rule_ids(report)
    assert report["validatorVersion"] == lint.VERSION


def test_completed_lints_require_scalar_frontmatter_pov_and_pov_notes(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    missing = validator.validate_text(
        "Meta.md",
        f"""\
---
lintedAt: "2026-08-19T09:00:00-04:00"
lintVersion: "{lint.VERSION}"
tags: [meta]
---
# Meta

%%^povNotes:v1%%
Temporal coverage: this note is not tied to in-world chronology.
%%^End%%
"""
    )
    malformed = validator.validate_text(
        "Meta.md",
        "---\ntags: [meta]\nPOV: []\n---\n# Meta\n"
    )
    legacy = validator.validate_text(
        "Meta.md",
        """\
---
tags: [meta]
POV: timeless
---
# Meta

%%^Metadata:article:v1%%
mode: meta
pov: current operational reference
povNotes: This note is not tied to in-world chronology.
%%^End%%
"""
    )

    assert "metadata.pov_missing" in rule_ids(missing)
    assert "metadata.pov_shape" in rule_ids(malformed)
    assert "metadata.legacy_article_block" in rule_ids(legacy)
    assert "metadata.pov_notes_empty" not in rule_ids(legacy)


def test_pov_review_gate_and_campaign_record_pov_notes_profile(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    current_session = validator.validate_text(
        "Campaigns/Test Campaign/Session Notes/Session 1.md",
        f"""\
---
lintedAt: "2026-08-20T09:00:00-04:00"
lintVersion: "{lint.POV_REVIEW_VERSION}"
tags: [session-note]
POV: 1748
---
# Session 1

The party crossed the river during this session.
"""
    )
    session_with_notes = validator.validate_text(
        "Campaigns/Test Campaign/Session Notes/Session 2.md",
        f"""\
---
lintedAt: "2026-08-20T09:00:00-04:00"
lintVersion: "{lint.POV_REVIEW_VERSION}"
tags: [session-note]
POV: 1748
---
# Session 2

The party returned during this session.

%%^povNotes:v1%%
Temporal coverage: the DR 1748 session chronology.
%%^End%%
"""
    )
    campaign_meta = validator.validate_text(
        "Campaigns/Test Campaign/Home.md",
        f"---\nlintedAt: \"2026-08-20T09:00:00-04:00\"\nlintVersion: \"{lint.POV_REVIEW_VERSION}\"\ntags: [meta]\nPOV: 1740s\n---\n# Home\n\nThis page summarizes the campaign.\n"
    )
    campaign_source = validator.validate_text(
        "Campaigns/Test Campaign/Letter.md",
        f"---\nlintedAt: \"2026-08-20T09:00:00-04:00\"\nlintVersion: \"{lint.POV_REVIEW_VERSION}\"\ntags: [source]\nPOV: 1748\n---\n# Letter\n\nThe letter records a warning.\n"
    )
    campaign_legacy = validator.validate_text(
        "Campaigns/Test Campaign/Legacy Letter.md",
        "---\ntags: [source]\nPOV: 1748\n---\n# Legacy Letter\n\nThe letter records a warning.\n\n%%^Metadata:article:v1%%\nmode: source\npovNotes: The letter was received in DR 1748.\n%%^End%%\n"
    )
    current_missing_pov = validator.validate_text(
        "Campaigns/Test Campaign/Missing POV.md",
        f"---\nlintedAt: \"2026-08-20T09:00:00-04:00\"\nlintVersion: \"{lint.POV_REVIEW_VERSION}\"\ntags: [meta]\n---\n# Missing POV\n\nThis page summarizes the campaign.\n"
    )
    campaign_entity = validator.validate_text(
        "Campaigns/Test Campaign/Place.md",
        f"---\nlintedAt: \"2026-08-20T09:00:00-04:00\"\nlintVersion: \"{lint.POV_REVIEW_VERSION}\"\ntags: [place]\ntypeOf: settlement\nPOV: 1748\n---\n# Place\n\nThis settlement appears in the campaign.\n"
    )
    noncampaign_source = validator.validate_text(
        "Primary Sources/Letter.md",
        f"---\nlintedAt: \"2026-08-20T09:00:00-04:00\"\nlintVersion: \"{lint.POV_REVIEW_VERSION}\"\ntags: [source]\nPOV: 1748\n---\n# Letter\n\nThe letter records a warning.\n"
    )
    current_with_notes = validator.validate_text(
        "People/Current POV.md",
        f"---\nlintedAt: \"2026-08-20T09:00:00-04:00\"\nlintVersion: \"{lint.POV_REVIEW_VERSION}\"\ntags: [person]\nspecies: human\nPOV: 1748\n---\n# Current POV\n\nThis person is recorded in the campaign era.\n\n%%^povNotes:v1%%\nTemporal coverage: the DR 1748 campaign era.\n%%^End%%\n"
    )
    stale = validator.validate_text(
        "People/Stale POV.md",
        "---\nlintedAt: \"2026-08-20T09:00:00-04:00\"\nlintVersion: \"3.1\"\ntags: [person]\nspecies: human\nPOV: 1748\n---\n# Stale POV\n\nThis person is recorded in the campaign era.\n"
    )

    assert not current_session["reviewGates"]["pov"]["required"]
    assert not current_session["reviewGates"]["pov"]["povNotesApplicable"]
    assert "metadata.pov_notes_missing" not in rule_ids(current_session)
    assert session_with_notes["reviewGates"]["pov"]["required"]
    assert "metadata.pov_notes_not_applicable" in rule_ids(session_with_notes)
    for report in [campaign_meta, campaign_source]:
        assert not report["reviewGates"]["pov"]["required"]
        assert not report["reviewGates"]["pov"]["povNotesApplicable"]
        assert "metadata.pov_notes_missing" not in rule_ids(report)

    legacy_finding = finding_for(campaign_legacy, "metadata.legacy_article_block")
    assert legacy_finding is not None
    assert legacy_finding.get("details", {}).get("candidate") is None
    assert "do not use povNotes" in legacy_finding["message"]
    assert not current_missing_pov["reviewGates"]["pov"]["required"]
    assert "metadata.pov_missing" in rule_ids(current_missing_pov)
    for report in [campaign_entity, noncampaign_source]:
        assert not report["reviewGates"]["pov"]["required"]
        assert report["reviewGates"]["pov"]["povNotesApplicable"]
        assert "metadata.pov_notes_missing" not in rule_ids(report)

    assert current_with_notes["reviewGates"]["pov"]["required"]
    assert stale["reviewGates"]["pov"]["required"]
    assert "metadata.pov_notes_missing" in rule_ids(stale)
    assert stale["reviewGates"]["pov"]["minimumVersion"] == lint.POV_REVIEW_VERSION


def test_pov_notes_blocks_require_v1_nonempty_plain_text_and_are_unique(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    valid = validator.validate_text(
        "Meta/Valid.md",
        "---\ntags: [meta]\n---\n# Valid\n\n%%^povNotes:v1%%\nTemporal coverage: modern; plain text needs no YAML quoting.\n%%^End%%\n"
    )
    unversioned = validator.validate_text(
        "Meta/Unversioned.md",
        "---\ntags: [meta]\n---\n# Unversioned\n\n%%^povNotes%%\nTemporal coverage: modern.\n%%^End%%\n"
    )
    empty = validator.validate_text(
        "Meta/Empty.md",
        "---\ntags: [meta]\n---\n# Empty\n\n%%^povNotes:v1%%\n%%^End%%\n"
    )
    duplicate = validator.validate_text(
        "Meta/Duplicate.md",
        "---\ntags: [meta]\n---\n# Duplicate\n\n%%^povNotes:v1%%\nTemporal coverage: modern.\n%%^End%%\n\n%%^povNotes:v1%%\nTemporal coverage: modern.\n%%^End%%\n"
    )
    stale_missing = validator.validate_text(
        "Meta/Missing.md",
        "---\nlintedAt: \"2026-08-20T09:00:00-04:00\"\nlintVersion: \"3.1\"\ntags: [meta]\nPOV: modern\n---\n# Missing\n"
    )

    assert "syntax.unknown_content_marker" not in rule_ids(valid)
    assert "metadata.invalid_pov_notes_version" not in rule_ids(valid)
    assert "metadata.pov_notes_empty" not in rule_ids(valid)
    assert "metadata.invalid_pov_notes_version" in rule_ids(unversioned)
    assert "metadata.pov_notes_empty" in rule_ids(empty)
    assert "metadata.duplicate_pov_notes_block" in rule_ids(duplicate)
    assert "metadata.pov_notes_missing" in rule_ids(stale_missing)


def test_completed_lints_accept_undated_pov_when_temporal_support_is_absent(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "Background/Undated Example.md",
        f"""\
---
lintedAt: "2026-08-20T09:00:00-04:00"
lintVersion: "{lint.VERSION}"
tags: [background]
POV: undated
---
# Undated Example

The available material does not establish when this account should be read.

%%^povNotes:v1%%
Temporal coverage: undated; the available evidence does not support a modern, decade, or year reading position.
%%^End%%
"""
    )

    assert "metadata.pov_missing" not in rule_ids(report)
    assert "metadata.pov_shape" not in rule_ids(report)
    assert report["validatorVersion"] == lint.VERSION


def test_current_name_review_still_validates_malformed_existing_blocks(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "People/Julius.md",
        f"---\nlintedAt: \"2026-08-20T09:00:00-04:00\"\nlintVersion: \"{lint.NAME_REVIEW_VERSION}\"\ntags: [person]\nspecies: human\nknownTo: []\n---\n# Julius\n\n%%^Metadata:names:v1%%\n- not-a-mapping\n%%^End%%\n"
    )

    assert "identity.implicit_name" not in rule_ids(report)
    assert "metadata.names_shape" in rule_ids(report)


def test_frontmatter_formatter_applies_full_order_and_collection_shapes():
    note = lint.ParsedNote(
        "People/Test.md",
        """\
---
dm_notes: none
POV: 1740s
aliases:
  - First
  - Second
timelineDescriptor: Test timeline
subTypeOf: secondary
whereabouts:
  - type: home
    location: Voltara
tags:
  - person
  - status/check/lint
displayDefaults:
  endStatus: absent
lintVersion: 2.1
headerVersion: 2023.11.25
lintedAt: 2026-08-19T09:00:00-04:00
customField: keep-me
name: Test
species: human
knownTo:
  - GL
---
# Test
"""
    )

    formatted = lint.FrontmatterFormatter(note).format_text()
    expected_fields = ["lintedAt", "lintVersion", "displayDefaults", "tags", "subTypeOf", "species", "timelineDescriptor", "headerVersion", "customField", "name", "aliases", "whereabouts", "knownTo", "dm_notes", "POV"]
    reparsed = lint.ParsedNote("People/Test.md", formatted)

    assert reparsed.field_order == expected_fields
    assert "tags: [person, status/check/lint]" in formatted
    assert "aliases: [First, Second]" in formatted
    assert "displayDefaults: {endStatus: absent}" in formatted
    assert "whereabouts:\n  - {type: home, location: Voltara}" in formatted
    assert 'lintedAt: "2026-08-19T09:00:00-04:00"' in formatted
    assert 'lintVersion: "2.1"' in formatted
    assert lint.FrontmatterFormatter(reparsed).format_text() == formatted


def test_frontmatter_formatter_refuses_comments_it_cannot_preserve_safely():
    note = lint.ParsedNote(
        "People/Test.md",
        "---\ntags: [person] # explain this\nspecies: human\nknownTo: []\n---\n# Test\n"
    )

    with pytest.raises(lint.FrontmatterFormatter.UnsafeFrontmatter):
        lint.FrontmatterFormatter(note).format_text()


def test_map_blocks_are_required_for_waterways_roads_and_settlements(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)

    for type in ["waterway", "road", "settlement"]:
        report = validator.validate_text(
            "Gazetteer/Test.md",
            f"---\ntags: [place]\ntypeOf: {type}\n---\n# Test\n"
        )
        assert "metadata.map_missing" in rule_ids(report)

    optional = validator.validate_text(
        "Gazetteer/Test.md",
        "---\ntags: [place]\ntypeOf: forest\n---\n# Test\n"
    )
    assert "metadata.map_missing" not in rule_ids(optional)


def test_missing_map_findings_supply_profile_specific_skeletons(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    expected = {
        "waterway": "%%^Metadata:map:v2%%\nlocations:\n  - map: world\n    endpoints:\n      - {role: source}\n      - {role: outlet}\n%%^End%%",
        "road": "%%^Metadata:map:v2%%\nlocations:\n  - map: world\n    endpoints:\n      - {}\n      - {}\n%%^End%%",
        "settlement": "%%^Metadata:map:v2%%\nlocations:\n  - map: world\n%%^End%%"
    }

    for type, candidate in expected.items():
        report = validator.validate_text(
            "Gazetteer/Test.md",
            f"---\ntags: [place]\ntypeOf: {type}\n---\n# Test\n"
        )
        finding = finding_for(report, "metadata.map_missing")

        assert finding is not None
        assert finding["details"]["candidate"] == candidate
        assert "status: missing" not in candidate


def test_v2_map_skeletons_allow_positions_to_be_omitted(tmp_path):
    validator = lint.Validator(root=make_vault(tmp_path), check_links=False)
    for type in ["waterway", "road", "settlement"]:
        block = lint.map_block_template(type)
        report = validator.validate_text(
            "Gazetteer/Test.md",
            f"---\ntags: [place]\ntypeOf: {type}\n---\n# Test\n\n{block}\n"
        )
        assert not any(name.startswith(("metadata.map_", "metadata.invalid_map_",)) for name in rule_ids(report))


def test_shared_map_locator_contract(tmp_path):
    cases = json.loads((FIXTURES / "map-locator-records.json").read_text())
    validator = lint.Validator(root=make_vault(tmp_path), check_links=False)
    for case in cases:
        if case["lint"] == "skip":
            continue
        text = case["source"]
        if not text.startswith("---"):
            text = "---\ntags: [place]\ntypeOf: region\n---\n" + text
        report = validator.validate_text("Gazetteer/Test.md", text)
        errors = [name for name in rule_ids(report) if name == "syntax.unknown_metadata_block"
                  or name.startswith(("metadata.map_", "metadata.invalid_map_", "metadata.duplicate_map_"))]
        assert (case["lint"] == "valid") == (not errors), (case["name"], errors)


def test_completed_typed_map_entries_clear_the_missing_location_finding(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    blocks = {
        "waterway": "%%^Metadata:map:v1%%\nlocations:\n  - {role: source, feature: , map: world, locator: \"13.07.15\"}\n  - {role: outlet, feature: Gulf of Chardon, map: world, locator: \"13.07.20\"}\n%%^End%%",
        "road": "%%^Metadata:map:v1%%\nlocations:\n  - {feature: Chardon, map: world, locator: \"13.07.15\"}\n  - {feature: Tollen, map: world, locator: \"13.07.20\"}\n%%^End%%",
        "settlement": "%%^Metadata:map:v1%%\nlocations:\n  - {map: world, locator: \"13.07.15\"}\n%%^End%%"
    }

    for type, block in blocks.items():
        report = validator.validate_text(
            "Gazetteer/Test.md",
            f"---\ntags: [place]\ntypeOf: {type}\n---\n# Test\n\n{block}\n"
        )

        assert "metadata.map_location_missing" not in rule_ids(report)


def test_legacy_empty_map_placeholder_proposes_the_typed_replacement(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "Gazetteer/Test.md",
        "---\ntags: [place]\ntypeOf: settlement\n---\n# Test\n\n%%^Metadata:map:v1%%\nstatus: missing\nlocations: []\n%%^End%%\n"
    )
    finding = finding_for(report, "metadata.map_location_missing")

    assert finding is not None
    assert finding["details"]["candidate"] == lint.map_block_template("settlement")


def test_world_square_locator_requires_world_map(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "Gazetteer/Test Road.md",
        "---\ntags: [place]\ntypeOf: road\n---\n%%^Metadata:map:v1%%\nlocations:\n  - {feature: Chardon, map: regional, locator: 13.07.15}\n  - {feature: Tollen, map: world, locator: 13.07.20}\n%%^End%%\n# Test Road\n"
    )

    assert "metadata.map_world_grid_mismatch" in rule_ids(report)


def test_world_locators_accept_only_square_address_strings_and_preserve_unknown_positions(tmp_path):
    validator = lint.Validator(root=make_vault(tmp_path), check_links=False)
    def check(value):
        report = validator.validate_text(
            "Gazetteer/Test.md",
            f"---\ntags: [place]\ntypeOf: settlement\n---\n# Test\n\n%%^Metadata:map:v1%%\nlocations:\n  - {{map: world, locator: {value}}}\n%%^End%%\n"
        )
        return rule_ids(report)

    for value in ["001.001", "360.360/33", "01.01.00/03", "36.36.99"]:
        assert "metadata.map_world_locator" not in check(json.dumps(value))

    for value in ["000.001", "360.361", "00.01.00", "37.36.99", "01.01.00/40", "15.14", "13.07.F16"]:
        assert "metadata.map_world_locator" in check(json.dumps(value))

    assert "metadata.map_world_locator" in check("101.123")
    assert "metadata.map_world_locator" not in check("")
    assert "metadata.map_location_missing" in check("")


def test_map_profile_shapes_and_required_map_field_are_validated(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)

    road = validator.validate_text(
        "Gazetteer/Test Road.md",
        "---\ntags: [place]\ntypeOf: road\n---\n%%^Metadata:map:v1%%\nlocations:\n  - {feature: Chardon, map: world, locator: 13.07.15}\n%%^End%%\n# Test Road\n"
    )
    assert "metadata.map_profile_shape" in rule_ids(road)

    waterway = validator.validate_text(
        "Gazetteer/Test River.md",
        "---\ntags: [place]\ntypeOf: waterway\n---\n%%^Metadata:map:v1%%\nlocations:\n  - {role: source, feature: , map: world, locator: 13.07.15}\n  - {role: source, feature: , map: world, locator: 13.07.20}\n%%^End%%\n# Test River\n"
    )
    assert "metadata.map_profile_shape" in rule_ids(waterway)

    settlement = validator.validate_text(
        "Gazetteer/Test Settlement.md",
        "---\ntags: [place]\ntypeOf: settlement\n---\n%%^Metadata:map:v1%%\nlocations:\n  - {locator: 13.07.15}\n%%^End%%\n# Test Settlement\n"
    )
    assert "metadata.map_required_field" in rule_ids(settlement)


def test_private_comment_forms_remain_semantically_distinct(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)

    secret = validator.validate_text(
        "People/Hidden.md",
        "---\ntags: [person]\nspecies: human\naudience: [all]\n---\n# Hidden\n\n%%SECRET\nLocal secret.\n%%\n"
    )
    assert "privacy.secret_block" in rule_ids(secret)
    assert "privacy.shared_comment" not in rule_ids(secret)
    assert not any("legacy" in name for name in rule_ids(secret))

    shared = validator.validate_text(
        "People/Shared.md",
        "---\ntags: [person]\nspecies: human\naudience: [all]\n---\n# Shared\n\n%% Shared DM context. %%\n"
    )
    assert "privacy.shared_comment" in rule_ids(shared)
    assert "dm.metadata_missing" not in rule_ids(shared)

    structured = validator.validate_text(
        "People/Structured.md",
        "---\ntags: [person]\nspecies: human\naudience: [all]\n---\n# Structured\n\n%%^Campaign:none%%\nShared structured DM context.\n%%^End%%\n"
    )
    assert "privacy.shared_comment" not in rule_ids(structured)
    assert "privacy.secret_block" not in rule_ids(structured)

    legacy_case = validator.validate_text(
        "People/Legacy Case.md",
        "---\ntags: [person]\nspecies: human\naudience: [all]\n---\n# Legacy Case\n\n%%^Campaign:None%%\nShared structured DM context.\n%%^End%%\n"
    )
    assert "syntax.noncanonical_campaign_block" in rule_ids(legacy_case)
    assert "syntax.unknown_campaign_block" not in rule_ids(legacy_case)

    alias_code = validator.validate_text(
        "People/Campaign Alias.md",
        "---\ntags: [person]\nspecies: human\naudience: [all]\n---\n# Campaign Alias\n\n%%^Campaign:GRLI%%\nCampaign material.\n%%^End%%\n"
    )
    assert "syntax.noncanonical_campaign_block" in rule_ids(alias_code)
    assert "syntax.unknown_campaign_block" not in rule_ids(alias_code)


def test_git_freshness_nominates_sources_without_deciding_materiality(tmp_path):
    root = make_vault(tmp_path)
    write_note(
        root,
        "People/Julius.md",
        "---\ntags: [person]\nname: Julius Prime\nspecies: human\nknownTo: [grli]\n---\n# Julius\n"
    )
    session_path = "Campaigns/Great Library Campaign/Session Notes/Session 1.md"
    write_note(
        root,
        session_path,
        "---\ntags: [session-note]\ncampaign: grli\n---\n# Session 1\n\n[[Julius]] greets the party.\n"
    )
    git(root, "init", "-q")
    git(root, "add", ".")
    git_commit(root, "baseline")
    baseline = git(root, "rev-parse", "HEAD").strip()

    with (root / session_path).open("a") as file:
            file.write("\nThe city changes while he is away.\n")
    write_note(
        root,
        "_dm_notes/Current Plans.md",
        "---\ntags: [meta]\naudience: [none]\n---\n# Current Plans\n\n[[Julius]] has an unresolved fate.\n"
    )
    write_note(
        root,
        "Gazetteer/Recent Regional Synthesis.md",
        "---\ntags: [place]\ntypeOf: region\naudience: [all]\n---\n# Recent Regional Synthesis\n\nJulius Prime is relevant here.\n"
    )
    hidden_source_path = ".backups/Research/Julius Notes.md"
    write_note(
        root,
        hidden_source_path,
        "---\ntags: [meta]\naudience: [none]\n---\n# Julius Notes\n\n[[Julius]] once crossed this region.\n"
    )
    binary_path = (root / "_dm_notes" / "map.png")
    binary_path.write_bytes(b"\x89PNG\x00[[Julius]]\xFF")
    git(root, "add", ".")
    git_commit(root, "new external invention")

    index = lint.NoteIndex(root)
    validator = lint.Validator(root=root, check_links=True, index=index)
    report = validator.validate_path("People/Julius.md")
    freshness = lint.FreshnessScanner(
        root=root,
        index=index,
        baseline_ref=baseline
    ).scan(report)

    by_path = {c["path"]: c for c in freshness["candidates"]}
    assert by_path[session_path]["mentionChanged"] == False
    assert by_path["_dm_notes/Current Plans.md"]["mentionChanged"] == True
    assert by_path["Gazetteer/Recent Regional Synthesis.md"]["sourceKind"] == "vault-note"
    assert by_path["Gazetteer/Recent Regional Synthesis.md"]["mentionChanged"] == True
    assert by_path[hidden_source_path]["sourceKind"] == "vault-note"
    assert by_path[hidden_source_path]["mentionChanged"] == True
    assert "_dm_notes/map.png" not in by_path
    assert not any(name.startswith("freshness.") for name in rule_ids(report))


def test_campaign_registry_resolves_fixture_names_codes_and_aliases(tmp_path):
    root = make_vault(tmp_path)
    registry = lint.CampaignRegistry(root)
    assert len(registry.campaigns) == 1
    assert registry.resolve("grli") == "grli"
    assert registry.resolve("Great Library Campaign") == "grli"
    assert registry.canonical_name("grli") == "Great Library Campaign"
    assert registry.resolve("GL") is None

    path = root / "_tools/Config/campaign-registry.json"
    path.write_text(json.dumps({"test": "Campaigns/_Index/Test.md"}))
    write_note(root, "Campaigns/_Index/Test.md", "---\nname: Test Voyage\n---\n")
    rewritten = lint.CampaignRegistry(root)
    assert rewritten.resolve("test") == "test"
    assert rewritten.canonical_name("TEST") == "Test Voyage"
    assert rewritten.resolve("GL") is None
    path.unlink()
    with pytest.raises(ValueError, match="Campaign registry not found"):
        lint.CampaignRegistry(root)


def test_campaign_fields_use_the_campaign_id(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    canonical = validator.validate_text(
        "Campaigns/Great Library Campaign/Session Notes/Session 1.md",
        "---\ntags: [session-note]\ncampaign: grli\n---\n# Session 1\n"
    )
    aliases = validator.validate_text(
        "Campaigns/Great Library Campaign/Session Notes/Session 1.md",
        "---\ntags: [session-note]\ncampaign: Great Library Campaign\n---\n# Session 1\n"
    )
    known = validator.validate_text(
        "People/Julius.md",
        "---\ntags: [person]\nspecies: human\nknownTo: [GRLI]\n---\n# Julius\n"
    )

    assert "campaign.noncanonical_code" not in rule_ids(canonical)
    assert "campaign.noncanonical_code" in rule_ids(aliases)
    assert "campaign.noncanonical_code" in rule_ids(known)


def test_persistent_blocks_are_at_note_end_and_legacy_article_blocks_get_a_copy_ready_migration(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    block = "%%^povNotes:v1%%\nTemporal coverage: modern; the geography has no narrower established limitation.\n%%^End%%"
    misplaced = validator.validate_text(
        "Gazetteer/Test.md",
        f"---\ntags: [place]\ntypeOf: forest\n---\n{block}\n\n# Test\n\nBody.\n"
    )
    placed = validator.validate_text(
        "Gazetteer/Test.md",
        f"---\ntags: [place]\ntypeOf: forest\n---\n# Test\n\nBody.\n\n{block}\n"
    )
    legacy = validator.validate_text(
        "Gazetteer/Test.md",
        "---\ntags: [place]\ntypeOf: forest\n---\n# Test\n\nBody.\n\n%%^Metadata:article:v1%%\nmode: geographic reference\npovNotes: \"Temporal coverage: modern; the geography has no narrower established limitation.\"\n%%^End%%\n"
    )

    assert "metadata.position" in rule_ids(misplaced)
    assert "metadata.position" not in rule_ids(placed)
    finding = finding_for(legacy, "metadata.legacy_article_block")
    assert finding is not None
    assert finding["details"]["candidate"] == block


def test_comments_belong_below_title_and_header_callout(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    above = validator.validate_text(
        "Gazetteer/Test.md",
        "---\ntags: [place]\ntypeOf: forest\n---\n%% editorial comment %%\n# Test\n> [!info] Header\n\nBody.\n"
    )
    below = validator.validate_text(
        "Gazetteer/Test.md",
        "---\ntags: [place]\ntypeOf: forest\n---\n# Test\n> [!info] Header\n\n%% editorial comment %%\n\nBody.\n"
    )

    assert "comment.before_header" in rule_ids(above)
    assert "comment.before_header" not in rule_ids(below)


def test_inline_campaign_block_in_header_callout_is_not_a_meta_comment(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "People/Test.md",
        "---\ntags: [person]\nspecies: human\n---\n# Test\n> [!info] Header\n>> %%^Campaign:dufr%% Met by the party. %%^End%%\n\nBody.\n"
    )

    assert "comment.before_header" not in rule_ids(report)


def test_markdown_code_examples_are_not_parsed_as_live_blocks_or_links(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=True)
    report = validator.validate_text(
        "_vault/Examples.md",
        """\
---
tags: [meta]
---
# Examples

Inline example: `%%^Campaign:dufr%%` and `[[Missing Inline Example]]`.

```yaml
%%^Metadata:names:v1%%
- {name: Example, language: unknown, source: "[[Missing Fenced Example]]"}
%%^End%%
```
"""
    )

    assert not any(name.startswith(("syntax.",)) for name in rule_ids(report))
    assert not any(name.startswith(("metadata.",)) for name in rule_ids(report))
    assert "link.unresolved" not in rule_ids(report)


def test_duplicate_and_invalid_names_report_the_authored_block_lines(tmp_path):
    validator = lint.Validator(root=make_vault(tmp_path), check_links=False)
    text = """\
---
tags: [person]
---
# Names

An inline example: `%%^Metadata:names:v1%% - {name: Inline} %%^End%%`.
```yaml
%%^Metadata:names:v1%%
- {name: Example}
%%^End%%
```

%%^Metadata:names:v1%%
- {name: [
%%^End%%

%%^Metadata:names:v1%%
- {name: Second, language: Common}
%%^End%%
"""
    findings = validator.validate_text("People/Names.md", text)["findings"]
    assert [f["line"] for f in findings if f["ruleId"] == "metadata.invalid_names_yaml"] == [13]
    assert [f["line"] for f in findings if f["ruleId"] == "metadata.duplicate_names_block"] == [17]


def test_dm_notes_review_uses_four_state_table_without_secret_block_influence(tmp_path):
    root = make_vault(tmp_path)
    write_note(
        root,
        "Groups/Aatmaji Dynasty.md",
        "---\ntags: [group]\nname: Aatmaji Dynasty\ndm_owner: tim\ndm_notes: none\n---\n# Aatmaji Dynasty\n"
    )
    write_note(root, "_DM_/Dunmar Notes.md", "# Dunmar Notes\n\n[[Aatmaji Dynasty]] has a private ruler list.\n")
    write_note(
        root,
        "Groups/Positive Dynasty.md",
        "---\ntags: [group]\nname: Positive Dynasty\ndm_owner: tim\ndm_notes: color\n---\n# Positive Dynasty\n"
    )
    write_note(root, "_DM_/Positive Notes.md", "# Positive Notes\n\n[[Positive Dynasty]] has private color.\n")
    write_note(
        root,
        "People/Secret Subject.md",
        "---\ntags: [person]\nspecies: human\nknownTo: []\ndm_owner: none\ndm_notes: none\n---\n# Secret Subject\n\n%%SECRET\n[[_DM_/Secret Detail]]\n%%\n"
    )
    write_note(root, "_DM_/Secret Detail.md", "# Secret Detail\n\n[[Secret Subject]] has hidden material.\n")
    write_note(
        root,
        "People/No Private File.md",
        "---\ntags: [person]\nspecies: human\nknownTo: []\ndm_owner: tim\ndm_notes: important\n---\n# No Private File\n"
    )
    write_note(
        root,
        "People/No Private Needed.md",
        "---\ntags: [person]\nspecies: human\nknownTo: []\ndm_owner: tim\ndm_notes: none\n---\n# No Private Needed\n"
    )
    index = lint.NoteIndex(root)
    validator = lint.Validator(root=root, check_links=True, index=index)
    review = validator.validate_path("Groups/Aatmaji Dynasty.md")
    supported = validator.validate_path("Groups/Positive Dynasty.md")
    secret = validator.validate_path("People/Secret Subject.md")
    unsupported = validator.validate_path("People/No Private File.md")
    clean_none = validator.validate_path("People/No Private Needed.md")
    finding = finding_for(review, "dm.notes_private_evidence_review")

    assert finding is not None
    assert finding["severity"] == "info"
    assert [s["path"] for s in finding["details"]["sources"]] == ["_DM_/Dunmar Notes.md"]
    assert "dm.notes_private_evidence_found" in rule_ids(supported)
    assert "dm.notes_no_local_evidence" not in rule_ids(supported)
    assert "dm.notes_private_evidence_review" in rule_ids(secret)
    assert "dm.notes_no_local_evidence" in rule_ids(unsupported)
    assert not any(name.startswith(("dm.notes_",)) for name in rule_ids(clean_none))

    review["fixes"] = []
    markdown = lint.CLI([]).markdown([review])
    assert "[[_DM_/Dunmar Notes]]" in markdown
    assert "`_DM_/Dunmar Notes.md`" not in markdown


def test_dm_notes_review_uses_linted_at_until_matching_private_source_is_modified(tmp_path):
    root = make_vault(tmp_path)
    linted_at = "2026-08-20T09:00:00-04:00"
    note_path = "Groups/Validated Dynasty.md"
    write_note(
        root,
        note_path,
        f"""\
---
lintedAt: "{linted_at}"
lintVersion: "{lint.DM_NOTES_REVIEW_VERSION}"
tags: [group]
name: Validated Dynasty
dm_owner: tim
dm_notes: none
POV: undated
---
# Validated Dynasty

%%^povNotes:v1%%
Temporal coverage: undated; the available evidence does not support a modern, decade, or year reading position.
%%^End%%
"""
    )
    dm_path = (root / "_DM_" / "Validated Notes.md")
    write_note(root, "_DM_/Validated Notes.md", "# Validated Notes\n\n[[Validated Dynasty]] has private material.\n")
    old_time = datetime.fromisoformat("2026-08-20T08:00:00-04:00")
    os.utime(dm_path, (old_time.timestamp(), old_time.timestamp()))

    old_validator = lint.Validator(root=root, check_links=True)
    old_report = old_validator.validate_path(note_path)

    assert "dm.notes_private_evidence_review" not in rule_ids(old_report)
    assert not old_report["reviewGates"]["dmNotes"]["required"]

    new_time = datetime.fromisoformat("2026-08-20T10:00:00-04:00")
    os.utime(dm_path, (new_time.timestamp(), new_time.timestamp()))
    new_validator = lint.Validator(root=root, check_links=True)
    new_report = new_validator.validate_path(note_path)
    finding = finding_for(new_report, "dm.notes_private_evidence_review")

    assert finding is not None
    assert new_report["reviewGates"]["dmNotes"]["required"]
    assert finding["details"]["sources"][0]["path"] == "_DM_/Validated Notes.md"
    assert datetime.fromisoformat(finding["details"]["sources"][0]["modifiedAt"]) > datetime.fromisoformat(linted_at)


def test_dm_notes_review_can_be_forced_for_an_explicit_targeted_repair(tmp_path):
    root = make_vault(tmp_path)
    linted_at = "2026-08-20T09:00:00-04:00"
    note_path = "Groups/Forced Review.md"
    write_note(
        root,
        note_path,
        f"""\
---
lintedAt: "{linted_at}"
lintVersion: "{lint.DM_NOTES_REVIEW_VERSION}"
tags: [group]
name: Forced Review
dm_owner: tim
dm_notes: none
POV: undated
---
# Forced Review

This dynasty is documented in the test vault.

%%^povNotes:v1%%
Temporal coverage: undated; the available evidence does not support a modern, decade, or year reading position.
%%^End%%
"""
    )
    dm_path = (root / "_DM_" / "Forced Review Notes.md")
    write_note(root, "_DM_/Forced Review Notes.md", "# Notes\n\n[[Forced Review]] has private material.\n")
    old_time = datetime.fromisoformat("2026-08-20T08:00:00-04:00")
    os.utime(dm_path, (old_time.timestamp(), old_time.timestamp()))

    ordinary = lint.Validator(root=root, check_links=True).validate_path(note_path)
    forced = lint.Validator(
        root=root,
        check_links=True,
        force_dm_notes_review=True
    ).validate_path(note_path)

    assert not ordinary["reviewGates"]["dmNotes"]["required"]
    assert "dm.notes_private_evidence_review" not in rule_ids(ordinary)
    assert forced["reviewGates"]["dmNotes"]["required"]
    assert "dm.notes_private_evidence_review" in rule_ids(forced)
    assert finding_for(forced, "dm.notes_private_evidence_review")["details"]["sources"][0]["path"] == "_DM_/Forced Review Notes.md"


def test_dm_notes_review_rechecks_versions_below_threshold_and_always_validates_vocabulary(tmp_path):
    root = make_vault(tmp_path)
    note_path = "Groups/Legacy Dynasty.md"
    write_note(
        root,
        note_path,
        """\
---
lintedAt: "2026-08-20T09:00:00-04:00"
lintVersion: "2.7"
tags: [group]
name: Legacy Dynasty
dm_owner: tim
dm_notes: none
---
# Legacy Dynasty
"""
    )
    dm_path = (root / "_DM_" / "Legacy Notes.md")
    write_note(root, "_DM_/Legacy Notes.md", "# Legacy Notes\n\n[[Legacy Dynasty]] has private material.\n")
    old_time = datetime.fromisoformat("2026-08-20T08:00:00-04:00")
    os.utime(dm_path, (old_time.timestamp(), old_time.timestamp()))
    write_note(
        root,
        "Groups/Validated Positive.md",
        f"""\
---
lintedAt: "2026-08-20T09:00:00-04:00"
lintVersion: "{lint.VERSION}"
tags: [group]
name: Validated Positive
dm_owner: tim
dm_notes: important
---
# Validated Positive
"""
    )
    unrelated_path = (root / "_DM_" / "Unrelated New Notes.md")
    write_note(root, "_DM_/Unrelated New Notes.md", "# Unrelated New Notes\n\nNothing matches the validated subject.\n")
    new_time = datetime.fromisoformat("2026-08-20T10:00:00-04:00")
    os.utime(unrelated_path, (new_time.timestamp(), new_time.timestamp()))
    write_note(
        root,
        "Groups/Invalid Attestation.md",
        f"""\
---
lintedAt: "2026-08-20T09:00:00-04:00"
lintVersion: "{lint.DM_NOTES_REVIEW_VERSION}"
tags: [group]
name: Invalid Attestation
dm_owner: tim
dm_notes: tim
---
# Invalid Attestation
"""
    )
    validator = lint.Validator(root=root, check_links=True)

    assert "dm.notes_private_evidence_review" in rule_ids(validator.validate_path(note_path))
    assert "dm.notes_no_local_evidence" not in rule_ids(validator.validate_path("Groups/Validated Positive.md"))
    assert "dm.notes_unknown" in rule_ids(validator.validate_path("Groups/Invalid Attestation.md"))


def test_supported_frontmatter_fields_do_not_emit_retired_deprecation_rules(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    report = validator.validate_text(
        "Groups/Dynasty.md",
        """\
---
tags: [group]
typeOf: family
subTypeOf: dynasty
subTypeOfAlias: ruling dynasty
subspecies: highborn
speciesAlias: dynast
deity: Laka
timelineDescriptor: The Dynasty
pcOwner: Hero
rarity: rare
activeYear: 1740
leaderOf: Realm
reignStart: 1700
aNoDate: undated
aPast: past
aPastWithStart: past with start
aCurrent: current
---
# Dynasty
"""
    )

    assert "classification.deprecated_subtype" not in rule_ids(report)
    assert "frontmatter.deprecated_field" not in rule_ids(report)


def test_session_story_and_primary_source_authority_are_explicit_in_reports(tmp_path):
    root = make_vault(tmp_path)
    validator = lint.Validator(root=root, check_links=False)
    session = validator.validate_text(
        "Campaigns/Great Library Campaign/Session Notes/Session 1.md",
        "---\ntags: [session-note]\ncampaign: grli\n---\n# Session 1\n"
    )
    source = validator.validate_text(
        "Primary Sources/Letter.md",
        "---\ntags: [source]\n---\n# Letter\n"
    )
    story = validator.validate_text(
        "Campaigns/Great Library Campaign/Stories/Story.md",
        "---\ntags: [story]\ncampaign: grli\nPOV: 1750\n---\n# Story\n\nAn authorial account of a scene.\n"
    )

    assert session["note"]["authority"] == "session-source"
    assert story["note"]["authority"] == "campaign-story"
    assert source["note"]["authority"] == "primary-source"
    assert story["note"]["profile"] == "story"
    assert story["reviewGates"]["pov"]["povNotesApplicable"] == False
