---
lintedAt: "2026-10-20T07:22:39-04:00"
lintVersion: "3.5"
tags: [place, status/check/name, status/check/lint, status/check/metadata, status/check/mike]
typeOf: waterway
typeOfAlias: river
name: Little Valmont
pronunciation: "VAL-mont"
whereabouts: Istaros Watershed
dm_owner: none
dm_notes: none
POV: modern
---
# The Little Valmont
*(VAL-mont)*
> [!taelgar-header]
> (river, in Istaros Watershed)

%% @Mike: set this and Valmont to Addermarian with an English pronunciation, but could also be Isinguese with an French spin. thoughts? %%

The Little Valmont is a small tributary of the [[Valmont]], joining it north of its confluence with the [[Andonne]].

%% The river is not labeled on the map. %%

%%^Metadata:names:v1%%
- {name: "Little Valmont", language: "Addermarian", pronunciation: "VAL-mont", status: "documented" }
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {role: source}
      - {role: outlet, feature: "Valmont"}
%%^End%%

%%^povNotes:v1%%
Temporal coverage: broadly modern; the article describes the drainage system in its current-era geographic reference role, with no narrower speaking position required.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Recorded a broadly modern geographic POV and a persistent temporal-coverage note.
- Retained the accepted name entry and stored a durable pronunciation proposal in its notes without changing documented values.
- Added the required typed map entries; unsupported coordinates remain blank for human completion.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** The required map block now has typed entries, but its source and outlet locator values remain blank. Supply the two verified map coordinates in those entries; do not infer positions from the prose or assign arbitrary coordinates.

- [x] **Warning — pronunciation.missing_or_exception:** The preserved documented name entry identifies Common, whose analogue is Modern English. The proposal uses ordinary Little, initial stress and short a/o in Valmont, and a pronounced final t. No accepted proper-name pronunciation is recorded; the proposal is retained in the entry notes without changing its documented status. Candidate if accepted: set frontmatter `pronunciation: LIT-ul VAL-mont` and the matching persistent entry pronunciation to `LIT-ul VAL-mont` with `status: documented`; otherwise correct the durable proposal and its derivation together.
%%^End%%
