"""Earth gridded climatology for the climate-only reference prototype.

ReferenceEarth.sample accepts latitude, coast distance, and optional explicit
elevation and rainfall filters. It does not read the Taelgar climate model.
WorldClim's normals are 1970–2000 monthly gridded means. Reported quantiles
describe the spread between selected Earth grid cells, not year-to-year weather.
"""

import json
import math
from zipfile import ZipFile

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, QhullError, cKDTree

from .earth_index import (
    CHECKSUMS, EARTH_RADIUS_KM, LATITUDES, LONGITUDES, OCEAN_FILE, PLACES_FILE,
    PLACES_SOURCE, QUADRANTS, SOURCES, SUBDIVISION_FILE, SUBDIVISION_SOURCE, _atomic_target,
    _continental, _places, _quadrant_fractions, _raster, _verify, _water_grid,
    directory_path, name_key, sphere_xyz,
)


REVISION = "worldclim21-ne511-places512-cldr47-global-v1"
COAST_BOUNDS_KM = (30, 120, 300, 650, 1200)
REGIMES = ("geography", "summer_wet", "winter_wet", "dry", "year_round")
EXAMPLE_COUNT = 3
CLUSTER_LINK_KM = 250
SECTOR_RADIUS_KM = [50, 150]
SECTOR_FRACTION = 0.60
SECTOR_MAX_LAT = 72


def _clusters(lat, lon):
    count = len(lat)
    if count < 2:
        return np.zeros(count, dtype=int)
    xyz = sphere_xyz(lat, lon)
    limit = 2 * math.sin(CLUSTER_LINK_KM / (2 * EARTH_RADIUS_KM))
    if count > 3:
        try:
            # The spherical Delaunay graph contains a minimum spanning tree.
            # Cutting its edges at the chord threshold yields the full proximity
            # graph's components without generating millions of interior edges.
            faces = ConvexHull(xyz).simplices
            edges = np.vstack((faces[:, [0, 1]], faces[:, [0, 2]], faces[:, [1, 2]]))
            edges = edges[np.linalg.norm(xyz[edges[:, 0]] - xyz[edges[:, 1]], axis=1) <= limit]
        except QhullError:
            # Points on one meridian or latitude ring can be coplanar.
            edges = cKDTree(xyz).query_pairs(limit, output_type="ndarray")
    else:
        edges = cKDTree(xyz).query_pairs(limit, output_type="ndarray")
    graph = coo_matrix((np.ones(len(edges), dtype=bool), edges.T), shape=(count, count))
    return connected_components(graph, directed=False)[1]


def _marine_geography(ocean_path, row, col):
    """WorldClim cell centres on dry land and spherical distance to 1' ocean pixels."""
    polygons = json.loads(ocean_path.read_text(encoding="utf-8"))["features"][0]["geometry"]["coordinates"]
    land = np.zeros(len(row), dtype=bool)
    shore_parts = []
    for top in range(90, -90, -15):
        bottom = top - 15
        # Include neighbouring rows so coastlines on a strip boundary survive.
        north, south = min(90, top + 1), max(-90, bottom - 1)
        water = _water_grid(polygons, 60, north, south)
        start, stop = (north - top) * 60, (north - bottom) * 60
        interior = ndimage.minimum_filter(water, size=3, mode=("nearest", "wrap"))
        rr, cc = np.nonzero(water[start:stop] & ~interior[start:stop])
        shore_parts.append(sphere_xyz(top - (rr + 0.5) / 60, -180 + (cc + 0.5) / 60))
        ids = np.flatnonzero((LATITUDES[row] < top) & (LATITUDES[row] >= bottom))
        fr = (row[ids].astype(int) - (90 - north) * 6) * 10 + 5
        land[ids] = ~water[fr, col[ids].astype(int) * 10 + 5]
    tree = cKDTree(np.concatenate(shore_parts))
    centres = sphere_xyz(LATITUDES[row[land]], LONGITUDES[col[land]])
    chord = tree.query(centres)[0]
    return land, (2 * EARTH_RADIUS_KM * np.arcsin(np.clip(chord / 2, 0, 1))).astype(np.float32)


def _build(directory, target):
    source = directory / "sources"
    for name, expected in CHECKSUMS.items():
        if _verify(source / name) != expected:
            raise ValueError(f"Unexpected checksum for {source / name}. Restore the pinned Earth source before building.")
    with ZipFile(source / "wc2.1_10m_elev.zip") as archive:
        elevation, no_data = _raster(archive, "elev")
    row, col = np.where(elevation != no_data)
    land, coast = _marine_geography(source / OCEAN_FILE, row, col)
    row, col = row[land], col[land]
    data = {"row": row.astype(np.int16), "col": col.astype(np.int16), "coast_km": coast,
            "elevation_m": elevation[row, col].astype(np.int16)}
    valid = np.ones(len(row), dtype=bool)
    for var, key in (("tmax", "high_c"), ("tmin", "low_c"), ("prec", "precip_mm")):
        monthly = []
        with ZipFile(source / f"wc2.1_10m_{var}.zip") as archive:
            for month in range(1, 13):
                image, missing = _raster(archive, var, month)
                cells = image[row, col]
                valid &= np.isfinite(cells) & (cells != missing)
                if var == "prec":
                    valid &= cells >= 0
                monthly.append(cells)
        data[key] = np.asarray(monthly, dtype=np.float32)
    # High-latitude or ice-covered cells can have elevations without complete
    # climate observations. Every reported cohort uses the same complete cells.
    for key, values in data.items():
        data[key] = values[..., valid]
    data.update(_places(source / PLACES_FILE, source / SUBDIVISION_FILE))
    with _atomic_target(target) as temporary:
        np.savez_compressed(temporary, **data)


def _build_directions(directory, target, data):
    """Compute 1' opposite-quadrant samples only where ocean lies within reach."""
    source = directory / "sources"
    for name in (OCEAN_FILE, "wc2.1_10m_elev.zip"):
        if _verify(source / name) != CHECKSUMS[name]:
            raise ValueError(f"Unexpected checksum for {source / name}. Restore the pinned Earth source.")
    polygons = json.loads((source / OCEAN_FILE).read_text(encoding="utf-8"))["features"][0]["geometry"]["coordinates"]
    mainland_grid = _continental(~_water_grid(polygons, 6, 90, -90))
    with ZipFile(source / "wc2.1_10m_elev.zip") as archive:
        elevation, missing = _raster(archive, "elev")
    row, col = data["row"], data["col"]
    centre_mainland = _continental(elevation != missing)[row, col]
    lat = LATITUDES[row]
    # Four bits for quadrants with >=60% marine or continental land. The
    # supporting 1' samples and 50–150 km radius match the cartographic check.
    marine = np.zeros((len(row), 4), dtype=bool)
    mainland = np.zeros_like(marine)
    for north in range(SECTOR_MAX_LAT, -SECTOR_MAX_LAT, -12):
        south = north - 12
        ids = np.flatnonzero((lat < north) & (lat >= south) & (data["coast_km"] <= 160))
        if not len(ids):
            continue
        top = north + 2
        water = _water_grid(polygons, 60, top, south - 2)
        wet, dry, n = _quadrant_fractions(water, mainland_grid, top, row[ids], col[ids], data["coast_km"][ids])
        marine[ids] = 5 * wet.astype(np.int32) >= 3 * n[:, None].astype(np.int32)
        mainland[ids] = 5 * dry.astype(np.int32) >= 3 * n[:, None].astype(np.int32)
    with _atomic_target(target) as temporary:
        np.savez_compressed(temporary, continental=centre_mainland, marine=marine, mainland=mainland)


def _map_axis(exposure):
    if exposure.get("radii_km") != SECTOR_RADIUS_KM:
        return None, "Map exposure does not cover the 50–150 km annulus."
    quadrants = exposure.get("quadrants", {})
    fields = ("marine", "mainland", "unknown")
    for key in QUADRANTS:
        values = [quadrants.get(key, {}).get(f) for f in fields]
        if (any(not isinstance(v, (int, float)) or not 0 <= v <= 1 for v in values)
                or sum(values) > 1.001):
            return None, "Complete marine, mainland and unknown fractions are needed in every quadrant."
    candidates = []
    for i, key in enumerate(QUADRANTS):
        sea = quadrants[key]
        land = quadrants[QUADRANTS[(i + 2) % 4]]
        if min(sea["marine"], land["mainland"]) >= SECTOR_FRACTION and max(sea["unknown"], land["unknown"]) <= 0.10:
            candidates.append((min(sea["marine"], land["mainland"]), sea["marine"] + land["mainland"], key))
    candidates.sort(reverse=True)
    if not candidates or (len(candidates) > 1 and candidates[0][:2] == candidates[1][:2]):
        return None, "The map does not resolve a single dominant sea quadrant opposite mainland."
    return candidates[0][2], None


def _finite(value, label):
    v = float(value)
    if not math.isfinite(v):
        raise ValueError(f"{label} must be finite.")
    return v


def _percentiles(data):
    low, median, high = np.percentile(data, [10, 50, 90], axis=-1)
    return [{"p10": round(float(a), 2), "median": round(float(b), 2), "p90": round(float(c), 2)}
            for a, b, c in zip(np.atleast_1d(low), np.atleast_1d(median), np.atleast_1d(high))]


def _rain_screen(regime, rain, ratio, dry_limit, month_floor):
    annual = rain.sum(axis=0)
    if regime == "dry":
        return annual < dry_limit, f"Annual precipitation below {dry_limit:g} mm."
    if regime == "year_round":
        return (rain >= month_floor).all(axis=0), f"Every calendar month averages at least {month_floor:g} mm of precipitation."
    wet, dry = (([5, 6, 7], [11, 0, 1]) if regime == "summer_wet" else ([11, 0, 1], [5, 6, 7]))
    wet_total = rain[wet].sum(axis=0)
    opposite = rain[dry].sum(axis=0)
    sel = (annual >= dry_limit) & (wet_total > 0) & (wet_total >= ratio * opposite)
    first, second = ("June–August", "December–February") if regime == "summer_wet" else ("December–February", "June–August")
    return sel, (f"At least {dry_limit:g} mm per year. {first} has measurable precipitation and at least "
                 f"{ratio:g} times the {second} total.")


class ReferenceEarth:
    """An offline comparison atlas. The first use builds a reusable external cache."""
    def __init__(self, directory=None):
        self.directory = directory_path(directory)
        self.path = self.directory / f"{REVISION}.npz"
        if not self.path.exists():
            _build(self.directory, self.path)
        with np.load(self.path, allow_pickle=False) as source:
            self.data = {key: source[key] for key in source.files}
        self.latitude = LATITUDES[self.data["row"]]
        self.longitude = LONGITUDES[self.data["col"]]
        places = self.data["place_latlon"]
        self.place_tree = cKDTree(sphere_xyz(places[:, 0], places[:, 1]))
        self.directions = None

    def _direction_data(self):
        if self.directions is None:
            path = self.directory / f"{REVISION}-directions-v1.npz"
            if not path.exists():
                _build_directions(self.directory, path, self.data)
            with np.load(path, allow_pickle=False) as source:
                self.directions = {key: source[key] for key in source.files}
        return self.directions

    def _match_direction(self, cells, sea, site_kind, lat_range):
        opposite = QUADRANTS[(QUADRANTS.index(sea) + 2) % 4]
        if min(lat_range) < -SECTOR_MAX_LAT or max(lat_range) > SECTOR_MAX_LAT:
            return None, None, "The latitude window exceeds the ±72° coverage of the local directional sectors."
        data = self._direction_data()
        use = data["marine"][cells, QUADRANTS.index(sea)] & data["mainland"][cells, QUADRANTS.index(opposite)]
        text = (f"Within the geographic baseline, at least 60% sea to the {sea} and 60% continental land "
                f"to the {opposite}, measured 50–150 km from each Earth grid centre.")
        if site_kind in ("mainland", "island"):
            use &= data["continental"][cells] == (site_kind == "mainland")
            text += f" Selected cells are on {site_kind if site_kind == 'mainland' else 'island'} landmasses."
        indices = cells[use]
        return indices, self._summarize(indices, text), None

    def _example(self, members):
        lat, lon = self.latitude[members], self.longitude[members]
        xyz = sphere_xyz(lat, lon)
        # Maximizing the dot product picks a real cell nearest the vector centre
        # even when a region straddles the antimeridian or curves around water.
        local = int(np.argmax(xyz @ xyz.sum(axis=0)))
        index = members[local]
        chord, town = self.place_tree.query(xyz[local])
        distance = 2 * EARTH_RADIUS_KM * math.asin(min(1, chord / 2))
        name, region, country = self.data["place_names"][town].tolist()
        parts = [name]
        if region and name_key(region) not in (name_key(name), name_key(country)):
            parts.append(region)
        if name != country:
            parts.append(country)
        return {"place": ", ".join(parts), "place_distance_km": round(distance, 1),
                "latitude_deg": round(float(lat[local]), 4), "longitude_deg": round(float(lon[local]), 4),
                "cells": len(members), "elevation_m": int(self.data["elevation_m"][index]),
                "coast_km": round(float(self.data["coast_km"][index]), 1),
                "annual_precip_mm": round(float(self.data["precip_mm"][:, index].sum()), 1)}

    def _summarize(self, indices, criteria):
        n = len(indices)
        group = {"criteria": criteria, "n_cells": n, "n_clusters": 0, "largest_cluster_share": 0.0,
                 "weak": True, "status": "empty", "flags": [], "examples": [], "months": [], "annual_precip_mm": None}
        if not n:
            group["flags"] = ["No Earth cells qualify. This selection supplies no numerical climate estimate."]
            return group
        clusters = _clusters(self.latitude[indices], self.longitude[indices])
        counts = np.bincount(clusters)
        largest = counts.max() / n
        weak = n < 20 or len(counts) < 3 or largest > 0.80
        group.update(n_clusters=len(counts), largest_cluster_share=round(float(largest), 4),
                     weak=bool(weak), status="sparse" if weak else "ok")
        if n < 20:
            group["flags"].append(f"Only {n} Earth cells qualify.")
        if len(counts) < 3:
            group["flags"].append(f"The selection represents {len(counts)} geographic group{'s' if len(counts) != 1 else ''}.")
        if largest > 0.80 and len(counts) > 1:
            group["flags"].append(f"One geographic group supplies {largest:.0%} of the cells.")
        for cluster in np.argsort(-counts, kind="stable")[:EXAMPLE_COUNT]:
            group["examples"].append(self._example(indices[clusters == cluster]))
        metrics = {key: _percentiles(self.data[key][:, indices]) for key in ("high_c", "low_c", "precip_mm")}
        group["months"] = [{"month": i + 1, **{k: values[i] for k, values in metrics.items()}} for i in range(12)]
        annual = self.data["precip_mm"][:, indices].sum(axis=0, dtype=float)
        group["annual_precip_mm"] = _percentiles(annual)[0]
        return group

    def sample(self, latitude_deg, coast_miles, regime="geography", elevation_m=None, *,
               latitude_tolerance_deg=2.0, coast_bounds_km=COAST_BOUNDS_KM, seasonal_ratio=2.0,
               dry_annual_mm=300.0, year_round_month_mm=30.0, exposure=None, coast_orientation=None,
               site_landmass=None):
        """Select Earth cells by geography and summarize an optional fixed-calendar rainfall regime."""
        latitude = _finite(latitude_deg, "Latitude")
        coast_km = _finite(coast_miles, "Coast distance") * 1.609344
        tolerance = _finite(latitude_tolerance_deg, "Latitude tolerance")
        ratio = _finite(seasonal_ratio, "Seasonal ratio")
        dry_limit = _finite(dry_annual_mm, "Annual precipitation threshold")
        monthly_floor = _finite(year_round_month_mm, "Monthly precipitation threshold")
        if not (-90 <= latitude <= 90 and coast_km >= 0 and 0 < tolerance <= 90):
            raise ValueError("Latitude must be within ±90°, the coast distance nonnegative, and latitude tolerance within (0, 90]°.")
        if ratio <= 1 or dry_limit <= 0 or monthly_floor <= 0:
            raise ValueError("Seasonal ratio must exceed 1 and precipitation thresholds must be positive.")
        if regime not in REGIMES:
            raise ValueError(f"Unknown rainfall regime {regime!r}. Choose one of {', '.join(REGIMES)}.")
        bounds = tuple(_finite(v, "Coast band boundary") for v in coast_bounds_km)
        if not bounds or any(v <= 0 for v in bounds) or any(a >= b for a, b in zip(bounds, bounds[1:])):
            raise ValueError("Coast-distance band boundaries must be positive and strictly increasing.")
        index = sum(coast_km > v for v in bounds)
        lower, upper = ((0,) + bounds)[index], (bounds + (None,))[index]
        mask = np.abs(self.latitude - latitude) <= tolerance
        if lower:
            mask &= self.data["coast_km"] > lower
        if upper is not None:
            mask &= self.data["coast_km"] <= upper
        coast_text = (f"up to {upper:g} km" if lower == 0 else
                      f"more than {lower:g} and up to {upper:g} km" if upper is not None else f"more than {lower:g} km")
        elevation = None
        elevation_text = "All elevations."
        if elevation_m is not None:
            if len(elevation_m) != 2:
                raise ValueError("Supply an elevation bracket as [lower, upper] metres.")
            lo, hi = (_finite(v, "Elevation bracket") for v in elevation_m)
            if hi < lo:
                raise ValueError("The lower elevation must be at or below the upper elevation.")
            elevation = [lo, hi]
            elevation_text = f"Earth elevations from {lo:g} to {hi:g} m inclusive."
            mask &= (self.data["elevation_m"] >= lo) & (self.data["elevation_m"] <= hi)
        lat_range = [max(-90.0, latitude - tolerance), min(90.0, latitude + tolerance)]
        criteria = f"Signed latitude from {lat_range[0]:g}° to {lat_range[1]:g}°, {coast_text} from the sea. {elevation_text}"
        cells = np.flatnonzero(mask)
        baseline = self._summarize(cells, criteria)
        if exposure is not None and coast_orientation is not None:
            raise ValueError("Pass either the map exposure or a prevalidated coast direction.")
        reason = "No directional map exposure was supplied."
        if exposure is not None:
            coast_orientation, reason = _map_axis(exposure)
            site_landmass = exposure.get("site_landmass", site_landmass)
        if site_landmass is not None and site_landmass not in ("mainland", "island"):
            raise ValueError("Earth land climate samples require a land site.")
        if coast_orientation is not None and coast_orientation not in QUADRANTS:
            raise ValueError("Coast direction must be NE, SE, SW or NW.")
        preferred = "geography"
        preferred_cells = cells
        directional = None
        if coast_orientation is not None:
            subset, directional, reason = self._match_direction(cells, coast_orientation, site_landmass, lat_range)
            if directional is not None and not directional["weak"]:
                preferred, preferred_cells = "directional", subset
                reason = "The directional set has at least 20 cells in three geographic groups, with no group supplying over 80%."
            elif directional is not None:
                reason = "Directional matches are sparse or geographically concentrated. The rainfall screen uses the broad geography."
        conditioned = None
        if regime != "geography":
            use, description = _rain_screen(regime, self.data["precip_mm"][:, preferred_cells], ratio, dry_limit, monthly_floor)
            parent = "directional coastal matches" if preferred == "directional" else "geographic baseline"
            conditioned = self._summarize(preferred_cells[use], f"Within the {parent}. {description}")
        selection = {"latitude_deg": latitude, "latitude_range": lat_range, "latitude_tolerance_deg": tolerance,
                     "coast_km": round(coast_km, 1), "coast_band_km": [lower, upper], "elevation_m": elevation,
                     "regime": regime, "seasonal_ratio": ratio, "dry_annual_mm": dry_limit,
                     "year_round_month_mm": monthly_floor, "preferred": preferred,
                     "orientation": {"sea_quadrant": coast_orientation, "site_landmass": site_landmass,
                                     "fraction": SECTOR_FRACTION, "radii_km": SECTOR_RADIUS_KM, "detail": reason}}
        reported = conditioned if conditioned is not None else directional if preferred == "directional" else baseline
        return {"status": reported["status"], "index_id": REVISION,
                "period": "1970–2000", "selection": selection, "geography": baseline, "directional": directional,
                "conditioned": conditioned,
                "sources": [*SOURCES, PLACES_SOURCE, SUBDIVISION_SOURCE]}


if __name__ == "__main__":
    print(ReferenceEarth().path)
