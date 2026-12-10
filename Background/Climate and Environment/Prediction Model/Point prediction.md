---
tags: [meta, ai/maintained]
noPublish: true
name: Point prediction
POV: modern
---
# Point prediction

Start with the two seasons in [[Climate and Environment]]. The [[Continental prediction index]] takes you from a point on the map to the relevant passage in the Regional Atlas. The atlas describes Taelgar. Earth observations help estimate how warm or wet a particular season could be. Gather the physical evidence from the regional text, maps and Earth observations. For local-environment, finish a model-based draft before checking site-specific accounts.

## Find the point and its air supply

From the vault root use the Python environment in the [climate setup guide](../../../_tools/Scripts/taelgar_environment/README.md). Supply a square with `--grid` to sample its center, or use `--point X Y` for an exact native point. Either the global or the atlas square address works. `--route` accepts square addresses, `X,Y` points and Gazetteer names in travel order. For `--place`, the helper uses the note's saved native point or a single world-map square locator. If neither resolves, use a confirmed square or exact point for that place.

```sh
python _tools/Scripts/predict_climate.py --route 117.125 12.13.75 "5034, 4786" --month 1 4 7 10 --season-map both
```

For a fresh climate or habitat reading, open both images returned by `--season-map both`. The local terrain sheet shows a ring around each site, 240 miles of country across each panel and the shapes of the drawn features. Follow the coast, rivers, mountain chains and gaps out from the ring. Use the continental charts for the winds in *both* seasons. For dated weather choose northern `winter` or `summer` and use both in a transition. Follow the air upstream from each marker over land, water and any intervening divide. Dashed outbreak arrows show possible events. The [[Background/Climate and Environment/Prediction Model/Regional circulation lookup]] identifies the prevailing winds and mapped departures, and [[Climate Maps#Prediction maps]] lists the regional charts for a closer look. Consult [[Evidence from the basemap]] when the height, slope or surface is uncertain. Use the continental pattern for an off-chart site and say which local detail remains unknown.

Read the atlas section for the site’s exposure. At a boundary compare both sides. On a route follow the same disturbance as it crosses the terrain. For review, show the marked chart and identify the feature that affected the judgment. When continuing an episode, reuse the reading for the same sites and seasonal phase.

For an unnamed site near a regional boundary, use the physical landmarks in the atlas to place it. Mark the site and nearby landmarks together with `--route` and `--season-map both`. Follow the mapped ridge or river between those markers. A nearby confluence can identify a highland river valley even when the generic circulation label also covers the lowlands. Proximity alone leaves the marker's precise elevation and local drainage open.

## Check local evidence

In the second pass of local-environment, check the draft against local evidence. Search the Gazetteer for both forms of the square address in world-map locator entries. Use a nearby place’s exact v2 locator when available. A separate label anchor identifies only where to draw the name. For an older locator, confirm the place against a mapped landmark or ask for a position on the current map. A settlement in the square gives evidence about its own terrain. Apply it across the square only where the atlas or landforms support that extent.

Check the atlas for adopted local exceptions and [[Climate by Place]] for established geography, habitat or seasonal conditions. [[Agriculture and Seasonal Landscapes]] and relevant local sources can establish what occupies the ground and how people use it. Compare the accounts with the original draft before revising it. Check the site, extent, and season of each claim and distinguish a single observation from a usual condition. Use documented local conditions to explain apparent mismatches. Keep a short, labeled discrepancy for a material disagreement even when the final reading uses the established local condition. State what the account says, what the physical model suggests, and which assumption or physical constraint is in question. Keep compatible details inferred from the physical setting. In a blind check, defer these checks until a requested comparison.

## When the geography is undecided

Start with what holds across the plausible readings, such as the source of the summer winds or the length of winter. If an unresolved feature changes the answer, name it and show what follows under each plausible assumption. At the southern Garamjala rim, for example, a site above the cliffs can miss nearly the whole monsoon, while a site below them can receive tropical sea air and sustain wet forest. State what would distinguish the cases, such as the position of the escarpment. The DM can leave that question open.

At the usual 24-mile scale, describe one landscape first. A riverbank can stay green below a dry plain, or a stream can run through a wooded valley. Those features can coexist in the same square. Give each its extent in a sentence. Use separate cases when a credible unresolved feature changes the dominant landscape across the square, or when it changes the particular crossing, camp or field the user asked about. At the Elderwood margin the reach of enchanted summer mist can change the whole forest under the same rainfall. Give the rainfall once. Above and below the Garamjala cliffs, temperatures, rainfall and habitat can all change. Give each case its own seasonal reading. Where the regional evidence settles the landscape, state it plainly and confine any doubt to the detail actually in question. If nothing favors a particular local feature, give the regional expectation at the scale the evidence supports. An unusually wet year is ordinary variability within a climate. An undecided route for moist air can imply two different climates, each with its own wet and dry years.

## When the DM corrects a reading

When the DM describes what a place or stretch of country is usually like, compare the ruling with its entry in [[Climate by Place]] and the relevant atlas passage. Leave generated estimates in the review. A storm or thaw on one journey belongs in [[Weather in Play]]. If the DM also says how often it happens, that statement can support a place entry.

- **Place record.** Show the single-place heading and the sentence you would add or revise in [[Climate by Place]], with a brief attribution to the DM or a link to the source they identify. Check the geography against the Gazetteer or map before attaching a regional name to feedback on an anonymous site. Give each place in a batch its own entry. Name the season and preserve any uncertainty about how far the ruling extends.
- **Regional model.** If the ruling suggests a change to the atlas, separately identify the section and propose its wording. Explain the inference, including which wind exposure, terrain, drainage or other condition would give comparable sites the same result. A local exception can stand on its own.

Ask which changes to adopt. Apply only those the DM accepts, amending an existing account where it already covers the ruling. An accepted regional change belongs in the shared atlas passage used for other sites with those conditions, including unnamed ones.

## Weather for a campaign

For dated campaign weather, look up the place or route and dates in [[Weather in Play]]. Use the latest relevant observation and follow its link to any saved forecast. If the entry has no forecast link, the campaign, dates and route can identify an episode in `Weather Prep/`. A played description or correction from the DM settles overlapping conditions. Carry its effects forward and reuse the remaining forecast where it still fits.

When asked to save prep, keep one note per episode in `Background/Climate and Environment/Weather Prep/` with `noPublish: true`. Name it for the campaign, starting DR date and route or place. Give each day a dated heading so a played entry can link directly to it. Continue in the same note when asked to save more of the journey. When recording played weather, include only what the table established, at the precision described in play. Link the session and, if that prep was used, the forecast day.

## Judge the season and the numbers

Work out when heat peaks, when the rains arrive and how long water stays in the landscape. Humid, cloudy days can have lower afternoon highs and warmer nights than a clear break in the same month. Use °F for typical daily highs and overnight lows and mm/month for monthly precipitation. Round to the precision the evidence supports. A prepared week is one plausible sequence within that climate.

Choose Earth parallels by **the feature being compared**, before looking at their numbers. Winter temperatures may resemble a coast at the same latitude while peak rain resembles a different monsoon coast. Match seasons across hemispheres. Check the site's height, maritime exposure and side of the first upwind divide before adopting a parallel. A rainfall sample selected by the helper's regional label already assumes that rain regime. Where the exposure is disputed, use an independent comparison for each defensible case or give a qualitative seasonal range. An average across a desert plateau and a humid coastal plain describes neither site. `--elevation LOW_M HIGH_M` explores a height assumption. Give the local reason for that assumption. WorldClim covers land.

When the terrain rises inland, weigh the competing effects by season. On a clear summer day a sheltered inland valley can heat more than the nearby coast. Cloud on a windward slope and higher elevation can suppress afternoon heat, while dry inland nights can cool sharply. Trace the air to the actual slope before deciding which effect matters. On major mountain chains consider whether the marker reaches the alpine zone. Compare high ground with a high Earth site of comparable exposure and growing season. If height remains unresolved, report the supported range or contrast.

### Explain an Earth comparison

For a local-environment reading, default to two named places that explain different features. Locate each for a reader who has never been there, describe what they could see there, and say what it helps picture in Taelgar. Link to a verified page that shows the feature, such as a park guide or photo gallery. For a focused comparison, one place is usually enough. For a climate comparison, name the season and quantity it helps estimate. For a numerical claim, put a measured value next to the Taelgar estimate for the same quantity and season. Explain what they share and why a gap is credible. Keep numerical sources with the estimates they support. A comparison for summer nights can leave rainfall entirely open. If a large difference lacks a physical or vault-supported explanation, seek a better match, widen the range or leave that quantity open.

As an example of the numerical comparison, a WorldClim cell in the wooded Green Mountains of Vermont in the northeastern United States (44.25°N, 72.85°W, mean elevation 546 m) has typical July nights around 54°F. For a comparable Taelgar upland, an estimate in the mid-50s means a traveler may want a blanket even after a warm day. The comparison helps with the overnight low. It gives little guidance about how much rain crosses a Sentinel divide.

The automatic WorldClim sample is a geographic cross-check. Latitude and distance to sea can match while elevation, winds or access to moist air differ. The helper can further select for one coast orientation or an assumed seasonal rainfall pattern. Each high, low and rainfall figure is a separate median across cells. The middle 80% describes variation among those Earth cells. A nearby town in the sample inventory helps locate a cell. Give the reader the chosen comparison and its meaning first. Put sample tables in optional evidence. In a review, show one material disagreement with the sample in the same units and explain which evidence carried the prediction. If the original reasoning leaves the gap unexplained, say so.

Use `--earth-point LAT LON` for a direct 10′ Earth land-cell lookup or `--compare-earth LAT LON` alongside a Taelgar site. Check the returned elevation and shift the months if comparing across hemispheres. Use `--sample-details` for the automatic sample tables and height comparisons. `--map-only` skips Earth data. `--json` includes all months and the requested map paths. `--html` embeds the maps.

**At sea**, give highs and lows for the air on deck. Water usually narrows the day–night swing, while a front or an offshore wind from land can change air temperature sharply. For a numerical Earth check, choose comparable latitude, season, current and exposure before consulting a buoy climatology or an offshore reanalysis cell. Use air temperatures for highs and lows and accumulated precipitation for rainfall. If marine observations are unavailable, label the Taelgar ranges as estimates and give the seasonal pattern where a monthly total is poorly constrained. For dated weather, carry the same wind shift, visibility and lingering swell along the route and into a continuation. [NOAA buoy climatologies](https://www.ndbc.noaa.gov/climate.php) · [ERA5 offshore air and precipitation data](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-timeseries)

## Match the detail to the question

For a quick question, answer it directly with the seasonal or local qualification that matters. An ordinary local-environment reading orients the reader to the geography, then gives a compact account of climate, habitat and water, human uses, and Earth parallels. Include representative monthly climate figures where the evidence supports them. Give enough physical detail to picture the site at the table. See [[Seasonal water and habitat]] for habitat and human uses.

Expand along the dimension the user asks about. A year of campaign planning can call for a monthly table, starts and breaks in the rains, or the window for snow-free travel. A farmer asking about a single valley needs spring ground conditions, dry-season water and frost risk. A habitat close-up can follow a traveler from the river to the hillside. Use the same annual judgment at each depth.

## Blind spot checks

Use the shared atlas, the map with vegetation hidden, and the measured Earth evidence. Defer any regional image that shows drawn cover until after the inference. Infer habitat with [[Seasonal water and habitat]]. For a blind weather episode, take any supplied starting conditions as given and identify any weather you assume for the preceding days. Withhold saved forecasts and played observations until comparison. Complete the reading before revealing mapped cover or consulting past results. For independent checks reuse the same native points and compare seasonal cycles and geographic gradients.

At review, say which evidence supports a match or a conflict. If the terrain is undecided, judge whether the outcome follows from its stated assumption and leave the actual landscape open. A discrepancy with established geography leads back to the shared regional account. Keep the original predictions and verdicts in the review material.

%%^povNotes:v1%%
Temporal coverage: modern baseline for local-environment and prepare-weather.
%%^End%%
