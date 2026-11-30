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
import sys
import tempfile

import numpy as np
import yaml
from PIL import Image, ImageChops, ImageDraw
from scipy.ndimage import binary_fill_holes, label
from scipy.spatial import cKDTree

WORK = Path.home() / "Documents/RPGs/worldbuilding/taelgar-environment"
DEFAULT_SOURCE = Path.home() / "Dropbox/TaeglarMaps/WorldMap/MapV4/base/taelgar-basemap.psb"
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
    root = Path(os.environ.get("TAELGAR_MAP_CORE", Path.home() / "RPGs/taelgarverse-core"))
    path = root / "scripts/map-export/map_coordinates.py"
    if not path.is_file():
        raise FileNotFoundError(f"Set TAELGAR_MAP_CORE to a taelgarverse-core checkout. Missing {path}")
    spec = importlib.util.spec_from_file_location("environment_core_coordinates", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def point_for_hex(ref):
    """Return the native canvas center, including the core's supported subdivisions."""
    left, top, right, bottom = _coordinates().hex_range_bounds(ref, ref)
    return ((left + right) / 2, (top + bottom) / 2)


GAZETTEER = Path(__file__).resolve().parents[2] / "Gazetteer"


def _note_names(path):
    """Look only at frontmatter when resolving a display name or alias."""
    with path.open(encoding="utf-8-sig") as handle:
        if handle.readline().strip() != "---":
            return []
        header = []
        for line in handle:
            if line.strip() in ("---", "..."):
                break
            header.append(line)
        else:
            return []
    try:
        metadata = yaml.load("".join(header), Loader=yaml.BaseLoader)
    except yaml.YAMLError:
        return []  # One malformed note should not suppress valid aliases elsewhere.
    if not isinstance(metadata, dict):
        return []
    aliases = metadata.get("aliases", [])
    if not isinstance(aliases, list):
        aliases = [aliases]
    return [v.casefold() for v in [metadata.get("name"), *aliases] if isinstance(v, str)]


def place_locator(name, gazetteer=None):
    """Read the world-map locator from the named Gazetteer note."""
    root = GAZETTEER if gazetteer is None else gazetteer
    wanted = name.strip().casefold()
    notes = sorted(root.rglob("*.md"))
    matches = [p for p in notes if wanted == p.stem.casefold()
               or wanted == p.relative_to(root).with_suffix("").as_posix().casefold()]
    if not matches:
        matches = [p for p in notes if wanted in _note_names(p)]
    if not matches:
        raise ValueError(f"No Gazetteer place named {name!r}. Supply its note name, a hex, or map coordinates.")
    if len(matches) > 1:
        paths = ", ".join(p.relative_to(root).with_suffix("").as_posix() for p in matches)
        raise ValueError(f"Ambiguous place {name!r}. Use a Gazetteer-relative name: {paths}.")
    note = matches[0]
    blocks = re.findall(r"^%%\^Metadata:map:v1%%[ \t]*\n(.*?)^%%\^End%%[ \t]*$", note.read_text(encoding="utf-8"),
                        flags=re.MULTILINE | re.DOTALL)
    if len(blocks) != 1:
        raise ValueError(f"{note.stem} needs one Metadata:map:v1 block. Supply a hex or map coordinates.")
    try:
        metadata = yaml.safe_load(blocks[0])
    except yaml.YAMLError:
        raise ValueError(f"Cannot read the map metadata in {note.name}.") from None
    locations = metadata.get("locations") if isinstance(metadata, dict) else None
    if not isinstance(locations, list) or len(locations) != 1:
        raise ValueError(f"{note.stem} does not identify a single location. Supply a specific hex or map coordinates.")
    entry = locations[0]
    locator = entry.get("locator") if isinstance(entry, dict) and entry.get("map") == "world" else None
    if not isinstance(locator, str) or not locator.strip():
        raise ValueError(f"{note.stem} has no usable world-map locator. Supply a hex or map coordinates.")
    return note.stem, locator


def resolve_place(name, gazetteer=None):
    label, locator = place_locator(name, gazetteer)
    return label, point_for_hex(locator)


def point_for_place(name):
    return resolve_place(name)[1]


def hex_at(x, y):
    """Nearest 24-mile hex using the core viewer's lexicographic edge tie rule."""
    geometry = _coordinates().GEOMETRY
    ox, oy = geometry["origin"]
    aq, ar = geometry["axialOrigin"]
    pixels = geometry["hexPixels"]
    step_x = math.sqrt(3) * pixels / 2
    fq = (x - ox) / step_x
    fr = (y - oy) / pixels - fq / 2
    q0, r0 = math.floor(fq), math.floor(fr)
    best = None
    distance = math.inf
    for q in range(q0 - 1, q0 + 3):
        for r in range(r0 - 1, r0 + 3):
            d = (q * step_x + ox - x) ** 2 + ((r + q / 2) * pixels + oy - y) ** 2
            if d < distance - 1e-7:
                best, distance = (q + aq, r + ar), d
    q, r = best
    row = r + math.ceil(q / 2)
    if q < 0 or row < 0:
        return None
    letter = chr(65 + q % 18 // 6 * 3 + row % 12 // 4)
    return f"{row // 12 + 1:02d}.{q // 18 + 1:02d}.{letter}.{(q % 6) * 4 + row % 4 + 1:02d}"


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
    try:
        from psd_tools import PSDImage
    except ModuleNotFoundError:
        # Optional isolated installation, so the map exporter's dependency need
        # not be installed into the campaign's shared Python environment.
        install = WORK / "dependencies"
        if not (install / "psd_tools").is_dir():
            raise RuntimeError("The first map build requires psd-tools==1.26.0 in this Python environment") from None
        sys.path.append(str(install))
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
    equator = _get_layer(document, "latitude/lat-major/equator")
    north = _get_layer(document, "latitude/lat-15-deg/deg-15N")
    zero_y = (equator.top + equator.bottom) / 2
    fifteen_y = (north.top + north.bottom) / 2
    if fifteen_y >= zero_y:
        raise ValueError("Unexpected latitude graticule")
    return arrays, {"native_size": native, "equator_y": zero_y, "pixels_per_degree": (zero_y-fifteen_y)/15}


class MapAtlas:
    def __init__(self, cache_dir=None):
        self.source = Path(os.environ.get("TAELGAR_MAP_PSB", DEFAULT_SOURCE)).expanduser()
        self.cache_path = self._source_cache(cache_dir)
        with np.load(self.cache_path, allow_pickle=False) as data:
            self.metadata = json.loads(str(data["meta"]))
            if self.metadata["cache_version"] != CACHE_VERSION:
                raise ValueError(f"Unsupported map layer version in {self.cache_path}.")
            self._layers = {key: data[key] for key in data.files if key != "meta"}
        self.width, self.height = self.metadata["native_size"]
        grid = _coordinates().GEOMETRY
        self.miles_per_pixel = grid["hexMiles"] / grid["hexPixels"]
        self._trees = {}

    def _source_cache(self, cache_dir):
        directory = Path(cache_dir or os.environ.get("TAELGAR_ENV_CACHE", WORK / "cache")).expanduser()
        try:
            before = self.source.stat()
        except FileNotFoundError:
            raise FileNotFoundError(f"Set TAELGAR_MAP_PSB to the world master. Missing {self.source}") from None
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
            "x": x, "y": y, "hex": hex_at(x,y),
            "latitude_deg": round((self.metadata["equator_y"]-y)/self.metadata["pixels_per_degree"], 2),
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

    def crop(self, bounds, vegetation=False):
        """Render an unlabeled crop. Both modes have identical physical geography."""
        left, top, right, bottom = bounds
        w, h = right-left, bottom-top
        if not all(math.isfinite(v) for v in bounds) or min(w,h) <= 0:
            raise ValueError("Crop must have finite bounds and positive dimensions")
        scale = min(1100/w, 850/h, 1)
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
