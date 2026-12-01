---
tags: [meta, status/check/ai]
---
# AI Designations

Notes a human has chosen to keep in generated form, grouped by their YAML designation. A note with two designations appears in both groups. See [[Note Categorization#AI tags|AI tag definitions]] or open [[AI Review]] for edits awaiting human review.

```dataviewjs
const groups = new Map();
for (const file of dv.app.vault.getMarkdownFiles()) {
    const raw = dv.app.metadataCache.getFileCache(file)?.frontmatter?.tags;
    const tags = new Set(String(raw ?? "").toLowerCase().split(/[#,\s]+/));
    for (const tag of tags) {
        if (tag !== "ai" && !tag.startsWith("ai/")) continue;
        if (!groups.has(tag)) groups.set(tag, []);
        groups.get(tag).push(file);
    }
}
if (!groups.size) dv.paragraph("No notes have an AI designation.");
for (const tag of [...groups.keys()].sort()) {
    const files = groups.get(tag).sort((a, b) => a.basename.localeCompare(b.basename) || a.path.localeCompare(b.path));
    dv.header(2, tag + " (" + files.length + ")");
    await dv.list(files.map(file => dv.fileLink(file.path, false, file.basename)));
}
```
