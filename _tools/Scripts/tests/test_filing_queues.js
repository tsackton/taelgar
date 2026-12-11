const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const source = fs.readFileSync(path.join(__dirname, "../view", "filing-queues.js"), "utf8");
const render = new Function("dv", "input", source);
const campaigns = new Function("dv", "input", fs.readFileSync(path.join(__dirname, "../view", "campaign-registry.js"), "utf8"));

function fixture() {
    const a = "Worldbuilding/Staging/A.md", b = "Worldbuilding/Staging/Great Library/B.md";
    const c = "Worldbuilding/Staging/C.md", d = "Worldbuilding/Staging/D.md";
    const records = new Map([
        [a, {}], [b, {name: "Bert", tags: ["status/stub"]}], [c, {}], [d, {}],
        ["_tools/Templates/Example.md", {tags: ["status/wip"]}],
        ["People/Work.md", {tags: "person, status/wip"}], ["People/Child.md", {tags: ["status/stub/child"]}],
        ["Campaigns/_Index/One.md", {name: "Outer", campaignDirectory: "Campaigns/Outer"}],
        ["Campaigns/_Index/Two.md", {name: "Inner", campaignDirectory: "Campaigns/Outer/Inner"}],
        ["Campaigns/Outer/Inner/Session.md", {}], ["Campaigns/Outer/Override.md", {campaign: "second"}],
        ["Campaigns/Outer/Other.md", {}], ["Campaigns/Outer/Wrong.md", {campaign: "bogus"}],
        ["Campaigns/Unregistered/Other.md", {}], ["_dm_notes/Private.md", {}], ["People/Source.md", {}]
    ]);
    const files = new Map([...records.keys()].map(p => [p, {path: p, basename: p.split("/").pop().slice(0, -3),
        parent: {path: p.split("/").slice(0, -1).join("/")}}]));
    const links = {
        ["Campaigns/Outer/Inner/Session.md"]: {[b]: 5},
        ["Campaigns/Outer/Override.md"]: {[b]: 1},
        ["Campaigns/Outer/Other.md"]: {[b]: 1},
        ["_dm_notes/Private.md"]: {[c]: 1},
        ["People/Source.md"]: {[b]: 2},
        ["Campaigns/Outer/Wrong.md"]: {[d]: 1},
        ["Campaigns/Unregistered/Other.md"]: {[d]: 1},
        [a]: {[a]: 1}
    };
    const result = {};
    const dv = {app: {
        vault: {getMarkdownFiles: () => [...files.values()], getAbstractFileByPath: p => files.get(p),
            adapter: {read: async () => JSON.stringify({first: "Campaigns/_Index/One.md", second: "Campaigns/_Index/Two.md"})}},
        metadataCache: {resolvedLinks: links, getFileCache: file => ({frontmatter: records.get(file.path)})}},
        view: async (name, data) => {
            if (name.endsWith("/campaign-registry")) return campaigns(dv, data);
            if (name.endsWith("/review-queue")) result.queue = data;
        },
        paragraph: msg => {result.message = msg;},
        fileLink: (p, embed, title) => ({path: p, label: title}), table: (_, rows) => {result.table = rows;},
        list: rows => {result.list = rows;}};
    return {dv, result, a, b, c, d};
}

test("staging shows unique source notes, registered campaigns, and filing evidence", async () => {
    const {dv, result, a, b, c, d} = fixture();
    await render(dv, {mode: "staging"});
    const rows = new Map(result.queue.rows.map(r => [r.path, r]));
    assert.equal(rows.size, 4);
    assert.equal(rows.get(a).pattern, "No backlinks");
    assert.equal(rows.get(b).stagingFolder, "Great Library");
    assert.equal(rows.get(b).backlinks, 4);
    assert.deepEqual(rows.get(b).campaignCounts, ["Inner (2)", "Outer (1)"]);
    assert.equal(rows.get(b).campaignScope, "Multiple campaigns");
    assert.deepEqual(rows.get(b).sourceFolders, ["People"]);
    assert.equal(rows.get(c).pattern, "DM material only");
    assert.deepEqual(rows.get(c).details, []);
    assert.ok(!JSON.stringify(rows.get(c)).includes("Private.md"));
    assert.deepEqual(rows.get(d).campaignCounts, ["Unassigned campaign source (2)"]);
    assert.equal(rows.get(d).campaignScope, "Includes unassigned campaign source");
});

test("campaign coverage distinguishes single-campaign sources from additional reference notes", async () => {
    const {dv, result, a} = fixture();
    const links = dv.app.metadataCache.resolvedLinks;
    links["Campaigns/Outer/Other.md"][a] = 3;
    await render(dv, {mode: "staging"});
    assert.equal(result.queue.rows.find(r => r.path === a).campaignScope, "One campaign only");
    links["People/Source.md"][a] = 1;
    await render(dv, {mode: "staging"});
    assert.equal(result.queue.rows.find(r => r.path === a).campaignScope, "One campaign plus reference notes");
});

test("finishing uses exact YAML tags, a single row per stub, and a plain WIP list", async () => {
    const {dv, result, b} = fixture();
    await render(dv, {mode: "stubs"});
    assert.deepEqual(result.table, [[{path: b, label: "Bert"}, "Worldbuilding/Staging/Great Library", 4, "Inner (2), Outer (1)"]]);
    await render(dv, {mode: "wip"});
    assert.deepEqual(result.list, [{path: "People/Work.md", label: "Work"}]);
});
