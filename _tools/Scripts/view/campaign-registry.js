// Read campaign IDs and index-note metadata for Dataview dashboards.
const {vault, metadataCache} = dv.app;
const registryPath = "_tools/Config/campaign-registry.json";
const pathText = value => typeof value === "string" ? value.trim().replaceAll("\\", "/").replace(/\/+$/, "") : "";
const key = value => typeof value === "string" ? value.trim().toLowerCase() : "";

return vault.adapter.read(registryPath).then(raw => {
    const data = JSON.parse(raw);
    if (!data || typeof data !== "object" || Array.isArray(data)) throw new Error("Invalid campaign registry");
    const entries = Object.entries(data).map(([code, indexPath]) => {
        if (typeof indexPath !== "string" || !indexPath.endsWith(".md")) throw new Error("Invalid campaign index path");
        const file = vault.getAbstractFileByPath(indexPath);
        const fm = file && metadataCache.getFileCache(file)?.frontmatter;
        return {code, indexPath, name: fm?.name || code, dm: fm?.dm,
            campaignRoot: pathText(fm?.campaignDirectory), campaignPage: pathText(fm?.campaignPage),
            partyPage: pathText(fm?.partyPage),
            dmNotesPaths: Array.isArray(fm?.dmNotesPaths) ? fm.dmNotesPaths.map(pathText).filter(Boolean) : []};
    });
    const byCode = new Map(entries.map(entry => [entry.code, entry]));
    const byIndex = new Map(entries.map(entry => [key(entry.indexPath), entry]));
    const roots = entries.filter(entry => entry.campaignRoot)
        .map(entry => [key(entry.campaignRoot) + "/", entry]).sort(([a], [b]) => b.length - a.length);

    input.registry = {path: registryPath, entries, byCode,
        // Some authored knowledge and interaction records still use a display name.
        codeFor(value) {
            const id = key(value);
            return byCode.get(id)?.code ?? entries.find(entry => key(entry.name) === id)?.code;
        },
        forSource(path, declaredCode) {
            const source = key(pathText(path));
            return byIndex.get(source) ?? byCode.get(declaredCode) ?? roots.find(([root]) => source.startsWith(root))?.[1];
        },
    };
}).catch(() => { input.registry = null; });
