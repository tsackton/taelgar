// Shared by the review views. Campaign indexes own the DM and the paths.
const {vault, metadataCache} = dv.app;
const metadata = path => {
    const file = vault.getAbstractFileByPath(path);
    return file && metadataCache.getFileCache(file)?.frontmatter;
};
const dmNames = new Map([["Mike Sackton", "Mike"], ["Tim Sackton", "Tim"]]);
const scopes = [
    ["dm", name => `${name}’s DM notes`],
    ["campaign", name => `${name}’s campaign notes`],
    ["both", name => `Both from ${name}`],
];
const filterValue = (name, scope) => `${name.toLowerCase()}-${scope}`;
const valid = new Set([...dmNames.values()].flatMap(name => scopes.map(([scope]) => filterValue(name, scope))));
const normalizePath = value => typeof value === "string" ? value.trim().replace(/\/+$/, "") : "";
const longestFirst = (a, b) => b.path.length - a.path.length;
const contains = (root, path) => path === root || path.startsWith(root + "/");

function configure(registry) {
    const owners = new Map();
    const indexes = new Map();
    const campaigns = [];
    const dmNotes = [];
    for (const [code, path] of Object.entries(registry)) {
        const fm = metadata(path);
        if (!fm) continue;
        const owner = dmNames.get(fm.dm);
        owners.set(code, owner);
        indexes.set(path, owner);
        const directory = normalizePath(fm.campaignDirectory);
        if (directory) campaigns.push({path: directory, owner});
        if (Array.isArray(fm.dmNotesPaths)) {
            for (const value of fm.dmNotesPaths) {
                const path = normalizePath(value);
                if (path) dmNotes.push({path, owner});
            }
        }
    }
    campaigns.sort(longestFirst);
    dmNotes.sort(longestFirst);

    function classify(path) {
        const dm = dmNotes.find(entry => contains(entry.path, path));
        if (dm) return {owner: dm.owner, scope: "dm"};
        if (indexes.has(path)) return {owner: indexes.get(path), scope: "campaign"};
        const code = metadata(path)?.campaign;
        const owner = owners.has(code) ? owners.get(code) : campaigns.find(entry => contains(entry.path, path))?.owner;
        const scope = /^_(?:dm_|dm_notes)\//i.test(path) ? "dm" : "campaign";
        return {owner, scope};
    }

    input.forRows = (rows, pathFor = row => row.path) => {
        const excludedBy = new Map();
        for (const row of rows) {
            const {owner, scope} = classify(pathFor(row));
            if (owner) excludedBy.set(row, [filterValue(owner, scope), filterValue(owner, "both")]);
        }
        if (!excludedBy.size) return null;
        return {
            includes: (row, value) => !excludedBy.get(row)?.includes(value),
            select: (parent, value) => {
                const doc = parent.ownerDocument;
                const label = parent.appendChild(doc.createElement("label"));
                label.style.display = "inline-grid";
                label.style.gap = ".2em";
                label.appendChild(doc.createElement("span")).textContent = "Exclude games";
                const control = label.appendChild(doc.createElement("select"));
                const showAll = control.appendChild(doc.createElement("option"));
                showAll.textContent = "Show all";
                showAll.value = "";
                for (const name of dmNames.values()) {
                    const group = control.appendChild(doc.createElement("optgroup"));
                    group.label = name;
                    for (const [scope, title] of scopes) {
                        const option = group.appendChild(doc.createElement("option"));
                        option.textContent = title(name);
                        option.value = filterValue(name, scope);
                    }
                }
                control.value = valid.has(value) ? value : "";
                return control;
            },
        };
    };
}

return vault.adapter.read("_tools/Config/campaign-registry.json").then(raw => {
    const registry = JSON.parse(raw);
    if (!registry || typeof registry !== "object" || Array.isArray(registry)) throw new Error("Invalid campaign registry");
    configure(registry);
}).catch(() => { dv.paragraph("Campaign registry unavailable. Showing notes from all DMs."); });
