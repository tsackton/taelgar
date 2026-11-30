"""Optional Earth checks share the ordinary climate, habitat, weather, and map entry points."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import environment
from taelgar_environment import cartography, temperature_check
from taelgar_environment.model import EnvironmentModel


class PilotAtlas:
    def site(self, x, y, vegetation=False):
        geo = dict(x=x, y=y, land=True, latitude_deg=29.54, coast_miles=8,
                   lake_miles=200, river_miles=40, relief=0.05)
        if vegetation:
            geo["forest"] = 0.7
        return geo


def query(monkeypatch, command, *options):
    # These tests exercise optional temperature checks at two positions inside the pilot.
    sites = {"Darba": (4515, 7064), "Tokra": (5209, 6881)}
    monkeypatch.setattr(cartography, "point_for_place", sites.__getitem__)
    monkeypatch.setattr(sys, "argv", ["environment.py", command, "--date", "1752-01-31", *options])
    return environment.point_query(environment.arguments(), EnvironmentModel(), PilotAtlas())


@pytest.mark.parametrize("command", ["climate", "habitat", "weather"])
def test_earth_check_is_an_optional_postprocessing_step(monkeypatch, command):
    route = ["--route", "Darba", "Tokra"]
    if command == "habitat":
        route.append("--vegetation")
    def reject(*args):
        pytest.fail("Blind query opened the Earth reference")
    monkeypatch.setattr(temperature_check, "check_temperatures", reject)
    original = query(monkeypatch, command, *route)
    locations = []

    def inspect(atlas, geography, climate):
        assert len(climate["annual_cycle"]) == 12
        locations.append((geography["x"], geography["y"]))
        return {"status": "ok", "highs": [m["temperature"]["high_c"] for m in climate["annual_cycle"]]}

    monkeypatch.setattr(temperature_check, "check_temperatures", inspect)
    with_checks = query(monkeypatch, command, *route, "--temperature-check")
    for blind, checked in zip(original, with_checks, strict=True):
        assert checked.pop("temperature_check")["status"] == "ok"
        assert checked == blind
    assert locations == [(4515, 7064), (5209, 6881)]


def test_missing_index_preserves_forecast_and_explains_unavailable_check(monkeypatch, tmp_path):
    monkeypatch.setenv("TAELGAR_EARTH_DIR", str(tmp_path))
    args = ["--place", "Darba", "--seed", "5"]
    blind = query(monkeypatch, "weather", *args)
    checked = query(monkeypatch, "weather", *args, "--temperature-check")
    result = checked.pop("temperature_check")
    assert result["status"] == "unavailable" and "index" in result["reason"].lower()
    assert checked == blind
