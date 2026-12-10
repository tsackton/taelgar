// A source note counts once per target, even when it links to the target several times.
const {vault, metadataCache} = dv.app;
const mode = input.mode;
const staging = "Worldbuilding/Staging/";
const referenceRoots = new Set(["Background", "Cosmology", "Creatures", "Events", "Gazetteer", "Gods and Religions", "Groups", "History", "People", "Things"]);
const files = vault.getMarkdownFiles();
const fm = file => metadataCache.getFileCache(file)?.frontmatter ?? {};
const values = value => Array.isArray(value) ? value : value == null ? [] : [value];
const tagsOf = data => values(data.tags).flatMap(tag => String(tag).toLowerCase().split(/[#,\s]+/));
const collate = new Intl.Collator(undefined, {sensitivity: "base", numeric: true}).compare;
const noteName = (file, data) => typeof data.name === "string" && data.name.trim() ? data.name : file.basename;
const link = row => dv.fileLink(row.path, false, row.name);

if (!["staging", "stubs", "wip"].includes(mode)) throw new Error("Unknown filing queue.");
const rows = [];
for (const file of files) {
    if (mode === "staging" && !file.path.startsWith(staging)) continue;
    if (mode === "wip" && file.path.startsWith("_tools/Templates/")) continue;
    const data = fm(file), tags = tagsOf(data);
    if (mode === "stubs" && !tags.includes("status/stub")) continue;
    if (mode === "wip" && !tags.includes("status/wip")) continue;
    rows.push({path: file.path, name: noteName(file, data), aliases: values(data.aliases),
        folder: file.parent?.path ?? "", tags, sources: []});
}

if (mode === "wip") {
    rows.sort((a, b) => collate(a.folder, b.folder) || collate(a.name, b.name));
    return displayFinishing("list", visible => [visible.map(link)], "No notes are tagged as work in progress.");
}

function displayFinishing(method, argsFor, emptyText) {
    if (!rows.length) {
        dv.paragraph(emptyText);
        return;
    }
    const helpers = {};
    return dv.view("_tools/Scripts/view/review-dm-filter", helpers).then(() => {
        const filter = helpers.forRows?.(rows);
        if (!filter) return dv[method](...argsFor(rows));

        const doc = dv.container.ownerDocument;
        const controls = dv.container.appendChild(doc.createElement("div"));
        controls.style.marginBottom = ".8em";
        const storageKey = `taelgar-review:${vault.getName()}:${mode}:excludeGames`;
        let storage, saved;
        try {
            storage = doc.defaultView?.sessionStorage;
            saved = storage?.getItem(storageKey);
        } catch (_) { /* Preferences are optional. */ }
        const select = filter.select(controls, saved);
        const output = dv.container.appendChild(doc.createElement("div"));
        let resultView;
        const component = {addChild: child => {
            resultView = child;
            return dv.component.addChild(child);
        }};
        function render() {
            try { storage?.setItem(storageKey, select.value); } catch (_) {}
            // Dataview registers a fresh list or table component on every render.
            if (resultView) dv.component.removeChild(resultView);
            resultView = undefined;
            output.replaceChildren();
            const visible = rows.filter(row => filter.includes(row, select.value));
            if (visible.length) return dv.api[method](...argsFor(visible), output, component, dv.currentFilePath);
            dv.paragraph("No notes match this filter.", {container: output});
        }
        select.addEventListener("change", () => { void render(); });
        return render();
    });
}

const byTarget = new Map(rows.map(row => [row.path, row]));
if (!metadataCache.resolvedLinks) {
    dv.paragraph("Obsidian’s backlink index is unavailable. Reopen this page when indexing finishes.");
    return;
}
for (const [source, destinations] of Object.entries(metadataCache.resolvedLinks)) {
    if (!source.endsWith(".md")) continue;
    for (const target of Object.keys(destinations)) {
        const row = byTarget.get(target);
        if (row && source !== target) row.sources.push(source);
    }
}

function sourceArea(path) {
    const folders = path.split("/").slice(0, -1);
    if (folders.some(s => /^(?:_dm_|_dm_notes|\.secrets.*)$/i.test(s))) return "DM material";
    if (folders[0] === "_sessions") return "Session artifacts";
    if (folders.some(s => s.startsWith("_") || s.startsWith("."))) return "Other notes";
    if (folders.includes("Worldbuilding")) return "Worldbuilding";
    if (referenceRoots.has(folders[0])) return "Reference notes";
    return ["Campaigns", "Primary Sources"].includes(folders[0]) ? folders[0] : "Other notes";
}
const missingCampaign = "Unassigned campaign source";
function display(registry) {
    if (registry === null) dv.paragraph("Campaign registry unavailable. Sources under Campaigns remain visible.");
    const roots = [...(registry?.values() ?? [])].filter(c => c.root).sort((a, b) => b.root.length - a.root.length);
    const sourceCache = new Map();
    function sourceInfo(path) {
        if (sourceCache.has(path)) return sourceCache.get(path);
        const area = sourceArea(path);
        const file = vault.getAbstractFileByPath(path);
        const data = file ? fm(file) : {};
        let campaign;
        if (area === "Campaigns") {
            const declared = typeof data.campaign === "string" && data.campaign.trim();
            campaign = declared ? registry?.get(declared)?.name : roots.find(c => path.startsWith(c.root + "/"))?.name;
            campaign ||= missingCampaign;
        }
        const info = {path, label: file ? noteName(file, data) : path, area, campaign};
        sourceCache.set(path, info);
        return info;
    }
    for (const row of rows) {
        const sources = row.sources.map(sourceInfo);
        delete row.sources;
        row.backlinks = sources.length;
        const counts = new Map();
        for (const s of sources) if (s.campaign) counts.set(s.campaign, (counts.get(s.campaign) || 0) + 1);
        row.campaigns = [...counts.keys()].sort(collate);
        row.campaignCounts = row.campaigns.map(name => name + " (" + counts.get(name) + ")");
        if (mode === "stubs") continue;
        row.stagingFolder = row.folder.slice(staging.length) || "(Staging root)";
        row.areas = [...new Set(sources.map(s => s.area))].sort(collate);
        row.sourceFolders = [...new Set(sources.filter(s => s.area === "Reference notes")
            .map(s => s.path.split("/")[0]))].sort(collate);
        row.pattern = row.backlinks === 0 ? "No backlinks"
            : row.areas.length === 1 && row.areas[0] === "DM material" ? "DM material only"
            : row.areas.some(a => ["Reference notes", "Primary Sources", "Campaigns"].includes(a)) ? "Linked from reference, campaign or primary sources"
            : "Other links only";
        if (row.campaigns.includes(missingCampaign)) row.campaignScope = "Includes unassigned campaign source";
        else if (!row.campaigns.length) row.campaignScope = "No campaign links";
        else if (row.campaigns.length > 1) row.campaignScope = "Multiple campaigns";
        else if (row.areas.includes("Reference notes")) row.campaignScope = "One campaign plus reference notes";
        else row.campaignScope = row.areas.length === 1 ? "One campaign only" : "One campaign plus other sources";
        row.status = row.tags.filter(t => t.startsWith("status/"));
        row.details = sources.filter(s => ["Reference notes", "Campaigns", "Primary Sources", "Worldbuilding"].includes(s.area))
            .sort((a, b) => collate(a.path, b.path)).map(s => ({path: s.path, label: s.label}));
    }
    if (mode === "stubs") {
        rows.sort((a, b) => b.backlinks - a.backlinks || collate(a.name, b.name));
        return displayFinishing("table", visible => [["Stub", "Folder", "Backlinks", "Linked campaigns (source notes)"],
            visible.map(row => [link(row), row.folder, row.backlinks, row.campaignCounts.join(", ") || "—"])],
        "No notes are tagged as stubs.");
    }
    return dv.view("_tools/Scripts/view/review-queue", {id: "staging", rows, detailsKey: "details",
        order: {key: "backlinks", label: "Most backlinks"},
        columns: [{key: "stagingFolder", label: "In Staging"}, {key: "backlinks", label: "Backlinks"},
            {key: "areas", label: "Source areas"}, {key: "campaignCounts", label: "Linked campaigns"}, {key: "status", label: "Status tags"}],
        filters: [{key: "stagingFolder", label: "Staging subfolder"}, {key: "pattern", label: "Backlink evidence"},
            {key: "areas", label: "Source area"}, {key: "sourceFolders", label: "Reference folder"}, {key: "campaigns", label: "Linked campaign"},
            {key: "campaignScope", label: "Campaign coverage"}, {key: "status", label: "Status tag"}]});
}
return vault.adapter.read("_tools/Config/campaign-registry.json").then(raw => {
    const registry = new Map();
    for (const [code, path] of Object.entries(JSON.parse(raw))) {
        const index = vault.getAbstractFileByPath(path);
        const data = index ? fm(index) : {};
        registry.set(code, {name: data.name || code, root: typeof data.campaignDirectory === "string"
            ? data.campaignDirectory.trim().replace(/\/+$/, "") : ""});
    }
    return registry;
}).catch(() => null).then(display);
