---
lintedAt: "2026-10-03T13:42:28-04:00"
lintVersion: "3.5"
tags: [person, status/check/lint]
species: fey
subspecies: nymph
campaignInfo:
  - {campaign: dufr, type: met, date: 1748-11-15}
born: null
gender: female
name: Melusine
pronunciation: "meh-loo-SEEN"
whereabouts: Amberglow
knownTo: [dufr]
dm_owner: tim
dm_notes: important
POV: 1748
---
# Melusine
*(meh-loo-SEEN)*
> [!taelgar-header]
> (fey, she/her, lives in Amberglow)

A water nymph in [[Amberglow]]. She resides in a small, secluded grotto near a river, overgrown with vines and foliage. 

%%SECRET[v2:dc41ddc4626ec2c2a439355b65706d99]%%

%%^Metadata:names:v1%%
- {name: "Melusine", language: "Sylvan", pronunciation: "meh-loo-SEEN", status: "documented"}
%%^End%%

%%^povNotes:v1%%
Temporal coverage: a DR 1748 snapshot of Melusine residing in her Amberglow grotto; the exact encounter date differs between the header and [[Session 67 (DuFr)]].
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Added `knownTo: [dufr]` and normalized its campaignInfo code.
- Added a proposed pronunciation and DR 1748 temporal metadata; normalized frontmatter.

### Validated judgments
- Confirmed the positive dm_notes attestation against the supplied source cluster; reviewed the local-only SECRET block separately without promoting it.

### Open findings

- [ ] **Warning — campaign.encounter_date_conflict:** The campaignInfo date and generated header say November 15, 1748, but the Timeline of [[Session 67 (DuFr)]] places the water-nymph meeting on November 14 and the exit from the Feywild on November 15. Confirm the intended material-plane date. If following the session timeline, use `{campaign: dufr, type: met, date: 1748-11-14}` and update the displayed encounter date to November 14; retain the current date only with a documented reason for the distinction.
- [ ] **Suggestion — syntax.noncanonical_campaign_block:** The header block uses `%%^Campaign:dufr%%`; the canonical registry code is `dufr`. Replace that opening marker with `%%^Campaign:dufr%%`, preserving the enclosed text and closing marker.

### DM evidence
- [[_DM_/_Dunmari Frontier/Dunmari Frontier OneNote/Adventures/Feywild (Session 61)/Session 61/Session 61]]
- [[_DM_/_Dunmari Frontier/Pre-Session-63/Raw Notes - Agata Feywild]]
%%^End%%
