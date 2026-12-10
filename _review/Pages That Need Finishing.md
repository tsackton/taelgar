# Pages That Need Finishing

Open [[Pages in Staging]] to find notes awaiting filing and see which campaign or reference pages link to each one.

## Stubs

Stubs are ordered by the number of other Markdown notes that link to them. The campaign column counts the linking notes from each registered campaign. Compare these counts with total backlinks to see whether a stub also matters outside that campaign.

```dataviewjs
await dv.view("_tools/Scripts/view/filing-queues", {mode: "stubs"});
```

## Work in progress

These notes carry `status/wip` for an unfinished formatting or restructuring pass.

```dataviewjs
await dv.view("_tools/Scripts/view/filing-queues", {mode: "wip"});
```
