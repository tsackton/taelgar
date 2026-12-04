---
lintedAt: "2026-10-20T07:22:39-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: road
name: Tyrwinghan Road
whereabouts:
  - {type: home, location: Tyrwingha}
dm_owner: none
dm_notes: none
POV: modern
---
# The Tyrwinghan Road
> [!taelgar-header]
> (road, in Tyrwingha)

The Tyrwinghan Road is a major route linking [[Tafolwern]] and [[Eskbridge]]. From Eskbridge, the road continues to [[Wisford]]. 

%%^Metadata:names:v1%%
- {"name": "Tyrwinghan Road", "language": "unknown", "pronunciation": "tuhr-WING-han road", "status": "proposed", "notes": "Proposal uses the Welsh analogue for Tyrwinghan in [[Languages]]: nonfinal y approximated as uh, consonantal w, ng as in sing followed by h, ah for a, and penultimate stress in Tyrwinghan, followed by ordinary English road. The compound name language and exact segmentation remain unconfirmed."}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {feature: "Tafolwern", locator: "138.174"}
      - {feature: "Wisford", locator: "134.163"}
%%^End%%
%% Map review. End 1 138.174. I used the Tyrwinghan capital symbol at the coastal end of the road east of Eskbridge on the Sembara regions map. End 2 134.163. I used the Wisford symbol where the road arrives from Eskbridge on the Sembara regions map. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern reference geography; no narrower temporal reading position is required.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter where needed and recorded the article’s broadly modern POV with persistent temporal coverage.
- Added an explicit subject name where absent and a persistent primary name entry.
- Added typed map metadata using unambiguous existing geographical evidence; unsupported locators remain blank.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.names_unresolved_status:** Confirm or revise `tuhr-WING-han road` in `Metadata:names:v1`. Proposal uses the Welsh analogue for Tyrwinghan in [[Languages]]: nonfinal y approximated as uh, consonantal w, ng as in sing followed by h, ah for a, and penultimate stress in Tyrwinghan, followed by ordinary English road. The compound name language and exact segmentation remain unconfirmed. If accepted, copy the accepted primary pronunciation to frontmatter and mark the entry `documented`; preserve uncertainty until that decision.

- [ ] **Warning — metadata.map_location_missing:** Supply verified world-map locators in the existing typed `locations` entries; the reviewed evidence does not establish their positions. Preserve the endpoint roles and do not infer hexes from prose distances.
%%^End%%
