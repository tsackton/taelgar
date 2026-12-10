"""Gather map observations, circulation references and Earth climatology for a DM or skill."""
import math
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from .earth_index import LATITUDES, LONGITUDES, SOURCES, _raster, directory_path
from .paths import CLIMATE_MAPS, VAULT
from .reference_earth import ReferenceEarth, REGIMES
from .reference_map import map_evidence

REFERENCE = VAULT / "Background/Climate and Environment/Prediction Model"
CIRCULATION_NOTE = "Regional circulation lookup.md"
CIRCULATION_DRAWING = Path(__file__).with_name("Prediction circulation areas.svg")
BACKGROUND = "Continental background"
EVIDENCE_GUIDANCE = (
    "The regional label locates the point on a sketched circulation diagram. Use the atlas, "
    "landforms and upwind terrain to place any climate boundary. Numerical tables in this packet "
    "describe Earth. A sample filtered for rainfall assumes that rainfall regime."
)


def earth_points(coordinates, directory=None):
    """Read the containing 10′ WorldClim cells directly, independently of Taelgar's cohorts."""
    sites = []
    for latitude, longitude in coordinates:
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError("Earth coordinates require latitude within ±90° and longitude within ±180°.")
        # Both spellings of the antimeridian refer to the same cell. WorldClim
        # rows run north to south. At the south pole the final row is inclusive.
        row = min(len(LATITUDES) - 1, math.floor((90 - latitude) * 6))
        col = math.floor((longitude + 180) * 6) % len(LONGITUDES)
        sites.append((row, col, {
            "product": "earth_grid_normals", "status": "ok", "period": "1970–2000",
            "requested": {"latitude_deg": latitude, "longitude_deg": longitude},
            "cell": {"latitude_deg": round(float(LATITUDES[row]), 5),
                     "longitude_deg": round(float(LONGITUDES[col]), 5), "resolution_arcmin": 10},
            "method": "Monthly WorldClim 2.1 land normals from the grid cell containing the supplied coordinates.",
            "sources": [SOURCES[0]], "months": [{"month": m} for m in range(1, 13)]
        }))
    if not sites:
        return []
    source = directory_path(directory) / "sources"
    for variable, key in (("elev", "elevation_m"), ("tmax", "high_c"), ("tmin", "low_c"), ("prec", "precip_mm")):
        if all(record["status"] == "unavailable" for _, _, record in sites):
            break
        with ZipFile(source / f"wc2.1_10m_{variable}.zip") as archive:
            for month in ([None] if variable == "elev" else range(1, 13)):
                image, missing = _raster(archive, variable, month)
                for row, col, record in sites:
                    if record["status"] != "ok":
                        continue
                    value = float(image[row, col])
                    if value == missing or not math.isfinite(value):
                        record.update(status="unavailable", months=[],
                                      reason="WorldClim has incomplete land data for this cell.")
                    elif variable == "elev":
                        record["cell"][key] = int(value)
                    else:
                        record["months"][month - 1][key] = round(value, 2)
    return [record for _, _, record in sites]


def _table(path, headings):
    """Read a named, ordinary Markdown table. Fail visibly on an incomplete edit."""
    lines = path.read_text(encoding="utf-8").splitlines()
    rows = {}
    reading = False
    for line in lines:
        if not line.strip().startswith("|"):
            if reading:
                break
            continue
        cells = [v.strip().strip("`") for v in line.strip().strip("|").split("|")]
        if not reading:
            reading = cells == headings
            continue
        if all(v and not v.strip(":- ") for v in cells):
            continue
        if len(cells) != len(headings) or not all(cells) or cells[0] in rows:
            raise ValueError(f"Invalid or repeated row in {path.name}: {line}")
        rows[cells[0]] = dict(zip(headings[1:], cells[1:]))
    if not rows:
        raise ValueError(f"Missing table '{headings[0]}' in {path.name}.")
    return rows


def _areas(svg, group_name, allowed):
    ns = {"s": "http://www.w3.org/2000/svg"}
    group = svg.find(f".//s:g[@id='{group_name}']", ns)
    if group is None:
        raise ValueError(f"Circulation map is missing '{group_name}'.")
    areas = []
    for polygon in group.findall("s:polygon", ns):
        name = polygon.findtext("s:title", namespaces=ns)
        if name not in allowed:
            raise ValueError(f"Circulation map names a missing {group_name} row: {name!r}.")
        vertices = [tuple(map(float, pair.split(","))) for pair in polygon.attrib["points"].split()]
        if len(vertices) < 3 or any(len(pair) != 2 or not all(map(math.isfinite, pair)) for pair in vertices):
            raise ValueError(f"Invalid polygon for {name}.")
        areas.append((name, vertices))
    return areas


def _position(x, y, vertices):
    inside = False
    distance = math.inf
    for (ax, ay), (bx, by) in zip(vertices, vertices[1:] + vertices[:1]):
        dx, dy = bx - ax, by - ay
        if dx == dy == 0:
            continue
        if (ay > y) != (by > y) and x < ax + dx * (y - ay) / dy:
            inside = not inside
        along = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        distance = min(distance, math.hypot(x - ax - along * dx, y - ay - along * dy))
    return inside, distance


class ClimateReference:
    def __init__(self, folder=REFERENCE, earth=None):
        self.earth = earth
        model_path = folder / CIRCULATION_NOTE
        self.systems = _table(model_path, ["System", "Northern summer", "Northern winter", "Earth rainfall comparison"])
        self.effects = _table(model_path, ["Effect", "Prediction consequence"])
        if BACKGROUND not in self.systems or any(
            row["Earth rainfall comparison"] not in REGIMES for row in self.systems.values()
        ):
            raise ValueError(f"Check the background and rainfall comparisons in {CIRCULATION_NOTE}.")
        settings = _table(model_path, ["Setting", "Value", "Meaning"])
        def setting(name):
            if name not in settings:
                raise ValueError(f"Missing setting in {CIRCULATION_NOTE}: {name}")
            return settings[name]["Value"]
        self.earth_options = {
            "latitude_tolerance_deg": float(setting("Latitude tolerance (degrees)")),
            "coast_bounds_km": tuple(map(float, setting("Coast-distance boundaries (km)").split(","))),
            "seasonal_ratio": float(setting("Wet-season ratio")),
            "dry_annual_mm": float(setting("Dry annual precipitation (mm)")),
            "year_round_month_mm": float(setting("Year-round monthly precipitation floor (mm)")),
        }
        self.edge = float(setting("Boundary uncertainty (diagram pixels)"))
        self.elevations = {name: tuple(map(float, setting(name).split(",")))
                           for name in ("Lowland sensitivity (m)", "Upland sensitivity (m)")}
        if not math.isfinite(self.edge) or self.edge < 0:
            raise ValueError("Boundary uncertainty must be finite and nonnegative.")
        svg = ET.parse(CIRCULATION_DRAWING).getroot()
        self.areas = _areas(svg, "systems", self.systems)
        self.overlays = _areas(svg, "departures", self.effects)
        if {name for name, _ in self.areas} != set(self.systems) - {BACKGROUND}:
            raise ValueError("Each regional circulation system needs a corresponding map area.")
        if {name for name, _ in self.overlays} != set(self.effects):
            raise ValueError("Each regional departure needs a corresponding map area.")

    def circulation(self, diagram_xy):
        systems, effects = {}, {}
        if diagram_xy is not None:
            for name, outline in self.areas:
                inside, distance = _position(*diagram_xy, outline)
                if inside or distance <= self.edge:
                    systems[name] = "interior" if inside and distance > self.edge else "near boundary"
            for name, outline in self.overlays:
                inside, distance = _position(*diagram_xy, outline)
                if inside or distance <= self.edge:
                    effects[name] = {"location": "inside sketched extent" if inside else "near sketched edge",
                                     "consequence": self.effects[name]["Prediction consequence"]}
        if len(systems) == 1 and "interior" in systems.values():
            selected = next(iter(systems))
            status = "regional"
        else:
            selected = BACKGROUND
            status = ("transition" if systems else
                      "outside circulation diagram" if diagram_xy is None else "unassigned area")
        records = {name: {**self.systems[name], "location": location} for name, location in systems.items()}
        if selected not in records:
            records[selected] = {**self.systems[selected], "location": "background"}
        return {"system": selected, "status": status, "systems": records, "departures": effects}

    def evidence(self, atlas, x, y, elevation_m=None, *, cover=False, include_earth=True):
        evidence = map_evidence(atlas, x, y, cover=cover)
        if evidence["status"] != "ok":
            raise ValueError(evidence["reason"])
        geo = evidence["approximate"]
        circulation = self.circulation(geo["diagram_xy"])
        result = {"product": "taelgar_climate_evidence", "interpretation": EVIDENCE_GUIDANCE,
                  "map": evidence, "circulation": circulation, "earth": None, "earth_comparison": None,
                  "elevation_sensitivity": []}
        if not include_earth:
            result["numerical_status"] = "Earth comparisons were omitted for this map-only query."
            return result
        if evidence["direct"]["surface"] != "land":
            result["numerical_status"] = "Open water. The available Earth temperature and precipitation normals cover land."
            return result
        if self.earth is None:
            self.earth = ReferenceEarth()
        earth = self.earth
        mode = self.systems[circulation["system"]]["Earth rainfall comparison"]
        options = {**self.earth_options, "coast_orientation": geo["coast_orientation"],
                   "site_landmass": geo["exposure"]["site_landmass"]}
        sample = earth.sample(geo["latitude_deg"], geo["coast_miles"], regime=mode, elevation_m=elevation_m, **options)
        result["earth"] = sample
        preferred = sample["selection"]["preferred"]
        if sample["conditioned"] and sample["conditioned"]["n_cells"]:
            selected = "conditioned"
        else:
            selected = preferred
        if sample[selected]["n_cells"]:
            result["earth_comparison"] = selected
        if result["earth_comparison"] is None:
            status = "No Earth cells meet the geographic and elevation criteria."
        elif sample["conditioned"] is not None and not sample["conditioned"]["n_cells"]:
            status = "No Earth cells match the regional rainfall criterion. The table uses the geographic comparison."
        elif selected == "conditioned":
            status = ("This Earth group was selected to fit the sketched region's rainfall pattern. "
                      "Its values illustrate conditions if that pattern reaches the site.")
        else:
            status = "Earth cells selected by geography. The regional account supplies the Taelgar seasonal context."
        result["numerical_status"] = status
        if elevation_m is None:
            # Hold the main selection criteria fixed. A sparse directional scenario
            # cannot silently widen to different coasts and still isolate height.
            for name, limits in self.elevations.items():
                scenario = earth.sample(geo["latitude_deg"], geo["coast_miles"], regime=mode,
                                        elevation_m=limits, **options)
                key = selected
                comparable = key != "conditioned" or scenario["selection"]["preferred"] == preferred
                group = scenario.get(key) if comparable else None
                result["elevation_sensitivity"].append({
                    "scenario": name, "elevation_m": limits,
                    "group": group if group and group["n_cells"] else None,
                    "reason": "" if comparable else "The eligible coastal sample changed. A like-for-like comparison is unavailable."
                })
        return result

    def predict(self, atlas, x, y, elevation_m=None):
        """Legacy API. 'estimate' names the Earth selection used in the original report."""
        result = self.evidence(atlas, x, y, elevation_m)
        result["estimate"] = result["earth_comparison"]
        return result
