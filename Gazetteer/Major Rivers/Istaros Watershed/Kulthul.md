---
lintedAt: "2026-10-20T07:22:39-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: waterway
typeOfAlias: river
name: Kulthul
whereabouts: Istaros Watershed
dm_owner: none
dm_notes: none
POV: modern
---
# Kulthul
> [!taelgar-header]
> (river, in Istaros Watershed)

A meandering river that flows from the southeastern [[Sentinel Range|Sentinels]], joining the [[Istaros]] near [[Uzgukhar]].

%% note: the Kulthul is the orcish name for this river; it likely also has a Dunmari name, and possibly more %%

%%^Metadata:names:v1%%
- {"name": "Kulthul", "language": "Orcish", "pronunciation": "kool-TOOL", "status": "proposed", "notes": "The existing naming comment identifies this form as Orcish. Proposal uses the Turkic analogue for Orcish in [[Languages]]: u approximated as oo, a sounded l, final stress, and th provisionally adapted as t rather than the English dental sound. Exact treatment of th and the in-world phonology require confirmation."}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {role: source, feature: "Sentinel Range", locator: "164.149"}
      - {role: outlet, feature: "Istaros", locator: "180.168"}
%%^End%%
%% Map review. Source 164.149. I traced the western river that joins the Istaros at Uzgukhar back to its drawn mountain headwater on the Upper Istaros map. Outlet 180.168. I used the western tributary’s confluence with the Istaros beside the Uzgukhar settlement symbol on the Upper Istaros map. %%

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

- [ ] **Warning — metadata.names_unresolved_status:** Confirm or revise `kool-TOOL` in `Metadata:names:v1`. The existing naming comment identifies this form as Orcish. Proposal uses the Turkic analogue for Orcish in [[Languages]]: u approximated as oo, a sounded l, final stress, and th provisionally adapted as t rather than the English dental sound. Exact treatment of th and the in-world phonology require confirmation. If accepted, copy the accepted primary pronunciation to frontmatter and mark the entry `documented`; preserve uncertainty until that decision.

- [ ] **Warning — metadata.map_location_missing:** Supply verified world-map locators in the existing typed `locations` entries; the reviewed evidence does not establish their positions. Preserve the endpoint roles and do not infer hexes from prose distances.

- [ ] **Suggestion — editorial.public_material_candidate:** The ordinary comment beginning “note: the Kulthul is the orcish name” gives one specific public-safe naming statement. Consider adopting only: “Kulthul is the Orcish name of this river.” This would clarify the name’s cultural use. The possible Dunmari and other names are explicitly unconfirmed and should remain an editorial naming question; do not invent additional forms. This is an adoption proposal from a noncanonical shared comment.
%%^End%%
