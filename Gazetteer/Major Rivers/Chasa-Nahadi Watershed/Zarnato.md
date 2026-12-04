---
lintedAt: "2026-10-20T07:22:39-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: waterway
typeOfAlias: river
name: Zarnato
pronunciation: zahr-NAH-toh
whereabouts:
  - {type: primary, location: Northwest Coast}
  - {type: secondary, location: Chasa-Nahadi Watershed}
dm_owner: tim
dm_notes: important
POV: modern
---
# Zarnato
*(zahr-NAH-toh)*
> [!taelgar-header]
> (river, in Northwest Coast / Chasa-Nahadi Watershed)

The Zarnato is the largest river of the northern branch of the [[Chasa-Nahadi Watershed]], draining the interior of the [[Northern Provinces]] and the western [[Sentinel Range|Sentinels]]. Just north of [[Lake Valandros]] it is joined by the [[Snake River]], and the combined waters ultimately reach the lake.

The major tributaries of the Zarnato include the [[Barzhen]], the outlet of the [[Blackwater Fens]], and the [[Arqa]], a swift river that descends from the Sentinels through wooded ravines.

%%^Metadata:names:v1%%
- {"name": "Zarnato", "language": "unknown", "pronunciation": "zahr-NAH-toh", "status": "documented"}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {role: source}
      - {role: outlet, feature: "Lake Valandros", locator: "124.108"}
%%^End%%
%% Map review. Outlet 124.108. I used the river entering the northeastern tip of the labeled Lake Valandros on the world map, matching the outlet feature in the old block. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern river geography; no narrower dated state is required by the visible account.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter field order and collection formatting without changing existing values.
- Recorded a broadly modern article POV and persistent temporal-coverage guidance.
- Added primary name metadata, preserving the accepted pronunciation and established etymology where present.
- Recorded the filename-derived subject name explicitly in frontmatter.
- Added typed source/outlet map entries, leaving unestablished coordinates blank.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** The source and outlet `locator` values remain blank in the required map block. The reviewed direct sources do not establish verified world-map coordinates. Fill each existing typed entry with its verified coordinate as a quoted string; retain its source/outlet role and do not infer a hex from the broader whereabouts.

- [ ] **Suggestion — dm.notes_no_local_evidence:** No matching local `_DM_` evidence was found in the prepared dossier. Verify the unchanged `dm_notes: important` attestation: it may refer to remembered information or another off-vault source. Retain it unless the responsible human confirms a different value.
%%^End%%
