---
tags: [meta, status/check/ai]
noPublish: true
name: Point prediction
POV: modern
---
# Point prediction

Start with the two seasons in [[Climate and Environment]]. The [[Continental prediction index]] takes you from a point on the map to the relevant passage in the Regional Atlas. The atlas describes Taelgar. Earth observations help estimate how warm or wet a particular season could be. For an ordinary prediction, use the regional text and published maps directly. Links to Gazetteer articles, campaign sources and archived alternatives are for checking provenance when requested.

## Find the point and its air supply

From the vault root use the Python environment in the [climate setup guide](../../../_scripts/taelgar_environment/README.md). Supply a Gazetteer name with `--place`, a world hex with `--hex`, native pixels with `--point X Y`, or the stops of a `--route` in travel order. For a named site the helper reads only the place identity and its world-map locator.

```sh
python _scripts/predict_climate.py --route Darba Tokra --month 1 4 7 10 --season-map both
```

For a fresh climate or habitat reading, open the marked map for *both* seasons. For dated weather choose northern `winter` or `summer` and use both in a transition. Follow the air upstream from each marker over land, water and any intervening divide. Dashed outbreak arrows show possible events. The [[Regional circulation lookup]] identifies the prevailing winds and mapped departures, and [[Climate Maps#Prediction maps]] lists the regional charts for a closer look. Consult [[Evidence from the basemap]] when the height, slope or surface is uncertain. Use the continental pattern for an off-chart site and say which local detail remains unknown.

Read the atlas section for the site’s exposure. At a boundary compare both sides. On a route follow the same disturbance as it crosses the terrain. For review, show the marked chart and identify the feature that affected the judgment. When continuing an episode, reuse the reading for the same sites and seasonal phase.

For an ordinary place query, check the relevant region in [[Climate by Place]] for established geography, habitat or seasonal conditions. Respect the extent of each account. If it conflicts with the prediction, identify which shared assumption needs review. For a blind check, make the prediction first, then compare it with the place record.

## When the DM corrects a reading

When the DM describes what a place or stretch of country is usually like, compare the ruling with its entry in [[Climate by Place]] and the relevant atlas passage. Leave generated estimates in the review. A storm or thaw on one journey belongs in [[Weather in Play]]. If the DM also says how often it happens, that statement can support a place entry.

- **Place record.** Show the sentence you would add or revise in [[Climate by Place]], with a brief attribution to the DM or a link to the source they identify. Name the area and season the ruling covers. Keep any uncertainty about its limits in the wording.
- **Regional model.** If the ruling suggests a change to the atlas, separately identify the section and propose its wording. Explain the inference, including which wind exposure, terrain, drainage or other condition would give comparable sites the same result. A local exception can stand on its own.

Ask which changes to adopt. Apply only those the DM accepts, amending an existing account where it already covers the ruling. An accepted regional change belongs in the shared atlas passage used for other sites with those conditions, including unnamed ones.

## Weather for a campaign

For dated campaign weather, look up the place or route and dates in [[Weather in Play]]. Use the latest relevant observation and follow its link to any saved forecast. If the entry has no forecast link, the campaign, dates and route can identify an episode in `Weather Prep/`. A played description or correction from the DM settles overlapping conditions. Carry its effects forward and reuse the remaining forecast where it still fits.

When asked to save prep, keep one note per episode in `Background/Climate and Environment/Weather Prep/` with `noPublish: true`. Name it for the campaign, starting DR date and route or place. Give each day a dated heading so a played entry can link directly to it. Continue in the same note when asked to save more of the journey. When recording played weather, include only what the table established, at the precision described in play. Link the session and, if that prep was used, the forecast day.

## Judge the season and the numbers

Work out when heat peaks, when the rains arrive and how long water stays in the landscape. Humid, cloudy days can have lower afternoon highs and warmer nights than a clear break in the same month. Give typical daily highs and overnight lows in °F and precipitation in mm/month. Round to the precision the evidence supports. A prepared week is one plausible sequence within that climate.

Choose Earth parallels by **the feature being compared**, before looking at their numbers. Winter temperatures may resemble a coast at the same latitude while peak rain resembles a different monsoon coast. Match seasons across hemispheres. Check for a narrow geographic sample or a difference in elevation. `--elevation LOW_M HIGH_M` explores a height assumption. Give the local reason for that assumption. WorldClim covers land.

Use `--earth-point LAT LON` for a direct 10′ Earth land-cell lookup or `--compare-earth LAT LON` for an additional comparison. `--map-only` skips Earth data. `--json` includes all months and the marked map path when requested. `--html` embeds the marked view.

**At sea**, give highs and lows for the air on deck. Water usually narrows the day–night swing, while a front or an offshore wind from land can change air temperature sharply. For a numerical Earth check, choose comparable latitude, season, current and exposure before consulting a buoy climatology or an offshore reanalysis cell. Use air temperatures for highs and lows and accumulated precipitation for rainfall. If marine observations are unavailable, label the Taelgar ranges as estimates and give the seasonal pattern where a monthly total is poorly constrained. For dated weather, carry the same wind shift, visibility and lingering swell along the route and into a continuation. [NOAA buoy climatologies](https://www.ndbc.noaa.gov/climate.php) · [ERA5 offshore air and precipitation data](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-timeseries)

## Blind spot checks

Use the shared atlas, the map with vegetation hidden, and the measured Earth evidence. Defer any regional image that shows drawn cover until after the inference. Infer habitat with [[Seasonal water and habitat]]. Complete the reading before revealing mapped cover or consulting past results. For independent checks use the same `--spot-checks` sites and compare seasonal cycles and geographic gradients. A discrepancy leads back to the shared regional account. Review sheets stay outside the vault.

%%^povNotes:v1%%
Temporal coverage: modern baseline for the three prediction skills.
%%^End%%
