---
tags: [meta, status/check/ai]
name: Climate at a point
noPublish: true
POV: modern
---
# Climate at a point

Use this reference to estimate the ordinary seasonal climate of a map point. Start with the coordinate. A settlement name gives the same answer as its coordinates. The numbers describe plausible monthly averages on land. Individual days vary more.

## How to make a prediction

1. Locate the point on the master basemap. Record the latitude, distance to the sea, and whether the sea is consistently on one side. Leave altitude open unless an independent height or elevation range is supplied. [[Map evidence]] records which observations have been tested.
2. Read the point on [[Circulation areas.svg|the circulation map]]. Each coloured area selects one row of [[Seasonal circulation]]. The outlines show a first reading of the pressure maps and the regional physical descriptions. They are broad areas of influence drawn for this trial. Points near a boundary can experience either neighboring regime. Unshaded country uses the continental background. The surrounding sea can supply air to several areas.
3. Select comparable Earth land cells using the settings below. Record the distribution of monthly mean daily highs, mean daily lows, and total precipitation. Keep the geographic comparison visible. A clear coastal orientation can narrow it. Where the circulation reference specifies a rainfall regime, also show the observations within that regime. This estimates the scale of the seasonal climate without assigning a temperature or rainfall amount to a Taelgar settlement.
4. Read the seasonal mechanism alongside the numbers. The median is a working estimate. The 10th and 90th percentiles describe the spread **among Earth places**. A sample dominated by one part of Earth, an uncertain regional boundary, or unknown altitude limits the inference. Especially in a rain shadow, the mechanism can establish the direction of a contrast more securely than the comparison establishes its size.

The regional map uses the inner frame of the two continental pressure diagrams. Its estimated registration to the master is documented in [[Map evidence]]. These outlines are a new interpretation of the older maps. The southern western winter-rain area includes coastal lowlands, inland valleys and the low western forest foothills. Forest shading follows the summer moisture hatching on the western regional diagram. Its consequence concerns the surviving enchanted woods within that area. The Eastern Isles outline identifies the general island chain for reporting possible exposure to its adopted storms. It does not establish the reach or frequency of individual storms. A shaded region crossing open water can supply a seasonal account there. The Earth observations used here cover land.

## Earth comparison settings

These are editable choices for selecting Earth observations. Change a method here to change every prediction that uses it. Months refer to the ordinary Taelgar calendar. “Northern summer” means June–August and “northern winter” means December–February on both worlds.

| Setting | Value | Meaning |
| --- | --- | --- |
| Latitude tolerance (degrees) | 2 | Compare the same signed latitude within this distance. |
| Coast-distance boundaries (km) | 30, 120, 300, 650, 1200 | Choose the band containing the point. The upper boundary belongs to the nearer band. |
| Wet-season ratio | 2 | In a summer-wet or winter-wet sample, the wet quarter receives at least this multiple of the opposite quarter's precipitation. |
| Dry annual precipitation (mm) | 300 | The dry sample falls below this total. Summer-wet and winter-wet samples start at this total. |
| Year-round monthly precipitation floor (mm) | 30 | In a year-round wet comparison every month meets this minimum. |
| Lowland sensitivity (m) | -500, 500 | When height is unknown, repeat the comparison with only lower-elevation Earth cells. |
| Upland sensitivity (m) | 1000, 2500 | Repeat with only Earth cells at these elevations. Both ranges are scenarios for the same coordinate. |
| Boundary uncertainty (diagram pixels) | 8 | Within roughly 37 miles of a sketched edge, show the geographic estimate and the alternative influences. The width describes uncertainty in the drawing. |

Clear coastal orientation uses the sea and mainland in opposite quadrants 50–150 km away. The map audit describes ambiguous cases. Use oriented Earth cells as the parent of the rainfall comparison if they include at least 20 cells in three geographic groups and the largest group contributes at most 80%. A group connects neighboring samples up to 250 km apart. A qualifying rainfall subset with limited geographic coverage is reported as sparse. If no cells pass the rainfall screen, fall back to the geographic comparison and say so. A small range of values from a single coast can be especially misleading.

The comparison uses the 1970–2000 WorldClim 2.1 global 10-arc-minute land grids for temperature, precipitation, and elevation, with Natural Earth ocean geometry. Town names identify Earth samples. The raw files live in `~/Documents/RPGs/worldbuilding/taelgar-environment/earth/sources/`. Each cell receives equal weight. River and lake proximity can qualify an interpretation. The model has no tested numerical adjustment for either. These inputs also leave wet-day counts, daily variability, and storm durations open. [WorldClim data](https://www.worldclim.org/data/worldclim21.html)

Spring and autumn estimates use the actual monthly normals of the selected cells. The two Taelgar circulation maps provide seasonal endpoints. They leave the date of a monsoon transition or the first winter storm at a particular point uncertain.

## Trying a point

From the vault root on Tim's Mac:

```sh
~/.local/miniforge3/envs/taelgar/bin/python _scripts/predict_climate.py --place Darba
~/.local/miniforge3/envs/taelgar/bin/python _scripts/predict_climate.py --point 6100 5300 --month 4
~/.local/miniforge3/envs/taelgar/bin/python _scripts/predict_climate.py --route Darba Tokra --json
~/.local/miniforge3/envs/taelgar/bin/python _scripts/predict_climate.py --spot-checks
```

The default report compares January and July. Add `--html` to produce a standalone review page with a summary, points on the model drawing, and an expandable calculation for each. The JSON output includes all twelve months, sample coordinates, names and selection criteria. Named places currently use the pilot's seven-entry coordinate lookup. Every coordinate and supported hex uses the same calculation. For a blind trial, judge the conditions before reading the regional atlas or played weather.
