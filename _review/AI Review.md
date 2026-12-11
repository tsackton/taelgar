# AI Review

Expand **Changes since review opened** to compare the saved note with its last version before the current AI-review tag was added. The comparison includes the opening edit and subsequent saved changes, including human and lint edits. Git history supplies the baseline on desktop.

To finish, open the note, make any corrections, and remove `status/check/ai` from its Properties. The row drops out when Dataview refreshes. Open lint findings have their own queue in [[Lint Review]].

```dataviewjs
const ui = {kind: "ai", refreshLabel: "Refresh changes", render};
await dv.view("_tools/Scripts/view/review-dashboard", ui);
const {fields, field, make, link, inline, byName, nameMatches, fmt, summary, output,
    card, countCards, badge, table, paginate, wire, load} = ui;
const {root, doc, values} = ui;
const noteTags = p => values(p.file.etags).map(t => String(t).replace(/^#/, ""));
const has = (p, tag) => noteTags(p).includes(tag);
const backlinks = p => new Set(values(p.file.inlinks).map(l => l.path)).size;
const topFolder = folder => folder.split("/", 1)[0];
const vaultArea = folder => {
    if (folder === "_DM_" || folder === "_dm_notes") return "dm";
    return folder === "Worldbuilding" ? "worldbuilding" : "regular";
};
if (typeof ui.saved.folder === "string") ui.saved.folder = topFolder(ui.saved.folder);

// Inline tags and child tags do not open an AI review.
const pages = dv.pages("#status/check/ai").array().filter(p => {
    const file = dv.app.vault.getAbstractFileByPath(p.file.path);
    return file && values(dv.app.metadataCache.getFileCache(file)?.frontmatter?.tags).includes("status/check/ai");
});
const article = text => text
    .replace(/^---\r?\n[\s\S]*?\r?\n---(?:\r?\n|$)/, "")
    .replace(/^%%\^(?:Metadata:[^%\n]+|povNotes:[^%\n]+|Lint|Campaign:none)%%[^\n]*\n[\s\S]*?^%%\^End%%[^\n]*/gmi, "")
    .replace(/%%\^Campaign:none%%[^\n]*?%%\^End%%/gi, "")
    .replace(/%%[\s\S]*?%%/g, "")
    .replace(/^>\s*\[!info\][^\n]*(?:\n>[^\n]*)*/gm, "")
    .replace(/^\s*(```|~~~)[^\n]*\n[\s\S]*?^\s*\1[^\n]*/gm, "")
    .replace(/`[^`\n]*`/g, "")
    .replace(/!\[\[[^\]]*\]\]/g, "")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, "")
    .replace(/^#+\s*/gm, "")
    .replace(/\n{3,}/g, "\n\n").trim();
const plain = text => text.replace(/\[\[([^\]]+)\]\]/g, (_, s) => s.split("|").pop())
    .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1").replace(/[*_~]/g, "");
const rows = (await load(pages, text => {
    const body = article(text);
    return {article: body, words: (plain(body).match(/[\p{L}\p{N}]+(?:[’'-][\p{L}\p{N}]+)*/gu) || []).length};
})).map(r => ({...r, folder: topFolder(r.p.file.folder),
    lint: has(r.p, "status/check/lint"), flags: noteTags(r.p).filter(t => t.startsWith("status/") && t !== "status/check/ai")}));
field("queue", "Review queue", [["all", "All AI review"], ["no-lint", "No open lint tag"], ["lint", "Also has open lint"], ["short", "Short articles (≤ 250 words)"], ["unreadable", "Could not read note"]], "all");
field("area", "Vault area", [["all", "All"], ["dm", "DM"], ["worldbuilding", "Worldbuilding"], ["regular", "Regular vault"]], "all");
const folders = [...new Set(rows.map(r => r.folder).filter(Boolean))].sort();
field("folder", "Top-level folder", [["", "All folders"], ...folders.map(folder => [folder, folder])]);
field("name", "Name or alias");
const flags = [...new Set(rows.flatMap(r => r.flags))].sort();
field("flag", "Other status", [["", "Any other status"], ["none", "No other status tags"], ...flags.map(t => [t, t.replace(/^status\//, "")])]);
field("sort", "Sort", [["shortest", "Shortest article"], ["backlinks", "Most backlinks"], ["name", "Name"], ["modified", "Recently modified"]], "shortest");
field("size", "Rows", [["10", "10"], ["25", "25"], ["50", "50"]], "10");
const includesGame = await ui.gameFilter(rows);
const areaMatches = folder => fields.area.value === "all" || fields.area.value === vaultArea(folder);
const queueMatch = (r, key) => key === "all" || (key === "lint" ? r.lint : key === "no-lint" ? !r.lint : key === "unreadable" ? r.unreadable : !r.unreadable && r.words <= 250);
for (const [key, label] of [["all", "Awaiting AI review"], ["no-lint", "No open lint tag"], ["lint", "Open lint too"], ["short", "Short articles"], ["unreadable", "Unreadable notes"]]) {
    card(key, label, () => fields.queue.value === key, () => { fields.queue.value = key; });
}
const helpers = typeof window.cJS === "function" ? await window.cJS() : {};
const changes = helpers.AIReviewChanges;
const history = helpers.AIReviewHistory;
const parseYaml = helpers.obsidian?.parseYaml;
const gitRoot = dv.app.vault.adapter.getBasePath?.();
const splitWords = (el, parts) => {
    for (const part of parts) {
        if (part.changed) make("strong", el, part.text, "background:var(--text-highlight-bg)");
        else el.appendChild(doc.createTextNode(part.text));
    }
};
const diffLine = (parent, sign, value, words) => {
    const color = sign === "+" ? "var(--text-success)" : "var(--text-error)";
    const line = make("div", parent, undefined, "white-space:pre-wrap;overflow-wrap:anywhere");
    make("span", line, sign + " ", "color:" + color + ";user-select:none");
    if (words) splitWords(line, words);
    else line.appendChild(doc.createTextNode(value || " "));
};
const drawHunks = (parent, hunks, sourceLines = false) => {
    for (const h of hunks) {
        const box = make("div", parent, undefined, "margin:.6em 0;padding-left:.65em;border-left:2px solid var(--background-modifier-border)");
        if (sourceLines) make("small", box, "Baseline line " + (h.i + 1) + " · working copy line " + (h.j + 1));
        if (h.heading) make("small", box, h.heading.replace(/^#+\s*/, ""));
        for (const scope of h.scopes || []) badge(box, scope);
        for (const edit of h.links || []) {
            const targets = side => side.map(l => l.label + " → " + l.target).join(" · ") || "Plain text";
            make("div", box, targets(edit.before) + " ⟶ " + targets(edit.after), "font-weight:600");
        }
        const paired = h.before.length === h.after.length ? h.before.map((line, i) => changes.words(line, h.after[i])) : [];
        h.before.forEach((line, i) => diffLine(box, "−", line, paired[i]?.[0]));
        h.after.forEach((line, i) => diffLine(box, "+", line, paired[i]?.[1]));
        if (h.context) make("small", box, h.context, "color:var(--text-muted)");
    }
};
const disclosure = (parent, title, draw, open = false) => {
    const details = make("details", parent);
    make("summary", details, title);
    let drawn = false;
    const populate = () => {
        if (details.open && !drawn) {
            drawn = true;
            draw(make("div", details, undefined, "margin:.4em 0 .6em .5em"));
        }
    };
    details.addEventListener("toggle", populate);
    details.open = open;
    populate();
};
const short = revision => revision === "working copy" ? revision : revision.slice(0, 9);
async function showChanges({r, panel}, head) {
    const path = r.p.file.path;
    const file = dv.app.vault.getAbstractFileByPath(path);
    const current = changes.safeSource(await dv.app.vault.read(file));
    const tagged = source => changes.tagged(source, parseYaml);
    if (!tagged(current)) {
        panel.textContent = "Review tag cleared";
        return;
    }
    const baseline = await history.baseline(gitRoot, head, path, tagged);
    panel.replaceChildren();
    if (baseline.kind === "new") {
        make("strong", panel, "New note · Full review");
        disclosure(panel, "Changes since review opened", el => {
            make("p", el, "Added in " + short(baseline.opened) + " · saved working copy");
            drawHunks(el, [{before: [], after: current.split("\n")}]);
        });
        return;
    }
    const old = changes.safeSource(baseline.source);
    let result;
    try { result = changes.compare(old, current, parseYaml); }
    catch (error) { result = {verdict: "Manual review", badges: [], groups: [], reason: error.message}; }
    make("strong", panel, result.verdict);
    for (const tag of result.badges) badge(panel, tag);
    disclosure(panel, "Changes since review opened", el => {
        make("p", el, "Baseline " + short(baseline.revision) + " → saved working copy · opened in " + short(baseline.opened)
            + (baseline.path === path ? "" : " · previously " + baseline.path));
        for (const group of result.groups) {
            disclosure(el, group.name, body => drawHunks(body, group.hunks),
                group.name === "Article" || (result.groups.length === 1 && group.name !== "Comments"));
        }
        if (result.reason) make("p", el, result.reason);
        disclosure(el, "Complete source diff", body => {
            const hunks = changes.textHunks(old, current);
            if (hunks.length) drawHunks(body, hunks, true);
            else make("p", body, "The saved sources are identical.");
        }, !!result.reason);
    });
}
let renderVersion = 0, pendingLoad;
async function loadChanges(jobs, version) {
    if (!root.contains(jobs[0].panel)) return;
    const unavailable = (panel, message) => { panel.textContent = "Baseline unavailable · " + message; };
    let head;
    try {
        if (!changes || !history || !parseYaml) throw new Error("CustomJS review helpers are unavailable.");
        if (!gitRoot || !window.require) throw new Error("Open the desktop vault to read Git history.");
        head = await history.head(gitRoot);
    } catch (error) {
        for (const {panel} of jobs) unavailable(panel, error.message.split("\n")[0]);
        return;
    }
    let index = 0;
    await Promise.all(Array.from({length: Math.min(3, jobs.length)}, async () => {
        while (version === renderVersion && index < jobs.length) {
            const job = jobs[index++];
            if (!root.contains(job.panel)) return;
            try { await showChanges(job, head); }
            catch (_) { unavailable(job.panel, "Open the note for whole-file review."); }
        }
    }));
}
function render() {
    const version = ++renderVersion, jobs = [];
    clearTimeout(pendingLoad);
    if (fields.folder.value && !areaMatches(fields.folder.value)) fields.folder.value = "";
    for (const opt of fields.folder.options) opt.hidden = opt.disabled = !!opt.value && !areaMatches(opt.value);
    const scoped = rows.filter(r => areaMatches(r.folder) && includesGame(r));
    countCards(key => scoped.filter(r => queueMatch(r, key)).length);
    const filtered = scoped.filter(r => queueMatch(r, fields.queue.value) && (!fields.folder.value || r.folder === fields.folder.value) && nameMatches(r.p, fields.name.value)
        && (!fields.flag.value || (fields.flag.value === "none" ? !r.flags.length : r.flags.includes(fields.flag.value))));
    const millis = v => typeof v?.toMillis === "function" ? v.toMillis() : Number(v) || 0;
    filtered.sort((a, b) => (fields.sort.value === "shortest" ? (a.words ?? Infinity) - (b.words ?? Infinity) :
        fields.sort.value === "backlinks" ? backlinks(b.p) - backlinks(a.p) :
        fields.sort.value === "modified" ? millis(b.p.file.mtime) - millis(a.p.file.mtime) : 0) || byName(a, b));
    summary.textContent = `${fmt(rows.length)} tagged notes · ${fmt(scoped.length)} after area and game filters. Cards count notes before other filters. Word counts are approximate visible article text; modified dates describe file edits, not when AI review began.`;
    const body = table(["Note", "Folder", "Changes since review opened", "Other review flags", "Backlinks"]);
    for (const r of paginate(filtered)) {
        const tr = make("tr", body);
        link(make("td", tr), r.p.file.path, r.p.name || r.p.file.name);
        make("td", tr, r.p.file.folder, "overflow-wrap:anywhere;max-width:180px");
        const cell = make("td", tr, undefined, "min-width:250px;max-width:650px;overflow-wrap:anywhere");
        if (r.unreadable) badge(cell, "Could not read note", "warning");
        else {
            const panel = make("div", cell, "Reading Git history…", "margin-bottom:.5em");
            jobs.push({r, panel});
            const details = make("details", cell, undefined, "margin-top:0.4em");
            make("summary", details, `Preview article (~${fmt(r.words)} words)`);
            const preview = make("div", details, undefined, "white-space:pre-wrap;max-height:28em;overflow-y:auto;margin-top:0.6em;line-height:1.6");
            inline(preview, r.article.slice(0, 6000) || "No article text after excluding comments and generated material.", r.p.file.path);
            if (r.article.length > 6000) make("p", details, "Preview shortened. Open the note to read the full article.");
            link(make("div", cell), r.p.file.path, "Open note for review →");
        }
        const status = make("td", tr);
        if (!r.flags.length) make("span", status, "—");
        for (const flag of r.flags) badge(status, flag.replace(/^status\//, ""));
        make("td", tr, backlinks(r.p));
    }
    if (!filtered.length) make("p", output, "No notes match these filters. Try another queue or reset the filters.");
    if (jobs.length) pendingLoad = setTimeout(() => loadChanges(jobs, version), 120);
}
wire({queue: "all", area: "all", sort: "shortest", size: "10"});
render();
```
