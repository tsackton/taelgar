#!/usr/bin/env python3
"""Query the readable climate reference using the master map and offline Earth data."""
import argparse
import calendar
from html import escape
import json
import math
import sys

from taelgar_environment.cartography import MapAtlas, point_for_hex, resolve_place
from taelgar_environment.reference_climate import ClimateReference


def locations(args):
    if args.spot_checks:
        # Labels orient the reader. Only x and y enter the climate calculation.
        return [resolve_place("Darba"), resolve_place("Tokra"),
                ("Unnamed point on the southern mainland", (4950, 7860)),
                ("Western Green Sea hinterland", (6100, 5300)),
                ("Outer Eastern Isles", (12194, 4446))]
    if args.point is not None:
        return [("Map point", args.point)]
    if args.hex:
        return [(args.hex, point_for_hex(args.hex))]
    if args.place:
        return [resolve_place(args.place)]
    return [(p, point_for_hex(p)) if p[:1].isdigit() else resolve_place(p) for p in args.route]


def temperature(value):
    return str(round(value * 1.8 + 32))


def reading(row, metric):
    fmt = temperature if metric != "precip_mm" else lambda v: str(round(v))
    values = row[metric]
    return f"{fmt(values['median'])} ({fmt(values['p10'])} to {fmt(values['p90'])})"


def describe(result, months):
    geo, circulation = result["map"], result["circulation"]
    site, point = geo["approximate"], geo["point"]
    lat = site["latitude_deg"]
    lines = [f"## {result['label']}", "",
             f"Hex {point['hex'] or 'outside the named grid'} · {abs(lat):g}°{'N' if lat >= 0 else 'S'} · "
             f"{site['coast_miles']:g} mi to sea · native pixel ({point['x']:g}, {point['y']:g}).",
             "", f"**{circulation['system']}** ({circulation['status']})."]
    if circulation["status"] == "transition":
        lines.append("The point is near or between sketched areas. The numbers use geography alone.")
    for name, record in circulation["systems"].items():
        if circulation["status"] == "transition" and name == circulation["system"]:
            continue
        prefix = f"{name} — " if len(circulation["systems"]) > 1 else ""
        lines += ["", f"{prefix}**Northern summer.** {record['Northern summer']}",
                  f"**Northern winter.** {record['Northern winter']}"]
    for name, effect in circulation["departures"].items():
        lines += ["", f"**{name}** ({effect['location']}). {effect['consequence']}"]
    lines += ["", result["numerical_status"]]
    if any(m in (3, 4, 5, 9, 10, 11) for m in months):
        lines.append("The summer and winter accounts bracket the transition seasons. Spring and autumn values use the corresponding Earth months.")
    data = result["earth"]
    if data is None:
        return "\n".join(lines)
    names = {"geography": "Geography", "directional": "Coast orientation", "conditioned": "Seasonal rainfall match"}
    selection = result["estimate"]
    if selection:
        target = data[selection]
        lines += ["", "| Month | Typical high °F | Typical low °F | Precipitation mm/month |",
                  "| --- | ---: | ---: | ---: |"]
        for m in months:
            row = target["months"][m - 1]
            values = [reading(row, key) for key in ("high_c", "low_c", "precip_mm")]
            lines.append(f"| {calendar.month_name[m]} | " + " | ".join(values) + " |")
        lines += ["", f"Medians and middle 80% of {target['n_cells']:,} Earth cells, "
                  f"{target['n_clusters']} geographic groups. " + " ".join(target["flags"])]
        examples = [f"{e['place']} ({e['place_distance_km']:g} km from sampled cell)" for e in target["examples"]]
        lines += ["", "Representative cells near " + " · ".join(examples) + "."]
    lines += ["", "**What determined the numbers**", ""]
    for key, label in names.items():
        group = data.get(key)
        if group is None:
            continue
        role = " · reported above" if key == selection else ""
        lines.append(f"- {label}{role}. {group['criteria']} {group['n_cells']:,} cells in {group['n_clusters']} groups.")
        if selection != key and group["n_cells"]:
            summaries = []
            for m in months:
                row = group["months"][m - 1]
                summaries.append(f"{calendar.month_abbr[m]} {temperature(row['high_c']['median'])}/"
                                 f"{temperature(row['low_c']['median'])}°F, {round(row['precip_mm']['median'])} mm")
            lines[-1] += " Median values are " + " and ".join(summaries) + "."
    lines += [f"- Exposure. {site['coast_orientation_note']} {data['selection']['orientation']['detail']}",
              "- Elevation. " + ("The comparison uses the supplied elevation range." if data["selection"]["elevation_m"]
                                 else "Unknown at this point. Earth cells at any elevation can enter the comparison.")]
    for s in result["elevation_sensitivity"]:
        lo, hi = s["elevation_m"]
        group = s["group"]
        if group:
            values = [f"{calendar.month_abbr[m]} {temperature(group['months'][m-1]['high_c']['median'])}/"
                      f"{temperature(group['months'][m-1]['low_c']['median'])}°F" for m in months]
            detail = ", ".join(values) + f" ({group['n_cells']:,} cells, {group['n_clusters']} groups)."
        else:
            detail = s["reason"] or "No comparable Earth cells."
        lines.append(f"- Earth sites at {lo:g} to {hi:g} m. {detail}")
    return "\n".join(line.rstrip() for line in lines)


def review_page(results, months):
    """A portable point-review sheet with the actual working drawing behind the samples."""
    import base64
    from io import BytesIO
    import xml.etree.ElementTree as ET

    import markdown
    from PIL import Image
    from taelgar_environment.reference_climate import REFERENCE

    namespace = "http://www.w3.org/2000/svg"
    ET.register_namespace("", namespace)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    svg = ET.parse(REFERENCE / "Circulation areas.svg").getroot()
    background = svg.find(f"{{{namespace}}}image")
    href = "{http://www.w3.org/1999/xlink}href"
    with Image.open(REFERENCE / background.attrib[href]) as chart:
        chart.thumbnail((1550, 1550))
        buffer = BytesIO()
        chart.convert("RGB").save(buffer, format="JPEG", quality=83)
    background.set(href, "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii"))
    headings = "".join(f"<th>{calendar.month_name[m]}</th>" for m in months)
    rows, details = [], []
    for i, result in enumerate(results, 1):
        label = escape(result["label"])
        geo = result["map"]["approximate"]
        coords = geo["diagram_xy"]
        if coords is not None:
            x, y = map(str, coords)
            ET.SubElement(svg, f"{{{namespace}}}circle", cx=x, cy=y, r="14", fill="#123a46", stroke="white",
                          attrib={"stroke-width": "2"})
            ET.SubElement(svg, f"{{{namespace}}}text", x=x, y=y, fill="white",
                          attrib={"text-anchor": "middle", "dy": "5.5", "font-size": "18"}).text = str(i)
        group = result["earth"][result["estimate"]] if result["estimate"] else None
        cells = []
        for m in months:
            if group is None:
                cells.append("<td>Qualitative only</td>")
                continue
            r = group["months"][m - 1]
            cells.append(f"<td><b>{temperature(r['high_c']['median'])} / {temperature(r['low_c']['median'])} °F</b>"
                         f"<br>{round(r['precip_mm']['median'])} mm</td>")
        assessment = escape(result["circulation"]["system"])
        if group and group["weak"]:
            assessment += "<br><em>Limited Earth comparison</em>"
        rows.append(f"<tr><th>{i}. {label}</th>{''.join(cells)}<td>{assessment}</td></tr>")
        body = describe(result, months).split("\n", 2)[-1]
        details.append(f"<details><summary>{i}. {label}</summary>"
                       f"{markdown.markdown(body, extensions=['tables'])}</details>")
    drawing = ET.tostring(svg, encoding="unicode")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Taelgar climate spot checks</title>
<style>body{{font:17px/1.55 system-ui,sans-serif;margin:auto;max-width:62rem;padding:2rem;color:#173338}}
h1,h2{{font-family:Georgia,serif;line-height:1.2}}table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;padding:.65rem;border-bottom:1px solid #c2d0ca;vertical-align:top}}thead th{{background:#e9efec}}
details{{margin:1rem 0;border-bottom:1px solid #c2d0ca;padding:.5rem 0}}summary{{cursor:pointer;font-weight:650}}
svg{{max-width:100%;height:auto}}em{{color:#795024}}.scroll{{overflow-x:auto}}@media(max-width:600px){{body{{padding:.75rem;font-size:15px}}th,td{{padding:.4rem}}details{{overflow-x:auto}}}}</style>
<main><h1>Taelgar climate spot checks</h1><p>Typical daytime high, overnight low and precipitation for the month.
The figures are medians across Earth places selected using the Taelgar reference. Open a point for ranges and sample names.</p>
<div class="scroll"><table><thead><tr><th>Point</th>{headings}<th>Regional influence</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<details><summary>See the points and circulation areas on the continental map</summary>
<p>Solid outlines are provisional areas of seasonal circulation. Dashed outlines mark regional magical influences.
The chart covers part of the native basemap. Points beyond its frame receive the continental background.</p>{drawing}</details>
<h2>Inspect a point</h2>{''.join(details)}</main></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    loc = parser.add_mutually_exclusive_group(required=True)
    loc.add_argument("--place")
    loc.add_argument("--hex")
    loc.add_argument("--point", type=float, nargs=2, metavar=("X", "Y"))
    loc.add_argument("--route", nargs="+", metavar="PLACE_OR_HEX")
    loc.add_argument("--spot-checks", action="store_true")
    parser.add_argument("--month", nargs="+", type=int, choices=range(1, 13), metavar="1..12",
                        default=[1, 7], help="Months to show in the text report (default January and July)")
    parser.add_argument("--elevation", type=float, nargs=2, metavar=("LOW_M", "HIGH_M"),
                        help="Compare Earth sites in this independently supplied elevation range")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="All months, sample provenance and map evidence")
    output.add_argument("--html", action="store_true", help="Write a self-contained spot-check page to stdout")
    args = parser.parse_args()
    try:
        if args.elevation and (not all(map(math.isfinite, args.elevation)) or args.elevation[0] > args.elevation[1]):
            raise ValueError("Give finite elevation bounds in increasing order.")
        sites = locations(args)
        model, atlas = ClimateReference(), MapAtlas()
        results = []
        for label, (x, y) in sites:
            result = model.predict(atlas, x, y, args.elevation)
            result["label"] = label
            results.append(result)
        if args.json:
            print(json.dumps(results if args.route or args.spot_checks else results[0], indent=2,
                             ensure_ascii=False, allow_nan=False))
        elif args.html:
            print(review_page(results, args.month))
        else:
            print("# Climate from the prediction reference\n")
            print("Monthly averages on land. Parentheses show the middle 80% of comparable Earth places.")
            print("\n" + "\n\n".join(describe(r, args.month) for r in results))
    except (ValueError, FileNotFoundError, OSError, RuntimeError) as exc:
        print(f"Climate query failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
