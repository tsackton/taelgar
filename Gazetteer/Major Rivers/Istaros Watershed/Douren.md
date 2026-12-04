---
lintedAt: "2026-10-20T07:22:39-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: waterway
typeOfAlias: river
name: Douren
aliases: [River Douren, Douren River]
whereabouts: Istaros Watershed
dm_owner: none
dm_notes: none
POV: modern
---
# Douren
> [!taelgar-header]
> (river, in Istaros Watershed)

The Douren starts in the high southern peaks of the [[Sentinel Range]] as many small streams tumbling over the mountain rocks, carrying the melting snow down, down, and north and east. These streams are rocky and full of gravel, and rush past scrubby alpine meadows with stunted pines. Occasionally, in flatter ground they pool and form marshy areas, where hawks hunt for rodents, and trout gather. Soon, the streams begin to join, and the Douren emerges in a deep valley marked by a series of cascades and narrow stands of tall fir and pine trees. As small side streams join, the river gathers force, until it reaches the [[Heuren Gorge]], a deep but narrow gorge where the [[South Dunmar Road]] crosses the river, on a rope bridge 100’ above the river floor. For the next 40 miles, the river continues to be marked by cascades and gorges, and is difficult or impossible to cross. Small fortified homesteads dot the hills, and fish weirs (to catch the abundant river trout) are sometimes seen on the more accessible parts of the river, but it is still a wild country. The eastern bank is unpopulated, the land of wild beasts and worse. Few cross the river.

%%^Metadata:names:v1%%
- {"name": "Douren", "language": "unknown", "pronunciation": "DOOR-en", "status": "proposed", "notes": "Cautious spelling-based proposal: ou read as oo, two syllables, and first-syllable stress. No reviewed source establishes the river name’s language, an accepted pronunciation, or a name-specific language rule."}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {role: source, feature: "Sentinel Range", locator: "159.144"}
      - {role: outlet, locator: "155.148"}
%%^End%%
%% Map review. Source 159.144. I traced the southern branch labeled Douren on the Upper Istaros map back to its mountain headwater. Outlet 155.148. I traced the labeled Douren downstream to its junction with the Aursen on the Upper Istaros map. %%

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

- [ ] **Warning — metadata.names_unresolved_status:** Confirm or revise `DOOR-en` in `Metadata:names:v1`. Cautious spelling-based proposal: ou read as oo, two syllables, and first-syllable stress. No reviewed source establishes the river name’s language, an accepted pronunciation, or a name-specific language rule. If accepted, copy the accepted primary pronunciation to frontmatter and mark the entry `documented`; preserve uncertainty until that decision.

- [ ] **Warning — metadata.map_location_missing:** Supply verified world-map locators in the existing typed `locations` entries; the reviewed evidence does not establish their positions. Preserve the endpoint roles and do not infer hexes from prose distances.
%%^End%%
