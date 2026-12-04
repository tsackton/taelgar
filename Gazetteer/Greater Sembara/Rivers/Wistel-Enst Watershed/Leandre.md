---
lintedAt: "2026-10-20T07:22:39-04:00"
lintVersion: "3.5"
displayDefaults: {defArt: the}
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: waterway
typeOfAlias: river
name: Leandre
pronunciation: Leh-ahn-dray
whereabouts:
  - {type: primary, location: Barony of Aveil}
  - {type: secondary, location: Wistel-Enst Watershed}
dm_owner: none
dm_notes: none
POV: modern
---
# The Leandre
*(Leh-ahn-dray)*
> [!taelgar-header]
> (river, in Barony of Aveil / Wistel-Enst Watershed)

A small river that runs from the [[Cleenseau Wood]] to the [[Auberonne]] in the [[Barony of Aveil]]. It is not navigable, and tends to be rocky and shallow.

%%^Metadata:names:v1%%
- {"name": "Leandre", "language": "unknown", "pronunciation": "Leh-ahn-dray", "status": "documented"}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {role: source, feature: "Cleenseau Wood", locator: "138.153"}
      - {role: outlet, feature: "Auberonne", locator: "139.154"}
%%^End%%
%% Map review. Source 138.153. I used the headwater at the forest edge beside the probable Windlea symbol on the Barony of Aveil map. The exact spring inside Cleenseau Wood is uncertain. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern reference geography; no narrower temporal reading position is required.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter where needed and recorded the article’s broadly modern POV with persistent temporal coverage.
- Added an explicit subject name where absent and a persistent primary name entry preserving the existing accepted pronunciation.
- Added typed map metadata using unambiguous existing geographical evidence; unsupported locators remain blank.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** The source locator remains blank because the visible article and [[Barony of Aveil]] put the headwaters in [[Cleenseau Wood]], while the shared mapped-river register in [[Wistel-Enst Watershed]] labels the source “Aveil Ridge” at `12.10.H.07`. Resolve this source discrepancy before using `12.10.H07`; retain the supported outlet `12.10.H19`. Copy-ready source entry after verification: `{role: source, feature: <verified headwater feature>, map: world, locator: <verified locator>}`.
%%^End%%
