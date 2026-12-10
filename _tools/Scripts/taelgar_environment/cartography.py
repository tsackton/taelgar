"""Read geographic evidence from the layered world map in its native pixel frame.

The cache contains artwork, never written descriptions or climate assignments.
A 4 × 4 native pixel cell spans 2.4 miles on the current master. Feature
distances are estimates at that resolution. Relief/cover indices summarize
local drawn ink and do not measure elevation or percentage ground cover.
The Photoshop layer names "plains" and "forest" denote open or partly open
ground and areas with trees. Neither layer identifies a biome or tree species.
"""
from functools import cached_property, lru_cache
import hashlib
import importlib.util
import json
import logging
import math
import os
from pathlib import Path
import re
import tempfile

import numpy as np
import yaml
from PIL import Image, ImageChops, ImageDraw
from scipy.ndimage import binary_fill_holes, label
from scipy.spatial import cKDTree

from .paths import LOCAL, VAULT, local_path

STEP = 4
CACHE_VERSION = 1
KM_PER_MILE = 1.609344
MAINLAND_AREA_KM2 = 8_000_000
EXPOSURE_SURFACES = ("marine", "mainland", "island", "lake", "unknown")
CHANNELS = {
    "coast": "coastline/coastline_VEC",
    "river": "rivers/rivers",
    "lake": "rivers/lakes",
    "relief": "topography",
    "forest": "forest",
    "swamp": "swamp",
    "plains": "plains",
}


@lru_cache(maxsize=1)
def _coordinates():
    root = local_path("map_core", VAULT.parent / "taelgarverse-core")
    path = root / "scripts/map-export/map_coordinates.py"
    if not path.is_file():
        raise FileNotFoundError(f"Missing {path}. Set map_core in ~/.taelgar/climate.toml or "
                                "TAELGAR_MAP_CORE to the taelgarverse-core checkout.")
    spec = importlib.util.spec_from_file_location("environment_core_coordinates", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "point_for_square") or "milesPerPixel" not in module.GEOMETRY:
        raise RuntimeError(f"Update the taelgarverse-core checkout at {root} to use the shared square grid.")
    return module


def point_for_square(locator):
    return _coordinates().point_for_square(locator)


def square_at(x, y, *, fine=False):
    return _coordinates().square_at(x, y, fine=fine)


GAZETTEER = VAULT / "Gazetteer"


def _frontmatter(lines, loader):
    if next(lines, "").strip() != "---":
        return {}
    header = []
    for line in lines:
        if line.strip() in ("---", "..."):
            break
        header.append(line)
    else:
        return {}
    try:
        metadata = yaml.load("".join(header), Loader=loader)
    except yaml.YAMLError:
        return {}  # One malformed note should not suppress valid aliases elsewhere.
    return metadata if isinstance(metadata, dict) else {}


def _note_names(path):
    """Look only at frontmatter when resolving a display name or alias."""
    with path.open(encoding="utf-8-sig") as handle:
        metadata = _frontmatter(handle, yaml.BaseLoader)
    aliases = metadata.get("aliases", [])
    if not isinstance(aliases, list):
        aliases = [aliases]
    return [v.casefold() for v in [metadata.get("name"), *aliases] if isinstance(v, str)]


class _MapLoader(yaml.SafeLoader):
    """Read map data without accepting duplicate keys or YAML aliases."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise yaml.YAMLError("Aliases are not supported in map metadata")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep=deep)
        if len(result) != len(node.value):
            raise yaml.YAMLError("Duplicate map metadata key")
        return result


class _MapV2Loader(_MapLoader):
    """Limit v2 to YAML 1.2 core scalar resolution."""
    yaml_implicit_resolvers = {}

    def compose_document(self):
        event = self.peek_event()
        if event.version or event.tags:
            raise yaml.YAMLError("YAML directives are unsupported in map metadata v2")
        return super().compose_document()

    def compose_node(self, parent, index):
        if getattr(self.peek_event(), "tag", None):
            raise yaml.YAMLError("Explicit YAML tags are unsupported in map metadata v2")
        return super().compose_node(parent, index)

    def construct_yaml_int(self, node):
        value = self.construct_scalar(node)
        if value.startswith(("0x", "0o")):
            return int(value, 0)
        return int(value, 10)


_YAML_TAG = "tag:yaml.org,2002:"
_MapV2Loader.add_implicit_resolver(_YAML_TAG + "null", re.compile(r"^(?:~|null|Null|NULL)?$"), "~nN")
_MapV2Loader.add_implicit_resolver(_YAML_TAG + "null", re.compile(r"^$"), [""])
_MapV2Loader.add_implicit_resolver(_YAML_TAG + "bool", re.compile(r"^(?:[Tt]rue|TRUE|[Ff]alse|FALSE)$"), "tTfF")
_MapV2Loader.add_implicit_resolver(
    _YAML_TAG + "int", re.compile(r"^(?:[-+]?[0-9]+|0x[0-9a-fA-F]+|0o[0-7]+)$"), "-+0123456789")
_MapV2Loader.add_implicit_resolver(
    _YAML_TAG + "float",
    re.compile(r"^(?:[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?"
               r"|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$"),
    "-+.0123456789")
_MapV2Loader.add_constructor(_YAML_TAG + "int", _MapV2Loader.construct_yaml_int)


def _mask_examples(text):
    """Keep example markers in Markdown code, frontmatter and HTML comments inert."""
    def blank(match):
        return re.sub(r"[^\r\n]", " ", match[0])

    text = re.sub(r"\A---[ \t]*\n.*?^(?:---|\.\.\.)[ \t]*(?:\n|$)", blank, text, flags=re.M | re.S)
    text = re.sub(r"<!--.*?(?:-->|$)", blank, text, flags=re.S)
    fence = None
    lines = []
    for line in text.splitlines(keepends=True):
        content = re.sub(r"^(?: {0,3}>[ \t]?)* {0,3}", "", line)
        candidate = re.match(r"`{3,}|~{3,}", content)
        if fence:
            if candidate and candidate[0].startswith(fence) and not content[candidate.end():].strip():
                fence = None
            lines.append(re.sub(r"[^\r\n]", " ", line))
            continue
        if candidate:
            fence = candidate[0]
            lines.append(re.sub(r"[^\r\n]", " ", line))
            continue
        lines.append(re.sub(r"(`+)[^`\n]*?\1", blank, line))
    return "".join(lines)


_STRUCTURED_MARKER = re.compile(r"%%\^([^%\r\n]+)%%")
_MAP_MARKER = re.compile(_STRUCTURED_MARKER.pattern + "|%%")


def _map_block(text):
    masked = _mask_examples(text)
    blocks = []
    end = 0
    while marker := _MAP_MARKER.search(masked, end):
        name = (marker[1] or "").strip().lower()
        if not name:
            end = masked.find("%%", marker.end())
            if end < 0:
                break
            end += 2
            continue
        closing = _STRUCTURED_MARKER.search(masked, marker.end())
        if not closing or closing[1].strip().lower() != "end":
            raise ValueError("Invalid structured comment")
        end = closing.end()
        if name == "metadata:map" or name.startswith("metadata:map:"):
            blocks.append((name, text[marker.end():closing.start()]))
    if len(blocks) != 1:
        raise ValueError("Expected one map metadata block")
    name, payload = blocks[0]
    if name not in ("metadata:map:v1", "metadata:map:v2") or len(payload) > 262144:
        raise ValueError("Unsupported map metadata block")
    return int(name[-1]), payload


def _field_node(node, field):
    if isinstance(node, yaml.MappingNode):
        return next((value for key, value in node.value if key.value == field), None)


def _fields(value, allowed):
    return isinstance(value, dict) and set(value) <= set(allowed)


def _locator(value, node, map_id, *, square_only=False):
    if map_id == "world" and isinstance(value, str) and value == value.strip() and node.style in ("'", '"'):
        point_for_square(value)
        return value
    if not square_only and isinstance(value, dict) and set(value) == {"x", "y"}:
        point = value["x"], value["y"]
        if all(type(axis) in (int, float) and 0 <= axis < math.inf for axis in point):
            if map_id == "world":
                square_at(*point)
            return point
    raise ValueError("Invalid map locator")


_MAP_FIELDS = ("map", "locator", "importance", "symbol", "label", "endpoints")
_MAP_SYMBOLS = ("auto", "square", "open-square", "diagonal-square", "crossed-square", "dot", "triangle", "gate")


def _v2_locators(data, node, place_type):
    if not _fields(data, ("locations",)) or not isinstance(data.get("locations"), list) or not data["locations"]:
        raise ValueError("Expected a nonempty locations list")
    found = {}
    for entry, entry_node in zip(data["locations"], _field_node(node, "locations").value):
        if not _fields(entry, _MAP_FIELDS):
            raise ValueError("Unknown map location fields")
        map_id = entry.get("map")
        if not isinstance(map_id, str) or not map_id.strip() or map_id != map_id.strip() or map_id in found:
            raise ValueError("Expected a unique map name")
        locator = _locator(entry["locator"], _field_node(entry_node, "locator"), map_id) if entry.get("locator") is not None else None
        found[map_id] = locator
        if entry.get("importance", "local") not in ("world", "continent", "regional", "realm", "local", "detail"):
            raise ValueError("Invalid map importance")
        if "symbol" in entry and (entry["symbol"] not in _MAP_SYMBOLS or not isinstance(locator, tuple)):
            raise ValueError("Map symbol requires an exact locator")
        if "label" in entry:
            label_value = entry["label"]
            if _fields(label_value, ("at", "angle")) and "at" in label_value:
                _locator(label_value["at"], _field_node(_field_node(entry_node, "label"), "at"), map_id)
                angle = label_value.get("angle", 0)
                if type(angle) not in (int, float) or not -90 <= angle <= 90:
                    raise ValueError("Label angle must be a number between -90 and 90 degrees")
            elif label_value is not True or locator is None:
                raise ValueError("Map label requires a position")
        if "endpoints" in entry:
            _validate_endpoints(entry["endpoints"], _field_node(entry_node, "endpoints"), map_id, place_type)
    return found


def _validate_endpoints(endpoints, node, map_id, place_type):
    if not isinstance(endpoints, list) or len(endpoints) != 2 or not all(
            _fields(endpoint, ("role", "feature", "locator")) for endpoint in endpoints):
        raise ValueError("Expected two endpoint dictionaries")
    roles = [endpoint.get("role") for endpoint in endpoints]
    river = "source" in roles and "outlet" in roles
    road = all("role" not in endpoint for endpoint in endpoints)
    if not (road or river) or (place_type == "road" and not road) or (place_type == "waterway" and not river):
        raise ValueError("Invalid map endpoint roles")
    for endpoint, endpoint_node in zip(endpoints, node.value):
        if "feature" in endpoint and (not isinstance(endpoint["feature"], str) or not endpoint["feature"].strip()):
            raise ValueError("Expected a named endpoint feature")
        if endpoint.get("locator") is not None:
            _locator(endpoint["locator"], _field_node(endpoint_node, "locator"), map_id)


def _world_locator(text, place_type):
    version, payload = _map_block(text)
    loader = (_MapV2Loader if version == 2 else _MapLoader)(payload)
    try:
        node = loader.get_single_node()
        data = loader.construct_document(node) if node is not None else None
    finally:
        loader.dispose()
    if version == 2:
        return _v2_locators(data, node, place_type).get("world")

    locations = data.get("locations") if isinstance(data, dict) else None
    if place_type in ("road", "waterway") or not isinstance(locations, list) or len(locations) != 1:
        return None
    entry = locations[0]
    if not isinstance(entry, dict) or entry.get("map") != "world" or entry.get("role") or entry.get("feature"):
        return None
    entry_node = _field_node(node, "locations").value[0]
    return _locator(entry.get("locator"), _field_node(entry_node, "locator"), "world", square_only=True)


def place_point(name, gazetteer=None):
    """Return the note name, native point and optional square used to locate it."""
    root = GAZETTEER if gazetteer is None else gazetteer
    wanted = name.strip().casefold()
    notes = sorted(root.rglob("*.md"))
    matches = [p for p in notes if wanted == p.stem.casefold()
               or wanted == p.relative_to(root).with_suffix("").as_posix().casefold()]
    if not matches:
        matches = [p for p in notes if wanted in _note_names(p)]
    if not matches:
        raise ValueError(f"No Gazetteer place named {name!r}. Supply its note name, a square address or native X/Y.")
    if len(matches) > 1:
        paths = ", ".join(p.relative_to(root).with_suffix("").as_posix() for p in matches)
        raise ValueError(f"Ambiguous place {name!r}. Use a Gazetteer-relative name: {paths}.")
    note = matches[0]
    text = note.read_text(encoding="utf-8-sig")
    header = _frontmatter(iter(text.splitlines(keepends=True)), yaml.BaseLoader)
    try:
        locator = _world_locator(text, header.get("typeOf"))
        if isinstance(locator, str):
            return note.stem, point_for_square(locator), locator
        if locator is not None:
            return note.stem, locator, None
    except (ValueError, yaml.YAMLError):
        pass
    raise ValueError(f"{note.stem} has no usable single world-map location. Supply --grid ADDRESS or --point X Y.")


def _get_layer(document, path):
    parent = document
    for name in path.split("/"):
        matches = [item for item in parent if item.name == name]
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one Photoshop layer at {path}")
        parent = matches[0]
    return parent


def _land_mask(layer, size, native_size):
    """Fill closed coastline rings. Some Photoshop open paths repeat their first anchor."""
    vector = layer.vector_mask
    if not vector or vector.inverted or vector.disabled or vector.initial_fill_rule:
        raise ValueError("Unrecognized world coastline vector mask")
    mask = Image.new("1", size)
    scale = np.array(native_size) / STEP
    for ring in vector.paths:
        if not ring:
            continue
        if not ring.is_closed() and not np.allclose(ring[0].anchor, ring[-1].anchor, atol=1e-6):
            raise ValueError("Coastline contains an open ring. Check the master before rebuilding.")
        points = []
        for start, end in zip(ring, list(ring[1:]) + [ring[0]]):
            a, b, c, d = (np.asarray(v[::-1]) * scale for v in (
                start.anchor, start.leaving, end.preceding, end.anchor))
            # Sample each cubic finely enough that detailed headlands survive reduction.
            length = np.linalg.norm(b-a) + np.linalg.norm(c-b) + np.linalg.norm(d-c)
            steps = max(1, math.ceil(length / 2))
            for i in range(steps):
                t = i / steps
                s = 1-t
                point = s**3*a + 3*s*s*t*b + 3*s*t*t*c + t**3*d
                points.append(tuple(point))
        if len(points) < 3:
            continue
        xy = np.asarray(points)
        x0, y0 = np.maximum(0, np.floor(xy.min(0)).astype(int))
        x1, y1 = np.minimum(size, np.ceil(xy.max(0)).astype(int) + 1)
        if x1 <= x0 or y1 <= y0:
            continue
        local = Image.new("1", (x1-x0, y1-y0))
        ImageDraw.Draw(local).polygon([(x-x0, y-y0) for x, y in points], fill=1)
        box = (x0, y0, x1, y1)
        mask.paste(ImageChops.logical_xor(mask.crop(box), local), box)
    return np.array(mask, dtype=np.uint8) * 255


def _ink(layer, size):
    # Align the layer origin to the common reduction grid, including padded margins.
    image = layer.topil(-1, apply_icc=False)
    if image is None:
        raise ValueError(f"Missing saved transparency channel for {layer.name}")
    result = Image.new("L", size)
    dx, dy = layer.left % STEP, layer.top % STEP
    if dx or dy:
        aligned = Image.new("L", (image.width + dx, image.height + dy))
        aligned.paste(image, (dx, dy))
        image = aligned
    result.paste(image.reduce(STEP), (layer.left // STEP, layer.top // STEP))
    return np.asarray(result)


def _extract(source):
    from psd_tools import PSDImage
    logging.getLogger("psd_tools.psd.tagged_blocks").setLevel(logging.ERROR)
    document = PSDImage.open(source, max_alloc_bytes=8 * 1024**3)
    native = (document.width, document.height)
    size = tuple(math.ceil(n / STEP) for n in native)
    layers = {name: _get_layer(document, path) for name, path in CHANNELS.items()}
    arrays = {name: _ink(layer, size) for name, layer in layers.items()}
    arrays["land"] = _land_mask(layers["coast"], size, native)
    # Enclosed lake shorelines and filled lake polygons both count as open water.
    arrays["lake_water"] = binary_fill_holes(arrays["lake"] >= 32).astype(np.uint8) * 255
    return arrays, {"native_size": native}


class MapAtlas:
    def __init__(self, cache_dir=None):
        self.source = local_path("map_psb")
        self.cache_path = self._source_cache(cache_dir)
        with np.load(self.cache_path, allow_pickle=False) as data:
            self.metadata = json.loads(str(data["meta"]))
            if self.metadata["cache_version"] != CACHE_VERSION:
                raise ValueError(f"Unsupported map layer version in {self.cache_path}.")
            self._layers = {key: data[key] for key in data.files if key != "meta"}
        self.width, self.height = self.metadata["native_size"]
        self._trees = {}

    @cached_property
    def miles_per_pixel(self):
        return _coordinates().GEOMETRY["milesPerPixel"]

    def _source_cache(self, cache_dir):
        directory = Path(cache_dir).expanduser() if cache_dir else local_path("env_cache", LOCAL / "terrain")
        try:
            before = self.source.stat()
        except FileNotFoundError:
            raise FileNotFoundError(f"Missing {self.source}. Set map_psb in ~/.taelgar/climate.toml "
                                    "or TAELGAR_MAP_PSB to the layered master.") from None
        identity = f"{CACHE_VERSION}:{self.source.resolve()}:{before.st_size}:{before.st_mtime_ns}"
        key = hashlib.sha256(identity.encode()).hexdigest()[:20]
        cache_path = directory / f"cartography-{key}.npz"
        if not cache_path.exists():
            directory.mkdir(parents=True, exist_ok=True)
            channels, meta = _extract(self.source)
            after = self.source.stat()
            if (after.st_size, after.st_mtime_ns) != (before.st_size, before.st_mtime_ns):
                raise RuntimeError("World master changed during extraction. Run the query again.")
            meta.update(source=self.source.name, size_bytes=before.st_size, mtime_ns=before.st_mtime_ns,
                        resolution_native_px=STEP, layers=CHANNELS, cache_version=CACHE_VERSION)
            with tempfile.NamedTemporaryFile(dir=directory, suffix=".npz", delete=False) as output:
                temporary = Path(output.name)
            try:
                np.savez_compressed(temporary, meta=json.dumps(meta), **channels)
                os.replace(temporary, cache_path)
            finally:
                temporary.unlink(missing_ok=True)
        return cache_path

    def _distance(self, name, x, y):
        if name not in self._trees:
            # Coordinates in the spatial index refer to cell centers. Distances
            # within the same visually occupied cell are unresolved.
            yy, xx = np.nonzero(self._layers[name] >= 8)
            if len(xx) == 0:
                raise ValueError(f"Empty {name} layer")
            self._trees[name] = cKDTree(np.column_stack((xx + 0.5, yy + 0.5)) * STEP)
        if self._layers[name][int(y//STEP), int(x//STEP)] >= 8:
            return 0.0
        distance, _ = self._trees[name].query((x, y))
        return round(float(distance) * self.miles_per_pixel, 1)

    def _density(self, name, col, row):
        # A 100-native-pixel (60 mile) neighborhood. Normalize the ink fraction
        # so a dense patch of repeated pictograms scores near 1. Each symbol
        # family has different ink weight in the source artwork.
        radius = 12
        a = self._layers[name]
        area = a[max(0,row-radius):row+radius+1,max(0,col-radius):col+radius+1]
        filled = {"relief": 0.13, "forest": 0.20, "swamp": 0.095, "plains": 0.10}[name]
        return round(min(1.0, float(area.mean())/(255*filled)), 3)

    def _canvas_point(self, x, y):
        x, y = float(x), float(y)
        if not (math.isfinite(x) and math.isfinite(y) and 0 <= x < self.width and 0 <= y < self.height):
            raise ValueError(f"Point outside the {self.width} × {self.height} world canvas")
        return x, y

    def site(self, x, y, vegetation=False):
        x, y = self._canvas_point(x, y)
        col, row = int(x//STEP), int(y//STEP)
        inland = bool(self._layers["land"][row,col])
        lake = bool(self._layers["lake_water"][row,col])
        answer = {
            "x": x, "y": y, "grid": square_at(x, y),
            "latitude_deg": round(_coordinates().latitude_at_y(y), 2),
            "land": inland and not lake, "surface": "lake" if lake else ("land" if inland else "sea"),
            "coast_miles": self._distance("coast",x,y),
            "river_miles": self._distance("river",x,y),
            "lake_miles": 0.0 if lake else self._distance("lake",x,y),
            "relief": self._density("relief",col,row),
            "map_resolution_miles": STEP*self.miles_per_pixel,
        }
        if vegetation:
            answer.update({k:self._density(k,col,row) for k in ("forest","swamp","plains")})
        return answer

    @cached_property
    def _exposure_surface(self):
        # Classify connected coastline polygons before marking inland lakes. A lake
        # does not split its surrounding landmass into separate continents.
        components, _ = label(self._layers["land"])  # four-connected, like the Earth grid
        sizes = np.bincount(components.ravel())
        area_per_cell = (STEP * self.miles_per_pixel * KM_PER_MILE) ** 2
        classes = np.full(len(sizes), EXPOSURE_SURFACES.index("island"), dtype=np.uint8)
        classes[sizes * area_per_cell >= MAINLAND_AREA_KM2] = EXPOSURE_SURFACES.index("mainland")
        classes[0] = EXPOSURE_SURFACES.index("marine")
        surface = classes[components]
        surface[self._layers["lake_water"] != 0] = EXPOSURE_SURFACES.index("lake")
        return surface

    def exposure(self, x, y):
        """Surface fractions in 90° geographic quadrants 50–150 km from a point.

        The fixed map scale gives equal-area cells. North is decreasing native y.
        Sample cell centers strictly inside each quadrant, omitting centers on
        cardinal axes. Off-canvas cells remain in the denominator as unknown.
        Mainland means a connected mapped landmass of at least 8 million km².
        """
        x, y = self._canvas_point(x, y)
        km_per_pixel = self.miles_per_pixel * KM_PER_MILE
        radius_px = 150 / km_per_pixel
        cols = np.arange(math.floor((x-radius_px)/STEP), math.ceil((x+radius_px)/STEP))
        rows = np.arange(math.floor((y-radius_px)/STEP), math.ceil((y+radius_px)/STEP))
        col, row = np.meshgrid(cols, rows)
        dx = (col + 0.5) * STEP - x
        dy = (row + 0.5) * STEP - y
        distance = np.hypot(dx, dy) * km_per_pixel
        annulus = (distance >= 50) & (distance <= 150)
        known = ((col >= 0) & (row >= 0) &
                 ((col + 0.5) * STEP < self.width) & ((row + 0.5) * STEP < self.height))
        surface = self._exposure_surface
        samples = np.full(row.shape, EXPOSURE_SURFACES.index("unknown"), dtype=np.uint8)
        samples[known] = surface[row[known], col[known]]
        quadrants = {}
        for name, sector in (("NE", (dx > 0) & (dy < 0)), ("SE", (dx > 0) & (dy > 0)),
                             ("SW", (dx < 0) & (dy > 0)), ("NW", (dx < 0) & (dy < 0))):
            counts = np.bincount(samples[annulus & sector], minlength=len(EXPOSURE_SURFACES))
            quadrants[name] = dict(zip(EXPOSURE_SURFACES, (counts / counts.sum()).tolist()))
        centre = EXPOSURE_SURFACES[surface[int(y//STEP), int(x//STEP)]]
        return {"radii_km": [50, 150], "site_landmass": "sea" if centre == "marine" else centre,
                "quadrants": quadrants}

    def crop(self, bounds, vegetation=False, *, max_size=(1100, 850)):
        """Render an unlabeled crop. Both modes have identical physical geography."""
        left, top, right, bottom = bounds
        w, h = right-left, bottom-top
        if not all(math.isfinite(v) for v in bounds) or min(w,h) <= 0:
            raise ValueError("Crop must have finite bounds and positive dimensions")
        scale = min(max_size[0]/w, max_size[1]/h, 1)
        size = (max(1, round(w*scale)), max(1, round(h*scale)))
        box = tuple(v/STEP for v in bounds)
        def sample(name):
            return Image.fromarray(self._layers[name]).transform(
                size, Image.Transform.EXTENT, box, Image.Resampling.BILINEAR)
        image = Image.new("RGB", size, "#c5dce1")
        image.paste("#f4efde", mask=sample("land"))
        if vegetation:
            for label, color in (("plains","#ac9963"),("forest","#527147"),("swamp","#608a7a")):
                image.paste(color, mask=sample(label))
        image.paste("#514d46", mask=sample("relief"))
        image.paste("#66848b", mask=sample("coast"))
        image.paste("#5e9cab", mask=sample("lake_water"))
        image.paste("#3a809e", mask=sample("river"))
        # Off-canvas padding is unknown, geometrically distinct from open sea.
        visible = Image.new("L", size, 0)
        ImageDraw.Draw(visible).rectangle(
            (-left*size[0]/w,-top*size[1]/h,(self.width-left)*size[0]/w,(self.height-top)*size[1]/h),
            fill=255)
        return Image.composite(image, Image.new("RGB", size, "#e2e1dd"), visible)
