"""Selection filters, state authorization and repeatable samples on synthetic notes."""
import json
from pathlib import Path
import random
import stat
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lint_fixture_vault import write_note
from lint_note_common import VERSION
from select_taelgar_lint_notes import SelectionError, Selector, main


def note(name, version=None):
    state = ""
    if version:
        state = f'lintedAt: "2026-08-19T09:00:00-04:00"\nlintVersion: "{version}"\n'
    return f"---\n{state}tags: [person]\nname: {name}\n---\n# {name}\n\n{name} is a documented person.\n"


def test_ineligible_paths_and_empty_stubs(tmp_path):
    write_note(tmp_path, "People/Eligible.md", note("Eligible"))
    write_note(tmp_path, "People/Heading Only.md", "---\ntags: [person]\n---\n# Heading Only\n")
    for path in ("Worldbuilding/Idea.md", "People/_generated/Generated.md", "People/.hidden/Hidden.md", "AGENTS.md"):
        write_note(tmp_path, path, note("Excluded"))

    result = Selector(tmp_path).select([".", "People"])
    assert result["paths"] == ["People/Eligible.md"]
    summary = result["selectionSummary"]
    assert summary["discovered"] == 6
    assert summary["skippedIneligiblePaths"] == 4
    assert summary["skippedNoReviewableProse"] == 1
    assert summary["eligible"] == 1
    assert summary["ineligiblePathReasons"] == {
        "AGENTS.md": 1, "Worldbuilding": 1, "dot directory": 1, "underscore directory": 1,
    }


def test_alphabetical_cap_applies_after_filtering(tmp_path):
    for name in ("zeta", "Alpha", "beta"):
        write_note(tmp_path, f"People/Chardonians/{name}.md", note(name))
    write_note(tmp_path, "People/Chardonians/Already Linted.md", note("Already Linted", VERSION))
    result = Selector(tmp_path, limit=2).select(["People/Chardonians"])
    assert result["paths"] == ["People/Chardonians/Alpha.md", "People/Chardonians/beta.md"]
    summary = result["selectionSummary"]
    assert summary["matchedState"] == 3
    assert summary["omittedByCap"] == 1
    assert summary["omittedByState"] == 1


@pytest.mark.parametrize("seed", [0, 340, 2**96, None])
def test_random_sample_can_be_replayed_with_its_recorded_seed(tmp_path, seed):
    paths = [f"People/Person {number}.md" for number in range(8)]
    for number, path in enumerate(paths):
        write_note(tmp_path, path, note(f"Person {number}"))
    first = Selector(tmp_path, order="random", limit=3, seed=seed).select(["People"])
    recorded = first["selection"]["seed"]
    assert isinstance(recorded, int)
    if seed is not None:
        assert recorded == seed
    replay = Selector(tmp_path, order="random", limit=3, seed=recorded).select(["People"])
    random.Random(recorded).shuffle(paths)
    assert first["paths"] == replay["paths"] == paths[:3]
    assert first["selectionSummary"]["omittedByCap"] == 5


def test_cli_discovers_only_completed_notes_in_linted_and_stale_collections(tmp_path, capsys):
    write_note(tmp_path, "Meta/Current.md", note("Current", VERSION))
    write_note(tmp_path, "Meta/Stale.md", note("Stale", "2.2"))
    for path in ("Worldbuilding/Linted.md", "Campaigns/_generated/Linted.md", "Campaigns/.chatgpt/Linted.md"):
        write_note(tmp_path, path, note("Excluded", "2.2"))
    for field in ("lintedAt", "lintVersion"):
        text = "".join(line for line in note("Partial", "2.2").splitlines(True) if not line.startswith(field + ":"))
        write_note(tmp_path, f"Meta/Missing-{field}.md", text)
    for state, expected in {
        "unlinted": ["Meta/Missing-lintedAt.md", "Meta/Missing-lintVersion.md"],
        "linted": ["Meta/Current.md", "Meta/Stale.md"],
        "stale": ["Meta/Stale.md"],
    }.items():
        args = ["--root", str(tmp_path), "--state", state, "."]
        if state != "unlinted":
            args.append("--re-lint")
        assert main(args) == 0
        assert json.loads(capsys.readouterr().out)["paths"] == expected


def test_state_filters_require_valid_completion_pairs(tmp_path):
    for name, version in (("Unlinted", None), ("Invalid Pair", "not-a-version"), ("Current", VERSION), ("Stale", "3.3")):
        write_note(tmp_path, f"People/{name}.md", note(name, version))
    assert Selector(tmp_path).select()["paths"] == ["People/Invalid Pair.md", "People/Unlinted.md"]
    for state, names in {
        "linted": ["Current", "Stale"], "current": ["Current"], "stale": ["Stale"],
        "all": ["Current", "Invalid Pair", "Stale", "Unlinted"],
    }.items():
        result = Selector(tmp_path, state=state, re_lint=True).select(["People"])
        assert result["paths"] == [f"People/{name}.md" for name in names]


@pytest.mark.parametrize("state", ["linted", "current", "stale", "all"])
def test_completed_states_require_explicit_relint_authorization(tmp_path, state):
    with pytest.raises(SelectionError, match="requires explicit --re-lint authorization"):
        Selector(tmp_path, state=state)


def test_uncapped_selection(tmp_path):
    paths = [f"People/Chardonians/{name}.md" for name in ("One", "Three", "Two")]
    for path in paths:
        write_note(tmp_path, path, note("Person"))
    result = Selector(tmp_path).select(["People/Chardonians"])
    assert result["paths"] == sorted(paths)
    assert result["selection"]["limit"] is None
    assert result["selectionSummary"]["omittedByCap"] == 0


def test_cli_cap_alias_and_private_output(tmp_path):
    for number in range(3):
        write_note(tmp_path, f"People/Person {number}.md", note(f"Person {number}"))
    output = tmp_path / "selection.json"
    assert main(["--root", str(tmp_path), "--cap", "2", "--output", str(output), "People"]) == 0
    assert len(json.loads(output.read_bytes())["paths"]) == 2
    assert stat.S_IMODE(output.stat().st_mode) == 0o600


def test_cli_relint_defaults_to_all(tmp_path, capsys):
    write_note(tmp_path, "People/Unlinted.md", note("Unlinted"))
    write_note(tmp_path, "People/Current.md", note("Current", VERSION))
    assert main(["--root", str(tmp_path), "--re-lint", "People"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["selection"]["state"] == "all"
    assert result["paths"] == ["People/Current.md", "People/Unlinted.md"]


def test_scope_must_resolve_inside_vault(tmp_path):
    root = tmp_path / "vault"
    root.mkdir()
    outside = write_note(tmp_path, "outside.md", note("Outside"))
    (root / "linked.md").symlink_to(outside)
    for path in ("../outside.md", "linked.md"):
        with pytest.raises(SelectionError, match="outside the vault"):
            Selector(root).select([path])
