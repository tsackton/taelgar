---
tags: [meta, status/check/ai]
---
# Pages That Need Finishing

## Stubs

```dataview
TABLE file.folder AS Folder, length(file.inlinks) AS Backlinks
FROM #status/stub
WHERE econtains(split(lower(join(file.frontmatter.tags, " ")), "[#,\\s]+"), "status/stub")
SORT length(file.inlinks) DESC, file.name ASC
```

## Stubs linked from campaign folders

Each row counts the notes in one campaign folder that link to the stub. **Only this folder** means every incoming link comes from that folder.

```dataview
TABLE WITHOUT ID file.link AS Stub, campaignFolder AS "Campaign folder",
    length(campaignLinks) AS "Linking notes", length(campaignLinks) = length(file.inlinks) AS "Only this folder"
FROM #status/stub
WHERE econtains(split(lower(join(file.frontmatter.tags, " ")), "[#,\\s]+"), "status/stub")
FLATTEN unique(map(filter(file.inlinks, (b) =>
    startswith(meta(b).path, "Campaigns/") AND length(split(meta(b).path, "/")) > 2
    AND !startswith(split(meta(b).path, "/")[1], "_") AND !startswith(split(meta(b).path, "/")[1], ".")),
    (b) => split(meta(b).path, "/")[1])) AS campaignFolder
FLATTEN list(filter(file.inlinks, (b) => startswith(meta(b).path, "Campaigns/" + campaignFolder + "/"))) AS campaignLinks
SORT campaignFolder ASC, length(campaignLinks) DESC, file.name ASC
```

## Work in progress

```dataview
LIST
FROM #status/wip AND !"_templates"
WHERE econtains(split(lower(join(file.frontmatter.tags, " ")), "[#,\\s]+"), "status/wip")
SORT file.folder ASC, file.name ASC
```
