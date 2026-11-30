"""Reference edits and geographic boundaries must affect the ordinary query path."""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taelgar_environment import reference_climate as climate
from taelgar_environment.reference_map import diagram_at


def test_reference_edits_change_the_rule_for_an_entire_region(tmp_path):
    for path in climate.REFERENCE.iterdir():
        if path.is_file():
            shutil.copy(path, tmp_path)
    path = tmp_path / "Seasonal circulation.md"
    lines = path.read_text().splitlines()
    i = next(i for i, row in enumerate(lines) if row.startswith("| Nevos monsoon |"))
    lines[i] = lines[i].replace("summer_wet", "geography")
    path.write_text("\n".join(lines))
    original, modified = climate.ClimateReference(), climate.ClimateReference(tmp_path)
    for x, y in ((4515, 7064), (4950, 7860)):
        a = original.circulation(diagram_at(x, y))
        b = modified.circulation(diagram_at(x, y))
        assert a["system"] == b["system"] == "Nevos monsoon"
        assert a["systems"][a["system"]]["Earth rainfall comparison"] == "summer_wet"
        assert b["systems"][b["system"]]["Earth rainfall comparison"] == "geography"


def test_low_western_foothills_have_winter_rain_independent_of_magic():
    reference = climate.ClimateReference()
    c = reference.circulation(diagram_at(4720, 5653))
    assert c["systems"][c["system"]]["Earth rainfall comparison"] == "winter_wet"
    assert "Enchanted forest moisture" in c["departures"]
    reference.overlays = []
    assert reference.circulation(diagram_at(4720, 5653))["systems"] == c["systems"]


def test_no_regime_is_forced_at_a_boundary_or_beyond_the_drawing():
    reference = climate.ClimateReference()
    c = reference.circulation((465, 474))
    assert c["status"] == "transition"
    assert c["system"] == climate.BACKGROUND
    assert len(c["systems"]) > 1
    assert reference.circulation(None)["status"] == "outside circulation diagram"


def test_water_can_be_described_without_loading_earth_land_data(monkeypatch):
    monkeypatch.setattr(climate, "map_evidence", lambda *args: {
        "status": "ok", "approximate": {"diagram_xy": [1470, 460]}, "direct": {"surface": "sea"}
    })
    def unexpected():
        raise AssertionError("A water query requested the land data")
    monkeypatch.setattr(climate, "ReferenceEarth", unexpected)
    r = climate.ClimateReference().predict(None, 0, 0)
    assert r["estimate"] is None and r["earth"] is None
    assert "Eastern Isles storm zone" in r["circulation"]["departures"]
