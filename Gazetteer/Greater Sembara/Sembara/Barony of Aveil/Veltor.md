---
lintedAt: "2026-10-20T00:45:23-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: settlement
typeOfAlias: fortified village
created: 1121
population: 699
name: Veltor
pronunciation: Vel-tor
whereabouts: Barony of Aveil
dm_owner: mike
dm_notes: important
POV: modern
---
# Veltor
*(Vel-tor)*
> [!taelgar-header]
> (fortified village, in Barony of Aveil)

Veltor is an ancient fortified village at the base of the [[Aveil Ridge]], sitting astride the [[Auberonne]]. It is the seat of the Baron of Aveil. The most prominent building, other than the keep, is the ancient Temple of the Warlord.

%% Need to incorporate notes from most recent game %%

%%^Metadata:names:v1%%
- {"name": "Veltor", "language": "unknown", "pronunciation": "Vel-tor", "status": "documented"}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - {map: world, locator: "137.154"}
%%^End%%
%% Map review. 137.154. I used the labeled village symbol on the Barony of Aveil map, aligning Cleenseau and Rinburg with their world-map symbols. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern village location and role as the baronial seat; the article does not identify a particular ruler or claim a continuous political history.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Recorded supported primary-name metadata without changing accepted frontmatter pronunciation; normalized frontmatter formatting.
- Recorded the article viewpoint and concise temporal coverage in persistent metadata.
- Added the required typed settlement map entry, leaving its unsupported locator blank for human completion.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** The required settlement map entry has `map: world` and a blank `locator`; no supported world-map coordinate was established by this review. Supply the verified locator in `Metadata:map:v1`, retaining the existing entry rather than adding a second one.
%%^End%%
