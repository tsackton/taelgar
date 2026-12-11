const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const view = name => new Function("dv", "input", fs.readFileSync(path.join(__dirname, "view", name + ".js"), "utf8"));
const campaigns = view("campaign-registry");
const dmFilter = view("review-dm-filter");
const registryPath = "_tools/Config/campaign-registry.json";
const first = "Campaigns/_Index/First.md", second = "Campaigns/_Index/Second.md";
for (const sample of require("./tests/fixtures/campaign-registry.json")) {
    test("registry contract — " + sample.name, async () => {
        const {dv} = fixture(sample.raw), helper = {};
        const notes = new Map([["One.md", {name: "One", ...sample.one}], ["Two.md", {name: "Two", ...sample.two}]]);
        dv.app.vault.getAbstractFileByPath = path => notes.has(path) && {path};
        dv.app.metadataCache.getFileCache = file => ({frontmatter: notes.get(file.path)});
        await campaigns(dv, helper);
        if (sample.valid) assert.deepEqual([...helper.registry.byCode.keys()], ["one", "two"]);
        else assert.equal(helper.registry, null);
    });
}

function fixture(raw = JSON.stringify({one: first, two: second})) {
    const fields = new Map([
        [first, {name: "First game", campaignDirectory: "Campaigns/First", campaign: "two", dm: "Tim Sackton",
            partyPage: "People/First Party.md", campaignPage: "Campaigns/First/Intro.md"}],
        [second, {name: "Second game", campaignDirectory: "Campaigns/First/Inner", dm: "Mike Sackton",
            dmNotesPaths: ["_dm_notes/Second"]}],
        ["_dm_notes/Second/Prep.md", {campaign: "one"}],
    ]);
    const messages = [];
    const dv = {
        app: {vault: {adapter: {read: async p => { assert.equal(p, registryPath); return raw; }},
            getAbstractFileByPath: p => fields.has(p) && {path: p}},
            metadataCache: {getFileCache: file => ({frontmatter: fields.get(file.path)})}},
        paragraph: s => messages.push(s),
        view: (id, result) => {
            assert.equal(id, "_tools/Scripts/view/campaign-registry");
            return campaigns(dv, result);
        },
    };
    return {dv, messages};
}

test("registered indexes, declarations and nearest folders resolve independently of page names", async () => {
    const {dv} = fixture(), helper = {};
    await campaigns(dv, helper);
    const registry = helper.registry;
    assert.equal(registry.path, registryPath);
    assert.equal(registry.codeFor(" first GAME "), "one");
    assert.equal(registry.codeFor("TWO"), "two");
    const entry = registry.forSource(first, "two");
    assert.equal(entry, registry.byCode.get("one"));
    assert.equal(entry.campaignPage, "Campaigns/First/Intro.md");
    assert.equal(entry.partyPage, "People/First Party.md");
    assert.equal(registry.forSource("Campaigns/First/Inner/Session.md")?.code, "two");
    assert.equal(registry.forSource("Campaigns/First/Inner/Session.md", "one")?.code, "one");
    assert.equal(registry.forSource("Campaigns/First/NPC.md", "unknown")?.code, "one");
    assert.equal(registry.forSource("Campaigns/Firstborn/NPC.md"), undefined);
    assert.equal(registry.forSource(entry.partyPage), undefined);
});

test("the DM filter retains its private path override and distinguishes DM notes from campaign notes", async () => {
    const {dv} = fixture(), helper = {};
    await dmFilter(dv, helper);
    const rows = [first, "_dm_notes/Second/Prep.md", "Campaigns/First/Inner/Session.md", "People/NPC.md"];
    const filter = helper.forRows(rows, row => row);
    assert.equal(filter.includes(rows[0], "tim-campaign"), false);
    assert.equal(filter.includes(rows[0], "mike-campaign"), true);
    assert.equal(filter.includes(rows[1], "mike-dm"), false);
    assert.equal(filter.includes(rows[1], "tim-both"), true);
    assert.equal(filter.includes(rows[2], "mike-both"), false);
    assert.equal(filter.includes(rows[2], "mike-dm"), true);
    assert.equal(filter.includes(rows[3], "tim-both"), true);
});

test("invalid registry data leaves DM filtering optional", async () => {
    const {dv, messages} = fixture("not json"), helper = {};
    await dmFilter(dv, helper);
    assert.equal(helper.registry, null);
    assert.equal(helper.forRows, undefined);
    assert.match(messages[0], /Showing notes from all DMs/);
});
