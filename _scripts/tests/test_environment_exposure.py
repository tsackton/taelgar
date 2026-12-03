"""Verify regional map exposure without opening the private Photoshop master."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taelgar_environment import cartography


@pytest.fixture
def place_coordinates(monkeypatch):
    def point_for_square(locator):
        points = {"002.002": (60, 60), "01.01.11/23": (75, 65)}
        if locator not in points:
            raise ValueError("Invalid square")
        return points[locator]

    def square_at(x, y, fine=False):
        if not (0 <= x < 14400 and 0 <= y < 14400):
            raise ValueError("Point outside map")
        return {"global": "002.002", "atlas": "01.01.11"}

    monkeypatch.setattr(cartography, "_coordinates",
                        lambda: SimpleNamespace(point_for_square=point_for_square, square_at=square_at))


def test_place_queries_follow_the_note_and_ignore_prose(tmp_path, place_coordinates):
    note = tmp_path / "Test Town.md"
    original = ("---\nname: Other spelling\naliases: [Old name]\n---\n"
                "The text mentions 010.010.\n%%^Metadata:map:v1%%\n"
                "locations:\n  - {map: world, locator: '002.002'}\n%%^End%%\n")
    note.write_text(original)
    for name in (" test town ", "OTHER SPELLING", "Old name"):
        assert cartography.place_point(name, tmp_path) == ("Test Town", (60, 60), "002.002")
    note.write_text(original.replace("002.002", "01.01.11/23"))
    assert cartography.place_point("Test Town", tmp_path) == ("Test Town", (75, 65), "01.01.11/23")
    for entry in ("", "'12.08.C23'", "'002.002'}\n  - {map: world, locator: '01.01.11/23'"):
        note.write_text(original.replace("'002.002'", entry))
        with pytest.raises(ValueError, match="Supply --grid ADDRESS or --point X Y"):
            cartography.place_point("Test Town", tmp_path)


# Mirrored in taelgarverse-core/tests/fixtures for its standalone CI.
_MAP_RECORDS = json.loads((Path(__file__).parent / "fixtures" / "map-locator-records.json").read_text())


@pytest.mark.parametrize("case", _MAP_RECORDS, ids=lambda case: case["name"])
def test_world_locator_contract(tmp_path, place_coordinates, case):
    source = case["source"]
    (tmp_path / "Town.md").write_text(source)
    place_type = cartography._frontmatter(iter(source.splitlines(keepends=True)), yaml.BaseLoader).get("typeOf")
    if case["lint"] == "valid":
        locator = case.get("worldLocator")
        if isinstance(locator, dict):
            locator = locator["x"], locator["y"]
        assert cartography._world_locator(source, place_type) == locator
    else:
        with pytest.raises((ValueError, yaml.YAMLError)):
            cartography._world_locator(source, place_type)
    if "climatePoint" not in case:
        with pytest.raises(ValueError, match="Supply --grid ADDRESS or --point X Y"):
            cartography.place_point("Town", tmp_path)
        return
    locator = case.get("worldLocator")
    square = locator if isinstance(locator, str) else None
    assert cartography.place_point("Town", tmp_path) == ("Town", tuple(case["climatePoint"]), square)


def test_duplicate_place_names_require_a_specific_note(tmp_path, place_coordinates):
    for district in ("East", "West"):
        (tmp_path / district).mkdir()
        (tmp_path / district / "Town.md").write_text(
            "%%^Metadata:map:v1%%\nlocations: [{map: world, locator: '002.002'}]\n%%^End%%\n")
    with pytest.raises(ValueError, match="Ambiguous"):
        cartography.place_point("town", tmp_path)
    assert cartography.place_point("West/Town", tmp_path)[1] == (60, 60)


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
