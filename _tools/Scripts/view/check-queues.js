const names = input.queue === "names";
if (!names && input.queue !== "reviewers") throw new Error("Unknown check queue.");
const app = dv.app;
const evidence = {};

const asList = value => value == null ? [] : Array.isArray(value) ? value : [value];
const options = labels => labels.map(label => ({value: label, label}));
const placeholder = value => typeof value === "string" && /^~[^~]+~$/.test(value.trim());
const nameCue = /\b(?:nam(?:e|es|ed|ing)|toponym|placeholder|provisional|tentative|call(?:ed)?|spell(?:ing)?|alternatives?)\b/i;
const reviewCue = /\b(?:check|review|clarify|correct|confirm|uncertain|verify|decid\w*|canon\w*|discrepan\w*|errors?|conflict\w*|reconsider\w*|resolve\w*|mismatch\w*)\b|\?/i;

function collect() {
    const rows = [];
    for (const file of app.vault.getMarkdownFiles()) {
        const fm = app.metadataCache.getFileCache(file)?.frontmatter ?? {};
        const tags = new Set(asList(fm.tags).flatMap(t => String(t).toLowerCase().split(/[#,\s]+/)));
        const checks = [];
        let assignment;
        if (names) {
            if (tags.has("status/check/name")) checks.push("Name check");
            if (placeholder(file.basename) || placeholder(fm.name)) checks.push("Tilde placeholder");
        } else {
            if (tags.has("status/check/mike")) checks.push("Mike");
            if (tags.has("status/check/tim")) checks.push("Tim");
            assignment = checks.join(" and ") || "Unassigned";
            if (tags.has("status/check/errors")) checks.push("Factual errors");
        }
        if (!checks.length) continue;
        const aliases = asList(fm.aliases).filter(a => typeof a === "string");
        const groups = [...checks];
        if (names && checks.includes("Tilde placeholder")) {
            groups.push(checks.includes("Name check") ? "Tagged placeholder" : "Untagged placeholder");
        }
        rows.push({file, path: file.path, folder: file.parent?.path ?? "",
            name: typeof fm.name === "string" && fm.name.trim() ? fm.name : file.basename,
            aliases, filename: file.basename, groups, checks, assignment,
            area: file.path.startsWith("Worldbuilding/") ? "Worldbuilding" : "Other vault notes"});
    }
    return rows;
}

function addEvidence(row) {
    if (evidence.privatePath(row.path)) {
        row.reminder = "Open the private note";
        row.context = "Private note";
        return;
    }
    return app.vault.cachedRead(row.file).then(markdown => {
        const {comments} = evidence.readEvidence(markdown);
        const reminders = comments.filter(text => (names ? nameCue : reviewCue).test(text));
        row.context = reminders.length ? "Has reminder" : "No matching reminder";
        row.details = reminders;
        row.sources = evidence.sourceLinks(reminders.join("\n"), row.path);
        if (!reminders.length) {
            row.reminder = "Open the note to check the reason";
            return;
        }
        const first = reminders[0].replace(/\s+/g, " ").trim();
        row.reminder = first.length > 180 ? first.slice(0, 179).trimEnd() + "…" : first;
    }).catch(() => {
        row.context = "Could not read";
        row.reminder = "Could not read this note";
    });
}

return dv.view("_tools/Scripts/view/review-evidence", evidence).then(() => {
    if (typeof evidence.readEvidence !== "function" || typeof evidence.sourceLinks !== "function")
        throw new Error("Could not load the review evidence helper.");
    const rows = collect();
    let remaining = Promise.resolve();
    for (let i = 0; i < rows.length; i += 8) {
        const batch = rows.slice(i, i + 8);
        remaining = remaining.then(() => Promise.all(batch.map(addEvidence)));
    }
    const filters = [{key: "groups", label: names ? "Name status" : "Check", multiple: true,
        options: options(names ? ["Name check", "Tilde placeholder", "Untagged placeholder", "Tagged placeholder"] : ["Mike", "Tim", "Factual errors"])}];
    if (names) filters.push({key: "area", label: "Vault area", options: options(["Worldbuilding", "Other vault notes"])});
    else filters.push({key: "assignment", label: "Assignment", options: options(["Mike", "Tim", "Mike and Tim", "Unassigned"])});
    filters.push({key: "context", label: "Review context"});
    const columns = [{key: "checks", label: names ? "Name status" : "Checks"}];
    if (names) columns.push({key: "filename", label: "Filename"}, {key: "aliases", label: "Aliases"});
    columns.push({key: "reminder", label: "Review reminder"}, {key: "sources", label: "Sources"});
    return remaining.then(() => dv.view("_tools/Scripts/view/review-queue", {
        id: input.queue, rows, columns, filters, detailsKey: "details", searchKeys: ["filename", "details"]
    }));
});
