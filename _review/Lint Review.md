# Lint Review

Choose a queue, narrow it to a folder or topic, and review ten notes at a time. **Names only** selects notes whose parsed findings all concern naming, language, or pronunciation. Expand a row to read every open finding and its proposals; source links open the cited notes.

This page reads the existing reports; it does not run the linter, validate proposals, or change notes. Category assignments use rule IDs and are browsing aids. Current-version reports are selected by default using [[Taelgar Note Linter]]. Cards count notes, and categories may overlap. Reports that cannot be parsed remain accessible under **Inspect report**.

Open [[Name Review]] for unsettled names and placeholders, or [[AI Review]] for AI-edited content. Filters and position persist in this window's session. Dataview refreshes the queue after note edits.

```dataviewjs
const ui = {kind: "lint", render};
await dv.view("_tools/Scripts/view/review-dashboard", ui);
const {fields, field, make, link, inline, byName, nameMatches, fmt, summary, output,
    card, countCards, badge, table, paginate, wire, load} = ui;
const reports = {};
await dv.view("_tools/Scripts/view/lint-report", reports);
const {has, collectPages, parse} = reports;
const backlinks = p => p.backlinkCount;
const within = (p, folder) => !folder || p.file.folder === folder || p.file.folder.startsWith(folder + "/");
const folderOptions = pages => {
    const paths = new Set();
    for (const p of pages) {
        const bits = p.file.folder.split("/").filter(Boolean);
        bits.forEach((_, i) => paths.add(bits.slice(0, i + 1).join("/")));
    }
    return [["", "All folders"], ...[...paths].sort().map(p => [p, p])];
};
const spec = dv.page("_vault/Taelgar Note Linter");
const currentVersion = String(spec?.linterVersion ?? "");
if (!currentVersion) {
    summary.textContent = "Cannot read linterVersion from Taelgar Note Linter. Open the specification and refresh this view.";
    return;
}
const pages = collectPages();
const rows = (await load(pages, parse)).map(r => ({...r, findings: r.findings || [],
    problem: r.unreadable ? "Could not read note" : r.problem,
    current: String(r.p.lintVersion ?? "") === currentVersion}));
field("version", "Report version", [["current", `Current (${currentVersion})`], ["older", "Other / missing version"], ["all", "All versions"]], "current");
field("queue", "Review queue", [["all", "All findings"], ["errors", "Errors"], ["names", "Names and pronunciation"], ["coverage", "Missing established information"], ["conflicts", "Conflicts and chronology"], ["other", "Editorial and other"], ["problems", "Report needs inspection"]], "all");
field("only", "Other findings", [["any", "Include mixed notes"], ["only", "Only this category / severity"]], "any");
field("severity", "Severity", [["", "Any severity"], ["error", "Error"], ["warning", "Warning"], ["suggestion", "Suggestion"]]);
field("folder", "Folder + subfolders", folderOptions(pages));
field("name", "Name or alias");
field("text", "Finding text or rule");
field("sort", "Sort", [["severity", "Severity, then fewest findings"], ["fewest", "Fewest findings"], ["backlinks", "Most backlinks"], ["name", "Name"]], "severity");
field("size", "Rows", [["10", "10"], ["25", "25"], ["50", "50"]], "10");
const includesGame = await ui.gameFilter(rows);
const queueMatch = (r, key) => key === "all" ? true : key === "problems" ? !!r.problem :
    key === "errors" ? r.findings.some(f => f.severity === "error") : r.findings.some(f => f.category === key);
for (const [key, label] of [["all", "All notes"], ["errors", "With errors"], ["names", "Names only"], ["coverage", "Missing information"], ["conflicts", "Conflicts / chronology"], ["other", "Editorial / other"], ["problems", "Inspect report"]]) {
    card(key, label,
        () => fields.queue.value === key && (key !== "names" || fields.only.value === "only"),
        () => { fields.queue.value = key; fields.only.value = key === "names" ? "only" : "any"; fields.severity.value = ""; });
}
const rank = r => Math.max(0, ...r.findings.map(f => ({error: 3, warning: 2, suggestion: 1}[f.severity] || 0)));
function render() {
    const scoped = rows.filter(r => includesGame(r)
        && (fields.version.value === "all" || (fields.version.value === "current" ? r.current : !r.current)));
    countCards(key => key === "names"
        ? scoped.filter(r => !r.problem && r.findings.length && r.findings.every(f => f.category === "names")).length
        : scoped.filter(r => queueMatch(r, key)).length);
    const key = fields.queue.value;
    const query = fields.text.value.trim().toLocaleLowerCase();
    const selectedFinding = f => (!fields.severity.value || f.severity === fields.severity.value)
        && (key === "errors" ? f.severity === "error" : ["all", "problems"].includes(key) || f.category === key)
        && (!query || (f.rule + " " + f.text).toLocaleLowerCase().includes(query));
    const filtered = scoped.filter(r => within(r.p, fields.folder.value) && nameMatches(r.p, fields.name.value)
        && queueMatch(r, key)
        && ((!fields.severity.value && !query && ["all", "problems"].includes(key)) || r.findings.some(selectedFinding))
        && (fields.only.value !== "only" || (!r.problem && r.findings.length > 0 && r.findings.every(f =>
            (!fields.severity.value || f.severity === fields.severity.value) &&
            (key === "errors" ? f.severity === "error" : ["all", "problems"].includes(key) || f.category === key)))));
    filtered.sort((a, b) => (fields.sort.value === "severity" ? rank(b) - rank(a) || a.findings.length - b.findings.length :
        fields.sort.value === "fewest" ? a.findings.length - b.findings.length :
        fields.sort.value === "backlinks" ? backlinks(b.p) - backlinks(a.p) : 0) || byName(a, b));
    summary.textContent = `${fmt(rows.length)} tagged notes · ${fmt(scoped.length)} after version and game filters. Cards count notes before folder, search, and severity filters; categories can overlap. Every expanded row shows all its findings.`;
    const body = table(["Note", "Folder", "Findings", "Decision preview"]);
    for (const r of paginate(filtered)) {
        const tr = make("tr", body);
        const note = make("td", tr);
        link(note, r.p.file.path, r.p.name || r.p.file.name);
        make("div", note, `${backlinks(r.p)} backlinks · lint ${r.p.lintVersion ?? "missing"}`, "color:var(--text-muted);margin-top:0.35em");
        if (has(r.p, "status/check/ai")) badge(note, "AI review too");
        make("td", tr, r.p.file.folder, "overflow-wrap:anywhere;max-width:200px");
        const counts = make("td", tr);
        for (const sev of ["error", "warning", "suggestion"]) {
            const n = r.findings.filter(f => f.severity === sev).length;
            if (n) badge(counts, `${n} ${sev}${n === 1 ? "" : "s"}`, sev);
        }
        if (r.problem) badge(counts, r.problem, "warning");
        const cell = make("td", tr, undefined, "min-width:260px;max-width:650px;overflow-wrap:anywhere");
        if (!r.findings.length) { make("p", cell, r.problem); continue; }
        const first = r.findings.find(selectedFinding) || r.findings[0];
        const text = first.text.replace(/\s+/g, " ");
        inline(make("div", cell), text.length > 220 ? text.slice(0, 220) + "…" : text, r.p.file.path);
        const details = make("details", cell, undefined, "margin-top:0.5em");
        make("summary", details, `Read all ${r.findings.length} finding${r.findings.length === 1 ? "" : "s"}`);
        for (const f of r.findings) {
            const finding = make("div", details, undefined, "padding:0.7em 0;border-bottom:1px solid var(--background-modifier-border)");
            badge(finding, f.severity, f.severity);
            make("code", finding, f.rule);
            inline(make("div", finding, undefined, "white-space:pre-wrap;margin-top:0.4em"), f.text, r.p.file.path);
        }
    }
    if (!filtered.length) make("p", output, "No notes match these filters. Try another queue or reset the filters.");
}
wire({version: "current", queue: "all", only: "any", severity: "", sort: "severity", size: "10"});
render();
```
