---
name: local-climate
description: Judge typical seasonal temperatures and rainfall anywhere on the Taelgar map using the regional model, mapped geography and Earth observations. Use for local climate, route contrasts, blind spot checks and review of DM corrections.
---

Apply the [shared prediction method](<../../../Background/Climate and Environment/Prediction Model/Point prediction.md>). Use the continental index to find the shared Regional Atlas chapter and compare its seasonal account with the mapped evidence. For a named place the helper resolves only its identity and its world-map locator from the Gazetteer. The live Photoshop master supplies terrain.

From the vault root, use the climate Python environment described in the shared method to gather evidence for the requested months or all twelve. Use native map pixels with `--point X Y`, a hex with `--hex`, a Gazetteer name with `--place`, or multiple places with `--route`. For a blank locator or a linear feature, ask for the desired hex or native map position. Use `--json` for the underlying measurements. For example:

```sh
python _scripts/predict_climate.py --route Darba Tokra --month 1 4 7 10 --season-map both
```

Open the returned PNG and compare the summer and winter air routes at the marker before estimating the seasonal cycle. For a review show the image and identify the map feature that mattered.

Form your own estimate from the seasonal cycle, the site's exposure and measured parallels that fit the particular climate variable. Name a comparison and its use where it materially determines a number. The helper reports Earth observations, including high and low elevation scenarios. It can also retrieve observations at an Earth coordinate you choose. A concentrated sample may still be useful for one variable and misleading for another. Report typical highs, lows and monthly totals with units. Include the principal uncertainty when it changes the usable answer. On open water, distinguish physical expectations from unavailable land-based normals.

For a blind point comparison, keep drawn cover hidden and use only the inputs specified in the shared method. Make the point judgments before comparing them. For a repeatability test, start a fresh reading with the same inputs and withhold the previous results. Surface disagreements affecting climate character or play. A list of Earth medians from `--spot-checks` supplies evidence for this exercise.

When the DM corrects the usual conditions, follow [When the DM corrects a reading](<../../../Background/Climate and Environment/Prediction Model/Point prediction.md#when-the-dm-corrects-a-reading>) to propose a place entry and any change to the regional model.
