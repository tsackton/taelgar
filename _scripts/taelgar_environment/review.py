"""Render a self-contained blind review, with an optional local live-query endpoint."""
import base64
from datetime import date
from functools import partial
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
import math
import os
from pathlib import Path
import tempfile
from urllib.parse import parse_qs, urlsplit

from PIL import Image
import yaml

from .temperature_check import check_temperatures

HERE = Path(__file__).resolve().parent
MODEL_DIR = HERE.parents[1] / "Background/Climate and Environment/Model"
TRIALS = MODEL_DIR / "trials/first-comparison.yaml"
SEASONS = (("January", 1), ("April", 4), ("July", 7), ("October", 10))


def signature(atlas):
    digest = hashlib.sha256()
    digest.update(atlas.cache_path.name.encode())
    for directory, patterns in ((MODEL_DIR, ("*.yaml", "*.json")), (HERE, ("*.py",))):
        for pattern in patterns:
            for path in sorted(directory.rglob(pattern)):
                digest.update(path.relative_to(directory).as_posix().encode())
                digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


def map_bounds(a, b):
    """Give both sites context while keeping north up and the image undistorted."""
    width = max(350, abs(a[0] - b[0]) * 1.55, abs(a[1] - b[1]) * 2.25)
    width = min(14400, math.ceil(width))
    height = math.ceil(width / 1.5)
    left = max(0, min(14400 - width, round((a[0] + b[0] - width) / 2)))
    top = max(0, min(14400 - height, round((a[1] + b[1] - height) / 2)))
    return [left, top, left + width, top + height]


def map_image(atlas, bounds, vegetation):
    img = atlas.crop(bounds, vegetation=vegetation)
    img.thumbnail((820, 600), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=85, method=4)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def compact(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def build_review(output, year, first_seed, seed_count, model, atlas):
    config = yaml.safe_load(TRIALS.read_text())
    dates = [date(year, month, 15) for _, month in SEASONS]
    seeds = list(range(first_seed, first_seed + seed_count))
    page = {"revision": signature(atlas), "milesPerPixel": atlas.miles_per_pixel,
            "seasons": [name for name, _ in SEASONS],
            "dates": [d.isoformat() for d in dates], "seeds": seeds, "pairs": [], "days": []}
    day_indices = {}

    def day_index(record):
        key = compact(record)
        if key not in day_indices:
            day_indices[key] = len(page["days"])
            page["days"].append(record)
        return day_indices[key]

    for index, pair in enumerate(config["pairs"]):
        bounds = map_bounds(pair["a"], pair["b"])
        item = {"id": pair["id"], "title": pair["title"], "index": index + 1, "bounds": bounds,
                "maps": [map_image(atlas, bounds, mode) for mode in (False, True)], "points": []}
        for i, (x, y) in enumerate((pair["a"], pair["b"])):
            blind = atlas.site(x, y)
            shown = atlas.site(x, y, vegetation=True)
            location = {"xy": [x, y], "hex": blind["hex"], "name": pair.get("labels", ["", ""])[i],
                        "geo": [blind, shown], "climates": [], "habitats": [], "forecasts": []}
            for d in dates:
                climate = model.climate(x, y, blind, d)
                location["climates"].append(climate)
                location["habitats"].append([model.habitat(x, y, geo, d) for geo in (blind, shown)])
                location["forecasts"].append([[day_index(row) for row in model.weather(x, y, blind, d, 5, seed)]
                                              for seed in seeds])
            location["temperature_check"] = check_temperatures(atlas, blind, location["climates"][0])
            item["points"].append(location)
        page["pairs"].append(item)
    payload = compact(page).replace("<", "\\u003c")
    template = (HERE / "review.html.in").read_text()
    html = template.replace("<!--TRIAL_DATA-->", payload)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=output.parent, prefix=".environment-", suffix=".tmp",
                                     encoding="utf-8", delete=False) as staged:
        try:
            staged.write(html)
            staged.close()
            os.replace(staged.name, output)
        finally:
            Path(staged.name).unlink(missing_ok=True)


class ReviewHandler(BaseHTTPRequestHandler):
    def __init__(self, *args, sheet, atlas, **kwargs):
        self.sheet = sheet
        self.atlas = atlas
        super().__init__(*args, **kwargs)

    def reply(self, status, body, mime):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        from .cartography import point_for_hex, resolve_place
        url = urlsplit(self.path)
        if url.path == "/":
            self.reply(200, self.sheet.read_bytes(), "text/html; charset=utf-8")
            return
        if url.path != "/point":
            self.reply(404, b"Unknown resource", "text/plain")
            return
        try:
            params = parse_qs(url.query)
            place = None
            if "hex" in params:
                x, y = point_for_hex(params["hex"][0])
            elif "place" in params:
                place, (x, y) = resolve_place(params["place"][0])
            else:
                x, y = (float(params[k][0]) for k in ("x", "y"))
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError("Map coordinates must be finite")
            day = date.fromisoformat(params["date"][0])
            if day.month == 2 and day.day == 29:
                raise ValueError("DR has no leap day")
            seed = int(params["seed"][0])
            use_cover = params.get("vegetation", ["0"])[0] == "1"
            geo = self.atlas.site(x, y)
            cover = self.atlas.site(x, y, vegetation=True) if use_cover else geo
            revision, model = self.server.current_model(self.atlas)
            result = {"geography": cover, "climate": model.climate(x, y, geo, day),
                      "habitat": model.habitat(x, y, cover, day),
                      "weather": model.weather(x, y, geo, day, 5, seed), "revision": revision}
            if place is not None:
                result["place"] = place
            if params.get("temperature_check", params.get("anchors", ["0"]))[0] == "1":
                result["temperature_check"] = check_temperatures(self.atlas, geo, result["climate"])
            self.reply(200, compact(result).encode(), "application/json")
        except (IndexError, KeyError, ValueError, OverflowError, RuntimeError) as exc:
            self.reply(400, compact({"error": str(exc)}).encode(), "application/json")


class ReviewServer(HTTPServer):
    def current_model(self, atlas):
        from .model import EnvironmentModel

        revision = signature(atlas)
        if revision != getattr(self, "_revision", None):
            self._model = EnvironmentModel()
            self._revision = revision
        return self._revision, self._model


def serve_review(sheet, port):
    from .cartography import MapAtlas

    if not sheet.is_file():
        raise ValueError("Build the comparison sheet with the review command first")
    handler = partial(ReviewHandler, sheet=sheet, atlas=MapAtlas())
    with ReviewServer(("127.0.0.1", port), handler) as server:
        print(f"Taelgar environment review at http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()
