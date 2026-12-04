---
lintedAt: "2026-10-20T07:22:39-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: waterway
typeOfAlias: river
name: Silírë
aliases: [Silírë]
pronunciation: see-LEER-eh
whereabouts: Istaros Watershed
dm_owner: none
dm_notes: none
POV: modern
---
# Silírë
*(see-LEER-eh)*
> [!taelgar-header]
> (river, in Istaros Watershed)

The Silírë is the easternmost of the three rivers that feed [[Lathirion Lake]]. Together with the [[Naithale|Naithalë]] and the [[Velasse|Velassë]], its waters form the [[Thalurien|Thalúrien]] downstream of the lake.

%%^Metadata:names:v1%%
- {"name":"Silírë","language":"unknown","status":"documented","pronunciation":"see-LEER-eh"}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {role: source, locator: "150.185"}
      - {role: outlet, feature: "Lathirion Lake", locator: "152.179"}
%%^End%%
%% Map review. Source 150.185. I followed the easternmost stream feeding Lathirion Lake on the Upper Istaros map to the end of its drawn headwater. Outlet 152.179. I used the point where the easternmost stream enters Lathirion Lake on the Upper Istaros map. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern geography; no narrower speaking position is required by the visible account.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter and recorded explicit identity where previously supplied by the filename.
- Added persistent name metadata, preserving accepted pronunciations and keeping unaccepted readings proposed.
- Added required typed map entries, leaving unsupported locators blank.
- Recorded POV: modern and concise temporal coverage in persistent metadata.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** The required source and outlet map entries have blank locators. Supply verified world-map coordinates in the existing `Metadata:map:v1` entries; no endpoint coordinate for these positions was established, and none was inferred from regional geography.
%%^End%%
