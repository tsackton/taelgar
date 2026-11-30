"""Run the skill's ordinary entry point from a vault containing only its model."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from types import SimpleNamespace
from urllib.parse import unquote
import xml.etree.ElementTree as ET

import numpy as np
import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from taelgar_environment import cartography
from taelgar_environment.reference_climate import CIRCULATION_DRAWING, CIRCULATION_NOTE, CLIMATE_MAPS, REFERENCE
from taelgar_environment.reference_earth import REVISION


def test_model_reading_links_and_svg_art_resolve_locally():
    files = {p.name for p in REFERENCE.glob("*.md")}
    files.update(p.name for p in (REFERENCE.parent / "Regional Atlas").glob("*.md"))
    for name in ("Climate and Environment.md", "Biomes of Taelgar.md"):
        assert (REFERENCE.parent / name).is_file()
        files.add(name)
    map_index = REFERENCE.parent / "Climate Maps.md"
    files.add(map_index.name)
    prediction_section = map_index.read_text().split("## Prediction maps\n", 1)[1].split("\n## ", 1)[0]
    for name in re.findall(r"\[\[([^\]|]+\.png)\]\]", prediction_section):
        assert (CLIMATE_MAPS / name).is_file(), name
    skills = {SCRIPTS.parent / ".agents/skills" / role / "SKILL.md"
              for role in ("local-climate", "prepare-weather", "local-habitat")}
    for note in [*REFERENCE.rglob("*.md"), *skills]:
        body = note.read_text()
        for match in re.findall(r"\[\[([^\]]+)\]\]", body):
            title = match.replace(r"\|", "|").split("|")[0].split("#")[0]
            if title:
                target = title if Path(title).suffix else title + ".md"
                assert target in files, (note, title)
        for link in re.findall(r"\]\((<[^>]+>|[^)\s]+)\)", body):
            path = unquote(link.strip("<>").split("#", 1)[0])
            if path and not path.startswith(("https://", "http://")):
                target = (note.parent / path).resolve()
                assert target.is_file() and (target.is_relative_to(REFERENCE) or target in skills
                                             or target == SCRIPTS / "taelgar_environment/README.md"), (note, path)
    for element in ET.parse(CIRCULATION_DRAWING).iter():
        for key, href in element.attrib.items():
            if key.rsplit("}", 1)[-1] == "href" and not href.startswith("#"):
                assert (CIRCULATION_DRAWING.parent / href).is_file(), href


@pytest.fixture
def live_master(tmp_path, monkeypatch):
    """Exercise the real cache lifecycle with small arrays in place of Photoshop decoding."""
    master = tmp_path / "test-world.psb"
    master.write_bytes(b"first drawing")
    cache = tmp_path / "map-cache"
    monkeypatch.setenv("TAELGAR_MAP_PSB", str(master))
    monkeypatch.setenv("TAELGAR_ENV_CACHE", str(cache))
    monkeypatch.setattr(cartography, "_coordinates",
                        lambda: SimpleNamespace(GEOMETRY={"hexMiles": 24, "hexPixels": 40}))
    reads = []
    def extract(path):
        reads.append(path)
        layers = {name: np.zeros((16, 16), dtype=np.uint8) for name in cartography.CHANNELS}
        for feature in ("coast", "river", "lake"):
            layers[feature][0, 0] = 255
        layers["land"] = np.full((16, 16), 255, dtype=np.uint8)
        layers["lake_water"] = np.zeros((16, 16), dtype=np.uint8)
        return layers, {"native_size": [64, 64], "equator_y": 56, "pixels_per_degree": 32 / 27}
    monkeypatch.setattr(cartography, "_extract", extract)
    return master, cache, reads


def test_cache_tracks_master_path_size_and_timestamp(live_master, monkeypatch):
    master, cache, reads = live_master
    first = cartography.MapAtlas()
    assert cartography.MapAtlas().cache_path == first.cache_path
    assert reads == [master]

    stamp = master.stat().st_mtime_ns + 2_000_000_000
    os.utime(master, ns=(stamp, stamp))
    newer = cartography.MapAtlas()
    master.write_bytes(b"a larger drawing")
    os.utime(master, ns=(stamp, stamp))
    larger = cartography.MapAtlas()

    other = master.with_name("other-world.psb")
    shutil.copy2(master, other)
    monkeypatch.setenv("TAELGAR_MAP_PSB", str(other))
    moved = cartography.MapAtlas()
    assert {a.cache_path for a in (first, newer, larger, moved)} == set(cache.glob("*.npz"))
    assert len(set(cache.glob("*.npz"))) == 4
    assert reads == [master, master, master, other]
    other.unlink()
    with pytest.raises(FileNotFoundError, match="TAELGAR_MAP_PSB"):
        cartography.MapAtlas()


def test_interrupted_cache_write_leaves_no_partial_entry(live_master, monkeypatch):
    _, cache, _ = live_master
    def interrupted(path, **fields):
        path.write_bytes(b"incomplete")
        raise OSError("interrupted")
    with monkeypatch.context() as patch:
        patch.setattr(cartography.np, "savez_compressed", interrupted)
        with pytest.raises(OSError, match="interrupted"):
            cartography.MapAtlas()
    assert not list(cache.iterdir())
    atlas = cartography.MapAtlas()
    assert atlas.cache_path.is_file() and atlas.width == 64


def test_master_edited_during_extraction_is_retried_on_next_query(live_master, monkeypatch):
    master, cache, _ = live_master
    extract = cartography._extract
    def changing(path):
        data = extract(path)
        master.write_bytes(b"edited before the extraction finished")
        return data
    with monkeypatch.context() as patch:
        patch.setattr(cartography, "_extract", changing)
        with pytest.raises(RuntimeError, match="changed during extraction"):
            cartography.MapAtlas()
    assert not list(cache.iterdir())
    assert cartography.MapAtlas().metadata["size_bytes"] == master.stat().st_size


def test_cli_uses_place_metadata_and_external_master_cache_in_isolation(tmp_path, live_master):
    # No old climate notes, pilot code/data, packaged location list or map arrays.
    # Subsequent CLI processes use the map cache built from the fixture master.
    master, cache, _ = live_master
    cartography.MapAtlas()
    scripts = tmp_path / "_scripts"
    package = scripts / "taelgar_environment"
    package.mkdir(parents=True)
    shutil.copy(SCRIPTS / "predict_climate.py", scripts)
    for name in ("cartography", "earth_index", "paths", "reference_climate", "reference_earth", "reference_map"):
        shutil.copy(SCRIPTS / "taelgar_environment" / f"{name}.py", package)
    model = tmp_path / REFERENCE.relative_to(SCRIPTS.parent)
    model.mkdir(parents=True)
    shutil.copy(CIRCULATION_DRAWING, package)
    shutil.copy(REFERENCE / CIRCULATION_NOTE, model)
    maps = tmp_path / CLIMATE_MAPS.relative_to(SCRIPTS.parent)
    maps.mkdir(parents=True)
    shutil.copy(CLIMATE_MAPS / "Continental summer circulation.png", maps)
    gazetteer = tmp_path / "Gazetteer"
    gazetteer.mkdir()
    (gazetteer / "Test locality.md").write_text(
        "---\nname: Test locality\n---\n# Test locality\n\n%%^Metadata:map:v1%%\nlocations:\n"
        "  - {map: world, locator: '01.01.A.01'}\n%%^End%%\n")
    core = tmp_path / "core"
    grid = core / "scripts/map-export/map_coordinates.py"
    grid.parent.mkdir(parents=True)
    grid.write_text("GEOMETRY = {'origin': [24, 24], 'axialOrigin': [0, 0], 'hexPixels': 40, 'hexMiles': 24}\n"
                    "def hex_range_bounds(a, b):\n"
                    "    assert a == b == '01.01.A.01'\n"
                    "    return (4, 4, 44, 44)\n")
    earth = tmp_path / "earth"
    earth.mkdir()
    np.savez(earth / f"{REVISION}.npz", row=[378], col=[1079], coast_km=[31], elevation_m=[200],
             place_latlon=[[27, 0]], place_names=[["Test town", "", "Example"]],
             high_c=np.full((12, 1), 20), low_c=np.full((12, 1), 10), precip_mm=np.full((12, 1), 5))
    env = {**os.environ, "PYTHONPATH": "", "TAELGAR_MAP_CORE": str(core), "TAELGAR_EARTH_DIR": str(earth)}

    def query(*args):
        return subprocess.run([sys.executable, scripts / "predict_climate.py", *args],
                              cwd=tmp_path, env=env, capture_output=True, text=True)

    output = query("--route", "Test locality", "01.01.A.01", "--json")
    assert output.returncode == 0, output.stderr
    point, hex_point = json.loads(output.stdout)
    assert point["label"] == "Test locality" and point["map"] == hex_point["map"]
    assert master.name in point["map"]["sources"]
    assert point["earth"]["geography"]["months"][0]["high_c"]["median"] == 20
    output = query("--place", "Test locality", "--map-only", "--html")
    assert output.returncode == 0 and "data:image/png;base64," in output.stdout, output.stderr
    assert "Test locality" in output.stdout and len(list(cache.glob("*.npz"))) == 1
    env["TAELGAR_MAP_PSB"] = str(tmp_path / "requested-but-missing.psb")
    output = query("--place", "Test locality", "--map-only")
    assert output.returncode and env["TAELGAR_MAP_PSB"] in output.stderr
