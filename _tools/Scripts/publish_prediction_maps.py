"""Publish the seven vault climate charts from their authored circulation and the MapV4 master."""
import argparse
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from taelgar_environment.cartography import MapAtlas
from taelgar_environment.paths import CLIMATE_MAPS, local_path
from taelgar_environment.reference_map import DIAGRAM_ORIGIN, DIAGRAM_SCALE, DIAGRAM_SIZE

ART = CLIMATE_MAPS / "atlas-figures"
CHARTS = {
    "Continental summer circulation": "continental-pressure-summer-v2",
    "Continental winter circulation": "continental-pressure-winter-v2",
    "Nevos summer inflow": "dunmar-nevos-summer-v3",
    "Southern summer moisture": "southern-moisture-summer-v1",
    "Western summer coast": "western-summer-v3",
    "Sentinel winter storms": "sentinels-winter-redevelopment-v1",
    "Green Sea water circulation": "green-sea-currents-v4",
}
SVG = "{http://www.w3.org/2000/svg}"
XLINK = "{http://www.w3.org/1999/xlink}href"


def geography(atlas, bounds, output):
    left, top, right, bottom = bounds
    x, y = DIAGRAM_ORIGIN
    sx, sy = DIAGRAM_SCALE
    native = (x + left * sx, y + top * sy, x + right * sx, y + bottom * sy)
    size = (round((right - left) * 2.5), round((bottom - top) * 2.5))
    atlas.crop(native, max_size=size).save(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        executable = local_path("inkscape", Path("inkscape"))
        inkscape = shutil.which(str(executable))
        if not inkscape:
            parser.error(f"Cannot run {executable}. Install Inkscape on PATH or set inkscape "
                         "in ~/.taelgar/climate.toml to its executable.")
        atlas = MapAtlas()
    except (OSError, ValueError) as error:
        parser.error(str(error))
    with TemporaryDirectory(dir=CLIMATE_MAPS.parent) as tmp:
        work = Path(tmp)
        full = work / "terrain.png"
        basin = work / "basin.png"
        geography(atlas, (0, 0, *DIAGRAM_SIZE), full)
        # The ocean chart embeds a separately scaled crop. Registration against the
        # original continental backdrop uses islands, headlands and mountain patches.
        left, top = 773.924, 321.272
        geography(atlas, (left, top, left + 1127 * .709390, top + 665 * .709253), basin)
        for name, source in CHARTS.items():
            tree = ET.parse(ART / f"taelgar-{source}.svg")
            root = tree.getroot()
            image, = root.iter(SVG + "image")
            is_basin = source == "green-sea-currents-v4"
            if is_basin:
                panel = next(p for p in root.iter(SVG + "svg") if image in list(p))
                veil, = (r for r in panel.findall(SVG + "rect") if r.get("fill-opacity") == ".72")
                panel.remove(veil)
            image.attrib.pop("opacity", None)
            image.attrib.pop("href", None)
            image.set(XLINK, (basin if is_basin else full).as_uri())
            # Inkscape can draw a nested SVG beyond its viewport, across the title
            # and legend. Clip in the inset's own geographic coordinates.
            for i, panel in enumerate(list(root.iter(SVG + "svg"))[1:]):
                x, y, w, h = panel.attrib["viewBox"].split()
                children = list(panel)
                clip_id = f"published-inset-{i}"
                clip = ET.SubElement(ET.SubElement(panel, SVG + "defs"), SVG + "clipPath", id=clip_id)
                ET.SubElement(clip, SVG + "rect", x=x, y=y, width=w, height=h)
                group = ET.SubElement(panel, SVG + "g", {"clip-path": f"url(#{clip_id})"})
                for child in children:
                    panel.remove(child)
                    group.append(child)
            # The replacement terrain omits the drawing's grid as well as vegetation.
            for label in root.iter(SVG + "text"):
                if label.text:
                    label.text = label.text.partition("Small hexes:")[0].rstrip()
                    label.text = label.text.replace(" Gulf exchange is detailed on its separate figure.", "")
            drawing = work / "chart.svg"
            tree.write(drawing, encoding="utf-8", xml_declaration=True)
            subprocess.run([inkscape, str(drawing), "--export-area-page",
                            f"--export-filename={work / (name + '.png')}"], check=True)
        for name in CHARTS:
            (work / f"{name}.png").replace(CLIMATE_MAPS / f"{name}.png")


if __name__ == "__main__":
    main()
