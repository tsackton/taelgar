"""Check the evidence contract without the private Photoshop master."""
import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taelgar_environment.reference_map import diagram_at, map_evidence


def sector(marine=0, mainland=0, unknown=0):
    return {"marine": marine, "mainland": mainland, "unknown": unknown,
            "island": 1 - marine - mainland - unknown, "lake": 0}


class MapSample:
    metadata = {"source": "synthetic master", "resolution_native_px": 4}

    def __init__(self):
        # No cover layers exist until a test opts in.
        self._layers = {k: np.zeros((1, 1), dtype=np.uint8) for k in ("coast", "river", "lake", "relief")}
        self._layers["river"][0, 0] = 9
        self.surface = "land"
        self.quadrants = {"NE": sector(mainland=1), "SW": sector(marine=1),
                          "NW": sector(), "SE": sector()}

    def site(self, x, y, vegetation=False):
        sample = {"grid": {"global": "001.001", "atlas": "01.01.00"},
                  "surface": self.surface, "latitude_deg": 30.0, "coast_miles": 8,
                  "river_miles": 0, "lake_miles": 40, "relief": 0.4, "map_resolution_miles": 2.4,
                  "elevation_m": 1234}
        if vegetation:
            sample.update(forest=0.7, plains=0.15, swamp=0.05)
        return sample

    def exposure(self, x, y):
        kind = "mainland" if self.surface == "land" else self.surface
        return {"radii_km": [50, 150], "site_landmass": kind, "quadrants": self.quadrants}


def test_blind_map_keeps_observed_ink_separate_from_estimates_and_unknowns():
    result = map_evidence(MapSample(), 2, 2)
    assert result["direct"]["surface"] == "land"
    assert result["direct"]["feature_ink_in_cell"] == {"coast": False, "river": True, "lake": False, "relief": False}
    assert result["approximate"]["relief"] == 0.4
    assert result["approximate"]["coast_orientation"] == "SW"
    assert "cover_in_neighborhood" not in result["approximate"]
    assert "cover_ink_in_cell" not in result["direct"]
    assert result["unknown"]["elevation_m"] is None
    assert "1234" not in json.dumps(result, allow_nan=False)


def test_cover_neighborhood_and_cell_are_independent_observations():
    atlas = MapSample()
    atlas._layers.update(forest=np.zeros((1, 1)), plains=np.full((1, 1), 60), swamp=np.zeros((1, 1)))
    result = map_evidence(atlas, 2, 2, cover=True)
    assert result["direct"]["cover_ink_in_cell"] == {"wooded": False, "open": True, "wetland": False}
    assert result["approximate"]["cover_in_neighborhood"] == {"wooded": 0.7, "open": 0.15, "wetland": 0.05}


def test_unknown_or_competing_quadrants_cannot_supply_an_orientation():
    atlas = MapSample()
    atlas.quadrants["NE"] = sector(mainland=0.7, unknown=0.3)
    assert map_evidence(atlas, 2, 2)["approximate"]["coast_orientation"] is None
    atlas.quadrants["NE"] = sector(mainland=1)
    atlas.quadrants.update(NW=sector(marine=0.98), SE=sector(mainland=1))
    result = map_evidence(atlas, 2, 2)["approximate"]
    assert result["coast_orientation"] is None
    assert all(name in result["coast_orientation_note"] for name in ("SW", "NW"))
    atlas.surface = "lake"
    assert map_evidence(atlas, 2, 2)["direct"]["surface"] == "lake"


def test_chart_registration_and_missing_map_coverage():
    assert diagram_at(4515, 7064) == pytest.approx([508.335, 733.555])
    assert diagram_at(0, 0) is None
    assert diagram_at(14_399, 14_399) is None
    missing = map_evidence(None, 4515, 7064)
    assert missing["status"] == "unavailable"
    assert missing["direct"] == missing["approximate"] == {}
    assert missing["unknown"]["elevation_m"] is None
    with pytest.raises(ValueError):
        map_evidence(None, float("nan"), 0)
