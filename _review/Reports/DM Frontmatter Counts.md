## Overall

```dataview
TABLE WITHOUT ID
  split(GroupKey, "\\|")[1] AS "dm_owner",
  split(GroupKey, "\\|")[0] AS "dm_notes",
  length(rows) AS "count"
FROM !"_DM_" AND !"_vault" AND !"_tools/Scripts" AND !"_tools/Templates" AND !"assets" AND !"Campaigns" AND !"Worldbuilding"
GROUP BY (
  default(dm_notes, "missing")
  + "|" 
  + default(dm_owner, "missing")
) AS GroupKey
SORT split(GroupKey, "\\|")[1], split(GroupKey, "\\|")[0]
```


## By Status Tag

```dataview
TABLE WITHOUT ID
  split(GroupKey, "\\|")[2] AS "status",
  split(GroupKey, "\\|")[1] AS "dm_owner",
  split(GroupKey, "\\|")[0] AS "dm_notes",
  length(rows) AS "count"
FROM !"_DM_" AND !"_vault" AND !"_tools/Scripts" AND !"_tools/Templates" AND !"assets" AND !"Campaigns" AND !"Worldbuilding"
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
GROUP BY (default(dm_notes, "missing") + "|" + default(dm_owner, "missing") + "|" + Status) AS GroupKey
SORT split(GroupKey, "\\|")[2] ASC, split(GroupKey, "\\|")[1] ASC, split(GroupKey, "\\|")[0] ASC

```


## By Directory

```dataview
TABLE WITHOUT ID
  split(GroupKey, "\\|")[0] AS "directory",
  split(GroupKey, "\\|")[2] AS "dm_owner",
  split(GroupKey, "\\|")[1] AS "dm_notes",
  length(rows) AS "count"
FROM !"_DM_" AND !"_vault" AND !"_tools/Scripts" AND !"_tools/Templates" AND !"assets" and !"Worldbuilding"
GROUP BY (
  join(split(file.path, "/", 1), "/")
  + "|" 
  + default(dm_notes, "missing")
  + "|" 
  + default(dm_owner, "missing")
) AS GroupKey
SORT split(GroupKey, "\\|")[0] ASC, split(GroupKey, "\\|")[2], split(GroupKey, "\\|")[1]

```
