"""Model-only field trials. These tests use synthetic map readings, without the PSB."""
from datetime import date
from pathlib import Path
import shutil
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taelgar_environment.model import EnvironmentModel, MODEL_DIR, advance_date


# Points inside the two pilot moisture regimes. All measurements below are
# controlled inputs so each comparison can vary one geographic influence.
COAST = (4545, 7010)
BASIN = (5320, 7250)
CHARDON = (3754, 5950)
JULY = date(1752, 7, 15)


def geography(**changes):
    return {
        "land": True, "latitude_deg": 30, "coast_miles": 150,
        "river_miles": 70, "lake_miles": 120, "relief": 0,
        **changes,
    }


@pytest.fixture(scope="module")
def model():
    return EnvironmentModel()


def test_regional_episode_is_shared_and_local_weather_is_reproducible(model):
    coastal = geography(coast_miles=8)
    inland = geography(coast_miles=400)
    whole = model.weather(*COAST, coastal, JULY, 16, 71)
    neighboring = model.weather(*BASIN, inland, JULY, 16, 71)

    assert [row["episode"] for row in whole] == [row["episode"] for row in neighboring]
    assert any(a["precipitation"] != b["precipitation"] for a, b in zip(whole, neighboring))

    # Request the later dates first from a fresh engine, including recent-ground
    # and river state. Reversing the order cannot change either interval.
    fresh = EnvironmentModel()
    later = fresh.weather(*COAST, coastal, advance_date(JULY, 6), 10, 71)
    earlier = fresh.weather(*COAST, coastal, JULY, 6, 71)
    assert earlier + later == whole


def test_dr_calendar_skips_leap_day_and_continues_across_year_end(model):
    start = date(1752, 2, 28)  # Gregorian leap year
    rows = model.weather(*COAST, geography(), start, 3, 5)
    assert [row["date"] for row in rows] == ["1752-02-28", "1752-03-01", "1752-03-02"]
    assert advance_date(date(1752, 3, 1), -1) == start
    with pytest.raises(ValueError):
        model.weather(*COAST, geography(), date(1752, 2, 29), 1, 5)

    end = date(1752, 12, 31)
    together = model.weather(*COAST, geography(), end, 3, 5)
    assert together[1:] == model.weather(*COAST, geography(), date(1753, 1, 1), 2, 5)


@pytest.mark.parametrize("point,is_land", [((100, 100), True), (CHARDON, False)])
def test_queries_decline_unmodeled_land_and_water_inside_the_pilot(model, point, is_land):
    geo = geography(land=is_land)
    for query, extra in ((model.climate, ()), (model.habitat, ()), (model.weather, (1, 7))):
        with pytest.raises(ValueError):
            query(*point, geo, JULY, *extra)


def test_habitat_uses_annual_climate_and_distinguishes_riverbank_and_drawn_cover(model):
    dry = model.habitat(*BASIN, geography(), JULY)
    wet_bank = model.habitat(*BASIN, geography(river_miles=0), JULY)
    in_winter = model.habitat(*BASIN, geography(river_miles=0), date(1752, 1, 15))
    revealed = model.habitat(*BASIN, geography(river_miles=0, forest=1.0), JULY)
    assert {r["predicted_habitat"] for r in (dry, wet_bank, in_winter, revealed)} == {dry["habitat"]}
    assert not dry["patch"] and wet_bank["patch"]
    assert not wet_bank["mapped_cover"] and revealed["mapped_cover"]
    assert revealed["patch"] == wet_bank["patch"]
    assert revealed["habitat"] == wet_bank["habitat"]


@pytest.mark.parametrize(
    "rain,marks,expected,cover",
    [
        (0.0, {"plains": 0.9}, "Arid desert", ["open ground"]),
        (0.0, {"forest": 0.9}, "Arid desert", ["wooded ground"]),
        (0.7, {"plains": 0.9}, "Moist woodland", ["open ground"]),
        (0.7, {"forest": 0.9, "plains": 0.9, "swamp": 0.9}, "Moist woodland",
         ["open ground", "wooded ground", "wetland"]),
    ],
)
def test_cover_qualifies_structure_without_replacing_ecology(rain, marks, expected, cover):
    model = EnvironmentModel()
    # Set uniform annual water supply independently of current geographical tuning.
    model.climates["dunmar"]["background_rain"] = [rain] * 12
    model.climates["dunmar"]["maritime_rain"] = [0] * 12
    blind = model.habitat(*BASIN, geography(), JULY)
    revealed = model.habitat(*BASIN, geography(**marks), JULY)
    assert blind["habitat"] == revealed["habitat"] == revealed["predicted_habitat"] == expected
    assert revealed["mapped_cover"] == cover
    assert not blind["mapped_cover"]
    rule = next(rule for rule in model.habitats["rules"] if rule["name"] == expected)
    # Unqualified density/vegetation descriptions belong only to the blind
    # prediction. On reveal, return the ecological conditions and actual cues.
    assert rule["description"] in blind["summary"] and rule["description"] not in revealed["summary"]
    assert rule["growing_conditions"] in revealed["summary"]
    assert all(label in revealed["summary"] for label in cover)
    assert model.habitat(*BASIN, geography(), JULY) == blind


def test_pilot_climates_produce_their_seasonal_contrasts(model):
    wet = model.climate(*COAST, geography(), JULY)["annual_cycle"]
    dry = model.climate(*BASIN, geography(), JULY)["annual_cycle"]
    assert wet[6]["rain_index"] > dry[6]["rain_index"]
    assert wet[6]["rain_index"] > wet[0]["rain_index"]

    shore = model.climate(*CHARDON, geography(coast_miles=2), JULY)["annual_cycle"]
    interior = model.climate(*CHARDON, geography(coast_miles=400), JULY)["annual_cycle"]
    assert shore[0]["rain_index"] > shore[6]["rain_index"]
    assert shore[6]["warmth_index"] < interior[6]["warmth_index"]
    assert shore[0]["warmth_index"] > interior[0]["warmth_index"]


def test_three_queries_run_from_only_the_authored_model_files(tmp_path, monkeypatch):
    # Run against a small physically isolated model, with no Gazetteer, session,
    # atlas prose, trial pairs, Photoshop cache, or named place lookup.
    runtime_files = set()
    for pattern in ("geography/*.json", "climate/*.yaml", "weather/*.yaml", "habitats/*.yaml"):
        for source in MODEL_DIR.glob(pattern):
            dest = tmp_path / source.relative_to(MODEL_DIR)
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(source, dest)
            runtime_files.add(dest)
    original_open = Path.open

    def model_file_only(path, *args, **kwargs):
        assert path in runtime_files, f"Unexpected model input: {path}"
        return original_open(path, *args, **kwargs)

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Path, "open", model_file_only)
    isolated = EnvironmentModel(tmp_path)
    assert len(isolated.climate(*BASIN, geography(), JULY)["annual_cycle"]) == 12
    assert isolated.habitat(*BASIN, geography(), JULY)["predicted_habitat"]
    assert len(isolated.weather(*BASIN, geography(), JULY, 5, 71)) == 5
