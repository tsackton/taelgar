"""Read the working climate reference and interpret its circulation drawing."""
import math
import xml.etree.ElementTree as ET
from pathlib import Path

from .reference_earth import ReferenceEarth, REGIMES
from .reference_map import map_evidence

REFERENCE = Path(__file__).resolve().parents[2] / "Background/Climate and Environment/Prediction Reference"
BACKGROUND = "Continental background"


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
        model_path = folder / "Seasonal circulation.md"
        self.systems = _table(model_path, ["System", "Northern summer", "Northern winter", "Earth rainfall comparison"])
        self.effects = _table(model_path, ["Effect", "Prediction consequence"])
        if BACKGROUND not in self.systems or any(
            row["Earth rainfall comparison"] not in REGIMES for row in self.systems.values()
        ):
            raise ValueError("Check the background and rainfall comparisons in Seasonal circulation.md.")
        settings = _table(folder / "Climate at a point.md", ["Setting", "Value", "Meaning"])
        def setting(name):
            if name not in settings:
                raise ValueError(f"Missing setting in Climate at a point.md: {name}")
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
        svg = ET.parse(folder / "Circulation areas.svg").getroot()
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

    def predict(self, atlas, x, y, elevation_m=None):
        evidence = map_evidence(atlas, x, y)
        if evidence["status"] != "ok":
            raise ValueError("The basemap is unavailable; no point prediction can be made.")
        geo = evidence["approximate"]
        circulation = self.circulation(geo["diagram_xy"])
        result = {"map": evidence, "circulation": circulation, "earth": None, "estimate": None,
                  "elevation_sensitivity": []}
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
            result["estimate"] = selected
        if result["estimate"] is None:
            status = "No Earth cells meet the geographic and elevation criteria."
        elif sample["conditioned"] is not None and not sample["conditioned"]["n_cells"]:
            status = "No Earth cells match the regional rainfall criterion. Showing the geographic estimate."
        elif selected == "conditioned":
            status = "Earth sample conditioned on the regional rainfall pattern."
        else:
            status = "Geographic Earth estimate. The seasonal account gives additional qualitative context."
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
