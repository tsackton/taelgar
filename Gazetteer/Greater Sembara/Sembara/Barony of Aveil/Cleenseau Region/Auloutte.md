---
lintedAt: "2026-10-20T00:45:23-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: settlement
typeOfAlias: fishing village
population: 102
name: Auloutte
pronunciation: OO-loot
whereabouts: Manor of Cleenseau
dm_owner: mike
dm_notes: none
POV: modern
---
# Auloutte
*(OO-loot)*
> [!taelgar-header]
> (fishing village, in Manor of Cleenseau)

A poor fishing village on the banks of the [[Enst]], a short walk from [[Cleenseau]]. It is nestled on reclaimed marsh between the [[Great South Road]], [[Amance Brook]], and the [[Enst]]. About a mile downriver from Cleenseau, just before the road crosses the Amance, it is part of the [[Manor of Cleenseau]]. About a dozen boats fish for river trout in the spring and summer, from a makeshift dock rebuilt each April. The twenty houses here flood at times, save for the sturdy mill, built on the banks of the [[Amance Brook]], and the small temple of the Warlord built next to the mill. 

### Notable Residents
* [[Gideon Thorne]], a prominent fisherman and part-time steward of the small temple
* Lucien, a skilled fisherman, quite knowledgeable about the river currents
* Marguerite, the toll collector and miller

%%^Campaign:None%%
### People in, or based in Auloutte
```taelgar-index
type: whereabouts
from: person
via: home
mode: table
heading: false
```
%%^End%%

%%^Metadata:names:v1%%
- {"name":"Auloutte","language":"unknown","pronunciation":"OO-loot","status":"documented"}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - {map: world, locator: "141.153"}
%%^End%%
%% Map review. 141.153. I used the village labeled “Aulout” on the Cleenseau region map, aligned to Cleenseau and Beury. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern; describes the village, seasonal fishing, and recurring floods rather than a dated snapshot.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter formatting; recorded the existing pronunciation in primary name metadata, and added a typed settlement map entry and modern temporal metadata.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** The settlement’s `Metadata:map:v1` entry has a blank `locator`; the consulted sources do not establish its world-map hex. Supply the verified coordinate as a string in `  - {map: world, locator: "<verified world hex>"}`. Do not infer the position from a nearby river, settlement, or regional map.
- [ ] **Suggestion — syntax.noncanonical_campaign_block:** The generated People section opens with the legacy `%%^Campaign:None%%`. [[Campaign Registry]] specifies `%%^Campaign:none%%`. Review the existing block’s intended filtering and replace only the opener with that canonical sentinel; preserve its query and closing marker. The block has been left unchanged for this visibility-sensitive decision.
%%^End%%
