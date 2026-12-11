const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");

const view = name => fs.readFileSync(path.join(__dirname, "../view", name + ".js"), "utf8");
const builder = view("work-queues"), helper = view("review-evidence");
const person = (name, tags, body, other = {}) => ({path: "People/" + name + ".md", tags, body, name, ...other});
const notes = [
    person("Market", ["status/gameupdate/dufr", "status/gameupdate/grli", "status/check/lint"], [
        "%% status/gameupdate/dufr — update after [[Riots]]. %%",
        "%%^povNotes:v1%%", "Temporal coverage: The market before the riots.", "%%^End%%",
        "%%^Lint%%", "%% status/gameupdate/grli generated suggestion %%", "### Open findings",
        "- [ ] **Warning — coverage.later_material_change:** [[Uprising]] supersedes that description.", "%%^End%%",
    ].join("\n"), {POV: 1749}),
    person("Outpost", ["status/gameupdate/other"], "%%SECRET\nSECRET TEST\n%%"),
    person("Camp", ["status/gameupdate"], "A former camp."),
    person("Feast", ["status/cleanup/text", "status/cleanup/map"], "%% Polish prose before publication. %%\n## Map\n{link to map of region}"),
    person("Festival", ["status/cleanup/image"], "%% Needs thought on illustrations. %%\n![[existing.png|300]]"),
    person("Archivist", ["status/cleanup/metadata", "status/check/metadata"], "%% Need to add campaign info. %%"),
    person("Sailor", ["status/cleanup/whereabouts"], "%% Could use whereabouts update. %%"),
    person("King", ["status/review"], "%% status/review — decide what to adopt from [[Riots|the event]]. %%", {dm_owner: "joint"}),
    person("Blank", ["status/review"], "%%^Campaign:none%%\n%% status/review secret plot %%\n%%^End%%"),
    person("Unreadable", ["status/review"], null),
    person("Private", ["status/review"], "secret", {path: "_dm_notes/Private.md"}),
    person("Inline", [], "A mention of #status/review."),
];
const registry = {"dufr": "Campaigns/Dunmar.md", "grli": "Campaigns/Library.md"};
const files = new Map(notes.map(n => [n.path, n]));
for (const [p, n] of Object.entries({"Campaigns/Dunmar.md":"Dunmari Frontier", "Campaigns/Library.md":"Great Library", "Events/Riots.md":"Riots", "Events/Uprising.md":"Uprising"})) files.set(p, {path:p,name:n,basename:n});
files.set("_tools/Config/campaign-registry.json", {path:"_tools/Config/campaign-registry.json", body: JSON.stringify(registry)});

const campaigns = new Function("dv", "input", fs.readFileSync(path.join(__dirname, "../view", "campaign-registry.js"), "utf8"));

async function run(queue) {
    let result;
    const dv = {
        app: {
            metadataCache: {
                getFileCache: f => ({frontmatter: f}),
                getFirstLinkpathDest: name => files.get("Events/" + name + ".md"),
            },
            vault: {
                getAbstractFileByPath: p => files.get(p),
                adapter: {read: async p => files.get(p).body},
                getMarkdownFiles: () => [...files.values()].filter(f => f.path.endsWith(".md")),
                cachedRead: async f => {
                    assert(!f.path.startsWith("_dm"));
                    if (f.body === null) throw Error("fixture read failed");
                    return f.body;
                },
            },
        },
        view: async (name, config) => {
            if (name.endsWith("/review-evidence")) return new Function("dv","input",helper)(dv, config);
            if (name.endsWith("/lint-report")) return new Function("dv","input",view("lint-report"))(dv, config);
            else if (name.endsWith("/campaign-registry")) return campaigns(dv, config);
            else if (name.endsWith("/review-queue")) result = config;
            else assert.fail(name);
        },
    };
    // The installed Dataview version wraps the contents in a detached async function
    // if this substring occurs anywhere in a custom view, including a comment.
    assert(!builder.includes("await"));
    await new Function("dv","input",builder)(dv, {queue});
    if (queue === "metadata") assert.deepEqual(result.filters.find(f=>f.key === "tasks").options.map(o=>o.value),
        ["Edit metadata","Fix whereabouts","Confirm entered value"]);
    return result.rows;
}

test("game tags keep campaign-specific reasons and legacy gaps", async () => {
    const rows = await run("gameupdate");
    assert.equal(rows.length,3);
    const market = rows.find(row => row.name === "Market");
    assert.deepEqual(market.campaigns, ["Dunmari Frontier (dufr)", "Great Library (grli)"]);
    assert.equal(market.context, "Some tasks lack a reminder");
    assert.match(market.reminder[1], /grli.*Confirm intended update/);
    assert.equal(market.pov,"1749");
    assert.match(market.coverage,/before the riots/);
    assert.equal(market.laterChange,"Open later-change finding");
    assert.deepEqual(market.sources,[
        {path:"Events/Riots.md",label:"Riots"},
        {path:"People/Market.md#Open findings",label:"Later-change finding"},
        {path:"Events/Uprising.md",label:"Lint · Uprising"},
    ]);
    assert.deepEqual(rows.find(r=>r.name === "Outpost").campaigns,["other (unregistered)"]);
    assert.deepEqual(rows.find(r=>r.name === "Camp").campaigns,["No campaign specified"]);
});

test("cleanup keeps concurrent tasks and describes existing assets", async () => {
    const rows = await run("cleanup");
    assert.equal(rows.length,2);
    const feast = rows.find(row=>row.name === "Feast");
    assert.deepEqual(feast.tasks, ["Text","Map"]);
    assert.deepEqual(feast.assets, ["Map placeholder"]);
    assert.deepEqual(rows.find(r=>r.name === "Festival").assets,["Image embed"]);
});

test("pending confirmation and outstanding edits have independent meanings", async () => {
    const rows = await run("metadata");
    assert.equal(rows.length,2);
    const a = rows.find(r=>r.name === "Archivist");
    assert.deepEqual(a.tasks,["Edit metadata","Confirm entered value"]);
    assert.equal(a.context,"Some tasks lack a reminder");
    assert.deepEqual(a.fields,["campaignInfo"]);
    assert.deepEqual(rows.find(r=>r.name === "Sailor").fields,["whereabouts"]);
});

test("editorial queue uses explicit YAML tags and safely handles missing evidence", async () => {
    const rows = await run("editorial");
    assert.equal(rows.length,4);
    assert.deepEqual(rows.find(r=>r.name === "King").sources,[{path:"Events/Riots.md",label:"the event"}]);
    assert.equal(rows.find(r=>r.name === "Blank").context,"Needs context");
    assert.equal(rows.find(r=>r.name === "Unreadable").context,"Could not read note");
    assert.equal(rows.find(r=>r.name === "Private").reminder,"Open the private note");
    assert.deepEqual(rows.find(r=>r.name === "Private").sources,[]);
    assert.doesNotMatch(JSON.stringify(rows),/secret plot/);
});
