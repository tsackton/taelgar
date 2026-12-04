---
lintedAt: "2026-10-20T07:22:39-04:00"
lintVersion: "3.5"
displayDefaults: {defArt: the}
tags: [place, status/check/lint, status/check/metadata]
typeOf: waterway
typeOfAlias: river
name: Lanting
whereabouts:
  - {type: primary, location: Duchy of Wisford, startFilter: r}
  - {type: secondary, location: Wistel-Enst Watershed, startFilter: "1"}
dm_owner: none
dm_notes: none
POV: modern
---
# The Lanting
> [!taelgar-header]
> (river, in Duchy of Wisford / Wistel-Enst Watershed)

The Lanting is a small tributary of the [[Wistel]], joining the river between [[Gowerbourne]] and [[Wisford]].

%%^Metadata:names:v1%%
- {"name": "Lanting", "language": "unknown", "pronunciation": "LAN-ting", "status": "proposed", "notes": "Uses the English option of the Sembaran analogue in [[Languages]], with the English-looking -ing ending: initial LAN has short a, t is pronounced, and final ng is one consonant. A French adaptation could nasalize an and shift emphasis to the end. The exact name language and intended reading are unestablished."}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {role: source, feature: "Duchy of Wisford", locator: "136.156"}
      - {role: outlet, feature: "Wistel", locator: "134.159"}
%%^End%%

%%^povNotes:v1%%
Temporal coverage: broadly modern geography and use; no narrower temporal reading position is established.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter field order and collection formatting while preserving existing values.
- Added persistent name metadata and a broadly modern POV with temporal-coverage notes.
- Recorded the existing subject explicitly in frontmatter name.
- Added typed river map entries with the positions explicitly recorded in the corresponding watershed map ledger.
- Stored the unresolved pronunciation proposal persistently in the name block; accepted frontmatter pronunciations were preserved.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.names_unresolved_status:** Review the persistent proposed pronunciation `LAN-ting` in Metadata:names:v1. Uses the English option of the Sembaran analogue in [[Languages]], with the English-looking -ing ending: initial LAN with short a, a pronounced t, and final ng as one consonant. A French adaptation could nasalize an and shift emphasis to the end; neither language nor intended reading is established. Accept or revise the proposal, then copy the accepted primary pronunciation to frontmatter and mark the entry documented.
%%^End%%
