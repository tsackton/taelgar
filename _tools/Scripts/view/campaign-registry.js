// Read campaign IDs and index-note metadata for Dataview dashboards.
const {vault, metadataCache} = dv.app;
const registryPath = "_tools/Config/campaign-registry.json";
const pathText = value => typeof value === "string" ? value.trim().replaceAll("\\", "/").replace(/\/+$/, "") : "";
const key = value => typeof value === "string" ? value.trim().toLowerCase() : "";
const vaultPath = path => typeof path === "string" && !/[\\\x00-\x1f]|^[A-Za-z]:/.test(path)
    && path.split("/").every(part => part && part !== "." && part !== ".." && part.trim() === part);

return vault.adapter.read(registryPath).then(raw => {
    const data = JSON.parse(raw);
    if (!data || typeof data !== "object" || Array.isArray(data) || !Object.keys(data).length)
        throw new Error("Invalid campaign registry");
    // JSON.parse collapses repeated keys. Each member of this flat string map
    // has exactly one colon outside JSON strings, even with escaped key names.
    if (raw.replace(/"(?:[^"\\]|\\.)*"/g, "").split(":").length - 1 !== Object.keys(data).length)
        throw new Error("Duplicate or nested campaign entry");
    const paths = new Set(), bundles = [];
    const entries = Object.entries(data).map(([code, indexPath]) => {
        if (!/^[a-z][a-z0-9]*$/.test(code) || !vaultPath(indexPath) || !/[^/]\.md$/.test(indexPath)
            || paths.has(key(indexPath))) throw new Error("Invalid or duplicate campaign index");
        paths.add(key(indexPath));
        const file = vault.getAbstractFileByPath(indexPath);
        const fm = file && metadataCache.getFileCache(file)?.frontmatter;
        if (!key(fm?.name)) throw new Error("Missing campaign index or name");
        for (const path of [fm.campaignDirectory, fm.sessionBundleDirectory]) {
            if (path != null && path !== "" && !vaultPath(path)) throw new Error("Invalid campaign directory");
        }
        if (fm.sessionBundleDirectory) {
            const root = key(fm.sessionBundleDirectory) + "/";
            if (bundles.some(other => other.startsWith(root) || root.startsWith(other)))
                throw new Error("Overlapping session bundle directories");
            bundles.push(root);
        }
        return {code, indexPath, name: fm.name, dm: fm.dm,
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
