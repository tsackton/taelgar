---
lintedAt: "2026-10-20T01:11:18-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: settlement
typeOfAlias: fortified town
name: Eskbridge
whereabouts: Duchy of Wisford
dm_owner: none
dm_notes: none
POV: modern
---
# Eskbridge
> [!taelgar-header]
> (fortified town, in Duchy of Wisford)

A fortified market town along the [[Enst]]. There is a bridge over the river here, one of only two bridges on the [[Enst]]. A border town between [[Sembara]] and [[Tyrwingha]].

%%^Metadata:names:v1%%
- {"name": "Eskbridge", "language": "unknown", "pronunciation": "ESK-brij", "status": "proposed", "notes": "Proposal using the English strand of the Sembaran analogue in [[Languages]]: Esk has short e as in desk, and bridge uses its ordinary English consonants and short i. Initial stress is proposed; neither the language of this name nor exact in-world phonology is recorded."}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - {map: world, locator: {x: 6608, y: 5464}, symbol: auto, label: true, importance: realm}
%%^End%%
%% Map review. 137.166. The town symbol beside “Eskbridge” on the registered Sembara regions map gives this square. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern; the article describes the place in its current-era reference role, with no narrower speaking position required by the visible account.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter and added persistent name and temporal metadata.
- Added the required settlement map skeleton with its unknown locator left blank.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** The required settlement map entry has an unknown world-map locator. Supply the verified coordinate in `locations: [{map: world, locator: "<verified coordinate>"}]`; no position was inferred from regional prose.

- [ ] **Warning — metadata.names_unresolved_status:** Review the name-block pronunciation `ESK-brij`. Proposal using the English strand of the Sembaran analogue in [[Languages]]: Esk has short e as in desk, and bridge uses its ordinary English consonants and short i. Initial stress is proposed; neither the language of this name nor exact in-world phonology is recorded. Accept the complete form in frontmatter and mark the entry `documented`, or replace it with the intended pronunciation.
%%^End%%
