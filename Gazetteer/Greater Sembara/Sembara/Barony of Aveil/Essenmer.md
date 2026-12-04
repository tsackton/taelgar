---
lintedAt: "2026-10-20T00:45:23-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai, status/check/errors, status/check/mike]
typeOf: settlement
typeOfAlias: village
population: 540
name: Essenmer
pronunciation: Essen-MER
whereabouts: Barony of Aveil
dm_owner: none
dm_notes: none
POV: modern
---
# Essenmer
*(Essen-MER)*
> [!taelgar-header]
> (village, in Barony of Aveil)

%% @Mike -> distances are wrong per the registered maps, up to you to decide what to do about it.
Errors in this note:
- [[Rinburg]] — 12 miles listed, about 19 miles by road.
- [[Champimont]] — 15 miles listed, about 19–20 miles by road.
- [[Cleenseau]] — 48 miles listed, about 56 miles by road.
%%

A village on the [[Great South Road]], known for its grand inn. A common stopping spot for travelers between [[Cleenseau]] and [[Rinburg]].

_Distances:_
* to [[Rinburg]], 12 miles
* to [[Champimont]], 15 miles
* to [[Cleenseau]], 48 miles

%%^Metadata:names:v1%%
- {"name": "Essenmer", "language": "unknown", "pronunciation": "Essen-MER", "status": "documented"}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - {map: world, locator: "140.155"}
%%^End%%
%% Map review. 140.155. I used the labeled village symbol on the Barony of Aveil map, aligning Cleenseau and Rinburg with their world-map symbols. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern village location and travel role; no narrower changing state is described.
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
