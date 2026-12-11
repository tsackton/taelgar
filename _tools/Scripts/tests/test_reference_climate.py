"""Reference edits and geographic boundaries must affect the ordinary query path."""
import shutil
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taelgar_environment import reference_climate as climate
from taelgar_environment.reference_map import diagram_at

MODEL_FIXTURE = Path(__file__).parent / "fixtures/climate"


def test_reference_edits_change_the_rule_for_an_entire_region(tmp_path):
    shutil.copy(MODEL_FIXTURE / climate.CIRCULATION_NOTE, tmp_path)
    path = tmp_path / climate.CIRCULATION_NOTE
    lines = path.read_text().splitlines()
    i = next(i for i, row in enumerate(lines) if row.startswith("| Nevos monsoon |"))
    lines[i] = lines[i].replace("summer_wet", "geography")
    path.write_text("\n".join(lines))
    original, modified = climate.ClimateReference(MODEL_FIXTURE), climate.ClimateReference(tmp_path)
    for x, y in ((4515, 7064), (4950, 7860)):
        a = original.circulation(diagram_at(x, y))
        b = modified.circulation(diagram_at(x, y))
        assert a["system"] == b["system"] == "Nevos monsoon"
        assert a["systems"][a["system"]]["Earth rainfall comparison"] == "summer_wet"
        assert b["systems"][b["system"]]["Earth rainfall comparison"] == "geography"


def test_low_western_foothills_have_winter_rain_independent_of_magic():
    reference = climate.ClimateReference(MODEL_FIXTURE)
    c = reference.circulation(diagram_at(4720, 5653))
    assert c["systems"][c["system"]]["Earth rainfall comparison"] == "winter_wet"
    assert "Enchanted forest moisture" in c["departures"]
    reference.overlays = []
    assert reference.circulation(diagram_at(4720, 5653))["systems"] == c["systems"]


def test_no_regime_is_forced_at_a_boundary_or_beyond_the_drawing():
    reference = climate.ClimateReference(MODEL_FIXTURE)
    # Exercise the uncertainty band on the current drawing as its outlines evolve.
    _, outline = reference.areas[0]
    c = reference.circulation(outline[0])
    assert c["status"] == "transition"
    assert c["system"] == climate.BACKGROUND
    assert len(c["systems"]) > 1
    assert reference.circulation(None)["status"] == "outside circulation diagram"


# Retain the same native sampling points across grid migrations.
@pytest.mark.parametrize(("site", "region"), [
    pytest.param((4069.4988897111725, 4640.5), "Northern western storm coast", id="windward-Tawir"),
    pytest.param((4866.242261192856, 4380.5), "Western mountain rain shadow", id="leeward-Erbalta"),
    pytest.param((5662.985632674539, 6520.5), "Sentinel highlands", id="southern-Sentinel-spur"),
    pytest.param((6321.164939550713, 7300.5), "Sheltered Garamjala plateau", id="between-Kharja-and-Istaros"),
    pytest.param((5281.9344550093865, 7180.5), "Nevos monsoon margin", id="Askandi-basin"),
    pytest.param((9681.343506234334, 8280.5), "Great Desert interior", id="inland-Great-Desert"),
    pytest.param((9369.574360871937, 6940.5), "Southern Green Sea", id="Zingra-coastal-wetland"),
    pytest.param((6598.293068761733, 8820.5), "Humid tropical coast", id="lower-Istaros-mouth"),
])
def test_region_at_established_geographic_controls(site, region):
    result = climate.ClimateReference(MODEL_FIXTURE).circulation(diagram_at(*site))
    assert result["system"] == region


@pytest.mark.parametrize(("site", "excluded"), [
    pytest.param((4970.165309646988, 3600.5), "Sentinel highlands", id="Blackwater-lowlands"),
    pytest.param((9369.574360871937, 6940.5), "Great Desert interior", id="Zingra-wetlands"),
    pytest.param((8919.241150904028, 7200.5), "Great Desert interior", id="undecided-northern-desert-approach"),
    pytest.param((6459.729004156223, 9660.5), "Humid tropical coast", id="open-Sea-of-Storms"),
])
def test_region_stays_clear_of_known_exclusions(site, excluded):
    result = climate.ClimateReference(MODEL_FIXTURE).circulation(diagram_at(*site))
    assert excluded not in result["systems"]


def test_enchanted_moisture_reaches_lakeside_woods_and_spares_open_chasa_valley():
    reference = climate.ClimateReference(MODEL_FIXTURE)
    for site, forest in (((4277.344986619438, 5200.5), True), ((4727.678196587346, 5780.5), True),
                         ((4173.421938165305, 5820.5), False)):
        result = reference.circulation(diagram_at(*site))
        assert ("Enchanted forest moisture" in result["departures"]) == forest


def test_undecided_southern_escarpment_offers_both_exposures():
    result = climate.ClimateReference(MODEL_FIXTURE).circulation(diagram_at(6390.446971853467, 8580.5))
    assert result["status"] == "transition"
    assert {"Sheltered Garamjala plateau", "Humid tropical coast"} <= result["systems"].keys()


def test_water_can_be_described_without_loading_earth_land_data(monkeypatch):
    monkeypatch.setattr(climate, "map_evidence", lambda *args, **kwargs: {
        "status": "ok", "approximate": {"diagram_xy": [1470, 460]}, "direct": {"surface": "sea"}
    })
    def unexpected():
        raise AssertionError("A water query requested the land data")
    monkeypatch.setattr(climate, "ReferenceEarth", unexpected)
    result = climate.ClimateReference(MODEL_FIXTURE).evidence(None, 0, 0)
    assert result["earth_comparison"] is None and result["earth"] is None
    assert "Eastern Isles storm zone" in result["circulation"]["departures"]


def test_map_only_skips_earth_and_requests_cover_only_on_reveal(monkeypatch):
    calls = []
    def observation(*args, cover):
        calls.append(cover)
        return {"status": "ok", "approximate": {"diagram_xy": [500, 750]}, "direct": {"surface": "land"}}
    def failed_load():
        pytest.fail("A map-only query loaded Earth data")
    monkeypatch.setattr(climate, "map_evidence", observation)
    monkeypatch.setattr(climate, "ReferenceEarth", failed_load)
    ref = climate.ClimateReference(MODEL_FIXTURE)
    for cover in (False, True):
        result = ref.evidence(None, 0, 0, include_earth=False, cover=cover)
        assert result["product"] == "taelgar_climate_evidence"
        assert result["earth"] is None and "estimate" not in result
    assert calls == [False, True]


def test_raw_earth_points_use_containing_cell_and_all_twelve_months(tmp_path, monkeypatch):
    # The eastern and western antimeridian coincide. A neighboring ocean cell
    # must stay empty, even with a sampled cell immediately adjacent.
    source = tmp_path / "sources"
    source.mkdir()
    for var in ("elev", "tmax", "tmin", "prec"):
        with ZipFile(source / f"wc2.1_10m_{var}.zip", "w"):
            pass
    def raster(archive, var, month):
        assert Path(archive.filename).name == f"wc2.1_10m_{var}.zip"
        values = {"elev": 25, "tmax": 30, "tmin": 12, "prec": 100}
        return {(540, 0): values[var] + (month or 0), (540, 1): -9999}, -9999
    monkeypatch.setattr(climate, "_raster", raster)
    a, b, sea = climate.earth_points([(0, -180), (0, 180), (-0.1, -179.8)], tmp_path)
    assert a["cell"] == b["cell"] == {"latitude_deg": -0.08333, "longitude_deg": -179.91667,
                                       "resolution_arcmin": 10, "elevation_m": 25}
    assert a["months"] == b["months"]
    assert len(a["months"]) == 12
    assert a["months"][0] == {"month": 1, "high_c": 31, "low_c": 13, "precip_mm": 101}
    assert a["months"][-1] == {"month": 12, "high_c": 42, "low_c": 24, "precip_mm": 112}
    assert sea["status"] == "unavailable" and not sea["months"]
    assert sea["cell"]["longitude_deg"] != a["cell"]["longitude_deg"]


@pytest.mark.parametrize("point", [(91, 0), (5, -180.01), (float("nan"), 0), (0, float("inf"))])
def test_invalid_earth_coordinates_fail_before_loading_data(point):
    with pytest.raises(ValueError, match="Earth coordinates"):
        climate.earth_points([point])
