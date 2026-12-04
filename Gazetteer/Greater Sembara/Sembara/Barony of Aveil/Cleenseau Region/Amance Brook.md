---
lintedAt: "2026-10-20T00:45:23-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: waterway
typeOfAlias: brook
name: Amance Brook
whereabouts: Cleenseau Region
dm_owner: none
dm_notes: none
POV: modern
---
# The Amance Brook
> [!taelgar-header]
> (brook, in Cleenseau Region)

 A bubbling brook that runs into the [[Enst]] near [[Auloutte]], with its origins somewhere in the [[Cleenseau Wood]]. A narrow cart track runs beside it leading to [[Valit]]. It is relatively easy to ford if you don't mind getting your feet wet or if on horseback, but wagons and caravans prefer to use one of the two bridges: the main bridge along the [[Great South Road]], and a smaller one in the town of [[Valit]]. 
 
 A rough way between [[Valit]] and [[Asineau]] is occasionally cleared across the fields (such as  in the winter of 1719–1720 to move timber from the [[Cleenseau Wood]] for regional defenses), but it has never developed into a proper road and is typically plowed over by the spring planting.

%% Sources:
- [[SimManor Approach (Email)]]
%%

%%^Metadata:names:v1%%
- {"name": "Amance Brook", "language": "unknown", "pronunciation": "ah-MAHNSS BROOK", "notes": "Proposed from the French strand of the regional Sembaran analogue in [[Languages]] for Amance, plus the ordinary English word Brook: initial a as ah, an as a nasal ah vowel (N marks nasalization, not a separate n), c before e as s, and silent final e. The name-specific source language and exact in-world phonology are unestablished.", "status": "proposed"}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {role: source, feature: "Cleenseau Wood"}
      - {role: outlet, feature: "Enst", locator: "141.153"}
%%^End%%
%% Map review. Outlet 141.153. The Cleenseau region map shows the brook entering the Enst beside Aulout, corresponding to the confluence in the Auloutte article. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern description of the subject in the current campaign era; the article does not require a narrower temporal reading position.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Added supported name and/or map metadata where absent and a temporal viewpoint with coverage guidance; normalized frontmatter where needed.

### Validated judgments
- No additional validated judgments.

### Open findings

- [ ] **Warning — metadata.names_unresolved_status:** Confirm or replace `ah-MAHNSS BROOK` in the name block. The French strand of the regional Sembaran analogue in [[Languages]] gives initial a as ah, nasal an (N here marks nasalization rather than a separate n), c before e as s, and silent final e; Brook retains its ordinary English reading. Name-specific language and in-world phonology remain unestablished, so the full reading stays proposed.
- [ ] **Warning — metadata.map_location_missing:** The source and outlet map entries identify [[Cleenseau Wood]] and [[Enst]], but both locators remain blank. Supply the two confirmed world-map locators; do not derive exact positions from the approximate headwaters or the crossing near Auloutte.
%%^End%%
