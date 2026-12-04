---
lintedAt: "2026-10-20T06:59:58-04:00"
lintVersion: "3.5"
displayDefaults: {defArt: ""}
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: road
typeOfAlias: street
name: Scrollwright Street
whereabouts: Tollen
dm_owner: none
dm_notes: none
POV: modern
---
# Scrollwright Street
> [!taelgar-header]
> (street, in Tollen)

A major thoroughfare linking [[Magus Street]] and the [[University of Tollen]] to the temples of [[Godshome]]. Home to numerous paper sellers, printers, mapmakers, booksellers, and scroll makers, including [[Guy Marchand]].

%%^Metadata:names:v1%%
- {"name": "Scrollwright Street", "language": "Common"}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {locator: "121.173"}
      - {locator: "121.173"}
%%^End%%
%% Map review. 121.173. The article places both ends within Tollen. I used the city’s world-map symbol for both ends at this scale. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern reference geography and use; no narrower temporal reading position is required by the article.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter field order and collection formatting.
- Added primary name metadata for the ordinary Common street name.
- Recorded the supported article POV and persistent temporal-coverage interpretation.
- Added the required two-end road map skeleton; both unknown locators remain blank.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** Both road-end entries in `Metadata:map:v1` lack a `locator`. The street connections are established, but no map coordinates are established by the reviewed sources. Supply the two endpoint locators in the existing `{feature: , map: world, locator: }` entries; do not infer hexes from ward names.
%%^End%%
