"""Build the optional Earth comparison index from pinned WorldClim and Natural Earth files.

From the vault root, run python -m _scripts.taelgar_environment.earth_index fetch
once, then replace fetch with build. Both commands accept --directory PATH.
The default 20–46° N input belt supplies the full ±2° latitude window for every
Dunmar/Chardon pilot site. Build accepts --south and --north for other belts.
"""

import argparse
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import tempfile
import unicodedata
from urllib.request import urlopen
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree


COORDINATES_ONLY_REVISION = "worldclim21-ne511-v1"
UNVERIFIED_SUBDIVISION_REVISION = "worldclim21-ne511-places512-v2"
EARTH_REVISION = "worldclim21-ne511-places512-cldr47-v3"
EARTH_RADIUS_KM = 6371.0088
QUADRANTS = ("NE", "SE", "SW", "NW")
DEFAULT_DIR = Path.home() / "Documents/RPGs/worldbuilding/taelgar-environment/earth"
SOURCE_URL = "https://geodata.ucdavis.edu/climate/worldclim/2_1/base/"
OCEAN_FILE = "ne_10m_ocean.geojson"
PLACES_FILE = "ne_10m_populated_places_simple.geojson"
NATURAL_EARTH_URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/"
SUBDIVISION_FILE = "cldr-47-subdivisions-en.xml"
SUBDIVISION_URL = "https://raw.githubusercontent.com/unicode-org/cldr/release-47/common/subdivisions/en.xml"
CHECKSUMS = {
    "wc2.1_10m_tmin.zip": "918edb6cc60786ec3335c544237074fe2ce50c1d83f0fa7bfd47921b26f3df9b",
    "wc2.1_10m_tmax.zip": "599d56a7745a2cd0a50dbe77e15fcb19d06a2c57e5c6922a18155388a58f4f20",
    "wc2.1_10m_elev.zip": "6a9f4e9a37f289d594ed1567b63be344a4dacf247f0b69756e81df031087e3bd",
    "wc2.1_10m_prec.zip": "1090f578f6402672a2b6438e252156f6cf867a25002a8ad6ffcbfa19e516ddc6",
    OCEAN_FILE: "f9696a1337c746a0f6c8c13bc60d0f230d2ef8d105198d5657726c8f8e763fc2",
    PLACES_FILE: "fd3fa867a320cbd5c5b6bb5bc550afeec2939fb2cef688e508007282a55ac42f",
    SUBDIVISION_FILE: "3435a9b0d49160ae532d5e391a7edf06c40e3360e6891aa6cab413dff1bf405d",
}
SOURCES = [
    {"title": "WorldClim 2.1 monthly temperatures, precipitation and elevation", "url": "https://www.worldclim.org/data/worldclim21.html"},
    {"title": "Natural Earth ocean polygons, 1:10 million", "url": "https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-ocean/"},
]
PLACES_SOURCE = {"title": "Natural Earth populated places, 1:10 million",
                 "url": "https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-populated-places/"}
SUBDIVISION_SOURCE = {"title": "Unicode CLDR 47, English subdivision names", "url": SUBDIVISION_URL}
LATITUDES = 90 - (np.arange(1080) + 0.5) / 6
LONGITUDES = -180 + (np.arange(2160) + 0.5) / 6
BUILD_COMMAND = "python -m _scripts.taelgar_environment.earth_index build"


def directory_path(directory=None):
    return Path(directory or os.environ.get("TAELGAR_EARTH_DIR", DEFAULT_DIR)).expanduser()


@contextmanager
def _atomic_target(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, suffix=path.suffix) as tmp:
        temporary = Path(tmp.name)
    try:
        yield temporary
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _verify(path):
    if not path.is_file():
        raise FileNotFoundError(f"Missing {path}. Run python -m _scripts.taelgar_environment.earth_index fetch first.")
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    return actual


def fetch(directory):
    urls = {OCEAN_FILE: NATURAL_EARTH_URL + OCEAN_FILE, PLACES_FILE: NATURAL_EARTH_URL + PLACES_FILE,
            SUBDIVISION_FILE: SUBDIVISION_URL}
    for name, expected in CHECKSUMS.items():
        path = directory / "sources" / name
        if path.is_file() and _verify(path) == expected:
            continue
        url = urls.get(name, SOURCE_URL + name)
        with _atomic_target(path) as temporary:
            with urlopen(url, timeout=60) as response, temporary.open("wb") as out:
                shutil.copyfileobj(response, out)
            if _verify(temporary) != expected:
                raise ValueError(f"Checksum mismatch for {url}. The existing source was preserved.")


def _raster(archive, variable, month=None):
    ending = f"_{month:02}" if month else ""
    name = f"wc2.1_10m_{variable}{ending}.tif"
    with archive.open(name) as source, Image.open(source) as img:
        if img.size != (2160, 1080) or img.tag_v2[33922][3:5] != (-180, 90):
            raise ValueError(f"Unexpected WorldClim grid in {name}")
        return np.asarray(img), float(img.tag_v2[42113])


def _water_grid(polygons, resolution, north, south):
    size = (360 * resolution, (north - south) * resolution)
    world = Image.new("L", size)
    for rings in polygons:
        piece = Image.new("L", size)
        brush = ImageDraw.Draw(piece)
        for index, ring in enumerate(rings):
            xy = np.asarray(ring)
            if xy[:, 1].min() > north or xy[:, 1].max() < south:
                continue
            x = np.rint((xy[:, 0] + 180) * resolution - 0.5).astype(int)
            y = np.rint((north - xy[:, 1]) * resolution - 0.5).astype(int)
            brush.polygon(list(zip(x.tolist(), y.tolist())), fill=255 if index == 0 else 0)
        world.paste(255, mask=piece)
    return np.asarray(world, dtype=bool)


def _continental(land):
    labels, _ = ndimage.label(land)
    sizes = np.bincount(labels.ravel())
    # Only the major continental land masses. This deliberately excludes a large
    # island even when there is mainland in the opposing quadrant across a strait.
    return land & (sizes[labels] >= 30000)


def sphere_xyz(latitude, longitude):
    lat, lon = np.radians(latitude), np.radians(longitude)
    return np.column_stack((np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)))


def _nearest_shore(ocean, north, resolution, latitude, longitude):
    # Water cells bordering land. Strip edges never count as a coastline.
    interior = ndimage.minimum_filter(ocean, size=3, mode=("nearest", "wrap"))
    rr, cc = np.nonzero(ocean & ~interior)
    shore_lat = north - (rr + 0.5) / resolution
    shore_lon = -180 + (cc + 0.5) / resolution
    tree = cKDTree(sphere_xyz(shore_lat, shore_lon))
    chord, closest = tree.query(sphere_xyz(latitude, longitude))
    distance = 2 * EARTH_RADIUS_KM * np.arcsin(np.clip(chord / 2, 0, 1))
    return distance, shore_lat[closest]


def _coast_distances(fine, coarse, top, bottom, latitude, longitude):
    fine_km, _ = _nearest_shore(fine, top, 60, latitude, longitude)
    # A far inland cell can be closer to an ocean outside the fine working strip.
    # For those remote shores, distance is approximate at the 10' resolution.
    coarse_km, coarse_lat = _nearest_shore(coarse, 90, 6, latitude, longitude)
    return np.where((coarse_lat >= top) | (coarse_lat <= bottom), np.minimum(fine_km, coarse_km), fine_km)


def _quadrant_fractions(fine, continental, top, row, col, coast_km):
    # Save integer hits and counts to preserve the inclusive 60% boundary. Each
    # quadrant is a 50–150 km annular sector sampled on the 1' marine grid.
    hits = np.zeros((len(row), 4), dtype=np.uint16)
    mainland_hits = np.zeros_like(hits)
    totals = np.zeros(len(row), dtype=np.uint16)
    one_minute_km = EARTH_RADIUS_KM * math.pi / (180 * 60)
    ypos = np.arange(math.ceil(150 / one_minute_km))
    for coarse_row in np.unique(row):
        ids = np.flatnonzero((row == coarse_row) & (coast_km <= 160))
        if not len(ids):
            continue
        lon_step = one_minute_km * math.cos(math.radians(LATITUDES[coarse_row]))
        mid = int(round((top - LATITUDES[coarse_row]) * 60))
        fc = col[ids] * 10 + 5
        tick_y = (ypos + 0.5) * one_minute_km
        hi = np.floor(np.sqrt(np.maximum(0, 150**2 - tick_y**2)) / lon_step - 0.5).astype(int) + 1
        lo = np.maximum(0, np.ceil(np.sqrt(np.maximum(0, 50**2 - tick_y**2)) / lon_step - 0.5).astype(int))
        hi = np.where(tick_y > 150, 0, hi)
        pad = int(hi.max() + 2)
        for southward, right_quad, left_quad in ((False, 0, 3), (True, 1, 2)):
            fine_rows = mid + ypos if southward else mid - 1 - ypos
            ocean = fine[fine_rows]
            big = np.repeat(continental[((90 - top) * 60 + fine_rows) // 10], 10, axis=1)
            for mask, result in ((ocean, hits), (~ocean & big, mainland_hits)):
                padded = np.pad(mask, ((0, 0), (pad, pad)), mode="wrap")
                prefix = np.zeros((len(ypos), padded.shape[1] + 1), dtype=np.uint16)
                np.cumsum(padded, axis=1, dtype=np.uint16, out=prefix[:, 1:])
                base = fc[None, :] + pad
                inds = ypos[:, None]
                right = prefix[inds, base + hi[:, None]] - prefix[inds, base + lo[:, None]]
                left = prefix[inds, base - lo[:, None]] - prefix[inds, base - hi[:, None]]
                result[ids, right_quad] = right.sum(axis=0)
                result[ids, left_quad] = left.sum(axis=0)
        totals[ids] = (hi - lo).sum()
    return hits, mainland_hits, totals


def _inputs(source, south, north):
    polygons = json.loads((source / OCEAN_FILE).read_text())["features"][0]["geometry"]["coordinates"]
    top, bottom = north + 3, south - 3
    fine = _water_grid(polygons, 60, top, bottom)
    coarse = _water_grid(polygons, 6, 90, -90)
    with ZipFile(source / "wc2.1_10m_elev.zip") as archive:
        elev, missing = _raster(archive, "elev")
    land = elev != missing
    row, col = np.where((LATITUDES[:, None] >= south) & (LATITUDES[:, None] < north) & land)
    fine_row = (row - (90 - top) * 6) * 10 + 5
    dry = ~fine[fine_row, col * 10 + 5]
    row, col = row[dry], col[dry]
    latitude, longitude = LATITUDES[row], LONGITUDES[col]
    coast = _coast_distances(fine, coarse, top, bottom, latitude, longitude)
    marine, mainland, counts = _quadrant_fractions(fine, _continental(~coarse), top, row, col, coast)
    high = ndimage.maximum_filter(np.where(land, elev, -10000), size=5, mode=("nearest", "wrap"))
    low = ndimage.minimum_filter(np.where(land, elev, 10000), size=5, mode=("nearest", "wrap"))
    data = {"row": row.astype(np.int16), "col": col.astype(np.int16), "coast_km": coast.astype(np.float32),
            "elevation_m": elev[row, col].astype(np.int16), "terrain_range_m": (high - low)[row, col].astype(np.int16),
            "continental": _continental(land)[row, col], "marine_hits": marine, "mainland_hits": mainland, "sector_cells": counts}
    for variable, key in (("tmax", "high_c"), ("tmin", "low_c"), ("prec", "prec_mm")):
        monthly = []
        with ZipFile(source / f"wc2.1_10m_{variable}.zip") as archive:
            for month in range(1, 13):
                image, missing = _raster(archive, variable, month)
                values = image[row, col]
                if not np.isfinite(values).all() or (values == missing).any():
                    raise ValueError(f"Missing {variable} normals for indexed land cells in month {month}")
                monthly.append(values)
        data[key] = np.array(monthly, dtype=np.float32)
    return data


def name_key(text):
    """Match spellings that differ in case, accents, spaces or punctuation."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if c.isalnum())


def _places(path, subdivisions_path):
    # Keep the global gazetteer. The nearest town can be outside the index's
    # climate belt or across a national boundary from a representative cell.
    # Some Natural Earth region strings lost letters in transcription. Only
    # use a subdivision corroborated by its full spelling in the same country.
    subdivisions = {}
    for element in ET.parse(subdivisions_path).iter("subdivision"):
        country = element.attrib["type"][:2].upper()
        subdivisions[(country, name_key(element.text))] = element.text
    places = []
    for feature in json.loads(path.read_text(encoding="utf-8"))["features"]:
        props = feature["properties"]
        lon, lat = feature["geometry"]["coordinates"]
        region = props.get("adm1name") or ""
        verified = subdivisions.get((props.get("iso_a2"), name_key(region)), "")
        # Keep the original tie order for towns at exactly the same point.
        places.append((props["name"], region, props["adm0name"], lat, lon, verified))
    places.sort()
    return {"place_names": np.asarray([(p[0], p[5], p[2]) for p in places]),
            "place_latlon": np.asarray([p[3:5] for p in places], dtype=float)}


def build(directory, south=20, north=46):
    if not (-85 <= south < north <= 85) or north - south < 4:
        raise ValueError("The index needs at least four degrees of latitude within 85°S–85°N.")
    source = directory / "sources"
    for name, expected in CHECKSUMS.items():
        if _verify(source / name) != expected:
            raise ValueError(f"The checksum of {source / name} differs from the pinned source.")
    data = _inputs(source, south, north)
    data.update(_places(source / PLACES_FILE, source / SUBDIVISION_FILE))
    meta = {"revision": EARTH_REVISION, "index_id": f"{EARTH_REVISION}:{south}:{north}",
            "south": south, "north": north, "period": "1970–2000", "source_sha256": CHECKSUMS}
    path = directory / "index.npz"
    with _atomic_target(path) as temporary:
        np.savez_compressed(temporary, meta=json.dumps(meta), **data)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="command")
    for verb in ("fetch", "build"):
        command = commands.add_parser(verb)
        command.add_argument("--directory", type=Path, default=None)
    command.add_argument("--south", type=int, default=20)
    command.add_argument("--north", type=int, default=46)
    args = parser.parse_args()
    directory = directory_path(args.directory)
    if args.command == "fetch":
        fetch(directory)
    else:
        print(build(directory, args.south, args.north))


if __name__ == "__main__":
    main()
