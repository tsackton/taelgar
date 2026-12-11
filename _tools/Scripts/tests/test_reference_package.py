"""Run the skill's ordinary entry point from a vault containing only its model."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from taelgar_environment import cartography
from taelgar_environment.reference_climate import CIRCULATION_DRAWING, CIRCULATION_NOTE, CLIMATE_MAPS, REFERENCE
from taelgar_environment.reference_earth import REVISION


@pytest.fixture
def live_master(tmp_path, monkeypatch):
    """Exercise the real cache lifecycle with small arrays in place of Photoshop decoding."""
    master = tmp_path / "test-world.psb"
    master.write_bytes(b"first drawing")
    cache = tmp_path / "map-cache"
    monkeypatch.setenv("TAELGAR_MAP_PSB", str(master))
    monkeypatch.setenv("TAELGAR_ENV_CACHE", str(cache))
    monkeypatch.setattr(cartography, "_coordinates",
                        lambda: SimpleNamespace(GEOMETRY={"milesPerPixel": 0.6}))
    reads = []
    def extract(path):
        reads.append(path)
        layers = {name: np.zeros((20, 20), dtype=np.uint8) for name in cartography.CHANNELS}
        for feature in ("coast", "river", "lake"):
            layers[feature][0, 0] = 255
        layers["land"] = np.full((20, 20), 255, dtype=np.uint8)
        layers["lake_water"] = np.zeros((20, 20), dtype=np.uint8)
        return layers, {"native_size": [80, 80]}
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
    assert atlas.cache_path.is_file() and atlas.width == 80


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
    scripts = tmp_path / "_tools/Scripts"
    package = scripts / "taelgar_environment"
    package.mkdir(parents=True)
    shutil.copy(SCRIPTS / "predict_climate.py", scripts)
    shutil.copytree(SCRIPTS / "taelgar", scripts / "taelgar", ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("cartography", "earth_index", "paths", "reference_climate", "reference_earth", "reference_map"):
        shutil.copy(SCRIPTS / "taelgar_environment" / f"{name}.py", package)
    model = tmp_path / REFERENCE.relative_to(SCRIPTS.parents[1])
    model.mkdir(parents=True)
    shutil.copy(CIRCULATION_DRAWING, package)
    shutil.copy(SCRIPTS / "tests/fixtures/climate" / CIRCULATION_NOTE, model)
    maps = tmp_path / CLIMATE_MAPS.relative_to(SCRIPTS.parents[1])
    maps.mkdir(parents=True)
    Image.new("RGB", (1, 1)).save(maps / "Continental summer circulation.png")
    gazetteer = tmp_path / "Gazetteer"
    gazetteer.mkdir()
    (gazetteer / "Test locality.md").write_text(
        "---\nname: Test locality\n---\n# Test locality\n\n%%^Metadata:map:v2%%\nlocations:\n"
        "  - {map: world, locator: '01.01.11'}\n%%^End%%\n")
    pinned_note = "%%^Metadata:map:v2%%\nlocations: [{map: world, locator: {x: 60.250123, y: 60.5}}]\n%%^End%%\n"
    (gazetteer / "Pinned locality.md").write_text(pinned_note)
    (gazetteer / "Legacy locality.md").write_text(
        "%%^Metadata:map:v1%%\nlocations: [{map: world, locator: '01.01.11'}]\n%%^End%%\n")
    (gazetteer / "Unresolved locality.md").write_text(
        "%%^Metadata:map:v1%%\nlocations: [{map: world, locator: '01.01.A.01'}]\n%%^End%%\n")
    (gazetteer / "Endpoint-only road.md").write_text(
        "---\ntypeOf: road\n---\n\n%%^Metadata:map:v2%%\nlocations:\n"
        "  - map: world\n    endpoints: [{feature: Test locality, locator: {x: 60, y: 60}}, {}]\n%%^End%%\n")
    (gazetteer / "Mixed versions.md").write_text(
        "%%^Metadata:map:v1%%\nlocations: [{map: world, locator: '01.01.11'}]\n%%^End%%\n\n" + pinned_note)
    core = tmp_path / "core"
    grid = core / "scripts/map-export/map_coordinates.py"
    grid.parent.mkdir(parents=True)
    grid.write_text("""GEOMETRY = {'milesPerPixel': 0.6}

def point_for_square(locator):
    if locator in ('002.002', '01.01.11'):
        return 60, 60
    if locator == '002.002/21':
        return 55, 65
    raise ValueError('Invalid square')

def square_at(x, y, fine=False):
    assert 40 <= x < 80 and 40 <= y < 80
    suffix = '/21' if fine else ''
    return {'global': '002.002'+suffix, 'atlas': '01.01.11'+suffix}

def latitude_at_y(y):
    return (92-y)*27/32
""")
    earth = tmp_path / "earth"
    earth.mkdir()
    np.savez(earth / f"{REVISION}.npz", row=[378], col=[1079], coast_km=[31], elevation_m=[200],
             place_latlon=[[27, 0]], place_names=[["Test town", "", "Example"]],
             high_c=np.full((12, 1), 20), low_c=np.full((12, 1), 10), precip_mm=np.full((12, 1), 5))
    env = {**os.environ, "PYTHONPATH": "", "TAELGAR_MAP_CORE": str(core), "TAELGAR_EARTH_DIR": str(earth)}

    def query(*args):
        return subprocess.run([sys.executable, scripts / "predict_climate.py", *args],
                              cwd=tmp_path, env=env, capture_output=True, text=True)

    output = query("--route", "Test locality", "Legacy locality", "002.002", "01.01.11", "60, 60", "Pinned locality", "--json")
    assert output.returncode == 0, output.stderr
    point, legacy, global_square, atlas_square, native, pinned = json.loads(output.stdout)
    assert point["label"] == "Test locality"
    assert point["map"] == legacy["map"] == global_square["map"] == atlas_square["map"] == native["map"]
    assert point["map"]["point"] == {"x": 60, "y": 60, "grid": {"global": "002.002", "atlas": "01.01.11"}}
    assert native["map"]["approximate"]["latitude_deg"] == 27
    assert pinned["map"]["point"]["x"] == 60.250123 and pinned["map"]["point"]["y"] == 60.5
    assert master.name in point["map"]["sources"]
    assert point["earth"]["geography"]["months"][0]["high_c"]["median"] == 20
    output = query("--grid", "002.002/21", "--map-only")
    assert output.returncode == 0 and "Square 002.002/21 (01.01.11/21)" in output.stdout, output.stderr
    for unresolved in ("Unresolved locality", "Endpoint-only road", "Mixed versions"):
        output = query("--place", unresolved, "--json")
        assert output.returncode == 1 and "Supply --grid ADDRESS or --point X Y" in output.stderr
        assert not output.stdout
    output = query("--place", "Test locality", "--map-only", "--html")
    assert output.returncode == 0 and "data:image/png;base64," in output.stdout, output.stderr
    assert "Test locality" in output.stdout and len(list(cache.glob("*.npz"))) == 1
    assert "square center at native point (60, 60)" in output.stdout
    output = query("--place", "Pinned locality", "--map-only")
    assert output.returncode == 0 and "exact native point (60.250123, 60.5)" in output.stdout, output.stderr
    env["TAELGAR_MAP_PSB"] = str(tmp_path / "requested-but-missing.psb")
    output = query("--place", "Test locality", "--map-only")
    assert output.returncode and env["TAELGAR_MAP_PSB"] in output.stderr
