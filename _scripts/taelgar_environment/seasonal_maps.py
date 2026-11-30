"""Mark Taelgar query locations on the published seasonal wind and pressure artwork."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont

from .reference_map import DIAGRAM_ORIGIN, DIAGRAM_SCALE, DIAGRAM_SIZE


# Both published charts place the same inner diagram on a 1900 × 1640 page.
FRAME_X, FRAME_Y = 60, 155
PAGE_SIZE = (1900, 1640)
INK = "#173845"


def marked_seasonal_map(folder, atlas, results, season):
    seasons = ("summer", "winter") if season == "both" else (season,)
    width, height = PAGE_SIZE
    left, top = DIAGRAM_ORIGIN
    terrain = atlas.crop((left, top, left + DIAGRAM_SIZE[0] * DIAGRAM_SCALE[0],
                          top + DIAGRAM_SIZE[1] * DIAGRAM_SCALE[1]), vegetation=False)
    terrain = terrain.resize(DIAGRAM_SIZE, Image.Resampling.LANCZOS)
    terrain = Image.blend(Image.new("RGB", DIAGRAM_SIZE, "white"), terrain, 0.48)

    markers = []
    legend = []
    occupied = []
    for number, result in enumerate(results, 1):
        point = result["map"]["point"]
        locator = result.get("locator") or point["hex"] or f"({point['x']:g}, {point['y']:g})"
        label = result["label"]
        entry = f"{number}. {label}" if label == locator else f"{number}. {label} · {locator}"
        coords = result["map"]["approximate"]["diagram_xy"]
        if coords is None:
            entry += " (outside the continental chart)"
        else:
            x, y = coords[0] + FRAME_X, coords[1] + FRAME_Y
            # Keep close route stops individually legible while anchoring each leader at its hex.
            bx, by = x + 18, y - 18
            while any(abs(bx - px) < 34 and abs(by - py) < 34 for px, py in occupied):
                by += 36
                if by > FRAME_Y + DIAGRAM_SIZE[1]:
                    by, bx = FRAME_Y, bx + 36
            occupied.append((bx, by))
            markers.append((number, x, y, bx, by))
        legend.append(entry)

    lines = wrap("     ".join(legend), width=105 * len(seasons))
    sheet = Image.new("RGB", (len(seasons) * width, height + 20 + len(lines) * 40), "white")
    font = ImageFont.load_default(size=24)
    for index, name in enumerate(seasons):
        page = Image.new("RGBA", PAGE_SIZE, "white")
        page.paste(terrain, (FRAME_X, FRAME_Y))
        with Image.open(folder / "Maps" / f"Continental {name} wind and pressure.png") as art:
            page.alpha_composite(art.convert("RGBA"))
        draw = ImageDraw.Draw(page)
        for number, x, y, bx, by in markers:
            draw.line((x, y, bx, by), fill="white", width=5)
            draw.line((x, y, bx, by), fill=INK, width=2)
            draw.ellipse((x-5, y-5, x+5, y+5), fill=INK, outline="white", width=2)
            draw.ellipse((bx-16, by-16, bx+16, by+16), fill=INK, outline="white", width=2)
            draw.text((bx, by), str(number), fill="white", font=font, anchor="mm")
        sheet.paste(page, (index * width, 0))
    draw = ImageDraw.Draw(sheet)
    for row, line in enumerate(lines):
        draw.text((30, height + 8 + row * 40), line, font=font, fill=INK)

    with NamedTemporaryFile(prefix="taelgar-circulation-", suffix=".png", delete=False) as output:
        path = Path(output.name)
        try:
            sheet.save(output, format="PNG")
        except BaseException:
            path.unlink(missing_ok=True)
            raise
    return path
