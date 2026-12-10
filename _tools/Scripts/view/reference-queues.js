// Dataview custom view. Read raw frontmatter so missing fields and explicit "none" remain distinct.
const referenceRoots = new Set([
    "Background", "Cosmology", "Creatures", "Events", "Gazetteer", "Gods and Religions",
    "Groups", "History", "People", "Things",
]);
const values = value => value == null ? [] : Array.isArray(value) ? value :
    typeof value.array === "function" ? value.array() : [value];
const options = names => names.map(label => ({value: label, label}));
const tagsOf = value => [...new Set(values(value).filter(t => typeof t === "string")
    .flatMap(t => t.toLowerCase().split(/[\s,#]+/)).filter(Boolean))];
const files = dv.app.vault.getMarkdownFiles();
const metadata = file => dv.app.metadataCache.getFileCache(file)?.frontmatter ?? {};
const note = (file, fm) => ({
    path: file.path, name: typeof fm.name === "string" && fm.name.trim() ? fm.name : file.basename,
    folder: file.parent?.path ?? "", aliases: values(fm.aliases).filter(v => typeof v === "string"),
});
const areaOf = file => {
    const folders = file.path.split("/").slice(0, -1);
    if (folders.some(s => s.startsWith("_") || s.startsWith("."))) return "Other indexed notes";
    if (folders.includes("Worldbuilding")) return "Worldbuilding";
    if (referenceRoots.has(folders[0])) return "Reference";
    if (folders[0] === "Campaigns" || folders[0] === "Primary Sources") return folders[0];
    return "Other indexed notes";
};

function referenceQueue() {
    const spec = dv.page("_vault/Taelgar Note Linter");
    const current = String(spec?.linterVersion ?? "");
    if (!/^\d+\.\d+$/.test(current)) {
        dv.paragraph("Cannot read the current linter version from Taelgar Note Linter.");
        return;
    }
    const final = "Current lint, no status tags";
    const outstanding = "Current lint, other status tags";
    const older = "Earlier lint, no status tags";
    const unlinted = "No recorded lint, no status tags";
    const inspect = "Inspect lint metadata";
    const rows = [];
    for (const file of files) {
        const fm = metadata(file);
        const area = areaOf(file);
        // Other areas qualify only for the older dashboard's current-version, open-status list.
        if (area !== "Reference" && String(fm.lintVersion ?? "") !== current) continue;
        const status = tagsOf(fm.tags).filter(tag => tag.startsWith("status/"));
        if (status.includes("status/check/lint")) continue;
        const hasPair = Object.hasOwn(fm, "lintedAt") || Object.hasOwn(fm, "lintVersion");
        const timestamp = fm.lintedAt;
        const validPair = typeof fm.lintVersion === "string" && /^\d+\.\d+$/.test(fm.lintVersion)
            && typeof timestamp === "string" && /T.*(?:Z|[+-]\d\d:?\d\d)$/i.test(timestamp)
            && dv.luxon.DateTime.fromISO(timestamp, {setZone: true}).isValid;
        let queue;
        if (status.length) {
            if (String(fm.lintVersion ?? "") !== current) continue;
            queue = validPair ? outstanding : inspect;
        } else {
            if (area !== "Reference") continue;
            if (!hasPair) queue = unlinted;
            else if (!validPair) queue = inspect;
            else if (fm.lintVersion === current) queue = final;
            else queue = fm.lintVersion.localeCompare(current, "en", {numeric: true}) < 0 ? older : inspect;
        }
        rows.push({...note(file, fm), area, queue, status, version: String(fm.lintVersion ?? ""),
            linted: typeof timestamp === "string" ? timestamp : "",
            type: tagsOf(fm.tags).filter(t => !t.startsWith("status/") && t !== "ai" && !t.startsWith("ai/")),
            pov: String(fm.POV ?? "")});
    }
    return dv.view("_tools/Scripts/view/review-queue", {
        id: "reference-notes", rows,
        columns: [{key: "version", label: "Lint version"}, {key: "linted", label: "Last lint"},
            {key: "pov", label: "POV"}, {key: "status", label: "Status tags"}],
        filters: [{key: "queue", label: "Review group", options: options([final, outstanding, older, unlinted, inspect]), defaultValue: final},
            {key: "area", label: "Vault area"}, {key: "type", label: "Descriptive tag"},
            {key: "pov", label: "POV"}, {key: "status", label: "Status tag"}],
    });
}

function dmQueue() {
    const policy = dv.page("_vault/Note Status");
    const owners = values(policy?.linterDmOwners);
    const attestations = values(policy?.linterDmNotes);
    if (!owners.length || !attestations.length) {
        dv.paragraph("Cannot read the accepted DM owner and attestation values from Note Status.");
        return;
    }
    const field = (fm, key, accepted) => {
        if (!Object.hasOwn(fm, key)) return {show: "Not recorded", state: "absent"};
        const raw = fm[key];
        if (raw == null || (typeof raw === "string" && !raw.trim())) return {show: "Blank", state: "blank"};
        if (typeof raw === "string" && accepted.includes(raw)) return {show: raw, state: "valid"};
        return {show: JSON.stringify(raw), state: "invalid"};
    };
    const rows = [];
    for (const file of files) {
        const area = areaOf(file);
        if (area === "Other indexed notes") continue;
        const fm = metadata(file);
        if (!Object.hasOwn(fm, "dm_owner") && !Object.hasOwn(fm, "dm_notes")) continue;
        const owner = field(fm, "dm_owner", owners);
        const notes = field(fm, "dm_notes", attestations);
        const issues = [];
        if (owner.state === "blank") issues.push("Blank owner");
        if (notes.state === "blank") issues.push("Blank attestation");
        if (owner.state === "invalid") issues.push("Unrecognized owner");
        if (notes.state === "invalid") issues.push("Unrecognized attestation");
        const group = [owner.state === "absent" ? "Attestation only" : notes.state === "absent" ? "Owner only" : "Both fields present"];
        if (issues.length) group.push("Fields to review", ...issues);
        rows.push({...note(file, fm), area, group, issues, owner: owner.show, attestation: notes.show});
    }
    return dv.view("_tools/Scripts/view/review-queue", {
        id: "dm-metadata", rows, excludeGames: true,
        columns: [{key: "owner", label: "DM owner"}, {key: "attestation", label: "DM notes"}, {key: "issues", label: "To review"}],
        filters: [{key: "area", label: "Vault area", options: options(["Reference", "Campaigns", "Primary Sources", "Worldbuilding"]), defaultValue: "Reference"},
            {key: "group", label: "Field state", options: options(["Fields to review", "Blank owner", "Blank attestation",
                "Unrecognized owner", "Unrecognized attestation", "Owner only", "Attestation only", "Both fields present"])},
            {key: "owner", label: "DM owner"}, {key: "attestation", label: "DM notes"}],
    });
}

if (input === "reference") return referenceQueue();
if (input === "dm") return dmQueue();
dv.paragraph("Unknown reference review queue.");
