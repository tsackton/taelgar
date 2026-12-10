# AI Designations

Within each [[_vault/Note Categorization#AI tags|AI designation]], notes are grouped by top-level folder and listed alphabetically. A note with two designations appears under both. Open [[AI Review]] for edits awaiting human review.

```dataviewjs
const groups = new Map();
for (const file of dv.app.vault.getMarkdownFiles()) {
    const raw = dv.app.metadataCache.getFileCache(file)?.frontmatter?.tags;
    const tags = new Set(String(raw ?? "").toLowerCase().split(/[#,\s]+/));
    for (const tag of tags) {
        if (tag !== "ai" && !tag.startsWith("ai/")) continue;
        const folder = file.path.includes("/") ? file.path.split("/")[0] : "(Vault root)";
        if (!groups.has(tag)) groups.set(tag, new Map());
        const folders = groups.get(tag);
        if (!folders.has(folder)) folders.set(folder, []);
        folders.get(folder).push(file);
    }
}
if (!groups.size) dv.paragraph("No notes have an AI designation.");
for (const [tag, folders] of [...groups].sort(([a], [b]) => a.localeCompare(b))) {
    const count = [...folders.values()].reduce((sum, files) => sum + files.length, 0);
    dv.container.createEl("h2", {text: tag + " (" + count + ")"});
    for (const [folder, files] of [...folders].sort(([a], [b]) => a.localeCompare(b))) {
        dv.container.createEl("h3", {text: folder + " (" + files.length + ")"});
        files.sort((a, b) => a.basename.localeCompare(b.basename) || a.path.localeCompare(b.path));
        await dv.list(files.map(file => dv.fileLink(file.path, false, file.basename)));
    }
}
```
