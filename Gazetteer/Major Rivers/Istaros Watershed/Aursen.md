---
lintedAt: "2026-10-20T07:22:39-04:00"
lintVersion: "3.5"
tags: [place, status/check/lint]
typeOf: waterway
typeOfAlias: river
name: Aursen
aliases: [Aursen River, River Aursen]
whereabouts: Istaros Watershed
dm_owner: none
dm_notes: none
POV: modern
---
# Aursen
> [!taelgar-header]
> (river, in Istaros Watershed)

The Aursen starts in the foothills of the [[Sentinel Range]], fed by snowmelt as it rushes to the flat highland basin on the [[Aurbez Plateau]], where it slows and meanders for 20 miles across marshy terrain before dropping in a series of large waterfalls off the plateau, to lower ground. This land around the upper Aursen is marshy and productive, although hard to farm. A small lizardfolk community has lived here since time immemorial, and they are much honored for the welcome and shelter they gave to the first refugees.



%%
# **The Aursen River – Geography and Historical Parallels**

  

## **1. Mountain Headwaters**

  

**Historical Parallel:** _Upper Dee, Scotland (medieval crofting economy)_ — In the medieval Scottish Highlands, high valleys like the upper Dee were home to small, dispersed crofting families who grazed cattle and sheep, fished salmon, and used seasonal shielings (summer pastures) higher up. Poor soils limited grain cultivation, so communities relied heavily on transhumance and preserved dairy products for winter. Political ties were clan-based, with strong local autonomy.

  

**Aurbez Context:** The upper Aursen has always been lightly settled, with lizardfolk and, later, human newcomers using seasonal fishing camps and upland grazing. Like Highland crofters, they maintain strong communal ties and oral agreements on resource use, with the Rangers respecting this as de facto local governance.

---

## **2. Plateau Marshlands**

  

**Historical Parallel 1:** _Klamath Marsh, Oregon (Klamath peoples)_ — At ~4,000 feet, this snowmelt-fed wetland floods dramatically in spring, covering its meadows under several feet of water. Tule reed boats were essential for fishing and waterfowl hunting. By midsummer, the water receded, revealing rich grazing grounds and peat banks. Winter ice locked the marsh, leaving a brief but vital productive season.

  

**Historical Parallel 2:** _Andean Puna Wetlands (Lake Junín, Peru)_ — At ~13,000 feet, these high-altitude wetlands were central to seasonal pastoralism and fishing. Communities moved herds to graze the exposed grasslands in late summer and autumn, and small raised mounds were used for limited cultivation in drier fringes.

  

**Historical Parallel 3:** _Tibetan Plateau Lacustrine Meadows_ — Seasonal flooding from snowmelt produces lush meadows that support intensive late-summer grazing. Rights to pasture and water are traditionally regulated by local councils, often with ceremonial openings of the grazing season.

  

**Aurbez Context:** The Aursen marshlands are the cultural heartland of the Marsh Lizardfolk, whose seasonal rhythm mirrors that of these real-world upland wetlands. In spring, the basin floods, and travel is entirely by reed boat. By midsummer, peat cutting begins, cattle and ponies are brought in to graze, and humans cultivate hardy crops on the fringes. Autumn fish runs of small silverfish mark a time of shared festivals between lizardfolk and human settlers. The Refounded Alliance maintains a seasonal rights council, held on anchored reed rafts, where disputes over grazing, fishing, and peat banks are resolved.

---

## **3. Escarpment Falls**

  

**Historical Parallel:** _Celilo Falls, Columbia River (pre-modern indigenous trade hub)_ — Before being flooded by a dam in the 20th century, Celilo Falls was a major fishing and trade site for multiple indigenous nations. The falls themselves were an obstacle to navigation but a magnet for seasonal gathering, where fishing rights were carefully negotiated and enforced. The site had both economic and cultural significance far beyond its immediate geography.

  

**Aurbez Context:** The Aursen Falls are less economically central than Celilo, but they serve as a landmark and symbolic edge of the Refounded Alliance of Aurbez. For lizardfolk storytellers, the falls mark the “river’s leap from the old world to the new.” While not a trading hub, they are a gathering point during certain festivals, with safe ledges above the drop where ceremonial offerings are made.

---

## **4. Aursen Crossing**

  

**Historical Parallel:** _Regensburg Stone Bridge, Germany (12th century)_ — The stone bridge at Regensburg transformed the city into a key trans-European trade hub, replacing unreliable ferries and ensuring year-round crossing. The control of bridge tolls was a major source of political and economic power, and the bridge itself became a focal point for regional politics and military defense.

  

**Aurbez Context:** Aursen Crossing shifted from a modest ferry hamlet to a bustling market town once the stone bridge was built a generation ago. Like Regensburg, the bridge cemented its role as a control point for trade and movement. The Refounded Alliance uses toll revenue to fund road patrols and maintain influence in the lowlands, and in wartime, “hold the bridge” becomes a rallying cry for defending the plateau’s link to the outside world.

%%

%%^Metadata:names:v1%%
- {"name": "Aursen", "language": "unknown", "pronunciation": "OR-sen", "status": "proposed", "notes": "A cautious spelling-based proposal: au as aw/or, first-syllable stress, s as in sun, and a reduced final en. The target and direct geographical and session sources do not establish the name language or an accepted pronunciation, so no particular language analogue can securely control this reading."}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {role: source, feature: "Sentinel Range", locator: {x: 5726, y: 6172}}
      - {role: outlet, feature: "Andonne", locator: {x: 5968, y: 6142}}
    label: {at: {x: 5862, y: 6171}, angle: -22}
    importance: realm
%%^End%%
%% Map review. Source 155.144. I followed the labeled Aursen on the Upper Istaros map upstream to the western end of the drawn headwater in the Sentinels. Outlet 154.150. I used the confluence with the south-flowing Masance on the Upper Istaros map, where the Andonne begins. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern river geography and lizardfolk settlement, with the welcome given to early refugees as historical background; the entry does not describe a particular wartime state.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter field order and collection formatting without changing existing values.
- Recorded a broadly modern article POV and persistent temporal-coverage guidance.
- Added primary name metadata with a proposed pronunciation and its derivation.
- Added typed source/outlet map entries, leaving unestablished coordinates blank.

### Validated judgments
- The direct geographical sources corroborate the upper marsh basin and downstream confluence. Incidental campaign encounters and proposed wartime timings do not establish a missing defining river event; local private recovery content remains outside this report.

### Open findings

- [x] **Warning — metadata.map_location_missing:** The source and outlet `locator` values remain blank in the required map block. The reviewed direct sources do not establish verified world-map coordinates. Fill each existing typed entry with its verified coordinate as a quoted string; retain its source/outlet role and do not infer a hex from the broader whereabouts.

- [ ] **Warning — metadata.names_unresolved_status:** Review the proposed complete pronunciation `OR-sen` in the persistent name block. A cautious spelling-based proposal: au as aw/or, first-syllable stress, s as in sun, and a reduced final en. The target and direct geographical and session sources do not establish the name language or an accepted pronunciation, so no particular language analogue can securely control this reading. Accept or revise the proposal; if accepted, copy the complete value into frontmatter and mark the existing entry `documented`.

- [ ] **Suggestion — editorial.public_material_candidate:** In the ordinary “The Aursen River – Geography and Historical Parallels” comment, the “Plateau Marshlands → Aurbez Context” paragraph gives a developed seasonal account that could explain how the marshes are used. Consider this bounded public candidate: “Spring snowmelt floods the upper Aursen basin, where reed boats carry travelers through the marshes. As the water recedes in summer, peat cutting and grazing become important, while hardy crops are grown on the drier fringes.” This is a proposal for human adoption from a noncanonical comment, not an attestation that every practice is established. [[Aursen Marshes]] corroborates spring flooding and farming on the marsh edges. Retain the real-world parallels and unadopted festivals, councils and toll arrangements as development guidance; reconcile the comment's ‘Aursen Crossing’ label with [[Aursenbourg]] before adopting that separate section.

### DM evidence
- [[_DM_/_Dunmari Frontier/Session 129 - (Plaguelands)/Aurbez NPC Charts]]
- [[_DM_/_Dunmari Frontier/Session 129 - (Plaguelands)/Session 129 - DM Notes]]
- [[_DM_/_Dunmari Frontier/Session 129 - (Plaguelands)/Session 130 - DM Notes]]
%%^End%%
