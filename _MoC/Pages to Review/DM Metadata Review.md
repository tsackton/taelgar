---
tags: [meta, status/check/ai]
---
# DM Metadata Review

Use **Field state** to find missing or unrecognized values, or combine **DM owner** and **DM notes** to find, for example, the reference notes where Mike has important private details. Campaigns, primary sources, and Worldbuilding have their own area filters.

An owner of `none` is an explicit choice. `dm_notes` records a human judgment about useful material held privately, including paper notes and unrecorded plans. This view reads the two fields using the vocabulary in [[Note Status#DM Frontmatter|DM frontmatter]].

```dataviewjs
await dv.view("_scripts/view/reference-queues", "dm");
```
