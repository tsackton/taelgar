"""Compare a completed Taelgar annual temperature cycle against Earth climatology.

Baseline and orientation select Earth cells from map geography alone. Rainfall
is an optional, separately labelled sensitivity. Every cell has the same weight.
The grid samples are correlated and their percentiles are descriptive.
"""

import json
import math
from zipfile import BadZipFile

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, QhullError, cKDTree

from .earth_index import (
    BUILD_COMMAND, COORDINATES_ONLY_REVISION, EARTH_RADIUS_KM, EARTH_REVISION,
    LATITUDES, LONGITUDES, PLACES_SOURCE, QUADRANTS, SOURCES, SUBDIVISION_SOURCE,
    UNVERIFIED_SUBDIVISION_REVISION, directory_path, name_key, sphere_xyz,
)


# Wider inland bands allow comparisons among places similarly far from the sea.
COAST_BOUNDS_KM = (30, 120, 300, 650, 1200)
CLUSTER_LINK_KM = 250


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


def _direction(exposure):
    quadrants = exposure.get("quadrants", {})
    candidates = []
    for index, coast in enumerate(QUADRANTS):
        opposite = QUADRANTS[(index + 2) % 4]
        sea = quadrants.get(coast, {})
        land = quadrants.get(opposite, {})
        marine, mainland = sea.get("marine", 0), land.get("mainland", 0)
        if min(marine, mainland) >= 0.60 and max(sea.get("unknown", 0), land.get("unknown", 0)) <= 0.1:
            candidates.append((min(marine, mainland), marine + mainland, index))
    if not candidates:
        return None, None
    index = max(candidates)[2]
    return QUADRANTS[index], QUADRANTS[(index + 2) % 4]


def _terrain(data, coast_km, relief):
    # A neighbourhood of topographic symbols describes terrain roughness. It
    # cannot tell whether the party is at a valley bottom or on the high crest.
    if relief >= 0.30:
        return (data["terrain_range_m"] >= 300,
                "Earth terrain rises or falls at least 300 m across five grid cells. All elevations are eligible.")
    if relief >= 0.12:
        return ((data["terrain_range_m"] >= 150) & (data["terrain_range_m"] <= 900),
                "Earth terrain rises or falls 150–900 m across five grid cells. All elevations are eligible.")
    if coast_km <= 30:
        return (data["elevation_m"] <= 150,
                "The smooth shore is compared with lowlands up to 150 m above sea level.")
    return (data["terrain_range_m"] <= 500,
            "Earth terrain rises or falls at most 500 m across five grid cells. Flat inland plateaus are eligible.")


def _rain_filter(rain_index, data, latitude):
    jja = [5, 6, 7]
    djf = [11, 0, 1]
    summer_months, winter_months = (jja, djf) if latitude >= 0 else (djf, jja)
    summer = float(rain_index[summer_months].mean())
    winter = float(rain_index[winter_months].mean())
    prec = data["prec_mm"]
    total = prec.sum(axis=0)
    dry = rain_index.mean() < 0.25 and max(summer, winter) < 0.48
    if dry:
        return "Dry climate", "Earth annual precipitation is below 300 mm.", total < 300
    difference = abs(summer - winter)
    if difference < 0.12 or max(summer, winter) < 1.5 * min(summer, winter):
        return None, None, None
    summer_wet = summer > winter
    season = "summer" if summer_wet else "winter"
    wet_months, dry_months = (summer_months, winter_months) if summer_wet else (winter_months, summer_months)
    wet_total = prec[wet_months].sum(axis=0)
    dry_total = prec[dry_months].sum(axis=0)
    return (f"{season.capitalize()}-wet climate",
            f"Earth {season} precipitation is at least twice the opposite season’s total and annual precipitation is at least 300 mm.",
            (total >= 300) & (wet_total > 0) & (wet_total >= 2 * dry_total))


def _numeric(value, label):
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f"{label} must be finite.")
    return num


def _measurements(values, targets):
    quantiles = np.percentile(values, (10, 50, 90), axis=1)
    q10, median, q90 = quantiles
    target = targets[:, None]
    ranks = 100 * ((values < target).mean(axis=1) + 0.5 * (values == target).mean(axis=1))
    return [
        {"target": round(float(t), 2), "p10": round(float(lo), 2), "median": round(float(mid), 2),
         "p90": round(float(hi), 2), "percentile": round(float(rank), 1),
         "direction": "below" if t < lo else "above" if t > hi else "inside"}
        for t, lo, mid, hi, rank in zip(targets, q10, median, q90, ranks)
    ]


class EarthReference:
    def __init__(self, directory=None):
        self.directory = directory_path(directory)
        self.path = self.directory / "index.npz"
        try:
            with np.load(self.path, allow_pickle=False) as source:
                self.meta = json.loads(str(source["meta"]))
                if self.meta["revision"] not in (EARTH_REVISION, UNVERIFIED_SUBDIVISION_REVISION, COORDINATES_ONLY_REVISION):
                    raise ValueError("outdated index revision")
                self.data = {key: source[key] for key in source.files if key != "meta"}
            self.index_id = self.meta["index_id"]
            n = len(self.data["row"])
            for key in ("row", "col", "coast_km", "elevation_m", "terrain_range_m", "continental", "sector_cells"):
                if self.data[key].shape != (n,):
                    raise ValueError(f"invalid {key} shape")
            for key in ("marine_hits", "mainland_hits"):
                if self.data[key].shape != (n, 4):
                    raise ValueError(f"invalid {key} shape")
            for key in ("high_c", "low_c", "prec_mm"):
                if self.data[key].shape != (12, n) or not np.isfinite(self.data[key]).all():
                    raise ValueError(f"invalid {key} grid")
            self.latitude = LATITUDES[self.data["row"]]
            self.longitude = LONGITUDES[self.data["col"]]
            self.place_xyz = None
            if self.meta["revision"] != COORDINATES_ONLY_REVISION:
                coords, names = self.data["place_latlon"], self.data["place_names"]
                if (coords.ndim != 2 or not len(coords) or coords.shape[1] != 2
                        or names.shape != (len(coords), 3) or names.dtype.kind != "U"
                        or not np.isfinite(coords).all() or np.any(np.abs(coords) > [90, 180])):
                    raise ValueError("invalid populated-place gazetteer")
                self.place_xyz = sphere_xyz(coords[:, 0], coords[:, 1])
        except (OSError, ValueError, KeyError, IndexError, EOFError, BadZipFile) as exc:
            raise RuntimeError(f"Earth reference unavailable at {self.path}. Run {BUILD_COMMAND} with its source files. ({exc})") from exc

    def _nearby_place(self, member_xyz, lat, lon, center_lat, center_lon):
        if self.place_xyz is None:
            return None
        # A group can curve around a gulf or straddle the antimeridian. Find a
        # real member nearest the centre before attaching a town to its location.
        centre = sphere_xyz(center_lat, center_lon)[0]
        rep = np.argmin(np.linalg.norm(member_xyz - centre, axis=1))
        chord = np.linalg.norm(self.place_xyz - member_xyz[rep], axis=1)
        place = np.argmin(chord)
        distance = 2 * EARTH_RADIUS_KM * math.asin(min(1.0, chord[place] / 2))
        place_lat, place_lon = self.data["place_latlon"][place]
        start, end = math.radians(place_lat), math.radians(lat[rep])
        delta = math.radians(lon[rep] - place_lon)
        east = math.sin(delta) * math.cos(end)
        north = math.cos(start) * math.sin(end) - math.sin(start) * math.cos(end) * math.cos(delta)
        bearing = math.degrees(math.atan2(east, north)) % 360
        compass = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
        name, region, country = self.data["place_names"][place].tolist()
        if self.meta["revision"] == UNVERIFIED_SUBDIVISION_REVISION:
            region = ""
        label = [name]
        if region and name_key(region) not in (name_key(name), name_key(country)):
            label.append(region)
        if name != country:
            label.append(country)
        label = ", ".join(label)
        return {"name": name, "region": region, "country": country, "label": label,
                "distance_km": round(distance, 1),
                "direction_from_place": compass[int((bearing + 22.5) // 45) % 8] if distance >= 0.05 else None,
                "sample_latitude_deg": round(float(lat[rep]), 4), "sample_longitude_deg": round(float(lon[rep]), 4)}

    def _group(self, label, criteria, mask, targets):
        selected = np.flatnonzero(mask)
        lat, lon = self.latitude[selected], self.longitude[selected]
        cl = _clusters(lat, lon)
        regions = []
        for i in np.unique(cl):
            members = cl == i
            member_lat, member_lon = lat[members], lon[members]
            xyz = sphere_xyz(member_lat, member_lon)
            summed = xyz.sum(axis=0)
            center_lat = float(np.mean(member_lat))
            center_lon = math.degrees(math.atan2(summed[1], summed[0]))
            regions.append({"cells": int(members.sum()), "latitude_deg": round(center_lat, 2),
                            "longitude_deg": round(center_lon, 2),
                            "nearby_place": self._nearby_place(xyz, member_lat, member_lon, center_lat, center_lon)})
        regions.sort(key=lambda region: -region["cells"])
        n = len(selected)
        share = regions[0]["cells"] / n if n else 0
        flags = []
        if n < 20:
            flags.append(f"Only {n} Earth grid cells meet these criteria." if n else "No Earth grid cells meet these criteria.")
        if 0 < len(regions) < 3:
            flags.append(f"The sample covers only {len(regions)} geographic group{'s' if len(regions) > 1 else ''}.")
        if len(regions) > 1 and share > 0.70:
            flags.append(f"One geographic group supplies {share:.0%} of the grid cells.")
        result = {"label": label, "criteria": criteria, "n_cells": n, "n_clusters": len(regions),
                  "largest_cluster_share": round(share, 4), "weak": n < 20 or len(regions) < 3 or share > 0.80,
                  "flags": flags, "clusters": regions, "months": []}
        if not n:
            return result
        highs = self.data["high_c"][:, selected].astype(float)
        lows = self.data["low_c"][:, selected].astype(float)
        ranges = highs - lows
        metrics = {key: _measurements(values, targets[key]) for key, values in
                   (("high_c", highs), ("low_c", lows), ("range_c", ranges))}
        result["months"] = [{"month": i + 1, **{k: rows[i] for k, rows in metrics.items()}} for i in range(12)]
        return result

    def check(self, geography, exposure, climate):
        """Return complete monthly comparison groups. No target temperatures select Earth cells."""
        latitude = _numeric(geography["latitude_deg"], "Latitude")
        coast_km = _numeric(geography["coast_miles"], "Coast distance") * 1.609344
        relief = _numeric(geography["relief"], "Relief")
        if coast_km < 0 or not 0 <= relief <= 1:
            raise ValueError("Coast distance must be nonnegative and the map relief index must be between 0 and 1.")
        if not self.meta["south"] <= latitude - 2 < latitude + 2 <= self.meta["north"]:
            raise ValueError(f"The Earth index lacks the full ±2° window for {latitude:g}°. Rebuild with {BUILD_COMMAND} --south and --north covering it.")
        annual = climate["annual_cycle"]
        if len(annual) != 12:
            raise ValueError("Earth comparison needs the twelve-month climate cycle in January–December order.")
        targets = {k: np.array([_numeric(m["temperature"][k], k) for m in annual]) for k in ("high_c", "low_c")}
        targets["range_c"] = np.round(targets["high_c"] - targets["low_c"], 6)
        if (targets["range_c"] < 0).any():
            raise ValueError("A monthly high falls below its low.")
        rain_index = np.array([_numeric(m["rain_index"], "Rain index") for m in annual])
        if ((rain_index < 0) | (rain_index > 1)).any():
            raise ValueError("Rain indices must be between 0 and 1.")
        selected_band = sum(coast_km > boundary for boundary in COAST_BOUNDS_KM)
        lower = ((0,) + COAST_BOUNDS_KM)[selected_band]
        upper = (COAST_BOUNDS_KM + (None,))[selected_band]
        sea, mainland = _direction(exposure)
        site_kind = exposure.get("site_landmass")
        terrain, assumption = _terrain(self.data, coast_km, relief)
        baseline = terrain & (abs(self.latitude - latitude) <= 2) & (self.latitude * latitude >= 0)
        if lower:
            baseline &= self.data["coast_km"] > lower
        if upper is not None:
            baseline &= self.data["coast_km"] <= upper
        if site_kind == "island":
            baseline &= ~self.data["continental"]
        distance_text = f"{lower}–{upper} km from the sea" if upper is not None else f"more than {lower} km from the sea"
        criteria = f"Land within 2° of the site’s latitude in the same hemisphere, {distance_text}. {assumption}"
        if site_kind == "island":
            criteria += " The site is on an island, so continental Earth cells are excluded."
        groups = {"baseline": self._group("Geographic baseline", criteria, baseline, targets)}
        preferred = "baseline"
        preferred_mask = baseline
        if sea is not None and site_kind in ("mainland", "island"):
            marine_i, land_i = QUADRANTS.index(sea), QUADRANTS.index(mainland)
            totals = self.data["sector_cells"].astype(np.int32)
            orientation = (baseline & (totals > 0)
                           & (5 * self.data["marine_hits"][:, marine_i].astype(np.int32) >= 3 * totals)
                           & (5 * self.data["mainland_hits"][:, land_i].astype(np.int32) >= 3 * totals))
            if site_kind == "mainland":
                orientation &= self.data["continental"]
            clause = (f"Within the baseline, at least 60% sea to the {sea} and 60% continental land to the {mainland}, "
                      "50–150 km from the site. This comparison is preferred when at least 20 cells in two or more geographic groups qualify.")
            groups["orientation"] = self._group("Matching coast orientation", clause, orientation, targets)
            if groups["orientation"]["n_cells"] >= 20 and groups["orientation"]["n_clusters"] >= 2:
                preferred, preferred_mask = "orientation", orientation
        name, rain_criteria, rain = _rain_filter(rain_index, self.data, latitude)
        if rain is not None:
            groups["rainfall"] = self._group(name, f"Among cells from the {groups[preferred]['label'].lower()}. {rain_criteria}",
                                            preferred_mask & rain, targets)
        if coast_km > 30 or relief >= 0.12:
            groups["elevation"] = self._group("Elevation sensitivity", "Baseline cells at or above 1,000 m. The map gives no exact site altitude.",
                                              baseline & (self.data["elevation_m"] >= 1000), targets)
        sources = SOURCES if self.place_xyz is None else [*SOURCES, PLACES_SOURCE]
        if self.meta["revision"] == EARTH_REVISION:
            sources = [*sources, SUBDIVISION_SOURCE]
        return {"status": "ok", "index_id": self.index_id, "period": self.meta["period"], "sources": sources,
                "geography": {"latitude_deg": latitude, "latitude_range": [max(0,latitude-2) if latitude>0 else latitude-2,
                                                                          min(0,latitude+2) if latitude<0 else latitude+2],
                              "coast_km": round(coast_km, 1), "coast_band_km": [lower, upper],
                              "relief": relief, "elevation_assumption": assumption,
                              "sea_quadrant": sea, "mainland_quadrant": mainland},
                "preferred": preferred, "groups": groups}
