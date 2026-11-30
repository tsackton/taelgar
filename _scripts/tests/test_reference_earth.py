"""Climate-only Earth cohorts, using real selection logic on a tiny synthetic globe."""
import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taelgar_environment.earth_index import _places, sphere_xyz
from taelgar_environment.reference_earth import ReferenceEarth
from scipy.spatial import cKDTree


@pytest.fixture
def reference():
    obj = ReferenceEarth.__new__(ReferenceEarth)
    # Four shore cells at the same signed southern latitude. The last two
    # otherwise plausible matches are inland and in the opposite hemisphere.
    obj.latitude = np.array([-30, -30, -30, -30, -30, 30], dtype=float)
    obj.longitude = np.array([10, 12, 50, 90, 100, 15], dtype=float)
    base = np.array([18, 24, 28, 30, 38, 41], dtype=float)
    rain = np.full((12, 6), 35.0)
    rain[5:8, 0] = 90             # JJA-wet in the Southern Hemisphere.
    rain[[11, 0, 1], 1] = 90      # DJF-wet.
    rain[:, 2] = 3                # Very dry through the year.
    rain[5:8, 2] = 9              # A summer rain ratio alone would misclassify it.
    rain[:, 3] = 40               # Rain all year.
    obj.data = {"high_c": np.broadcast_to(base, (12, 6)), "low_c": np.broadcast_to(base - 10, (12, 6)),
                "precip_mm": rain, "coast_km": np.array([10, 30, 10, 12, 31, 5], dtype=float),
                "elevation_m": np.array([20, 300, 1000, 1500, 20, 20]),
                "place_names": np.array([["Harbour", "A", "Exampleland"], ["Drytown", "", "Exampleland"]]),
                "place_latlon": np.array([[-30, 11], [-30, 50]])}
    obj.place_tree = cKDTree(sphere_xyz([-30, -30], [11, 50]))
    obj.directions = {"marine": np.zeros((6, 4), dtype=bool),
                      "mainland": np.zeros((6, 4), dtype=bool), "continental": np.ones(6, dtype=bool)}
    obj.directions["marine"][:3, 2] = True  # SW sea
    obj.directions["mainland"][:3, 0] = True  # NE continental land
    return obj


def test_signed_latitude_coast_and_elevation_select_without_a_climate_prediction(reference):
    baseline = reference.sample(-30, 5)["geography"]
    assert baseline["n_cells"] == 4 and baseline["n_clusters"] == 3
    assert baseline["months"][0]["high_c"] == {"p10": 19.8, "median": 26, "p90": 29.4}
    assert baseline["examples"][0]["cells"] == 2
    assert baseline["examples"][0]["place"] == "Harbour, A, Exampleland"
    assert set(m["month"] for m in baseline["months"]) == set(range(1, 13))
    above = reference.sample(-30, 5, elevation_m=(300, 1000))
    assert above["geography"]["n_cells"] == 2 and above["selection"]["elevation_m"] == [300, 1000]
    assert above["geography"]["months"][0]["high_c"]["median"] == 26


def test_fixed_calendar_regimes_and_actual_annual_precipitation(reference):
    for regime, expected in [("summer_wet", 18), ("winter_wet", 24), ("dry", 28)]:
        data = reference.sample(-30, 5, regime=regime)
        assert data["geography"]["n_cells"] == 4
        assert data["conditioned"]["n_cells"] == 1
        assert data["conditioned"]["months"][7]["high_c"]["median"] == expected
        assert data["status"] == "sparse" and data["conditioned"]["flags"]
    year_round = reference.sample(-30, 5, "year_round", year_round_month_mm=30)["conditioned"]
    assert year_round["n_cells"] == 3
    assert year_round["annual_precip_mm"]["median"] == 585
    assert year_round["months"][6]["precip_mm"]["median"] == 40
    # A median of annual cell totals is different from summing twelve monthly medians.
    assert sum(m["precip_mm"]["median"] for m in year_round["months"]) != 585


def test_empty_regime_retains_geographic_set_and_accepts_custom_method(reference):
    result = reference.sample(-30, 5, "year_round", year_round_month_mm=500)
    assert result["status"] == "empty"
    assert result["geography"]["n_cells"] == 4
    assert result["conditioned"]["months"] == [] and result["conditioned"]["annual_precip_mm"] is None
    assert result["conditioned"]["examples"] == []
    data = reference.sample(-30, 5, coast_bounds_km=[15, 60], latitude_tolerance_deg=1)
    assert data["geography"]["n_cells"] == 3 and data["selection"]["coast_band_km"] == [0, 15]
    with pytest.raises(ValueError, match="strictly increasing"):
        reference.sample(-30, 5, coast_bounds_km=[100, 30])


def test_signed_equatorial_window_and_invalid_sites(reference):
    reference.latitude[0] = -0.8
    reference.latitude[1] = 1.3
    assert reference.sample(0.4, 5)["geography"]["n_cells"] == 2
    assert reference.sample(80, 5)["status"] == "empty"
    with pytest.raises(ValueError, match="Latitude"):
        reference.sample(91, 5)
    with pytest.raises(ValueError, match="elevation"):
        reference.sample(29, 10, elevation_m=(400, 200))


def test_sparse_direction_stays_visible_and_rain_filters_the_baseline(reference):
    result = reference.sample(-30, 5, "year_round", coast_orientation="SW", site_landmass="mainland")
    assert result["geography"]["n_cells"] == 4
    assert result["directional"]["n_cells"] == 3 and result["directional"]["weak"]
    assert result["selection"]["preferred"] == "geography"
    assert result["conditioned"]["n_cells"] == 3
    no_axis = reference.sample(-30, 5, exposure={"site_landmass": "mainland", "radii_km": [0, 30]})
    assert no_axis["directional"] is None and "50–150" in no_axis["selection"]["orientation"]["detail"]
    polar = reference.sample(75, 5, coast_orientation="SW")
    assert polar["directional"] is None and "coverage" in polar["selection"]["orientation"]["detail"]


def test_direction_uses_measured_sectors_before_screening_rain(reference):
    # Three distant coastal regions with eight matching cells each. A fourth place
    # faces another coastline orientation but otherwise also has year-round rain.
    copies = 8
    for key in ("latitude", "longitude"):
        setattr(reference, key, np.repeat(getattr(reference, key), copies))
    reference.longitude += np.tile(np.linspace(0, 0.2, copies), 6)
    reference.longitude[8:16] += 20
    for key in ("coast_km", "elevation_m"):
        reference.data[key] = np.repeat(reference.data[key], copies)
    for key in ("high_c", "low_c", "precip_mm"):
        reference.data[key] = np.repeat(reference.data[key], copies, axis=1)
    reference.directions = {k: np.repeat(v, copies, axis=0) for k, v in reference.directions.items()}
    exposure = {"radii_km": [50, 150], "site_landmass": "mainland", "quadrants": {
        q: {"marine": float(q == "SW"), "mainland": float(q != "SW"), "unknown": 0.0}
        for q in ("NE", "SE", "SW", "NW")}}
    result = reference.sample(-30, 5, "year_round", exposure=exposure)
    assert result["geography"]["n_cells"] == 32
    assert result["directional"]["n_clusters"] == 3 and result["directional"]["n_cells"] == 24
    assert result["selection"]["preferred"] == "directional"
    assert result["conditioned"]["n_cells"] == 16
    # Off-map unknown and exact ties are insufficient evidence for a single axis.
    exposure["quadrants"]["NE"].update(mainland=0.85, unknown=0.15)
    assert reference.sample(-30, 5, exposure=exposure)["directional"] is None


def test_subdivision_spelling_requires_a_same_country_match(tmp_path):
    places_path = tmp_path / "places.json"
    sub_path = tmp_path / "subdivisions.xml"
    rows = [("Sétif", "SZtif", "Algeria", "DZ"), ("Béni Ounif", "BZchar", "Algeria", "DZ"),
            ("Town A", "Certifiee", "Algeria", "DZ"), ("Town B", "Punjab", "India", "IN"),
            ("Town C", "Florida", "India", "IN")]
    features = [{"geometry": {"coordinates": [20 + i, 30]}, "properties": {
        "name": name, "adm1name": region, "adm0name": country, "iso_a2": code,
    }} for i, (name, region, country, code) in enumerate(rows)]
    places_path.write_text(json.dumps({"features": features}))
    sub_path.write_text('<ldml><subdivision type="dz19">Sétif</subdivision>'
                        '<subdivision type="dz08">Béchar</subdivision><subdivision type="dz01">Certifiée</subdivision>'
                        '<subdivision type="inpb">Punjab</subdivision><subdivision type="usfl">Florida</subdivision></ldml>')
    names = {name: (region, country) for name, region, country in _places(places_path, sub_path)["place_names"]}
    assert names == {"Sétif": ("", "Algeria"), "Béni Ounif": ("", "Algeria"),
                     "Town A": ("Certifiée", "Algeria"), "Town B": ("Punjab", "India"), "Town C": ("", "India")}
