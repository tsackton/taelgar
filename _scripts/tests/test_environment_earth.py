"""Numerical checks for the Earth comparison, independent of the downloaded index."""
import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taelgar_environment.earth_index import (
    COORDINATES_ONLY_REVISION, EARTH_REVISION, QUADRANTS, UNVERIFIED_SUBDIVISION_REVISION, _places,
)


@pytest.fixture
def reference(tmp_path, request):
    from taelgar_environment.earth import EarthReference

    # The first four coastal cells have the same orientation as the target.
    # The fifth faces east, the sixth is inland and the last is at another latitude.
    n = 7
    high = np.array([10, 20, 30, 40, 36, 41, 45])
    low = np.array([9, 0, 25, 20, 31, 5, 30])
    # Add a common seasonal change to keep each location's day–night range fixed.
    season = np.arange(12)[:, None]
    marine = np.zeros((n, 4), dtype=np.uint16)
    mainland = np.zeros_like(marine)
    marine[:, QUADRANTS.index("SW")] = 90
    mainland[:, QUADRANTS.index("NE")] = 90
    marine[4] = [80, 80, 0, 0]
    mainland[4] = [0, 0, 80, 80]
    precip = np.full((12, n), 10, dtype=np.float32)
    precip[5:8, :2] = 100
    precip[5:8, 4] = 100  # Summer-wet, but at the opposite-facing coast.
    meta = {"revision": EARTH_REVISION, "index_id": "synthetic", "south": 20, "north": 46,
            "period": "1970–2000"}
    data = dict(
        row=[362, 362, 362, 362, 362, 362, 398], col=[40, 440, 840, 1240, 1430, 1620, 1980],
        coast_km=[10, 10, 10, 10, 10, 950, 10], terrain_range_m=np.full(n, 50),
        elevation_m=np.full(n, 50), continental=np.ones(n, dtype=bool),
        marine_hits=marine, mainland_hits=mainland, sector_cells=np.full(n, 100),
        high_c=(high + season).astype(np.float32), low_c=(low + season).astype(np.float32), prec_mm=precip,
    )
    # Extra adjacent grid cells strengthen coverage without adding distinct regions.
    copies = getattr(request, "param", 1)
    if copies > 1:
        for key, values in data.items():
            axis = 1 if key in ("high_c", "low_c", "prec_mm") else 0
            data[key] = np.repeat(values, copies, axis=axis)
        data["col"] += np.tile(np.arange(copies), n)
    data["place_names"] = np.array([["Westport", "Westport", "Exampleland"],
                                    ["North Haven", "", "Otherland"],
                                    ["Dateline Village", "East Shore", "Test Islands"]])
    data["place_latlon"] = np.array([[29.583333, -173.5], [29.583333, -106.583333], [29.583333, 179.9]])
    np.savez_compressed(tmp_path / "index.npz", meta=json.dumps(meta), **data)
    return EarthReference(directory=tmp_path)


def comparison(reference, high=25, low=13, seed=17, latitude=29.54, sea_quadrant="SW"):
    geo = {"x": 4515, "y": 7064, "latitude_deg": latitude, "coast_miles": 7.9, "relief": 0,
           "surface": "land", "land": True, "lake_miles": 400, "river_miles": 200}
    exposure = {"site_landmass": "mainland", "radii_km": [50, 150], "quadrants": {}}
    for quadrant in QUADRANTS:
        marine = 1.0 if quadrant == sea_quadrant else 0.0
        exposure["quadrants"][quadrant] = {"marine": marine, "mainland": 1 - marine, "island": 0,
                                           "lake": 0, "unknown": 0}
    climate = {"seed": seed, "system": "dunmar", "annual_cycle": [
        {"month": i + 1, "temperature": {"high_c": high + i, "low_c": low + i},
         "rain_index": 0.8 if i in (5, 6, 7) else 0.15}
        for i in range(12)
    ]}
    return reference.check(geo, exposure, climate)


def test_paired_daily_ranges_have_their_own_quantiles(reference):
    report = comparison(reference)
    oriented = report["groups"]["orientation"]
    assert oriented["n_cells"] == oriented["n_clusters"] == 4
    assert oriented["largest_cluster_share"] == pytest.approx(0.25)
    assert len(oriented["months"]) == 12
    for i, month in enumerate(oriented["months"]):
        assert month["month"] == i + 1
        assert month["high_c"]["median"] == pytest.approx(25 + i)
        assert month["low_c"]["median"] == pytest.approx(14.5 + i)
        # Cell-wise ranges are 1, 20, 5, 20. Subtracting the two medians gives 10.5.
        spread = month["range_c"]
        assert [spread[k] for k in ("p10", "median", "p90")] == pytest.approx([2.2, 12.5, 20])
        assert spread["target"] == 12
        assert spread["direction"] == "inside"
    # Two cells have exactly this range. Ties share a midrank, and a target at
    # the 90th percentile is still inside the central interval.
    edge = comparison(reference, high=30, low=10)["groups"]["orientation"]["months"][0]["range_c"]
    assert edge["direction"] == "inside"
    assert edge["percentile"] == 75


def test_target_temperature_and_weather_seed_do_not_select_cells(reference):
    ordinary = comparison(reference)
    extreme = comparison(reference, high=60, low=-10, seed=2026)
    assert ordinary["preferred"] == extreme["preferred"]
    assert ordinary["groups"].keys() == extreme["groups"].keys()
    for name, group in ordinary["groups"].items():
        other = extreme["groups"][name]
        for field in ("n_cells", "n_clusters", "largest_cluster_share", "weak", "clusters"):
            assert group[field] == other[field]
        for before, after in zip(group["months"], other["months"], strict=True):
            for metric in ("high_c", "low_c", "range_c"):
                for stat in ("p10", "median", "p90"):
                    assert before[metric][stat] == after[metric][stat]
    january = extreme["groups"]["orientation"]["months"][0]
    assert [january[key]["direction"] for key in ("high_c", "low_c", "range_c")] == [
        "above", "below", "above"]


def test_sparse_or_empty_geographic_selections_remain_visible(reference):
    report = comparison(reference)
    assert report["geography"]["sea_quadrant"] == "SW"
    assert report["geography"]["mainland_quadrant"] == "NE"
    assert report["preferred"] == "baseline"
    assert report["groups"]["baseline"]["n_cells"] == 5
    assert report["groups"]["orientation"]["weak"]
    assert report["groups"]["rainfall"]["n_cells"] == 3
    empty_axis = comparison(reference, sea_quadrant="NW")
    assert empty_axis["preferred"] == "baseline"
    assert empty_axis["groups"]["orientation"]["n_cells"] == 0
    assert empty_axis["groups"]["orientation"]["months"] == []
    no_matches = comparison(reference, latitude=40)
    baseline = no_matches["groups"][no_matches["preferred"]]
    assert baseline["weak"] and baseline["n_clusters"] == 0 and baseline["months"] == []


@pytest.mark.parametrize("reference", [5], indirect=True)
def test_well_sampled_matching_orientation_is_preferred(reference):
    report = comparison(reference)
    assert report["preferred"] == "orientation"
    assert report["groups"]["baseline"]["n_cells"] == 25
    oriented = report["groups"]["orientation"]
    assert not oriented["weak"]
    assert oriented["n_cells"] == 20 and oriented["n_clusters"] == 4
    assert report["groups"]["rainfall"]["n_cells"] == 10


def test_cluster_names_locate_an_actual_sample_cell(reference):
    regions = comparison(reference)["groups"]["orientation"]["clusters"]
    westport, haven = [row["nearby_place"] for row in regions[:2]]
    assert westport["label"] == "Westport, Exampleland"  # City and province have the same name.
    assert westport["sample_latitude_deg"] == pytest.approx(29.5833)
    assert westport["sample_longitude_deg"] == pytest.approx(-173.25)
    assert westport["distance_km"] == pytest.approx(24.2, abs=0.1)
    assert westport["direction_from_place"] == "E"
    assert haven["label"] == "North Haven, Otherland" and not haven["region"]
    assert haven["distance_km"] == 0 and haven["direction_from_place"] is None

    # Three cells straddle the dateline. The centre is between them, and the
    # gazetteer's closest village is across the date boundary from the middle cell.
    reference.longitude[:3] = [179.2, -179.2, -178.5]
    cluster = comparison(reference)["groups"]["orientation"]["clusters"][0]
    nearby = cluster["nearby_place"]
    assert cluster["cells"] == 3 and cluster["longitude_deg"] == pytest.approx(-179.5, abs=0.01)
    assert nearby["label"] == "Dateline Village, East Shore, Test Islands"
    assert nearby["sample_longitude_deg"] == -179.2
    assert 86 < nearby["distance_km"] < 89 and nearby["direction_from_place"] == "E"


def test_old_index_still_supplies_coordinate_only_temperature_results(reference, tmp_path):
    from taelgar_environment.earth import EarthReference

    new = comparison(reference)
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    with np.load(reference.path, allow_pickle=False) as bundle:
        arrays = {key: bundle[key] for key in bundle.files if key not in ("meta", "place_names", "place_latlon")}
        meta = json.loads(str(bundle["meta"]))
    meta["revision"] = COORDINATES_ONLY_REVISION
    np.savez_compressed(legacy / "index.npz", meta=json.dumps(meta), **arrays)
    old = comparison(EarthReference(legacy))
    assert new["sources"][:-2] == old["sources"]
    for key, current in new["groups"].items():
        for region in current["clusters"]:
            region["nearby_place"] = None
        assert old["groups"][key] == current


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


def test_legacy_gazetteer_keeps_cities_and_countries_without_unverified_regions(reference):
    reference.meta["revision"] = UNVERIFIED_SUBDIVISION_REVISION
    check = comparison(reference)
    nearby = check["groups"]["orientation"]["clusters"][0]["nearby_place"]
    assert nearby["region"] == "" and nearby["label"] == "Westport, Exampleland"
    assert not any("CLDR" in s["title"] for s in check["sources"])
