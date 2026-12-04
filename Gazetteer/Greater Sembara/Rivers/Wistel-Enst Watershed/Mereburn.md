---
lintedAt: "2026-10-20T07:22:39-04:00"
lintVersion: "3.5"
displayDefaults: {defArt: the}
tags: [place, status/check/lint, status/check/metadata]
typeOf: waterway
typeOfAlias: brook
name: Mereburn
pronunciation: MEER-burn
whereabouts:
  - {type: primary, location: Sembara}
  - {type: secondary, location: Wistel-Enst Watershed}
POV: modern
---
# The Mereburn
*(MEER-burn)*
> [!taelgar-header]
> (brook, in Sembara / Wistel-Enst Watershed)

The Mereburn is a brook flowing from the [[Aine Hills]] into the [[Wistel]], one of the more prominent small tributaries draining the hills. Below its wooded headwaters, it winds through wet meadows between alder-lined banks, spilling into the surrounding grassland during spring rain and thaw.

%%^Metadata:names:v1%%
- {name: Mereburn, language: Sembaran, pronunciation: MEER-burn, status: documented}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {role: source, feature: "Aine Hills"}
      - {role: outlet, feature: "Wistel"}
%%^End%%

%%^povNotes:v1%%
Temporal coverage: broadly modern; the article describes the drainage system in its current-era geographic reference role, with no narrower speaking position required.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Recorded a broadly modern geographic POV and a persistent temporal-coverage note.
- Added the required typed map entries; unsupported coordinates remain blank for human completion.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** The required map block now has typed entries, but its source and outlet locator values remain blank. Supply the two verified map coordinates in those entries; do not infer positions from the prose or assign arbitrary coordinates.
%%^End%%
