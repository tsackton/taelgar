---
tags: [meta, status/check/ai]
---
# Metadata Review

Use **Work** to choose outstanding edits, whereabouts fixes, or recorded values needing confirmation. A note can have more than one task. The field column identifies fields named in the reminder. See [[Note Status#check|the approval rule]] for recording and clearing confirmation.

```dataviewjs
await dv.view("_scripts/view/work-queues", {queue: "metadata"});
```
