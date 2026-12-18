---
lintedAt: "2026-10-20T01:11:18-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata]
typeOf: settlement
typeOfAlias: city
name: Valarin
pronunciation: vah-lah-REHN
whereabouts: Duchy of Maseau
dm_owner: none
dm_notes: none
POV: modern
---
# Valarin
*(vah-lah-REHN)*
> [!taelgar-header]
> (city, in Duchy of Maseau)

The largest city in the [[Duchy of Maseau]] and the seat of the Duke. 

%% Nothing canonical; probably needs details made up before being used %%

%%^Metadata:names:v1%%
- {name: "Valarin",language: "Sembaran",pronunciation: "vah-lah-REHN",status: "documented",notes: "The city follows the pronunciation in [[Marcel de Valarin]]. The French reading suggested by [[Languages]] has open a vowels, a nasal final -in and final stress."}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - {map: world}
%%^End%%

%%^povNotes:v1%%
Temporal coverage: broadly modern reference description; earlier events, where mentioned, are historical background.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter ordering and collection formatting.
- Added persistent name metadata, retaining documented pronunciations and keeping derived readings proposed.
- Added the typed settlement map block with its unknown locator left blank.
- Added modern POV and persistent temporal-coverage metadata.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** The required settlement map block is now present, but its `map: world` entry has a blank `locator`. Supply an established map coordinate for this settlement; the typed placeholder deliberately makes no location claim.

- [x] **Warning — metadata.names_unresolved_status:** The persistent `Valarin` entry proposes `vah-lah-RAN`, informed by the southern French Sembaran analogue in [[Languages]]: open a vowels, a nasal final -in, and final-group prominence. Exact name language and in-world phonology are unestablished. Accept the reading in frontmatter and mark the entry documented, or correct the proposed entry.
%%^End%%
