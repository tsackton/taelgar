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
const contains = (root, path) => path === root || path.startsWith(root + "/");

function configure(registry) {
    const dmNotes = registry.entries.flatMap(campaign => campaign.dmNotesPaths.map(path => ({path, campaign})))
        .sort((a, b) => b.path.length - a.path.length);

    function classify(path) {
        const dm = dmNotes.find(entry => contains(entry.path, path));
        if (dm) return {owner: dmNames.get(dm.campaign.dm), scope: "dm"};
        const campaign = registry.forSource(path, metadata(path)?.campaign);
        const owner = dmNames.get(campaign?.dm);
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

const load = "registry" in input ? Promise.resolve() : dv.view("_tools/Scripts/view/campaign-registry", input);
return load.then(() => {
    if (input.registry) configure(input.registry);
    else dv.paragraph("Campaign registry unavailable. Showing notes from all DMs.");
});
