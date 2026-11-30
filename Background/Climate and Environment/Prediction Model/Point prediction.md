---
tags: [meta, status/check/ai]
noPublish: true
name: Point prediction
POV: modern
---
# Point prediction

This folder holds the climate model for weather, climate and habitat queries. Use a place note only to resolve its name and world-map locator. The physical accounts supply the seasonal pattern. Earth observations help the reader estimate its magnitude. Reuse the same local climate when generating an episode or inferring a habitat.

## Find the point and its air supply

Run the helper from the vault root with the Python environment in the [climate setup guide](../../../_scripts/taelgar_environment/README.md). Use the configured interpreter directly when the environment is inactive. Use `--place`, `--point X Y` (native pixels), `--hex` or `--route`. The output gives mapped water, latitude, nearby rough terrain, the matching [[Regional circulation lookup|circulation rows]] and Earth comparisons. `--map-only` omits Earth data. See [[Evidence from the basemap]] for ambiguous terrain or a map reading close to a boundary.

For a fresh climate or habitat judgment add `--season-map both` to the same query. For dated weather select `winter` or `summer` by the northern circulation in effect; use `both` during a transition. Supply all route stops together in travel order. Open the reported PNG before judging the point. It places numbered stops on copies of the same continental maps you can open in the vault. The legend lists any stops outside the chart. Text output gives its temporary path; JSON with this option returns `seasonal_map`, `sites` and `earth_points`. HTML embeds the marked view.

Find the numbered site on each requested chart. Trace the prevailing air back over sea or land and across any intervening divide. Dashed outbreak arrows show a possible episode; their proximity to a point gives no recurrence rate. Use [[Climate Maps#Prediction maps]] to select any regional map needed to trace a gap, storm, current or rain shadow. For a blind vegetation comparison use the cover-free continental view and defer regional artwork that would reveal the local cover. A continuation can reuse a reading from the same places and seasonal phase. For review, show the marked image and say in one sentence how the visible circulation affected the judgment. Identify off-chart stops or unresolved exposure explicitly.

Open [[Continental prediction index]] with the helper’s system names, surface, exposure and any regional departure. It routes named and unnamed points to the same regional sections. For a transition, trace the plausible air routes on both sides. If the point falls outside the drawing, use the continental framework below and carry any unresolved geographical choice into the prediction.

Follow the air from its source across sea, plains, gaps and divides. Summer and winter below are northern seasons. In summer the tropical rain belt, ocean ridges and temperate storm tracks shift north. Land heating draws moisture inland where the winds cross open water. A hot interior can sustain a heat low under dry, stable air. In winter, western storms reach farther south. Northern continental highs send cold outbreaks toward the temperate districts between maritime storms.

On a continental route, follow the same disturbance from one air supply to the next. A winter western front can wet Chardon, snow on the Sentinels, then redevelop east of the mountains with fresh gulf moisture. In summer a dry ridge over Chardon can coincide with rain on the eastern foothills. Check which side supplies the air on that day. The broad seasonal pattern permits both a western passage that fades at the crest and one that affects both sides.

Latitude sets the broad temperature range. Inland clear skies permit stronger heating by day and cooling at night. Maritime inflow moderates these swings where terrain admits it. Uplands can be cool above warm valleys, and cold air can collect in a winter basin. Moist ascent supplies windward rain or snow; descending air warms and dries. Snowmelt, soil storage and water from upstream can keep a site green well beyond its rainy season. Shallow fog can wet vegetation even when rainfall is sparse.

## Judge the season and the numbers

Establish the local seasonal cycle before estimating a month. Decide when daytime heat peaks, when moist air reaches the site, and how long the ground or vegetation retains water. Use the relevant regional account for ordinary spells and any adopted magical influence. For a habitat question, [[Seasonal water and habitat]] gives the landscape consequences.

Choose each Earth comparison for a physical reason before inspecting its values. Latitude and maritime access may guide winter temperatures; an exposed monsoon coast elsewhere can better illustrate summer rain. Match the season across hemispheres. Check whether the Earth sample reproduces the relevant season. A group selected for summer rain may have a parched winter even where Taelgar receives winter storms. Inspect sample elevation and geographic concentration when either could distort the answer. Document a consequential assumption, such as a basin floor's altitude. `--elevation LOW_M HIGH_M` compares Earth elevations as a scenario. The map cannot supply those bounds.

Give typical daily high and overnight low in °F and total precipitation in mm/month. Round the judgment to the precision the evidence supports. Check pre-rain heat against cloudy wet-season afternoons, humid nights, and conditions during breaks. Explain briefly which physical detail and which observations carry the estimate. Open water has a circulation account; the available WorldClim normals cover land.

```sh
python _scripts/predict_climate.py --route Darba Tokra --month 1 4 7 10 --season-map both
```

`--earth-point LAT LON` looks up a 10′ WorldClim land cell. Add repeatable `--compare-earth LAT LON` to a query for additional parallels. `--json` includes all twelve months; `--html` displays the helper's evidence. Runtime inputs are the live MapV4 Photoshop master, shared hex geometry and the WorldClim/Natural Earth data. The skill makes the Taelgar estimate.

## Blind spot checks

Read only this model and the measured evidence. Keep drawn vegetation hidden until after the habitat prediction. Generate independent readings of the `--spot-checks` sites before comparing them to each other or to the DM’s comments. Compare the seasonal sequence, spatial gradients, and temperature and rainfall differences. Use one identified reading for the associated weather and habitat. Review sheets stay outside the vault and never become point parameters.

%% Sources: Taelgar Climate Model, continental framework and seasonal atmospheric model, and the earlier Climate at a point prediction method. %%

%%^povNotes:v1%%
Temporal coverage: modern baseline for the three prediction skills.
%%^End%%
