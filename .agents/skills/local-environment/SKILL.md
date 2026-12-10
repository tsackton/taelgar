---
name: local-environment
description: Describe what a Taelgar square, place, or route is usually like using the regional atlas, maps, and Earth evidence. Give local geography, typical temperatures and precipitation, habitat and water, human uses, and Earth parallels in one reading. Also use for focused questions about any of these, blind checks, and DM corrections.
---

Use this skill for a request as short as `local-environment grid 117.125`. A date can focus a reading on what the land usually looks like then. Use [prepare-weather](../prepare-weather/SKILL.md) for weather on specific days.

## First pass from the physical model

Follow the [shared prediction method](<../../../Background/Climate and Environment/Prediction Model/Point prediction.md>). Make a short working draft of the climate, habitat and water, plausible human uses, and Earth parallels before opening local accounts. Use the atlas's regional mechanisms and defer its target-specific examples to the second pass. From the vault root, use the climate Python environment described in the shared method to gather map and Earth evidence.

```sh
python _tools/Scripts/predict_climate.py --grid 117.125 --month 1 4 7 10 --season-map both
```

Use `--grid` with a global address such as `117.125` or its atlas form `12.13.64`. Either accepts a fine-square suffix such as `/21`. Use `--point X Y` for native map pixels and `--place` for a Gazetteer name. With `--route`, give names, square addresses or `X,Y` points in travel order. The helper resolves a named place from its saved native point or its square locator. Save the note's prose for the second pass. If the location is unresolved or the request names a linear feature, ask which square or native point to describe.

For a fresh reading, open the local terrain sheet and both seasonal circulation charts. Identify the relevant regional atlas passage. Follow the incoming air to the site, checking the upwind water, divides, and gaps. Inspect the drawn landforms to judge terrain, exposure, drainage, and whether the marker appears to be in a valley, on a plateau, or near a crest. For an ordinary reading, use `--vegetation` when mapped cover helps distinguish plausible habitats. Consult the [seasonal habitat method](<../../../Background/Climate and Environment/Prediction Model/Seasonal water and habitat.md>) and [Biomes of Taelgar](<../../../Background/Climate and Environment/Biomes of Taelgar.md>) to work out what grows and lives in the conditions you infer. Use the same annual cycle for the climate, habitat, and human uses.

## Second pass with local evidence

Once the draft is complete, [check relevant local evidence](<../../../Background/Climate and Environment/Prediction Model/Point prediction.md#check-local-evidence>). For a square, check both address forms and mapped landmarks for Gazetteer evidence. Look for adopted local exceptions in the atlas and consult the place and land-use records. Before revising, compare their claims about climate, habitat, water, and land use against the first pass. Test newly encountered crops and habitats against the growing season, moisture, and terrain you inferred. Check whether each claim applies to the same place, extent, and season, and whether a documented local condition explains an apparent mismatch.

Put a short **Discrepancy** note next to the affected section for any material disagreement. Link the vault claim, state what the first pass predicted, and explain the physical reason for the mismatch. Keep the flag even if the local evidence takes precedence in the main description. Mark any proposed explanation as tentative.

Give one integrated reading. Use established local conditions where they apply and carry forward compatible inferences that give the reader new details.

## Give the default answer

Start with **Geography**. Report the square address, latitude (°N or °S), and approximate distances in miles to the nearest mapped coast, river, and lake. Take the values from the map helper and name the features when you can identify them. For a route, give these values for each stop. Say when a reading is unavailable. Then orient the reader to the landforms and exposure that matter here.

Aim for about four or five sentences in Geography and in each of the four sections below, plus the climate table. Use that space for details that help the reader picture the site or make a decision at the table.

- **Climate.** Describe the typical year and its strongest seasonal contrasts. Add a small table of representative months with typical daily high and overnight low (°F) and monthly precipitation (mm). Use January, April, July, and October by default. Label uncertain estimates or give a qualitative pattern where the evidence cannot support numbers.
- **Habitat and water.** Describe the dominant habitat at ground level. Give a sense of the canopy or open cover, the plants or ground beneath it, how vegetation changes with slope or access to water, and representative wildlife or signs of it that plausibly belong there. Place streams, pools, wetlands, or dry ground where they make ecological sense. Consider the whole year and describe the seasonal contrasts that help someone picture the place. For a month-specific request, lead with that month and add an off-season detail where it explains the scene.
- **Human uses.** Describe a distinct plausible use beyond any documented activity you discuss. Tie it to a characteristic resource, the ground where it could work, and what limits it. For a site with no established use, phrase settlement and cultivation as possibilities. Where farming is plausible, say what could grow and where if people farmed it. For a crossing or a site suited to transient use, explain how people could use it. Attribute established practices and explain why the setting suits them if that adds something useful.
- **Earth parallels.** Default to two named real places from different broad geographic regions, such as separate mountain systems or coasts. Choose a different feature for each parallel. Describe what a traveler could recognize in each place, such as where wooded slopes give way to open grass, and explain what each helps picture or estimate in Taelgar. Link directly to verified pages that show the features, such as photo-rich park guides, landscape profiles, or galleries. Use paired measurements for numerical comparisons and keep WorldClim and technical papers with the numerical evidence.

Make the description useful at the table. Use mapped and documented facts to ground new details and consequences the reader could use to describe a scene. Use representative plants and animals by default. Consider ecologically comparable regions around the world, including habitats outside North America. Choose examples that fit the local climate, soils, water and vegetation and could plausibly occur together. When the user asks for more detail, offer specific plausible species or Earth counterparts and explain where they fit. Keep inferred details provisional.

For narrower questions, answer the part requested. For an unresolved feature that could change the prevailing landscape or the requested site, give the defensible cases and explain what would distinguish them. Share the climate summary when only the habitat differs.

In a blind check, complete the first pass with drawn cover, local accounts and practices, and prior predictions withheld. Defer the second pass until a requested comparison, when `--vegetation` can reveal drawn cover. For an independent repeat, keep the same inputs and start fresh. Use the shared method for review evidence and to propose changes when the DM corrects a reading.
