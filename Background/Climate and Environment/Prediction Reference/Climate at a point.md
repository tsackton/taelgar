---
tags: [meta, status/check/ai]
name: Climate at a point
noPublish: true
POV: modern
---
# Climate at a point

Historical prototype. The climate, weather and habitat skills now use [[Point prediction]] in the Prediction Model folder.

The skill makes the climate estimate when the DM asks for it. The map supplies location and exposure, the physical model supplies the seasonal mechanisms, and Earth observations help judge their scale. Climate, dated weather and habitat use the same reading of the site.

## How to make a prediction

Locate the point with the map helper below. Read [[Taelgar Climate Model#Continental framework]] for temperature and moisture, then follow the mapped region into the appropriate **physical** note. The polygons and the rows in [[Seasonal circulation]] help find the relevant passages. Use both adjoining accounts at a boundary. Outside the diagram, use the continental mechanisms supported by the geography and identify any missing regional information.

| Where the point lies | Physical passages to read |
| --- | --- |
| Western ocean coast, western forests and inland rain shadow | [[Western Ocean and Coast Circulation]] and, near a divide, [[Sentinels and Continental Weather Connections]] |
| Nevos coast, Hara and sheltered Garamjala | [[Dunmar and Nevos Circulation#Seasonal cycle]] and [[Dunmar and Nevos Circulation#Terrain and monsoon progression]] |
| Nayan and Shrev country, southern mainland, Great Desert or Orekatu | [[Southern Tropical and Desert Circulation]] and the neighboring Nevos or Green Sea account where its inflow reaches the point |
| Sembara, Green Sea coasts and islands | [[Green Sea Atmospheric Circulation]] and, where water temperature matters, [[Green Sea Ocean Circulation]] |
| Sentinel highlands, leeward basins and inland storm passages | [[Sentinels and Continental Weather Connections]] and the upwind regional account |

Follow the seasonal source of air and water to the site. Read the local sequence across the year. When does daytime heat peak? When do damp air, cloud or clearing change the nights? Which slopes receive the rain, how far does it penetrate, and when does it retreat? Include an adopted regional magical influence where the map and text support it. [[Map evidence]] records what the art can establish. Relief ink locates rough country. Site height, drainage and upstream discharge require other evidence.

Use Earth observations to answer particular questions of magnitude. A same-latitude coast may help estimate temperatures while a monsoon coast at a different latitude may better illustrate rainfall during sustained inflow. Choose a parallel for its physical relevance before looking at its numbers. Check how elevation, continentality, exposure or the timing of the rains limits the comparison. Where several choices fit, use their spread to judge how much precision the evidence supports. The regional sections of [[Taelgar Climate Model]] identify parallels and the features they illustrate. For a Southern Hemisphere comparison, align the relevant seasons before comparing monthly normals. Each number still needs a reason to transfer to this site.

Give typical daytime highs and overnight lows in °F and precipitation in mm per month for the requested season. Use rounded estimates or a useful range. Say which map facts and passages determined the answer, which Earth observations supplied scale, and where judgment was needed. Check heat, cloud, moisture and seasonal contrasts together. A monthly mean and a hot afternoon within a dry break describe different things. For the same point and season, reuse a climate estimate already made in the conversation unless new evidence or an explicit independent trial calls for a fresh reading.

For blind checks, use the map, the continental framework, regional physical mechanisms and measured Earth comparisons. Keep the target's Gazetteer, Regional Atlas, dated examples from play and mapped vegetation out of this first reading. Use named places in a physical passage to locate a regional gradient. Reserve published numbers for the target itself for a check after the blind estimate. Keep spot-check results outside the reference. Diagnose repeat failures at the scale of the mechanism or skill instruction that produced them.

The regional map uses the inner frame of the two continental pressure diagrams. Its estimated registration to the master is documented in [[Map evidence]]. These outlines are a new interpretation of the older maps. The southern western winter-rain area includes coastal lowlands, inland valleys and the low western forest foothills. Forest shading follows the summer moisture hatching on the western regional diagram. Its consequence concerns the surviving enchanted woods within that area. The Eastern Isles outline identifies the general island chain for reporting possible exposure to its adopted storms. It does not establish the reach or frequency of individual storms. A shaded region crossing open water can supply a seasonal account there. The Earth observations used here cover land.

## Earth comparison settings

These settings control the helper’s geographic comparison sample. Its percentiles describe variation among Earth cells. The skill decides which measurements bear on the Taelgar point. Months refer to the ordinary Taelgar calendar. “Northern summer” means June–August and “northern winter” means December–February on both worlds.

| Setting | Value | Meaning |
| --- | --- | --- |
| Latitude tolerance (degrees) | 2 | Compare the same signed latitude within this distance. |
| Coast-distance boundaries (km) | 30, 120, 300, 650, 1200 | Choose the band containing the point. The upper boundary belongs to the nearer band. |
| Wet-season ratio | 2 | In a summer-wet or winter-wet sample, the wet quarter receives at least this multiple of the opposite quarter's precipitation. |
| Dry annual precipitation (mm) | 300 | The dry sample falls below this total. Summer-wet and winter-wet samples start at this total. |
| Year-round monthly precipitation floor (mm) | 30 | In a year-round wet comparison every month meets this minimum. |
| Lowland sensitivity (m) | -500, 500 | When height is unknown, repeat the comparison with only lower-elevation Earth cells. |
| Upland sensitivity (m) | 1000, 2500 | Repeat with only Earth cells at these elevations. Both ranges are scenarios for the same coordinate. |
| Boundary uncertainty (diagram pixels) | 8 | Within roughly 37 miles of a sketched edge, show geographic comparison data and the alternative influences. The width describes uncertainty in the drawing. |

Clear coastal orientation uses the sea and mainland in opposite quadrants 50–150 km away. The map audit describes ambiguous cases. Use oriented Earth cells as the parent of the rainfall comparison if they include at least 20 cells in three geographic groups and the largest group contributes at most 80%. A group connects neighboring samples up to 250 km apart. A qualifying rainfall subset with limited geographic coverage is reported as sparse. If no cells pass the rainfall screen, fall back to the geographic comparison and say so. A small range of values from a single coast can be especially misleading.

The comparison uses the 1970–2000 WorldClim 2.1 global 10-arc-minute land grids for temperature, precipitation, and elevation, with Natural Earth ocean geometry. Town names identify Earth samples. The raw files live in `~/Documents/RPGs/worldbuilding/taelgar-environment/earth/sources/`. Each cell receives equal weight. River and lake proximity can qualify an interpretation. The model has no tested numerical adjustment for either. These inputs also leave wet-day counts, daily variability, and storm durations open. [WorldClim data](https://www.worldclim.org/data/worldclim21.html)

Earth comparisons include actual monthly normals for spring and autumn. Interpret these in light of the Taelgar seasonal sequence. The two Taelgar circulation maps provide seasonal endpoints. They leave the date of a monsoon transition or the first winter storm at a particular point uncertain.

## Trying a point

From the vault root on Tim's Mac:

```sh
~/.local/miniforge3/envs/taelgar/bin/python _scripts/predict_climate.py --place Darba
~/.local/miniforge3/envs/taelgar/bin/python _scripts/predict_climate.py --point 6100 5300 --month 4
~/.local/miniforge3/envs/taelgar/bin/python _scripts/predict_climate.py --route Darba Tokra --json
~/.local/miniforge3/envs/taelgar/bin/python _scripts/predict_climate.py --spot-checks
```

The default report shows January and July **Earth evidence**. Add `--map-only` for the map and circulation lookup alone, or add `--compare-earth LAT LON` for each additional Earth site you select. Use `--earth-point LAT LON --month 1 7` for an independently chosen Earth comparison. Add `--html` to a Taelgar query for a map and an expandable record of the evidence. Generating the Taelgar estimates themselves requires running the skill. The JSON output includes all twelve months, sample coordinates, names and selection criteria. Named places currently use the pilot's seven-entry coordinate lookup. Every coordinate and supported hex uses the same calculation. For a blind trial, judge the conditions before reading the regional atlas or played weather.

## Repeating the point checks

Ask the local-climate skill to repeat the five `--spot-checks` locations for January, April, July and October. Each reader gets the same points and references. Hold earlier estimates and the DM’s comments back until each reader has recorded the numbers, the physical reasoning and the Earth evidence for each site. Then place the readings side by side. Compare the season of peak heat, winter nights, rainfall contrasts and the largest numerical disagreements. Use one identified reading when running the weather and habitat examples. The review sheet belongs with the generated material in `~/Documents/RPGs/worldbuilding/taelgar-environment/`. A saved review records that trial and supplies no inputs to subsequent climate estimates.
