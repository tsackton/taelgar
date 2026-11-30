"""Numerical temperature regressions for the local environment prototype."""
from datetime import date
from pathlib import Path
from statistics import mean
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taelgar_environment.model import EnvironmentModel, _daily_temperatures, advance_date


@pytest.fixture(scope="module")
def model():
    return EnvironmentModel()


def terrain(latitude, coast, relief=0):
    return {"land": True, "latitude_deg": latitude, "coast_miles": coast, "river_miles": 30,
            "lake_miles": 500, "relief": relief}


def check_units(pair):
    assert pair["low_c"] < pair["high_c"] and pair["low_f"] < pair["high_f"]
    for part in ("high", "low"):
        assert pair[f"{part}_f"] == pytest.approx(pair[f"{part}_c"] * 1.8 + 32, abs=0.15)


def test_monthly_normals_and_darba_anchor(model):
    point = (4515, 7064)
    coast = terrain(29.6, 4, 0.03)
    january = model.climate(*point, coast, date(1752, 1, 15))
    for month, record in enumerate(january["annual_cycle"], 1):
        site = model.climate(*point, coast, date(1752, month, 15))
        assert record["temperature"] == site["temperature"]
        assert record["warmth"] == site["thermal_band"]
        check_units(record["temperature"])
    # The vault's explicit bound is for a typical coldest-month daytime temperature.
    assert 50 <= min(m["temperature"]["high_f"] for m in january["annual_cycle"]) < 70


def test_seasonal_heat_and_maritime_range(model):
    july = date(1752, 7, 15)
    gulf = model.climate(3754, 5950, terrain(37, 3), july)["temperature"]
    inland = model.climate(4460, 5750, terrain(37, 400), july)["temperature"]
    assert inland["high_c"] > gulf["high_c"]
    assert inland["high_c"] - inland["low_c"] > gulf["high_c"] - gulf["low_c"]
    karawa = model.climate(5607, 6912, terrain(30.6, 600), date(1752, 5, 15))["temperature"]
    assert karawa["high_c"] >= 35
    assert karawa["high_c"] - karawa["low_c"] >= 15


def test_daily_temperature_continuity_and_seed(model):
    start = date(1752, 12, 20)
    args = (4545, 7010, terrain(30, 20))
    days = model.weather(*args, start, 45, 941)
    assert days[9:] == model.weather(*args, advance_date(start, 9), 36, 941)
    changed_seed = model.weather(*args, start, 45, 942)
    assert any(a["temperature"] != b["temperature"] for a, b in zip(days, changed_seed))
    for row in days:
        check_units(row["temperature"])
    highs = [day["temperature"]["high_c"] for day in days]
    # Nearby days tend to share an air mass more often than days a week apart.
    assert mean(abs(a - b) for a, b in zip(highs, highs[1:])) < mean(abs(a - b) for a, b in zip(highs, highs[7:]))


def test_dunmar_may_heat_and_august_shore_cooling(model):
    for point, latitude, miles in [((5209, 6881), 30.85, 406), ((5607, 6912), 30.62, 617)]:
        may = model.climate(*point, terrain(latitude, miles), date(1752, 5, 15))["temperature"]
        assert 99 < may["high_f"] < 105 and 70 < may["low_f"] < 76
        assert 26 < may["high_f"] - may["low_f"] < 32
    august = model.climate(4515, 7064, terrain(29.54, 8), date(1752, 8, 15))["temperature"]
    assert 15 < august["high_f"] - august["low_f"] < 25


def test_chasa_winter_air_reaches_the_valley_and_summer_heat_returns(model):
    valley = (4454, 5766)
    interior = (4620, 5900)
    reading = terrain(39, 420)
    jan = date(1752, 1, 15)
    jul = date(1752, 7, 15)
    winter = model.climate(*valley, reading, jan)["temperature"]
    assert winter["low_c"] > model.climate(*interior, reading, jan)["temperature"]["low_c"]
    assert 2 <= winter["low_c"] <= 6
    assert model.climate(*valley, reading, jul)["temperature"] == model.climate(*interior, reading, jul)["temperature"]


def test_rain_and_fog_narrow_day_night_range():
    # Hold season, site and air mass fixed to isolate the effect of cloud cover.
    site = {"region": "chardon", "coast": 0.8, "lake": 0}
    args = (site, "14", 150_000, 26, 16, 6)
    clear = _daily_temperatures(*args, rain=0.0, typical_rain=0.15, fog=False)
    wet = _daily_temperatures(*args, rain=0.8, typical_rain=0.15, fog=False)
    fog = _daily_temperatures(*args, rain=0.0, typical_rain=0.15, fog=True)
    assert wet["high_c"] < clear["high_c"] and wet["low_c"] > clear["low_c"]
    assert fog["high_c"] < clear["high_c"] and fog["low_c"] > clear["low_c"]
