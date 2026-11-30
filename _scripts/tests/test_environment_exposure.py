"""Verify regional map exposure without opening the private Photoshop master."""
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taelgar_environment import cartography


def test_place_queries_follow_the_note_and_ignore_prose(tmp_path, monkeypatch):
    note = tmp_path / "Test Town.md"
    monkeypatch.setattr(cartography, "point_for_hex", lambda locator: locator)
    original = ("---\nname: Other spelling\naliases: [Old name]\n---\n"
                "The text mentions 01.01.A01.\n%%^Metadata:map:v1%%\n"
                "locations:\n  - {map: world, locator: 12.08.C23}\n%%^End%%\n")
    note.write_text(original)
    for name in (" test town ", "OTHER SPELLING", "Old name"):
        assert cartography.resolve_place(name, tmp_path) == ("Test Town", "12.08.C23")
    note.write_text(original.replace("12.08.C23", "15.08.C17/2"))
    assert cartography.resolve_place("Test Town", tmp_path)[1] == "15.08.C17/2"
    for entry in ("", "15.08.C17}\n  - {map: world, locator: 12.08.C23"):
        note.write_text(original.replace("12.08.C23", entry))
        with pytest.raises(ValueError, match="specific hex|Supply a hex"):
            cartography.resolve_place("Test Town", tmp_path)


def test_duplicate_place_names_require_a_specific_note(tmp_path, monkeypatch):
    monkeypatch.setattr(cartography, "point_for_hex", lambda locator: locator)
    for district in ("East", "West"):
        (tmp_path / district).mkdir()
        (tmp_path / district / "Town.md").write_text(
            "%%^Metadata:map:v1%%\nlocations: [{map: world, locator: 12.08.C23}]\n%%^End%%\n")
    with pytest.raises(ValueError, match="Ambiguous"):
        cartography.resolve_place("town", tmp_path)
    assert cartography.resolve_place("West/Town", tmp_path)[1] == "12.08.C23"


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
