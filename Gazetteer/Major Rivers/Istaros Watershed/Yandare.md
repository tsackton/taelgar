---
lintedAt: "2026-10-20T07:22:39-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: waterway
typeOfAlias: river
name: Yandarë
aliases: Vistala
pronunciation: yahn-DAH-reh
whereabouts: Istaros Watershed
dm_owner: none
dm_notes: none
POV: modern
---
# Yandarë
*(yahn-DAH-reh)*
> [!taelgar-header]
> (river, in Istaros Watershed)

A broad, wide river that flows southwest from the mountains to the east, until it joins the [[Istaros]] south of [[Xurkhaz]]. 

Called the Vistala (*vis-tah-lah*) by the [[Dunmar|Dunmari]].

%%^Metadata:names:v1%%
- {name: "Yandarë", language: "unknown", pronunciation: "yahn-DAH-reh", status: "documented"}
- {name: "Vistala", role: "alias", language: "Dunmari", pronunciation: "vis-tah-lah", status: "documented", notes: "Dunmari usage and pronunciation are recorded in the visible article."}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {role: source}
      - {role: outlet, feature: "Istaros", locator: "191.170"}
%%^End%%
%% Map review. Outlet 191.170. I used the first major tributary entering the Istaros from the east below the Xurkhaz capital on the world map, matching the article’s location south of Xurkhaz. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern; the article describes the drainage system in its current-era geographic reference role, with no narrower speaking position required.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter field order and collection formatting while preserving parsed values and headerVersion.
- Recorded a broadly modern geographic POV and a persistent temporal-coverage note.
- Added persistent name metadata, preserving accepted pronunciations and documenting proposal provenance where needed.
- Added the required typed map entries; unsupported coordinates remain blank for human completion.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** The required map block now has typed entries, but its source and outlet locator values remain blank. Supply the two verified map coordinates in those entries; do not infer positions from the prose or assign arbitrary coordinates.
%%^End%%
