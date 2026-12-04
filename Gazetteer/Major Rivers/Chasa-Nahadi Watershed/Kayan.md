---
lintedAt: "2026-10-20T07:22:39-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: waterway
typeOfAlias: river
name: Kayan
pronunciation: KAH-yan
whereabouts:
  - {type: primary, location: Elderwood}
  - {type: secondary, location: Chasa-Nahadi Watershed}
dm_owner: none
dm_notes: color
POV: modern
---
# Kayan
*(KAH-yan)*
> [!taelgar-header]
> (river, in Elderwood / Chasa-Nahadi Watershed)

A tributary of the [[Chasa]] that flows north through the [[Elderwood]], joining the [[Chasa]] near [[Arendum]].

%%^Metadata:names:v1%%
- {"name":"Kayan","language":"unknown","status":"documented","pronunciation":"KAH-yan"}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {role: source, feature: "Elderwood"}
      - {role: outlet, feature: "Chasa", locator: "143.114"}
%%^End%%
%% Map review. Outlet 143.114. I followed the labeled Kayan to the Chasa junction immediately east of Arendum’s symbol on the world map. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern geography; no narrower speaking position is required by the visible account.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Removed trailing horizontal whitespace on changed prose or the former end-of-file boundary.
- Normalized frontmatter and recorded explicit identity where previously supplied by the filename.
- Added persistent name metadata, preserving accepted pronunciations and keeping unaccepted readings proposed.
- Added required typed map entries, leaving unsupported locators blank.
- Recorded POV: modern and concise temporal coverage in persistent metadata.

### Validated judgments
- The positive dm_notes attestation has confirmed local source support; private contents remain outside this report.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** The required source and outlet map entries have blank locators. Supply verified world-map coordinates in the existing `Metadata:map:v1` entries; no endpoint coordinate for these positions was established, and none was inferred from regional geography.

### DM evidence
- [[_DM_/Timelines/Old Timeline (Table)]]
- [[_DM_/Timelines/Unified Timeline From OneNote]]
%%^End%%
