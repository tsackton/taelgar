---
lintedAt: "2026-10-20T00:45:23-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: settlement
typeOfAlias: village
name: Enclaut
pronunciation: ahn-KLOH
whereabouts: Lake Rin
POV: modern
---
# Enclaut
*(ahn-KLOH)*
> [!taelgar-header]
> (village, in Lake Rin)

Enclaut is a village on the shore of [[Lake Rin]], near [[Rinburg]]. It serves as a lakeside resort, with numerous elegant houses belonging to wealthy residents of Rinburg.

%%^Metadata:names:v1%%
- {name: Enclaut, language: Sembaran, pronunciation: ahn-KLOH, status: documented}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - {map: world, locator: "140.156"}
%%^End%%
%% Map review. 140.156. I estimated the offset from Rinburg to the symbol for Enclaut on the Rinburg local map, using Lake Rin’s approximate three-mile width for scale. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern description of the lakeside village and its resort function; no narrower state change is established.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Recorded the supported article viewpoint and concise temporal-coverage metadata.
- Added the required typed settlement map block with its unsupported position left blank.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** The required settlement map block has a blank `locator` because no supported world-map hex is established in the reviewed evidence. Supply the village's verified position in `- {map: world, locator: <verified hex>}`; the placeholder is a human task, not a coordinate proposal.
%%^End%%
