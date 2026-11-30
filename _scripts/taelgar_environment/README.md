# Taelgar environment prototype

## Evidence for the local-climate skill

The skill uses the map, the seasonal circulation notes and Earth comparisons to estimate Taelgar conditions. From the vault root, `predict_climate.py` retrieves the evidence used in that estimate.

```sh
ENV_PY="$HOME/.local/miniforge3/envs/taelgar/bin/python"
"$ENV_PY" _scripts/predict_climate.py --place Darba --map-only
"$ENV_PY" _scripts/predict_climate.py --spot-checks --month 1 4 7 10 --html
"$ENV_PY" _scripts/predict_climate.py --earth-point 29.95 -90.07 --month 1 7
```

Taelgar queries report distances to mapped water, relief marks, coastal exposure and the physical system marked on the seasonal diagram. The Earth tables give the spread between comparable places. Use `--vegetation` to reveal the mapped cover after a blind reading. A standalone `--earth-point LAT LON` reads the original WorldClim grid for an independently chosen Earth coordinate. Repeat `--compare-earth LAT LON` to include additional cells alongside either kind of query. For land cells with complete data, `--json` includes all twelve monthly normals.

[Prediction Model](<../../Background/Climate and Environment/Prediction Model/>) contains the skill's setting material, location registry, circulation polygons and preview, and the frozen 4-pixel map layers in `Prediction map layers.npz`. The helper reads this snapshot by default. To evaluate a different master, set `TAELGAR_MAP_PSB` to its path. The normal map extractor checks for an existing external cache and rebuilds it when needed. Both paths use the hex geometry in `taelgarverse-core` (`TAELGAR_MAP_CORE`). Earth comparisons read the WorldClim and Natural Earth sources or their local indexes (`TAELGAR_EARTH_DIR`). With `--map-only`, the packaged map, shared grid and Python environment suffice.

## Earlier Dunmar and Chardon pilot

The pilot predicts climate, habitat, and dated weather on land around Dunmar and the Gulf of Chardon. The comparison sheet opens directly in a browser. It contains six pairs of points, four seasonal dates, and eight weather seeds by default. All controls for the paired trials work offline.

## Use the sheet

Start with **Use mapped vegetation** and **Show place labels** unchecked. Change the weather seed to see another realization of the same season, or change the season to compare the same points through the year. Each site shows its typical high and low. Each forecast day has its own high and low. The temperature selector switches between Fahrenheit and Celsius, including in an open live lookup. Show the place labels to orient yourself. Switching on mapped vegetation reveals the drawing alongside the climate-derived habitat. Expand **Inspect model inputs** to see the reasons and hexes. Keep the pair, date, and seed when comparing a change to a model rule.

After making a blind assessment, turn on **Check temperatures against Earth**. The overview shows where each trial point falls outside the middle 80% of geographically comparable Earth cells in each month. Open a point’s details to see the full year of daytime highs, overnight lows, and day–night ranges. Expand **Geography, coverage and sources** for the sample size and locations. Each group lists a nearby town, its distance and direction to a representative grid cell, and coordinates for both that cell and the group’s centre. The temperature band uses the entire sample.

Run these shell commands from the vault root on Tim’s Mac.

```sh
ENV_PY="$HOME/.local/miniforge3/envs/taelgar/bin/python"
"$ENV_PY" _scripts/environment.py review
"$ENV_PY" _scripts/environment.py serve
```

The sheet is written to `~/Documents/RPGs/worldbuilding/taelgar-environment/environment-review.html`. The server prints its loopback address. In the live sheet, click a map or use the lookup form to enter a registered place such as Darba, a hex, or native pixel coordinates. A point outside the two pilot areas returns a coverage message. Leave the server running while using live queries. Run `review` again and reload the browser to update the six precomputed comparisons after editing the data. Restart the server after changing Python code or the master map.

## Query the engine

```sh
"$ENV_PY" _scripts/environment.py climate --place Tokra --date 1752-07-15
"$ENV_PY" _scripts/environment.py climate --place Darba --date 1752-01-15 --temperature-check
"$ENV_PY" _scripts/environment.py habitat --point 5280 7200 --date 1752-07-15
"$ENV_PY" _scripts/environment.py habitat --point 5280 7200 --date 1752-07-15 --vegetation
"$ENV_PY" _scripts/environment.py weather --route Darba Tokra Askandi --date 1752-07-15 --days 2 --seed 7
```

All three queries return JSON. They accept a registered settlement, a native Photoshop point (`x` right, `y` down), a Taelgar map hex (such as `15.09.E.01`), or an ordered route of settlements and hexes. Names resolve to map coordinates. A single hex resolves to its center, so a town or a river elsewhere in that hex can have different conditions. Climate and habitat sample every waypoint on the requested date. Weather advances the DR date by the requested days at each waypoint. A one-day stop is the route default. For unequal stops, query consecutive legs with the same seed. DR uses 365 days every year.

To make another standalone sheet, use `review --year 1748 --seed 25 --seeds 12 --output FILE`. Its four trials begin on the fifteenth of January, April, July, and October.

All three queries accept `--temperature-check`. Each waypoint receives a `temperature_check` object covering all twelve months. This compares the model’s midmonth typical highs and lows with long-term Earth monthly averages. The day–night comparison uses the monthly high minus low in each individual Earth grid cell. The same location produces the same check across seeds and dates. A daily weather extreme can exceed a monthly climate range.

## Earth temperature reference

The reference uses WorldClim 2.1 monthly mean daily maxima, minima, and precipitation for 1970–2000 at ten arc-minute resolution, its matching elevation grid, and Natural Earth marine polygons. Natural Earth populated places supply the names. States and provinces appear where Unicode CLDR confirms the name in that country. Run-time queries use a local index. The source archives and derived index live outside the vault under `~/Documents/RPGs/worldbuilding/taelgar-environment/earth/`. Set `TAELGAR_EARTH_DIR` to use another location. [WorldClim 2.1](https://www.worldclim.org/data/worldclim21.html) · [Natural Earth ocean polygons](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-ocean/) · [Natural Earth populated places](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-populated-places/) · [CLDR subdivisions](https://raw.githubusercontent.com/unicode-org/cldr/release-47/common/subdivisions/en.xml)

Earth cells must fall within two degrees of the site’s latitude, in the same distance-to-sea band, and meet the terrain criteria shown for that site. For example, a smooth shore draws from Earth lowlands up to 150 m above sea level. A flat inland site can also draw from plateaus. For a directional coast, the engine measures sea and mainland in opposite quadrants 50–150 km from the site. If each occupies at least 60% of its quadrant, the engine looks for that orientation on Earth. It prefers this narrower sample when at least 20 cells from two geographic groups qualify.

The preferred sample depends only on geography. An additional rainfall comparison uses the modeled seasonal pattern. An elevation comparison shows the baseline sites at or above 1,000 m where this assumption is relevant. Wind, sea temperature, local mountain shelter, and lake effects can all explain departures from the Earth sample. The map supplies relief symbols and leaves the actual site elevation open.

The 10th and 90th percentiles describe differences **between places**. Every matching cell counts equally. To show when one coast or region dominates, the engine groups cells connected by steps of at most 250 km. The sheet marks coverage as limited when fewer than 20 cells or three groups qualify, or when one group supplies more than 80% of the cells. You can still inspect the available values. A flagged month is a prompt to look at the size and persistence of the difference. The rainfall comparison also depends on the model’s rainfall assumptions and can have much narrower geographic coverage.

To prepare another machine, run these commands from the vault root. The first downloads the reference sources. The second builds the index using those local files. After an index rebuild, generate a new offline sheet with `review`.

```sh
"$ENV_PY" -m _scripts.taelgar_environment.earth_index fetch
"$ENV_PY" -m _scripts.taelgar_environment.earth_index build
```

## Change the model

[Model](<../../Background/Climate and Environment/Model/>) contains the complete authored runtime inputs. The engine opens these records and the map cache. It does not retrieve vault prose during a prediction.

| Editable source | What changes |
| --- | --- |
| [geography](<../../Background/Climate and Environment/Model/geography/>) | Coverage, moisture corridors, their strength and width, the Yuvanti barrier, local water contributions, and a short list of verified settlement coordinates. Geometry uses the native canvas. |
| [climate](<../../Background/Climate and Environment/Model/climate/>) | Regional temperature calibration, rainfall opportunity, coastal influence, and seasonal winds. The annual cycle interpolates between midmonth anchors. |
| [weather](<../../Background/Climate and Environment/Model/weather/>) | Seasonal selection weights, duration, strength, and local timing of regional episodes. A seed and DR date determine the same regional history regardless of the query order. |
| [habitats](<../../Background/Climate and Environment/Model/habitats/placement.yaml>) | Ordered placement rules using the annual cycle, near-water patches, interpretation of mapped cover, and seasonal descriptions. |
| [trials](<../../Background/Climate and Environment/Model/trials/first-comparison.yaml>) | Paired locations to display. Trial names and descriptions take no part in the predictions. |

The temperature curves are provisional. In Dunmar the inland spring curves allow hot afternoons and warmer nights as the season progresses. The coast retains a smaller summer day–night range. Darba’s ordinary coldest-month afternoons stay in the continental model’s 50s–60s °F.

Around Chardon the winter latitude gradient is steeper over open land. Gulf air also reaches the Chasa and Nahadi valleys and low forest foothills through mapped openings. Each route has a provisional width and strength, and rough ground reduces its influence. Nearby lake water moderates the remaining continental influence. The same local exposure reduces day-to-day air-mass temperature variation. Summer air warms more strongly inland, and the model keeps the mild winter lowlands even where comparable Earth interiors are colder. The climate and weather JSON return `high_c`, `low_c`, `high_f`, and `low_f` inside `temperature`.

## Map inputs

The extractor reads the current rivers, lakes, vector coastline, relief, vegetation, and latitude marks from the MapV4 Photoshop master. It writes a rebuildable cache at `~/Documents/RPGs/worldbuilding/taelgar-environment/cache`. Physical layers are identical between the blind and vegetation-on maps. The 2.4-mile cache cells support approximate distances to features drawn on the master. Relief and vegetation indices measure symbol density over a roughly 60-mile neighborhood. Individual slopes, actual elevations, small channels, farms, and local land use require finer geographic data.

The raw `plains` and `forest` keys retain their Photoshop layer names. The first records open or partly open ground, which can include savanna and bare desert. The second records trees, ranging from sparse woodland to upland pines or dense jungle. Where both marks occur, the map supports a mixture of open and wooded ground. Climate and water supply the ecological interpretation. The amount of ink in the neighborhood does not measure canopy closure.

The Python environment uses Pillow, NumPy, SciPy and PyYAML. A fresh extraction also uses `psd-tools==1.26.0`, installed for this prototype under the external working directory’s `dependencies/` on Tim’s Mac. `TAELGAR_MAP_PSB` can point to another copy of the master. `TAELGAR_MAP_CORE` can point to another taelgarverse-core checkout and `TAELGAR_ENV_CACHE` can move the cache. The self-contained HTML needs none of these to open.

Run the model regressions with `"$ENV_PY" -m pytest _scripts/tests/test_environment_*.py`.
