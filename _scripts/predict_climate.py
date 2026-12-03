#!/usr/bin/env python3
"""Gather Taelgar map evidence, seasonal circulation and WorldClim comparison data."""
import argparse
import calendar
from html import escape
import json
import math
import re
import sys

from taelgar_environment.cartography import MapAtlas, place_point, point_for_square, square_at
from taelgar_environment.reference_climate import (
    CIRCULATION_DRAWING, CLIMATE_MAPS, ClimateReference, EVIDENCE_GUIDANCE, earth_points,
)


def route_stop(stop):
    stop = stop.strip()
    fields = stop.split(",")
    if len(fields) == 2:
        try:
            x, y = map(float, fields)
        except ValueError:
            pass  # A place name can contain a comma.
        else:
            return stop, (x, y), None
    if re.match(r"\d+\.\d", stop):
        return stop, point_for_square(stop), stop
    return place_point(stop)


def locations(args):
    if args.point is not None:
        return [("Map point", args.point, None)]
    if args.grid is not None:
        locator = args.grid.strip()
        return [(locator, point_for_square(locator), locator)]
    if args.place is not None:
        return [place_point(args.place)]
    return [route_stop(stop) for stop in args.route]


def temperature(value):
    return str(round(value * 1.8 + 32))


def reading(row, metric):
    fmt = temperature if metric != "precip_mm" else lambda v: str(round(v))
    values = row[metric]
    return f"{fmt(values['median'])} ({fmt(values['p10'])} to {fmt(values['p90'])})"


def describe_earth(record, months):
    requested, cell = record["requested"], record["cell"]
    lines = [f"## Earth point ({requested['latitude_deg']:g}°, {requested['longitude_deg']:g}°)", "",
             f"The requested coordinate falls in the 10′ cell centered at "
             f"{cell['latitude_deg']:g}°, {cell['longitude_deg']:g}°."]
    if record["status"] == "unavailable":
        lines.append(record["reason"])
    else:
        lines += [f"The cell averages {cell['elevation_m']:,} m in elevation.",
                  f"WorldClim {record['period']} monthly normals are interpolated from Earth observations.", "",
                  "| Earth month | Mean daily high °F | Mean daily low °F | Mean precipitation mm/month |",
                  "| --- | ---: | ---: | ---: |"]
        for m in months:
            row = record["months"][m-1]
            lines.append(f"| {calendar.month_name[m]} | {temperature(row['high_c'])} | "
                         f"{temperature(row['low_c'])} | {row['precip_mm']:g} |")
    source = record["sources"][0]
    lines += ["", f"[{source['title']}]({source['url']})"]
    return "\n".join(lines)


def describe_map(geo, locator=None):
    direct, site, point = geo["direct"], geo["approximate"], geo["point"]
    lat = site["latitude_deg"]
    surface = site['exposure']['site_landmass'] if direct['surface'] == 'land' else direct['surface']
    grid = point["grid"]
    x, y = (str(point[axis]).removesuffix(".0") for axis in ("x", "y"))
    position = "square center at native point" if locator else "exact native point"
    lines = [f"Square {grid['global']} ({grid['atlas']}) · {abs(lat):g}°{'N' if lat >= 0 else 'S'} · "
             f"{position} ({x}, {y}).", "",
             f"The point lies on mapped {surface}. "
             f"The nearest drawn coast is {site['coast_miles']:g} mi away, the nearest river "
             f"{site['river_miles']:g} mi and the nearest lake {site['lake_miles']:g} mi. "
             f"The sampling grid resolves about {site['map_resolution_miles']:.1f} mi.",
             f"The local cell contains {', '.join(k for k, v in direct['feature_ink_in_cell'].items() if v) or 'no'} "
             "feature marks. Use the shape and position of the drawn hills, peaks and divides "
             "to interpret the terrain. Sparse marks can occur on a high plateau."]
    if site["coast_orientation"]:
        lines.append(f"At 50–150 km the {site['coast_orientation']} quadrant faces the sea with mainland opposite.")
    else:
        lines.append(site["coast_orientation_note"])
    lines.append("The map leaves site elevation, slope aspect, barrier height, river discharge, "
                 "soil drainage and sea temperature unresolved.")
    if "cover_ink_in_cell" in direct:
        marks = ", ".join(k for k, v in direct["cover_ink_in_cell"].items() if v)
        density = ", ".join(f"{k} {v:g}" for k, v in site["cover_in_neighborhood"].items())
        lines += ["", "**Mapped vegetation reveal.** "
                  f"The local cell shows {marks or 'no vegetation'} marks. "
                  f"Neighborhood symbol densities (0–1) are {density}."]
    return lines


def describe(result, months, sample_details=False):
    geo, circulation = result["map"], result["circulation"]
    lines = [f"## {result['label']}", "", *describe_map(geo, result.get("locator")), "",
             f"**Circulation chart lookup** · {circulation['system']} ({circulation['status']})."]
    if circulation["status"] == "transition":
        lines.append("The point is near or between sketched areas. The Earth comparison uses geography alone.")
    for name, record in circulation["systems"].items():
        if circulation["status"] == "transition" and name == circulation["system"]:
            continue
        prefix = f"{name} — " if len(circulation["systems"]) > 1 else ""
        lines += ["", f"{prefix}**Northern summer.** {record['Northern summer']}",
                  f"**Northern winter.** {record['Northern winter']}"]
    for name, effect in circulation["departures"].items():
        lines += ["", f"**{name}** ({effect['location']}). {effect['consequence']}"]
    data = result["earth"]
    if data is None:
        lines += ["", result["numerical_status"]]
        return "\n".join(lines)
    lines += ["", "### Automatic Earth sample", "", result["numerical_status"]]
    if any(m in (3, 4, 5, 9, 10, 11) for m in months):
        lines.append("The circulation accounts describe summer and winter. The Earth data also cover the intervening months.")
    names = {"geography": "Geography", "directional": "Coast orientation", "conditioned": "Seasonal rainfall match"}
    selection = result["earth_comparison"]
    if selection:
        target = data[selection]
        lines += ["", f"{target['n_cells']:,} Earth grid cells in {target['n_clusters']} geographic groups. "
                  "Each column summarizes its own set of measurements across those cells. The three medians "
                  "can come from different places. " + target["criteria"]]
        if selection == "conditioned":
            lines.append("The lookup assumed the regional rainfall pattern when choosing these cells. "
                         "Use the geography-only group to see how much that assumption matters.")
        if not sample_details:
            lines.extend(target["flags"])
            lines += ["", "Earth medians (daily high / low and monthly precipitation):"]
            for m in months:
                row = target["months"][m - 1]
                lines.append(f"- {calendar.month_name[m]}: {temperature(row['high_c']['median'])} / "
                             f"{temperature(row['low_c']['median'])} °F, {round(row['precip_mm']['median'])} mm.")
            lines += ["", "Use --sample-details for the spread, other selection rules and height comparisons.",
                      " · ".join(f"[{s['title']}]({s['url']})" for s in data["sources"])]
            return "\n".join(lines)
        lines += ["", "| Earth month | Mean daily high °F | Mean daily low °F | Mean precipitation mm/month |",
                  "| --- | ---: | ---: | ---: |"]
        for m in months:
            row = target["months"][m - 1]
            values = [reading(row, key) for key in ("high_c", "low_c", "precip_mm")]
            lines.append(f"| {calendar.month_name[m]} | " + " | ".join(values) + " |")
        lines += ["", f"Medians and middle 80% across {target['n_cells']:,} Earth cells in "
                  f"{target['n_clusters']} geographic groups. Each cell contributes its {data['period']} "
                  "monthly average. " + " ".join(target["flags"])]
    lines += ["", "**How Earth cells were selected**", ""]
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
    lines += [f"- Exposure. {data['selection']['orientation']['detail']}",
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
    lines += ["", " · ".join(f"[{s['title']}]({s['url']})" for s in data["sources"])]
    return "\n".join(line.rstrip() for line in lines)


def review_page(results, months, independent=(), seasonal_map=None, terrain_map=None):
    """A portable point-review sheet with the actual working drawing behind the samples."""
    import base64
    import xml.etree.ElementTree as ET

    import markdown

    independent_html = "\n".join(markdown.markdown(describe_earth(r, months), extensions=["tables"])
                                 for r in independent)
    if not results:
        return ("""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Earth grid normals</title>
<style>body{max-width:55rem;margin:2rem auto;padding:0 1rem;font:17px/1.5 system-ui}
table{border-collapse:collapse}th,td{padding:.4rem;text-align:left;border-bottom:1px solid #bcc}</style>
<main><h1>Earth grid normals</h1>""" + independent_html + "</main></html>")

    namespace = "http://www.w3.org/2000/svg"
    ET.register_namespace("", namespace)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    svg = ET.parse(CIRCULATION_DRAWING).getroot()
    summer = CLIMATE_MAPS / "Continental summer circulation.png"
    encoded = base64.b64encode(summer.read_bytes()).decode("ascii")
    background = ET.Element(f"{{{namespace}}}image", x="-60", y="-155", width="1900", height="1640",
                            attrib={"{http://www.w3.org/1999/xlink}href": "data:image/png;base64," + encoded})
    svg.insert(0, background)
    show_months = any(r["earth"] is not None for r in results)
    headings = ("".join(f"<th>{calendar.month_name[m]}</th>" for m in months) if show_months
                else "<th>Latitude</th><th>Mapped surface</th>")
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
        key = result["earth_comparison"]
        group = result["earth"][key] if key else None
        cells = []
        for m in (months if show_months else []):
            if group is None:
                cells.append("<td>No Earth sample</td>")
                continue
            r = group["months"][m - 1]
            cells.append(f"<td><b>{temperature(r['high_c']['median'])} / {temperature(r['low_c']['median'])} °F</b>"
                         f"<br>{round(r['precip_mm']['median'])} mm</td>")
        if not show_months:
            lat = geo["latitude_deg"]
            cells = [f"<td>{abs(lat):g}°{'N' if lat >= 0 else 'S'}</td>",
                     f"<td>{escape(geo['exposure']['site_landmass'])}</td>"]
        assessment = escape(result["circulation"]["system"])
        if group and group["weak"]:
            assessment += "<br><em>Limited Earth comparison</em>"
        rows.append(f"<tr><th>{i}. {label}</th>{''.join(cells)}<td>{assessment}</td></tr>")
        body = describe(result, months, sample_details=True).split("\n", 2)[-1]
        details.append(f"<details><summary>{i}. {label}</summary>"
                       f"{markdown.markdown(body, extensions=['tables'])}</details>")
    drawing = ET.tostring(svg, encoding="unicode")
    seasonal_figure = ""
    for path, caption in ((seasonal_map, "Marked seasonal circulation"), (terrain_map, "Local terrain with vegetation hidden")):
        if path:
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            seasonal_figure += (f'<figure><img style="max-width:100%" alt="{caption}" '
                                f'src="data:image/png;base64,{encoded}"><figcaption>{caption}</figcaption></figure>')
    table_title = "Automatic Earth samples by Taelgar location" if show_months else "Map and circulation"
    table_note = ("Each column gives Earth medians for the geography and rainfall filters used at that location. "
                  "The high, low and rainfall can each come from a different cell. "
                  "Open a point for the filters and spread." if show_months else
                  "Open a point for mapped rivers, lakes, relief and seasonal circulation.")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Taelgar climate evidence</title>
<style>body{{font:17px/1.55 system-ui,sans-serif;margin:auto;max-width:62rem;padding:2rem;color:#173338}}
h1,h2{{font-family:Georgia,serif;line-height:1.2}}table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;padding:.65rem;border-bottom:1px solid #c2d0ca;vertical-align:top}}thead th{{background:#e9efec}}
details{{margin:1rem 0;border-bottom:1px solid #c2d0ca;padding:.5rem 0}}summary{{cursor:pointer;font-weight:650}}
svg{{max-width:100%;height:auto}}em{{color:#795024}}.scroll{{overflow-x:auto}}@media(max-width:600px){{body{{padding:.75rem;font-size:15px}}th,td{{padding:.4rem}}details{{overflow-x:auto}}}}</style>
<main><h1>Taelgar climate evidence</h1><p>{escape(EVIDENCE_GUIDANCE)}</p>{seasonal_figure}
<details{' open' if not show_months else ''}><summary>{table_title}</summary><p>{table_note}</p>
<div class="scroll"><table><thead><tr><th>Taelgar point</th>{headings}<th>Taelgar circulation</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div></details>
<details><summary>See the geographic lookup outlines on the summer chart</summary>
<p>Solid outlines are provisional areas of seasonal circulation. Dashed outlines mark regional magical influences.
The chart covers part of the native basemap. Points beyond its frame receive the continental background.</p>{drawing}</details>
<h2>Inspect a point</h2>{''.join(details)}{independent_html}</main></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    loc = parser.add_mutually_exclusive_group(required=True)
    loc.add_argument("--place", help="Read a named Gazetteer place with a usable map position")
    loc.add_argument("--grid", metavar="ADDRESS",
                     help="Sample a square center in RRR.CCC or RR.CC.rc form, optionally followed by /rc")
    loc.add_argument("--point", type=float, nargs=2, metavar=("X", "Y"), help="Read an exact native map point")
    loc.add_argument("--earth-point", type=float, nargs=2, metavar=("LAT", "LON"),
                     help="Read the WorldClim cell at supplied Earth coordinates")
    loc.add_argument("--route", nargs="+", metavar="STOP",
                     help="Gazetteer names, square addresses or X,Y native points in travel order")
    parser.add_argument("--month", nargs="+", type=int, choices=range(1, 13), metavar="1..12",
                        default=[1, 7], help="Months to show in the text report (default January and July)")
    parser.add_argument("--elevation", type=float, nargs=2, metavar=("LOW_M", "HIGH_M"),
                        help="Compare Earth sites in this independently supplied elevation range")
    parser.add_argument("--vegetation", action="store_true", help="Reveal mapped cover after a blind prediction")
    parser.add_argument("--map-only", action="store_true", help="Read the Taelgar map and circulation without loading Earth data")
    parser.add_argument("--season-map", choices=("summer", "winter", "both"),
                        help="Render temporary marked PNGs of seasonal circulation and local physical terrain")
    parser.add_argument("--sample-details", action="store_true",
                        help="Show raw Earth sample tables and selection details in the text report")
    parser.add_argument("--compare-earth", type=float, nargs=2, metavar=("LAT", "LON"), action="append",
                        default=[], help="Add an independently chosen Earth grid cell to the evidence (repeatable)")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="All months, sample provenance and map evidence")
    output.add_argument("--html", action="store_true", help="Write a self-contained evidence report to stdout")
    args = parser.parse_args()
    try:
        if args.earth_point is not None and (args.vegetation or args.elevation or args.map_only or args.season_map):
            raise ValueError("Use vegetation, elevation and map options with a Taelgar location.")
        if args.map_only and (args.elevation or args.compare_earth):
            raise ValueError("A map-only query takes no Earth comparisons or Earth elevation bounds.")
        if args.elevation and (not all(map(math.isfinite, args.elevation)) or args.elevation[0] > args.elevation[1]):
            raise ValueError("Give finite elevation bounds in increasing order.")
        earth_coords = ([args.earth_point] if args.earth_point is not None else []) + args.compare_earth
        comparisons = earth_points(earth_coords)
        results = []
        if args.earth_point is None:
            sites = locations(args)
            model, atlas = ClimateReference(), MapAtlas()
            for label, (x, y), locator in sites:
                result = model.evidence(atlas, x, y, args.elevation, cover=args.vegetation, include_earth=not args.map_only)
                if locator:
                    result["locator"] = locator
                    if "/" in locator:
                        result["map"]["point"]["grid"] = square_at(x, y, fine=True)
                results.append({**result, "label": label})
        seasonal_map = terrain_map = None
        if args.season_map:
            from taelgar_environment.seasonal_maps import local_terrain_map, marked_seasonal_map

            seasonal_map = marked_seasonal_map(CLIMATE_MAPS, results, args.season_map)
            terrain_map = local_terrain_map(atlas, results)
        if args.json:
            if args.earth_point is not None:
                payload = comparisons if args.compare_earth else comparisons[0]
            elif comparisons or seasonal_map:
                payload = {"product": "climate_evidence_collection", "sites": results, "earth_points": comparisons}
                if seasonal_map:
                    payload["seasonal_map"] = str(seasonal_map)
                    payload["terrain_map"] = str(terrain_map)
            else:
                payload = results if args.route else results[0]
            print(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False))
        elif args.html:
            print(review_page(results, args.month, comparisons, seasonal_map, terrain_map))
        else:
            if results:
                print("# Taelgar climate evidence\n")
                if seasonal_map:
                    print(f"Marked circulation map: {seasonal_map}\n")
                    print(f"Local terrain map: {terrain_map}\n")
                print(EVIDENCE_GUIDANCE + "\n")
                print("\n\n".join(describe(r, args.month, args.sample_details) for r in results))
            if comparisons:
                print("\n" if results else "# Earth grid normals\n")
                print("\n\n".join(describe_earth(r, args.month) for r in comparisons))
    except (ValueError, FileNotFoundError, OSError, RuntimeError) as exc:
        print(f"Climate query failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    if sys.platform == "win32" and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
