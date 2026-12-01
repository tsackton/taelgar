# People Details

This gives various ways of breaking down species and ancestry, as well as finding pages with missing frontmatter

## Species, Subspecies, Ancestry

- Species is species
- Subspecies is a subtype of a species that is not connected to a place or culture, e.g. salt lizardfolk may exist outside of Mawar; peronar may exist outside of Drankor, etc
- Ancestry is a culture or origin; ancestries should always refer back to locations in the Gazetteer

### Counts
```dataview
TABLE WITHOUT ID
  split(Combo, "\\|")[0] AS "Species",
  split(Combo, "\\|")[1] AS "Subspecies",
  split(Combo, "\\|")[2] AS "Ancestry",
  length(rows) AS "Count"
FROM #person
GROUP BY (default(species, "missing") + "|" + 
   default(subspecies, "none") + "|" + 
   default(ancestry, "none")) AS Combo

SORT split(Combo, "\\|")[0], length(rows) DESC

```

### Missing Species, With Status, Excluding Stubs

```dataview
TABLE WITHOUT ID
  file.link AS "Page",
  Status AS "Status"
FROM #person AND !#status/stub
WHERE !species
FLATTEN [filter(split(lower(join(file.frontmatter.tags, " ")), "[#,\\s]+"), (tag) => startswith(tag, "status/"))] AS StatusTags
FLATTEN nonnull(
  choice(econtains(StatusTags, "status/stub"), "Stub", null),
  choice(econtains(StatusTags, "status/check/ai"), "AI review", null),
  choice(any(StatusTags, (tag) => regexmatch("status/check/errors(/.*)?", tag) or !regexmatch("status/(check|gameupdate)(/.*)?", tag)), "Needs work", null),
  choice(any(StatusTags, (tag) => regexmatch("status/check(/.*)?", tag) and tag != "status/check/lint"), "Check", null),
  choice(any(StatusTags, (tag) => regexmatch("status/gameupdate(/.*)?", tag)), "Updates pending", null),
  choice(econtains(StatusTags, "status/check/lint"), "Lint", null),
  "Complete"
)[0] AS Status
SORT Status ASC
```

## Possibly Incomplete People

### Humans

Humans Missing Ancestry

```dataview
TABLE WITHOUT ID
  file.link AS "Page",
  Status AS "Status"
FROM #person
WHERE species = "human" and !ancestry
FLATTEN [filter(split(lower(join(file.frontmatter.tags, " ")), "[#,\\s]+"), (tag) => startswith(tag, "status/"))] AS StatusTags
FLATTEN nonnull(
  choice(econtains(StatusTags, "status/stub"), "Stub", null),
  choice(econtains(StatusTags, "status/check/ai"), "AI review", null),
  choice(any(StatusTags, (tag) => regexmatch("status/check/errors(/.*)?", tag) or !regexmatch("status/(check|gameupdate)(/.*)?", tag)), "Needs work", null),
  choice(any(StatusTags, (tag) => regexmatch("status/check(/.*)?", tag) and tag != "status/check/lint"), "Check", null),
  choice(any(StatusTags, (tag) => regexmatch("status/gameupdate(/.*)?", tag)), "Updates pending", null),
  choice(econtains(StatusTags, "status/check/lint"), "Lint", null),
  "Complete"
)[0] AS Status
SORT Status ASC
```

### Halflings and Dwarves

No affiliation. Note this doesn't capture dwarves without a thuhr, for example, as a dwarf with a clan affiliation will not be included here. Including family to catch those using the old frontmatter.

```dataview
table species, ancestry, family, Status as "status"
from #person
where !affiliations and (species = "dwarf" or species = "halfling") 
FLATTEN [filter(split(lower(join(file.frontmatter.tags, " ")), "[#,\\s]+"), (tag) => startswith(tag, "status/"))] AS StatusTags
FLATTEN nonnull(
  choice(econtains(StatusTags, "status/stub"), "Stub", null),
  choice(econtains(StatusTags, "status/check/ai"), "AI review", null),
  choice(any(StatusTags, (tag) => regexmatch("status/check/errors(/.*)?", tag) or !regexmatch("status/(check|gameupdate)(/.*)?", tag)), "Needs work", null),
  choice(any(StatusTags, (tag) => regexmatch("status/check(/.*)?", tag) and tag != "status/check/lint"), "Check", null),
  choice(any(StatusTags, (tag) => regexmatch("status/gameupdate(/.*)?", tag)), "Updates pending", null),
  choice(econtains(StatusTags, "status/check/lint"), "Lint", null),
  "Complete"
)[0] AS Status
sort species, subspecies, ancestry
```

### Elves

Not clear what makes an elf complete. For now, showing ka, subspecies, and ancestry. 

```dataview
table species, ancestry, subspecies, ka, Status as "status"
from #person
where species = "elf" 
FLATTEN [filter(split(lower(join(file.frontmatter.tags, " ")), "[#,\\s]+"), (tag) => startswith(tag, "status/"))] AS StatusTags
FLATTEN nonnull(
  choice(econtains(StatusTags, "status/stub"), "Stub", null),
  choice(econtains(StatusTags, "status/check/ai"), "AI review", null),
  choice(any(StatusTags, (tag) => regexmatch("status/check/errors(/.*)?", tag) or !regexmatch("status/(check|gameupdate)(/.*)?", tag)), "Needs work", null),
  choice(any(StatusTags, (tag) => regexmatch("status/check(/.*)?", tag) and tag != "status/check/lint"), "Check", null),
  choice(any(StatusTags, (tag) => regexmatch("status/gameupdate(/.*)?", tag)), "Updates pending", null),
  choice(econtains(StatusTags, "status/check/lint"), "Lint", null),
  "Complete"
)[0] AS Status
sort species, ka
```

### Fey, Dragon, Elemental, Giant, Undead

For these, we have used 'subspecies' instead of 'ancestry'. Plotting the pages without subspecies here. Including ancestry to catch places where we accidentally use "ancestry" instead of subspecies. 

```dataview
TABLE WITHOUT ID
  file.link AS "Page",
  species,
  ancestry,
  Status AS "Status"
FROM #person AND !#status/stub
WHERE (species = "fey" or species = "elemental" or species = "dragon" or species = "giant" or species = "undead") and !subspecies
FLATTEN [filter(split(lower(join(file.frontmatter.tags, " ")), "[#,\\s]+"), (tag) => startswith(tag, "status/"))] AS StatusTags
FLATTEN nonnull(
  choice(econtains(StatusTags, "status/stub"), "Stub", null),
  choice(econtains(StatusTags, "status/check/ai"), "AI review", null),
  choice(any(StatusTags, (tag) => regexmatch("status/check/errors(/.*)?", tag) or !regexmatch("status/(check|gameupdate)(/.*)?", tag)), "Needs work", null),
  choice(any(StatusTags, (tag) => regexmatch("status/check(/.*)?", tag) and tag != "status/check/lint"), "Check", null),
  choice(any(StatusTags, (tag) => regexmatch("status/gameupdate(/.*)?", tag)), "Updates pending", null),
  choice(econtains(StatusTags, "status/check/lint"), "Lint", null),
  "Complete"
)[0] AS Status
SORT species, Status
```

### Other Species

Centaur, hobgoblin, kenku, lizardfolk, orc, stoneborn currently have nothing obvious to include besides species, so nothing to display. 

### Freeform Species

List of species that are not one of:
human, dwarf, elf, halfling, stoneborn, lizardfolk, orc, hobgoblin, kenku, centaur, fey, giant, dragon, undead, elemental. 

```dataview
TABLE WITHOUT ID
  file.link AS "Page",
  species,
  ancestry,
  subspecies,
  Status AS "Status"
FROM #person AND !#status/stub
WHERE species != "fey" and species != "elemental" and species != "dragon" and species != "giant" and species != "undead" and species != "human" and species != "elf" and species != "dwarf" and species != "lizardfolk" and species != "centaur" and species != "halfling" and species != "hobgoblin" and species != "kenku" and species != "orc" and species != "stoneborn"
FLATTEN [filter(split(lower(join(file.frontmatter.tags, " ")), "[#,\\s]+"), (tag) => startswith(tag, "status/"))] AS StatusTags
FLATTEN nonnull(
  choice(econtains(StatusTags, "status/stub"), "Stub", null),
  choice(econtains(StatusTags, "status/check/ai"), "AI review", null),
  choice(any(StatusTags, (tag) => regexmatch("status/check/errors(/.*)?", tag) or !regexmatch("status/(check|gameupdate)(/.*)?", tag)), "Needs work", null),
  choice(any(StatusTags, (tag) => regexmatch("status/check(/.*)?", tag) and tag != "status/check/lint"), "Check", null),
  choice(any(StatusTags, (tag) => regexmatch("status/gameupdate(/.*)?", tag)), "Updates pending", null),
  choice(econtains(StatusTags, "status/check/lint"), "Lint", null),
  "Complete"
)[0] AS Status
SORT species, Status
```
