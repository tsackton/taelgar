---
tags: [status/check/ai]
---
# People Known To Review

Choose a campaign and start with **Evidence, missing knownTo**. Filter to session links, other campaign pages, or interactions recorded only in `campaignInfo`. Expand a source count to open the pages that mention the person. Each row shows the authored `knownTo` value, including a missing field, a blank, or an explicit empty list.

The list includes indexed `#person` notes throughout the vault. The campaign comes from each source’s authored `campaign` or its registered folder. Session notes, other campaign pages (including planning), and interaction records supply different evidence for a human decision about party knowledge. The **Marked known** group uses the authored `knownTo` field.

Campaigns and directories come from [[Campaign Registry]] and its configuration. See [[Metadata Specification#Campaign Association and Party Knowledge|Campaign Association and Party Knowledge]] for the meaning of the field. Requires Dataview JavaScript queries; tables update when Dataview refreshes after note edits.

```dataviewjs
const api = globalThis.Taelgarverse;
const queries = api?.apiVersion === 1 ? await api.getNoteQueries() : null;
if (!queries?.getCampaigns) {
    dv.paragraph("This review requires Taelgarverse with the campaign query API.");
    return;
}
const registry = queries.getCampaigns();
const campaigns = [...registry].sort((a, b) => a.name.localeCompare(b.name));
if (!campaigns.length) {
    dv.paragraph("No registered campaigns are available.");
    return;
}
const campaignKey = value => String(value ?? "").trim().toLowerCase();
const campaignCode = value => {
    const key = campaignKey(value);
    return registry.find(c => key === campaignKey(c.code) || key === campaignKey(c.name))?.code;
};
const normalizePath = path => (path ?? "").replaceAll("\\", "/").toLowerCase();
const campaignFolders = registry
    .map(c => ({code: c.code, path: normalizePath(c.campaignRoot).replace(/\/+$/, "")}))
    .filter(c => c.path)
    .sort((a, b) => b.path.length - a.path.length);
const values = value => value == null ? [] : Array.isArray(value) ? value :
    typeof value.array === "function" ? value.array() : [value];
const people = dv.pages("#person").array();
const sourceCache = new Map();
const sourceFor = path => {
    if (!sourceCache.has(path)) {
        const file = app.vault.getAbstractFileByPath(path);
        const fm = file && app.metadataCache.getFileCache(file)?.frontmatter;
        const declared = fm?.campaign;
        const declaredCode = typeof declared === "string" ? campaignCode(declared) : undefined;
        const notePath = normalizePath(path);
        const code = declaredCode ?? campaignFolders.find(c => notePath.startsWith(c.path + "/"))?.code;
        const tags = values(fm?.tags).flatMap(tag => String(tag).toLowerCase().split(/[\s,#]+/));
        sourceCache.set(path, {path, code, session: tags.includes("session-note")});
    }
    return sourceCache.get(path);
};
const root = dv.container;
const doc = root.ownerDocument;
const make = (tag, parent, text) => {
    const element = doc.createElement(tag);
    if (text !== undefined) element.textContent = text;
    parent.appendChild(element);
    return element;
};
const controls = make("div", root);
controls.style.cssText = "display:flex;flex-wrap:wrap;gap:0.8em;align-items:end;margin-bottom:1em";
const select = (label, options) => {
    const wrapper = make("label", controls, label + " ");
    const element = make("select", wrapper);
    for (const [value, text] of options) {
        const option = make("option", element, text);
        option.value = value;
    }
    return element;
};
const campaign = select("Campaign", campaigns.map(c => [c.code, `${c.name} (${c.code})`]));
campaign.value = campaigns.some(c => c.code === "dufr") ? "dufr" : campaigns[0].code;
const group = select("Review group", [
    ["priority", "Evidence, missing knownTo"],
    ["sessions", "Played session links, missing knownTo"],
    ["otherLinks", "Other campaign links only, missing knownTo"],
    ["interactions", "campaignInfo only, missing knownTo"],
    ["known", "Marked known"],
    ["other", "No campaign evidence or recorded knowledge"],
]);
const folder = select("Folder", [["", "All folders"], ...[...new Set(people.map(p => p.file.folder))]
    .sort().map(path => [path, path || "Vault root"])]);
const searchLabel = make("label", controls, "Name ");
const search = make("input", searchLabel);
search.type = "search";
search.placeholder = "Name or alias";
const size = select("Rows", [["25", "25"], ["50", "50"], ["10", "10"]]);
const summary = make("p", root);
const navigation = make("div", root);
navigation.style.cssText = "display:flex;gap:1em;align-items:center;margin-bottom:1em";
const previous = make("button", navigation, "Previous");
const position = make("span", navigation);
const next = make("button", navigation, "Next");
const output = make("div", root);
let pageNumber = 0;
const link = (parent, path, label) => {
    const anchor = make("a", parent, label);
    anchor.className = "internal-link";
    anchor.setAttribute("data-href", path);
    anchor.setAttribute("href", path);
    anchor.addEventListener("click", event => {
        event.preventDefault();
        event.stopPropagation();
        void dv.app.workspace.openLinkText(path, dv.current().file.path, event.metaKey || event.ctrlKey);
    });
};
const knownText = p => {
    const fm = p.file.frontmatter ?? {};
    if (!Object.hasOwn(fm, "knownTo")) return "Missing field";
    if (fm.knownTo === null || fm.knownTo === "") return "Blank field";
    const entries = values(fm.knownTo);
    return entries.length ? entries.map(String).join(", ") : "[] (none recorded)";
};
const campaignRows = new Map();
function peopleInCampaign(code) {
    if (campaignRows.has(code)) return campaignRows.get(code);
    const rows = people.map(person => {
        const fm = person.file.frontmatter ?? {};
        const sources = [...new Set(values(person.file.inlinks).map(l => l.path))].sort()
            .map(sourceFor).filter(s => s.code === code);
        const sessionCount = sources.filter(s => s.session).length;
        const known = values(fm.knownTo).some(value => typeof value === "string" && campaignCode(value) === code);
        const interactions = values(fm.campaignInfo).filter(info => campaignCode(info?.campaign) === code);
        const groups = [];
        if (known) groups.push("known");
        else if (sources.length || interactions.length) {
            groups.push("priority", sessionCount ? "sessions" : sources.length ? "otherLinks" : "interactions");
        } else groups.push("other");
        return {person, sources, interactions, groups, sessionCount};
    });
    campaignRows.set(code, rows);
    return rows;
}
function render() {
    const selected = campaigns.find(c => c.code === campaign.value);
    const prefix = selected.campaignRoot ? selected.campaignRoot + "/" : "";
    const rows = peopleInCampaign(selected.code);
    const count = key => rows.filter(r => r.groups.includes(key)).length;
    summary.textContent = `${selected.name} · ${count("priority")} with evidence, missing knownTo · ${count("known")} marked known · ${count("other")} with neither. Counts cover all folders.`;
    const query = search.value.trim().toLocaleLowerCase();
    const filtered = rows.filter(r => r.groups.includes(group.value) && (!folder.value || r.person.file.folder === folder.value)
        && [r.person.file.name, r.person.name, ...values(r.person.aliases)]
            .some(name => String(name ?? "").toLocaleLowerCase().includes(query)))
        .sort((a, b) => (group.value === "priority" ? b.sessionCount - a.sessionCount || b.sources.length - a.sources.length : 0)
            || a.person.file.name.localeCompare(b.person.file.name));
    const pageSize = Number(size.value);
    const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
    pageNumber = Math.min(pageNumber, pages - 1);
    previous.disabled = pageNumber === 0;
    next.disabled = pageNumber >= pages - 1;
    position.textContent = `${filtered.length} people · Page ${pageNumber + 1} of ${pages}`;
    output.replaceChildren();
    if (!filtered.length) {
        make("p", output, "No people match this selection.");
        return;
    }
    const table = make("table", output);
    table.className = "dataview table-view-table";
    const heading = make("tr", make("thead", table));
    for (const title of ["Person", "Folder", "knownTo", "Campaign sources", "campaignInfo"])
        make("th", heading, title);
    const body = make("tbody", table);
    for (const row of filtered.slice(pageNumber * pageSize, (pageNumber + 1) * pageSize)) {
        const tr = make("tr", body);
        link(make("td", tr), row.person.file.path, row.person.name || row.person.file.name);
        make("td", tr, row.person.file.folder);
        make("td", tr, knownText(row.person));
        const sourceCell = make("td", tr);
        if (row.sources.length) {
            const details = make("details", sourceCell);
            make("summary", details, `${row.sessionCount} session · ${row.sources.length - row.sessionCount} other`);
            for (const {path, session} of row.sources) {
                const line = make("div", details);
                const label = path.startsWith(prefix) ? path.slice(prefix.length) : path;
                link(line, path, (session ? "Session · " : "") + label.replace(/\.md$/, ""));
            }
        } else sourceCell.textContent = "No campaign source links";
        make("td", tr, row.interactions.length
            ? row.interactions.map(info => `${info.type || "Recorded interaction"}${info.date ? " — " + String(info.date) : " (undated)"}`).join("; ")
            : "—");
    }
}
for (const control of [campaign, group, folder, size]) control.addEventListener("change", () => { pageNumber = 0; render(); });
search.addEventListener("input", () => { pageNumber = 0; render(); });
previous.addEventListener("click", () => { pageNumber--; render(); });
next.addEventListener("click", () => { pageNumber++; render(); });
render();
```
