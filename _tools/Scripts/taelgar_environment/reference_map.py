"""Map observations for reference predictions, in the MapV4 native pixel frame."""
import math


DIAGRAM_SIZE = (1780, 1376)
DIAGRAM_SCALE = (7.6845, 7.6849)
DIAGRAM_ORIGIN = (608.7, 1426.7)
QUADRANTS = ("NE", "SE", "SW", "NW")
COVER_LAYERS = {"wooded": "forest", "open": "plains", "wetland": "swamp"}


def diagram_at(x, y):
    """Locate the point in the unshifted seasonal chart artwork, before page cropping."""
    u = (x - DIAGRAM_ORIGIN[0]) / DIAGRAM_SCALE[0]
    v = (y - DIAGRAM_ORIGIN[1]) / DIAGRAM_SCALE[1]
    if 0 <= u < DIAGRAM_SIZE[0] and 0 <= v < DIAGRAM_SIZE[1]:
        return [round(u, 3), round(v, 3)]
    return None


def _orientation(exposure):
    if exposure["site_landmass"] not in ("mainland", "island"):
        return None, "The query point is on water."
    sectors = exposure["quadrants"]
    matches = []
    for i, direction in enumerate(QUADRANTS):
        sea = sectors[direction]
        opposite = sectors[QUADRANTS[(i + 2) % 4]]
        if max(sea["unknown"], opposite["unknown"]) > 0.10:
            continue
        score = min(sea["marine"], opposite["mainland"])
        if score >= 0.60:
            matches.append((score, sea["marine"] + opposite["mainland"], direction))
    matches.sort(reverse=True)
    if not matches:
        return None, "No well-sampled quadrant pairs 60% marine area with 60% mainland opposite."
    if len(matches) > 1 and matches[0][0] - matches[1][0] < 0.05:
        directions = " and ".join(m[2] for m in matches if matches[0][0] - m[0] < 0.05)
        return None, f"The {directions} sea quadrants give similar exposure."
    return matches[0][2], "Sea-facing quadrant with substantial mainland opposite, sampled 50–150 km away."


def map_evidence(atlas, x, y, *, cover=False):
    """Return JSON-safe observations, geographic estimates, and unresolved questions.

    The calling CLI owns loading the atlas. It can pass None if the private map
    is unavailable. Cover is opt-in and is read only in that branch.
    """
    x, y = float(x), float(y)
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ValueError("Native map coordinates must be finite.")
    unknown = dict.fromkeys(("elevation_m", "slope_aspect", "barrier_height_m",
                             "river_discharge", "soil_drainage", "sea_temperature_c"))
    if atlas is None:
        return {"status": "unavailable", "point": {"x": x, "y": y, "grid": None},
                "direct": {}, "approximate": {}, "unknown": unknown, "sources": [],
                "reason": "MapV4 basemap unavailable. Set TAELGAR_MAP_PSB to the layered master."}
    site = atlas.site(x, y, vegetation=cover)
    exposure = atlas.exposure(x, y)
    direction, direction_note = _orientation(exposure)
    direct = {"surface": site["surface"]}
    approximate = {key: site[key] for key in ("latitude_deg", "coast_miles", "river_miles", "lake_miles",
                                              "relief", "map_resolution_miles")}
    approximate.update(coast_orientation=direction, coast_orientation_note=direction_note,
                       relief_note="Ink density on the topography layer. Use mapped landforms and atlas descriptions for height and terrain.",
                       exposure=exposure, diagram_xy=diagram_at(x, y))
    step = atlas.metadata["resolution_native_px"]
    col, row = int(x // step), int(y // step)
    direct["feature_ink_in_cell"] = {
        key: bool(atlas._layers[key][row, col] >= 8) for key in ("coast", "river", "lake", "relief")
    }
    if cover:
        direct["cover_ink_in_cell"] = {
            name: bool(atlas._layers[layer][row, col] >= 8) for name, layer in COVER_LAYERS.items()
        }
        approximate["cover_in_neighborhood"] = {name: site[layer] for name, layer in COVER_LAYERS.items()}
    sources = [atlas.metadata["source"], "MapV4 square grid and latitude graticule", "1780 × 1376 seasonal diagram background"]
    return {"status": "ok", "point": {"x": x, "y": y, "grid": site["grid"]}, "direct": direct,
            "approximate": approximate, "unknown": unknown,
            "sources": sources}
