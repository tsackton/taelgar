"""Verify regional map exposure without opening the private Photoshop master."""
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taelgar_environment import cartography


def test_registered_place_resolves_case_insensitively_and_lists_options():
    assert cartography.point_for_place(" dArBa ") == (4515, 7064)
    with pytest.raises(ValueError) as error:
        cartography.point_for_place("unknown settlement")
    assert all(term in str(error.value) for term in ("unknown settlement", "Darba", "map coordinates"))


def atlas_from_layers(land, lakes):
    atlas = cartography.MapAtlas.__new__(cartography.MapAtlas)
    atlas.width = land.shape[1] * cartography.STEP
    atlas.height = land.shape[0] * cartography.STEP
    atlas.miles_per_pixel = 1 / cartography.KM_PER_MILE  # one native pixel per km
    atlas._layers = {"land": land, "lake_water": lakes}
    return atlas


def test_quadrants_distinguish_continent_island_lake_and_sea(monkeypatch):
    # A coastal continent to the east contains a large lake. A separate island
    # lies southwest, with a narrow channel between it and the continent.
    land = np.zeros((100, 100), dtype=bool)
    land[:, 50:] = True
    land[51:, :49] = True
    lakes = np.zeros_like(land)
    lakes[50:, 50:] = True
    monkeypatch.setattr(cartography, "MAINLAND_AREA_KM2", 60_000)
    atlas = atlas_from_layers(land, lakes)
    result = atlas.exposure(200, 200)
    sectors = result["quadrants"]
    assert result["radii_km"] == [50, 150]
    assert sectors["NE"]["mainland"] == sectors["SE"]["lake"] == sectors["NW"]["marine"] == 1
    assert 0.9 < sectors["SW"]["island"] < 1
    assert sectors["SW"]["marine"] == pytest.approx(1 - sectors["SW"]["island"])
    assert all(sum(sector.values()) == pytest.approx(1) for sector in sectors.values())
    assert result["site_landmass"] == "lake"
    assert [atlas.exposure(*p)["site_landmass"] for p in [(100, 100), (300, 100), (100, 300)]] == [
        "sea", "mainland", "island"]


def test_map_edge_preserves_unsampled_area():
    water = np.zeros((100, 100), dtype=bool)
    atlas = atlas_from_layers(water, water)
    corner = atlas.exposure(1, 1)["quadrants"]
    assert all(corner[direction]["unknown"] == 1 for direction in ("NE", "NW", "SW"))
    assert corner["SE"]["marine"] == 1
    northwest = atlas.exposure(80, 200)["quadrants"]["NW"]
    assert 0 < northwest["unknown"] < 1
    assert northwest["unknown"] + northwest["marine"] == pytest.approx(1)
    with pytest.raises(ValueError):
        atlas.exposure(-1, 0)


def test_only_samples_the_50_to_150_km_annulus():
    rows, cols = np.indices((100, 100))
    distance = np.hypot((cols + 0.5) * cartography.STEP - 200,
                        (rows + 0.5) * cartography.STEP - 200)
    lakes = (distance < 50) | (distance > 150)
    atlas = atlas_from_layers(np.zeros_like(lakes), lakes)
    sectors = atlas.exposure(200, 200)["quadrants"]
    assert all(sector["marine"] == 1 for sector in sectors.values())
