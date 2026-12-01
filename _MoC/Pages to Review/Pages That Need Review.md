# Pages That Need Review

This page collects open checks. See [[Note Status]] for the meaning of each tag.

## Review

### Needs AI Cleanup

```dataview
TABLE join(split(file.path, "/", 2), "/") as Folder, 
      length(file.inlinks) as Backlinks
FROM #status/check/ai
FLATTEN length(file.inlinks) AS BacklinkCount
SORT join(split(file.path, "/", 2), "/"), BacklinkCount DESC
```

### Need Lint Cleanup
currentLinterVersion:: "3.5"

Has the lint status tag and the current linter version. 

```dataview
TABLE join(split(file.path, "/", 2), "/") as Folder, 
      length(file.inlinks) as Backlinks
FROM #status/check/lint
WHERE lintVersion = this.currentLinterVersion
FLATTEN length(file.inlinks) AS BacklinkCount
SORT join(split(file.path, "/", 2), "/")
```

### Check: Mike
```dataview
list from #status/check/mike and !#status/check/tim
```

### Check: Tim
```dataview
list from #status/check/tim and !#status/check/mike
```

### Check: Mike & Tim
```dataview
list from #status/check/tim and #status/check/mike
```

## Errors

```dataview
TABLE join(split(file.path, "/", 2), "/") as Folder, 
      length(file.inlinks) as Backlinks
FROM #status/check/errors and !"Worldbuilding" and !"_DM_"
FLATTEN length(file.inlinks) AS BacklinkCount
SORT BacklinkCount DESC, join(split(file.path, "/", 2), "/")
```
## Names

### Needs Name Confirmation
```dataview
list from #status/check/name and !"Worldbuilding"
where !contains(file.name, "~")
sort file.name
```
### Needs Official Name
```dataview
list from !"Worldbuilding"
where contains(file.name, "~")
sort file.name
```

## Metadata awaiting confirmation

Review the recorded values on these notes. For metadata edits still to make, see [[Pages that Need Cleanup#Tagged Metadata Cleanup|metadata cleanup]].

```dataview
LIST
FROM #status/check/metadata
WHERE econtains(split(lower(join(file.frontmatter.tags, " ")), "[#,\\s]+"), "status/check/metadata")
SORT file.name ASC
```

