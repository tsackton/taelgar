// Read-only tables for People/PCs/PC Index.md. Roles belong to party affiliations,
// not to species, folder names, knownTo, or dm_owner.
const options = input ?? {};
const text = value => typeof value === "string" ? value.trim() : "";
const dmOwners = new Set(["tim", "mike", "schwartz", "kong", "eric", "isaac"]);
const validOwners = new Set(["player", ...dmOwners, "joint", "none"]);
const pageName = page => text(page.file.frontmatter?.name) || page.file.name;
const pageRef = page => ({path: page.file.path, name: pageName(page)});
const link = ref => typeof ref === "string" ? ref : dv.fileLink(ref.path, false, ref.name);
const markdown = ref => typeof ref === "string" ? ref : link(ref).markdown();
const controlGroup = owner => owner === "player" ? "player" : dmOwners.has(owner) ? "dm" : "other";
const control = owner => owner === "player" ? "Player" : dmOwners.has(owner) ? `DM: ${owner}`
    : owner === "joint" ? "Shared" : owner === "none" ? "Unassigned" : "⚠ Check ownership";

function buildRows(registry) {
    const pages = dv.pages('"People/PCs" and #person').array();
    const byName = new Map();
    for (const party of dv.pages('"People/PCs" and #group').where(p => p.typeOf === "adventuring party").array()) {
        for (const key of new Set([party.file.name, pageName(party), party.file.path, party.file.path.replace(/\.md$/i, "")])) {
            if (!byName.has(key)) byName.set(key, []);
            byName.get(key).push(party);
        }
    }
    const campaigns = registry?.entries || [];
    const collection = c => c.partyPage?.split("/").slice(0, -1).join("/");
    function campaignLink(page, party, ambiguousParty, issues) {
        let matches = [];
        if (party) matches = campaigns.filter(c => c.partyPage === party.file.path);
        else if (!ambiguousParty) {
            // The collection supplies navigation only. Never infer a party or role from it.
            matches = campaigns.filter(c => {
                const root = collection(c);
                return root?.startsWith("People/PCs/") && (page.file.folder === root || page.file.folder.startsWith(root + "/"));
            }).sort((a, b) => collection(b).length - collection(a).length);
            matches = matches.filter(c => collection(c) === collection(matches[0]));
        }
        if (matches.length === 1) {
            const {name, campaignPage} = matches[0];
            if (campaignPage && dv.app.vault.getAbstractFileByPath(campaignPage)?.extension === "md") {
                return {path: campaignPage, name};
            }
            issues.push(campaignPage ? "Registered campaign page is missing" : "No campaign landing page recorded");
            return name + " (no campaign page)";
        }
        issues.push(!registry ? "Campaign registry unavailable" : matches.length ? "Multiple campaigns match" : "Campaign link needs mapping");
        return "—";
    }

    const rows = [];
    for (const page of pages) {
        const fm = page.file.frontmatter, raw = fm.affiliations ?? [];
        const parties = [];
        for (const value of Array.isArray(raw) ? raw : [raw]) {
            const affiliation = typeof value === "string" ? {org: value} : value;
            const org = affiliation?.org;
            const key = typeof org === "string" ? org.replace(/^\[\[|\]\]$/g, "").split("|")[0] : org?.path;
            if (!key) continue;
            const candidates = byName.get(key);
            if (candidates?.length > 1) {
                parties.push({issue: "Ambiguous adventuring-party affiliation: " + key});
                continue;
            }
            const party = candidates?.[0] ?? dv.page(key);
            if (party?.typeOf === "adventuring party") parties.push({party, affiliation});
        }
        if (!parties.length) parties.push({});
        for (const {party, affiliation, issue} of parties) {
            const issues = [];
            const title = text(affiliation?.title).toLowerCase();
            let role = "Review";
            if (!party) issues.push(issue || "Missing adventuring-party affiliation; role unclassified");
            else if (title === "companion") role = "Companion";
            else if (title === "guest") role = "Guest";
            else if (!title || title === "member" || title === "regular") role = "Regular";
            else issues.push(`Clarify affiliation title “${affiliation.title}” as Regular, Guest, or Companion`);
            rows.push({character: pageRef(page), player: text(fm.player), owner: fm.dm_owner, role, issues,
                party: party ? pageRef(party) : issue ? "⚠ Ambiguous" : "⚠ Missing",
                campaign: campaignLink(page, party, issue, issues),
                about: [text(fm.speciesAlias) || text(fm.species), text(fm.ancestry)].filter(Boolean).join(" · ") || "—"});
        }
    }
    return rows;
}

// Each authored heading runs a separate view. Share only plain row data between those sections.
function sharedRows() {
    const cacheKey = Symbol.for("taelgar.pcIndex.rows.v1");
    const index = dv.index, revision = index.revision, cached = index[cacheKey];
    const fileStamp = path => path && dv.app.vault.getAbstractFileByPath(path)?.stat?.mtime;
    const stamp = fileStamp(cached?.path);
    if (cached && cached.revision === revision && cached.stamp === stamp) return cached.rows;

    const helper = {}, batch = {revision, path: cached?.path, stamp};
    batch.rows = dv.view("_tools/Scripts/view/campaign-registry", helper).then(() => {
        if (helper.registry && !batch.path) {
            batch.path = helper.registry.path;
            batch.stamp = fileStamp(batch.path);
        }
        if (!helper.registry && index[cacheKey] === batch) delete index[cacheKey];
        return buildRows(helper.registry);
    });
    index[cacheKey] = batch;
    batch.rows.catch(() => { if (index[cacheKey] === batch) delete index[cacheKey]; });
    return batch.rows;
}
const roleOrder = { Regular: 0, Guest: 1, Companion: 2, Review: 3 };
const sortRows = values => [...values].sort((a, b) => roleOrder[a.role] - roleOrder[b.role]
    || Number(b.owner === "player") - Number(a.owner === "player")
    || a.character.name.localeCompare(b.character.name));
const category = row => row.role === "Companion" ? "companions" : row.role === "Review" ? "unclassified" : "pcs";
const categories = [["pcs", "PCs"], ["companions", "Companions"], ["unclassified", "Role to classify"]];
function renderCharacters(values) {
    const showRole = values.some(row => category(row) === "pcs");
    dv.table(["Character", ...(showRole ? ["Role"] : []), "Party / campaign", "About", "Control"], sortRows(values).map(row => [
        link(row.character), ...(showRole ? [row.role] : []),
        `${markdown(row.party)}<br>${markdown(row.campaign)}`, row.about, control(row.owner)
    ]));
}
function renderPlayer(values) {
    if (!values.length) return dv.paragraph("No characters in this section.");
    for (const [key, label] of categories) {
        const group = values.filter(row => category(row) === key);
        if (!group.length) continue;
        dv.header(3, label);
        renderCharacters(group);
    }
}
function renderIssues(values) {
    dv.table(["Character", "Player", "Party", "Review"], sortRows(values).map(row => [
        link(row.character), row.player || "—", link(row.party), row.issues.join("; ")
    ]));
}

function render(rows) {
    if (options.mode === "newPlayers") {
        return dv.io.load(dv.currentFilePath).then(source => {
            const headings = new Set([...source.matchAll(/^## (.+)$/gm)].map(match => match[1]));
            const newPlayers = [...new Set(rows.map(row => row.player).filter(player => player && !headings.has(player)))].sort();
            for (const player of newPlayers) {
                dv.header(2, player);
                renderPlayer(rows.filter(row => row.player === player));
            }
        });
    } else if (options.mode === "roles") {
        const review = rows.filter(row => category(row) === "unclassified");
        if (!review.length) dv.paragraph("All characters have a recorded role.");
        else renderIssues(review.map(row => ({ ...row, issues: [...row.issues,
            ...(!row.player ? ["No player recorded; confirm whether this is a PC or companion"] : []),
            ...(!validOwners.has(row.owner) ? ["Missing or unrecognized ownership"] : [])
        ] })));
    } else if (options.mode === "review") {
        const selected = rows.filter(row => category(row) === options.category);
        const issues = selected.filter(row => row.issues.length);
        const missingPlayers = selected.filter(row => !row.player);
        const owners = [...new Map(selected.filter(row => !validOwners.has(row.owner)).map(row => [row.character.path, row])).values()];
        if (!issues.length && !owners.length && (!missingPlayers.length || options.category === "companions")) {
            dv.paragraph("No metadata issues to review.");
        }
        if (issues.length) {
            dv.header(3, "Party and campaign links");
            renderIssues(issues);
        }
        if (missingPlayers.length) {
            dv.header(3, options.category === "companions" ? "No player recorded — for reference" : "Player names to fill in");
            for (const [key, label] of [["player", "Player-controlled"], ["dm", "DM-controlled"], ["other", "Shared or unassigned"]]) {
                const group = missingPlayers.filter(row => controlGroup(row.owner) === key);
                if (!group.length) continue;
                dv.header(4, label);
                renderCharacters(group);
            }
        }
        if (owners.length) {
            dv.header(3, "Ownership to review");
            dv.table(["Character", "Player", "Recorded owner"], owners.map(row => [
                link(row.character), row.player || "—", text(row.owner) || "⚠ Missing"
            ]));
        }
    } else {
        renderPlayer(rows.filter(row => row.player === options.player));
    }
}

return sharedRows().then(render);
