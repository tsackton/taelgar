"""Run the skill's ordinary entry point from a vault containing only its model."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import unquote
import xml.etree.ElementTree as ET

import numpy as np

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from taelgar_environment.reference_climate import CIRCULATION_DRAWING, CIRCULATION_NOTE, REFERENCE
from taelgar_environment.reference_earth import REVISION


def test_model_reading_links_and_svg_art_resolve_locally():
    files = {p.relative_to(REFERENCE) for p in REFERENCE.rglob("*") if p.is_file()}
    skills = {SCRIPTS.parent / ".agents/skills" / role / "SKILL.md"
              for role in ("local-climate", "prepare-weather", "local-habitat")}
    for note in [*REFERENCE.rglob("*.md"), *skills]:
        body = note.read_text()
        for match in re.findall(r"\[\[([^\]]+)\]\]", body):
            title = match.split("|")[0].split("#")[0]
            if title:
                target = Path(title) if Path(title).suffix else Path(title + ".md")
                assert target in files or any(target == Path(p.name) for p in files), (note, title)
        for link in re.findall(r"\]\((<[^>]+>|[^)\s]+)\)", body):
            path = unquote(link.strip("<>").split("#", 1)[0])
            if path and not path.startswith(("https://", "http://")):
                target = (note.parent / path).resolve()
                assert target.is_file() and (target.is_relative_to(REFERENCE) or target in skills), (note, path)
    for element in ET.parse(REFERENCE / CIRCULATION_DRAWING).iter():
        for key, href in element.attrib.items():
            if key.rsplit("}", 1)[-1] == "href" and not href.startswith("#"):
                assert Path(href) in files, href


def test_cli_works_in_an_isolated_copy_with_no_private_master(tmp_path):
    # No old climate notes, pilot code/data, other assets or external map cache.
    # Substitute a tiny shared grid and Earth index for these external services.
    scripts = tmp_path / "_scripts"
    package = scripts / "taelgar_environment"
    package.mkdir(parents=True)
    shutil.copy(SCRIPTS / "predict_climate.py", scripts)
    for name in ("cartography", "earth", "earth_index", "reference_climate", "reference_earth", "reference_map"):
        shutil.copy(SCRIPTS / "taelgar_environment" / f"{name}.py", package)
    model = tmp_path / REFERENCE.relative_to(SCRIPTS.parent)
    model.mkdir(parents=True)
    for name in (CIRCULATION_NOTE, CIRCULATION_DRAWING, "Prediction map layers.npz",
                 "Prediction circulation preview.jpg"):
        shutil.copy(REFERENCE / name, model)
    (model / "places.yaml").write_text("Test locality: [9165, 7420]\n")
    core = tmp_path / "core"
    grid = core / "scripts/map-export/map_coordinates.py"
    grid.parent.mkdir(parents=True)
    grid.write_text("GEOMETRY = {'origin': [9165, 7420], 'axialOrigin': [0, 0], 'hexPixels': 40, 'hexMiles': 24}\n"
                    "def hex_range_bounds(a, b):\n"
                    "    assert a == b == '01.01.A.01'\n"
                    "    return (9145, 7400, 9185, 7440)\n")
    earth = tmp_path / "earth"
    earth.mkdir()
    np.savez(earth / f"{REVISION}.npz", row=[378], col=[1079], coast_km=[400], elevation_m=[200],
             place_latlon=[[27, 0]], place_names=[["Test town", "", "Example"]],
             high_c=np.full((12, 1), 20), low_c=np.full((12, 1), 10), precip_mm=np.full((12, 1), 5))
    env = {**os.environ, "HOME": str(tmp_path / "empty-home"), "PYTHONPATH": "",
           "TAELGAR_MAP_CORE": str(core), "TAELGAR_EARTH_DIR": str(earth),
           "TAELGAR_ENV_CACHE": str(tmp_path / "absent-cache")}
    env.pop("TAELGAR_MAP_PSB", None)

    def query(*args):
        return subprocess.run([sys.executable, scripts / "predict_climate.py", *args],
                              cwd=tmp_path, env=env, capture_output=True, text=True)

    output = query("--route", "Test locality", "01.01.A.01", "--json")
    assert output.returncode == 0, output.stderr
    point, hex_point = json.loads(output.stdout)
    assert point["label"] == "Test locality" and point["map"] == hex_point["map"]
    assert "Prediction map layers.npz" in point["map"]["sources"]
    assert point["earth"]["geography"]["months"][0]["high_c"]["median"] == 20
    output = query("--place", "Test locality", "--map-only", "--html")
    assert output.returncode == 0 and "data:image/jpeg;base64," in output.stdout, output.stderr
    assert "Test locality" in output.stdout and not (tmp_path / "absent-cache").exists()
    env["TAELGAR_MAP_PSB"] = str(tmp_path / "requested-but-missing.psb")
    output = query("--place", "Test locality", "--map-only")
    assert output.returncode and env["TAELGAR_MAP_PSB"] in output.stderr
