---
lintedAt: "2026-10-03T12:58:09-04:00"
lintVersion: "3.5"
tags: [person, status/check/lint]
species: halfling
ancestry: Sembaran
born: 1643
gender: male
name: Venra Stonebridge
affiliations:
  - {org: Stonebridges, type: primary}
  - {place: The Crossroads Inn, title: Proprietor, start: 1}
whereabouts: Cleenseau
knownTo: []
dm_owner: none
dm_notes: none
POV: 1720
---
# Venra Stonebridge
> [!taelgar-header]
> (halfling, Sembaran, he/him, b. 1643, lives in Cleenseau)

An elderly halfling and one of the owners of [[The Crossroads Inn]] in [[Cleenseau]] along with [[Willow Stonebridge]] and [[Marigold Stonebridge]]. Often called Grandmother Venra.

%%^Metadata:names:v1%%
- {name: "Venra Stonebridge", language: "Common", status: "documented"}
%%^End%%

%%^povNotes:v1%%
Temporal coverage: a Cleenseau campaign-era portrait around DR 1720 of an elderly co-proprietor of the Crossroads Inn; tenure boundaries are not established.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter and added persistent name and temporal-viewpoint metadata; unestablished name languages remain `unknown`.
- Added `knownTo: []`; shared inn ownership alone does not establish a party interaction.

### Validated judgments
- The co-proprietor role and contemporary household context support a DR 1720 portrait; the identity/title discrepancy remains unresolved.

### Open findings

- [ ] **Warning — correctness.internal_conflict:** Frontmatter says `gender: male` and the generated header uses he/him, but the visible article calls Venra “Grandmother Venra.” Neither [[Marigold Stonebridge]], [[Willow Stonebridge]], nor [[The Crossroads Inn]] settles the discrepancy. Confirm whether the title, gender, or pronouns are intentional. If the title is correct and female is intended, candidate `gender: female` plus the matching regenerated header; if male and he/him are intended with a conventional title, candidate “Often called Grandfather Venra.” An intentionally gender-independent title is also possible. No identity value has been inferred or changed.
%%^End%%
