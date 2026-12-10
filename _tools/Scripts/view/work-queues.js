// Dataview's custom-view loader returns promises from synchronous view functions.
const queues = {
    cleanup: {tags: ["status/cleanup/image", "status/cleanup/map", "status/cleanup/text"],
        columns: [["tasks", "Work"], ["reminder", "Editorial reminder"], ["assets", "Article assets"], ["sources", "Sources"]],
        filters: [["tasks", "Work"], ["context", "Reminder"], ["assets", "Article assets"]]},
    metadata: {tags: ["status/cleanup/metadata", "status/cleanup/whereabouts", "status/check/metadata"],
        columns: [["tasks", "Work"], ["fields", "Fields mentioned"], ["reminder", "Editorial reminder"], ["sources", "Sources"]],
        filters: [["tasks", "Work"], ["fields", "Field"], ["context", "Reminder"]]},
    gameupdate: {tags: ["status/gameupdate"],
        columns: [["campaigns", "Campaign"], ["pov", "POV"], ["reminder", "Update reminder"], ["sources", "Sources"]],
        filters: [["campaigns", "Campaign"], ["context", "Reminder"], ["laterChange", "Lint finding"], ["pov", "POV"], ["campaignCount", "Campaign scope"]]},
    editorial: {tags: ["status/review"],
        columns: [["reminder", "Question or reminder"], ["owner", "DM owner"], ["sources", "Sources"]],
        filters: [["context", "Reminder"], ["owner", "DM owner"]]},
};
const queue = input.queue, config = queues[queue], evidence = {};
const label = {
    "status/cleanup/image": "Image", "status/cleanup/map": "Map", "status/cleanup/text": "Text",
    "status/cleanup/metadata": "Edit metadata", "status/cleanup/whereabouts": "Fix whereabouts",
    "status/check/metadata": "Confirm entered value", "status/review": "Editorial decision",
};
const fieldWords = [
    ["whereabouts", /whereabouts|away dates?/i], ["campaignInfo", /campaign\s*info|campaign interactions?/i],
    ["knownTo", /known\s*to/i], ["affiliations", /affiliations?/i], ["born", /\bborn\b|birth date/i],
    ["died", /\bdied\b|death date/i], ["created", /\bcreated\b|creation date/i], ["ancestry", /ancestr(y|ies)/i],
    ["POV", /\bPOV\b/i], ["dm_notes", /dm_notes/i], ["dm_owner", /dm_owner/i],
];
const proposal = /\b(?:needs?|want|should|could|update|add|revis\w*|rewrit\w*|rework|fix|convert|polish|clean\w*|check|verify|confirm|consider|organize|reconcile|collate|incorporate|review)\b/i;
const topic = {
    "status/cleanup/image": /\b(?:images?|illustrat\w*|portrait|holy symbol|artwork)\b/i,
    "status/cleanup/map": /\b(?:maps?|cartograph\w*)\b/i,
    "status/cleanup/text": /\b(?:text|prose|wording|publish\w*|rewrit\w*|rephras\w*|reformat\w*)\b/i,
    "status/cleanup/metadata": /metadata|whereabouts|campaign\s*info|known\s*to|affiliation|away dates?|\bborn\b|death date/i,
    "status/cleanup/whereabouts": /whereabouts|away dates?/i,
    "status/check/metadata": /metadata|whereabouts|campaign\s*info|known\s*to|affiliation|date|ancestry|\bPOV\b/i,
};

function normalizeTags(tags) {
    return [...new Set((Array.isArray(tags) ? tags : String(tags ?? "").split(/[,\s]+/))
        .filter(tag => typeof tag === "string").map(tag => tag.trim().replace(/^#/, "").toLowerCase()))];
}
function taskTag(tag) {
    return config.tags.includes(tag) || (queue === "gameupdate" && tag.startsWith("status/gameupdate/"));
}
function summary(text, limit = 280) {
    const plain = text.replace(/\[\[([^\]\n]+)\]\]/g, (_, s) => s.split("|").pop()).replace(/\s+/g, " ").trim();
    return plain.length > limit ? plain.slice(0, limit - 1).trimEnd() + "…" : plain;
}
function reminderFor(tag, comments, singleCampaign) {
    const direct = comments.find(c => normalizeTags(c.toLowerCase().match(/status\/[a-z0-9/_-]+/g) || []).includes(tag));
    if (direct) return direct;
    return comments.find(c => {
        // A reminder mentioning a different tag already has an assigned task.
        if (/\bstatus\//i.test(c)) return false;
        if (queue === "gameupdate") return singleCampaign && /\bgame[ -]?update\b|\bupdate\b.*\b(?:after|aftermath|game|session|campaign|post-)\b/i.test(c);
        if (queue === "editorial") return /\b(?:review|decide|decision)\b/i.test(c) && proposal.test(c);
        if (tag === "status/check/metadata" && !/\b(?:confirm|verify|check|review)\b/i.test(c)) return false;
        return topic[tag]?.test(c) && proposal.test(c);
    });
}
function campaignRegistry() {
    if (queue !== "gameupdate") return Promise.resolve(new Map());
    const file = dv.app.vault.getAbstractFileByPath("_tools/Config/campaign-registry.json");
    if (!file) return Promise.resolve(null);
    return dv.app.vault.cachedRead(file).then(text => {
        const registry = new Map();
        for (const [code, path] of Object.entries(JSON.parse(text))) {
            const index = dv.app.vault.getAbstractFileByPath(path);
            const name = index && dv.app.metadataCache.getFileCache(index)?.frontmatter?.name;
            registry.set(code, name || code);
        }
        return registry;
    }).catch(() => null);
}
function campaignName(tag, registry) {
    const code = tag.split("/").slice(2).join("/");
    if (!code) return "No campaign specified";
    if (registry === null) return code;
    return registry.has(code) ? registry.get(code) + " (" + code + ")" : code + " (unregistered)";
}
function makeRow(file, fm, tags, registry, markdown, wasRead) {
    const path = file.path, privateNote = evidence.privatePath(path);
    const row = {path, name: fm.name || file.basename, folder: file.parent?.path || "",
        aliases: Array.isArray(fm.aliases) ? fm.aliases : fm.aliases ? [String(fm.aliases)] : []};
    const {comments, povNotes, publicText, laterChange, laterChangeLinks} = evidence.readEvidence(markdown);
    const found = new Map();
    for (const tag of tags) {
        const text = reminderFor(tag, comments, tags.length === 1);
        if (text) found.set(tag, text);
    }
    row.tasks = tags.map(tag => label[tag] || campaignName(tag, registry));
    const lines = [...new Set(found.values())];
    row.reminder = lines.map(text => summary(text));
    row.context = !wasRead ? "Could not read note" : found.size === tags.length ? "Reminder found"
        : found.size ? "Some tasks lack a reminder" : "Needs context";
    if (queue === "gameupdate" && tags.length > 1) {
        row.reminder = tags.map((tag, n) => row.tasks[n] + " — " + (found.has(tag) ? summary(found.get(tag)) : "Confirm intended update"));
    } else if (!row.reminder.length) {
        row.reminder = wasRead ? "Open note to identify the task" : "Could not read note";
    }
    let sourceText = lines.join("\n");
    if (queue === "gameupdate") {
        row.campaigns = row.tasks;
        row.campaignCount = tags.length > 1 ? "Multiple campaigns" : "One campaign tag";
        row.pov = fm.POV == null ? "Unrecorded" : String(fm.POV);
        row.coverage = povNotes ? "Temporal coverage: " + summary(povNotes, 650) : "";
        sourceText += "\n" + povNotes;
    }
    if (queue === "cleanup") {
        row.assets = [];
        if (fm.image) row.assets.push("Image field");
        if (/!\[\[[^\]\n]+\.(?:png|jpg|jpeg|webp|avif|gif|svg)(?:\|[^\]\n]*)?\]\]|!\[[^\]]*\]\([^)]+\.(?:png|jpe?g|webp|avif|gif|svg)\)/i.test(publicText)) row.assets.push("Image embed");
        if (/\{[^{}\n]*(?:map link|link to map|insert map|map here)[^{}\n]*\}/i.test(publicText)) row.assets.push("Map placeholder");
    }
    if (queue === "metadata") {
        row.fields = fieldWords.filter(([, pattern]) => pattern.test(sourceText)).map(([name]) => name);
        if (tags.includes("status/cleanup/whereabouts") && !row.fields.includes("whereabouts")) row.fields.push("whereabouts");
    }
    if (queue === "editorial") row.owner = fm.dm_owner || "Unrecorded";
    row.sources = evidence.sourceLinks(sourceText, path);
    if (queue === "gameupdate") {
        const open = normalizeTags(fm.tags).includes("status/check/lint") && laterChange;
        row.laterChange = open ? "Open later-change finding" : "No open later-change finding";
        if (open) {
            row.sources.push({path: path + "#Open findings", label: "Later-change finding"});
            for (const link of evidence.sourceLinks(laterChangeLinks, path)) {
                if (!row.sources.some(source => source.path === link.path)) row.sources.push({path: link.path, label: "Lint · " + link.label});
            }
        }
    }
    if (privateNote) {
        row.context = "Private note";
        row.reminder = "Open the private note";
        if (queue === "gameupdate") row.laterChange = "Open the private note";
    }
    return row;
}

function build(registry) {
    if (queue === "gameupdate" && registry === null) dv.paragraph("Campaign registry unavailable. Showing campaign codes from the tags.");
    const candidates = [];
    for (const file of dv.app.vault.getMarkdownFiles()) {
        const fm = dv.app.metadataCache.getFileCache(file)?.frontmatter || {};
        const tags = normalizeTags(fm.tags).filter(taskTag);
        if (tags.length) candidates.push({file, fm, tags});
    }
    const rows = new Array(candidates.length);
    let cursor = 0;
    const readNext = () => {
        if (cursor >= candidates.length) return Promise.resolve();
        const i = cursor++;
        const {file, fm, tags} = candidates[i];
        if (evidence.privatePath(file.path)) {
            rows[i] = makeRow(file, fm, tags, registry, "", false);
            return Promise.resolve().then(readNext);
        }
        return dv.app.vault.cachedRead(file).then(
            text => { rows[i] = makeRow(file, fm, tags, registry, text, true); },
            () => { rows[i] = makeRow(file, fm, tags, registry, "", false); }
        ).then(readNext);
    };
    return Promise.all(Array.from({length: Math.min(6, candidates.length)}, readNext)).then(() =>
        dv.view("_tools/Scripts/view/review-queue", {
            id: queue, rows, excludeGames: queue === "cleanup", columns: config.columns.map(([key, label]) => ({key, label})),
            filters: config.filters.map(([key, title]) => ({key, label: title, options: key === "tasks"
                ? config.tags.map(tag => ({value: label[tag], label: label[tag]})) : undefined})),
            detailsKey: queue === "gameupdate" ? "coverage" : undefined,
            searchKeys: ["reminder", "tasks", "fields", "coverage", "campaigns"],
            emptyText: "No notes match this queue.",
        })
    );
}

if (!config) throw new Error("Unknown work queue: " + queue);
return dv.view("_tools/Scripts/view/review-evidence", evidence).then(campaignRegistry).then(build);
