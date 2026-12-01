---
tags: [meta, status/check/ai]
---
# Reference Note Review

The opening list shows reference notes with a recorded completion at the current [[Taelgar Note Linter|linter version]] and no open YAML status tags. Use it to browse the vault’s reviewed reference material by folder, subject, or temporal POV.

The review group selector also shows untagged reference notes with an earlier lint or no recorded lint. **Current lint, other status tags** includes all indexed areas and lets you filter by the outstanding tag. Notes with incomplete or malformed completion fields appear under **Inspect lint metadata**. [[Lint Review]] lists the open lint reports.

```dataviewjs
await dv.view("_scripts/view/reference-queues", "reference");
```
