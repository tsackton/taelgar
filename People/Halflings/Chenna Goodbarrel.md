---
lintedAt: "2026-10-03T12:58:09-04:00"
lintVersion: "3.5"
tags: [person, testcase]
species: halfling
ancestry: null
born: 1688
gender: female
campaignInfo:
  - {campaign: dufr, person: Wellby, date: 1730, type: met, wParty: "<met:u> <person:q> around <target> <current:2rq>"}
  - {campaign: dufr, date: 1748-12-30, type: met}
name: Chenna Goodbarrel
pronunciation: "CHEN-nah"
affiliations:
  - {org: Goodbarrels, type: primary}
  - {org: The Singing Fox, title: Proprietor, type: leader}
whereabouts:
  - {type: home, end: 1725, location: Sembara}
  - {type: home, start: 1725, location: The Singing Fox}
  - {type: away, start: 1748-12-30, end: 1748-12-30, location: Vindristjarna}
knownTo: [dufr]
dm_owner: tim
dm_notes: color
POV: 1740s
---
# Chenna Goodbarrel
*(CHEN-nah)*
> [!taelgar-header]
> (halfling, she/her, b. 1688)

> [!image|right standard]
> ![[chenna-goodbarrel-portrait.webp]]
> *Chenna Goodbarrel*

Chenna Goodbarrel owns a small and charming halfling tavern in [[Fairgate Outer]] called *[[The Singing Fox]]*, with her wife [[Harriet Goodbarrel|Harriet]]. Chenna runs the bar and kitchen; warm, welcoming, and charming, she's the heart of the establishment.
## Relationships
- [[Harriet Goodbarrel]], wife
- [[Wellby]], a distant relation, something like a third cousin once removed






%%^Campaign:none%%
```dataview
TABLE WITHOUT ID choice(contains(file.tags,"organization"), "Organization", "Person") as Type, name as Name, choice(species, species, typeof) as Info, file.link as Link
FROM #person OR #organization 
WHERE contains(file.outlinks, this.file.link) OR contains(file.inlinks, this.file.link)
SORT choice(species, species, typeof)
```
%%^End%%

%% notes
Secret mostly contains roleplaying notes; ask if they'd be useful
%%

%%SECRET[v2:e5240229d5ad35fe54e169c1ca837ae5]%%

%%^Metadata:names:v1%%
- {name: "Chenna Goodbarrel", language: "Common", pronunciation: "CHEN-nah", status: "documented"}
%%^End%%

%%^povNotes:v1%%
Temporal coverage: a late-1740s portrait of Chenna as an established tavern owner with Harriet; the earlier Wellby encounter and settlement dates remain qualified. The campaignInfo entry for meeting Wellby in 1730 retains its exact qualifier "#date is approx"; the Sembara whereabouts entry ending in 1725 retains its exact qualifier "# settled in Tollen in 1725 or earlier".
%%^End%%

