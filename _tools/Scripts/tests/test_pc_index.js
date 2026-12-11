const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const path = require("node:path");
const test = require("node:test");

// Dataview 0.5.68 wraps views containing this keyword without returning the inner promise.
const source = readFileSync(path.join(__dirname, "../view/pc_index.js"), "utf8");
const view = new Function("dv", "input", source.includes("await") ? "(async () => { " + source + " })()" : source);
function page(path, frontmatter) {
    const parts = path.split("/"), name = parts.pop().replace(/\.md$/, "");
    return {...frontmatter, file: {name, path, folder: parts.join("/"), frontmatter}};
}
function fixture() {
    const party = page("People/PCs/Test/Crew.md", {name: "Test Crew", typeOf: "adventuring party"});
    const pc = page("People/PCs/Elsewhere/Character.md", {
        name: "Character", player: "Player", dm_owner: "player", affiliations: [{org: "Test Crew", title: "Guest"}],
    });
    const data = {people: [pc], parties: [party], index: {revision: 1}, registryFile: {stat: {mtime: 1}},
        registry: {path: "_tools/Config/campaign-registry.json", entries: [{code: "test", partyPage: party.file.path, campaignPage: "Campaigns/Landing.md", name: "The Campaign"}]},
        files: new Set(["Campaigns/Landing.md", "Campaigns/Moved.md"]), reads: 0, scans: 0};
    function section(input) {
        const out = {tables: [], headings: [], messages: []};
        const dv = {
            index: data.index, currentFilePath: "People/PCs/PC Index.md", io: {load: async () => "# PC Index\n## Player\n"},
            pages: query => {
                data.scans++;
                const result = query.endsWith("#person") ? data.people : data.parties;
                return {array: () => result, where: fn => ({array: () => result.filter(fn)})};
            },
            page: () => null,
            app: {vault: {getAbstractFileByPath: key => key === "_tools/Config/campaign-registry.json"
                ? data.registryFile : data.files.has(key) ? {path: key, extension: "md"} : null}},
            view: async (name, helper) => {
                assert.equal(name, "_tools/Scripts/view/campaign-registry");
                data.reads++;
                helper.registry = data.registry;
            },
            fileLink: (path, embed, name) => ({path, name, markdown: () => "[[" + path + "|" + name + "]]"}),
            header: (level, heading) => out.headings.push([level, heading]),
            paragraph: message => out.messages.push(message),
            table: (head, rows) => out.tables.push({head, rows}),
        };
        const pending = view(dv, input);
        assert.equal(typeof pending?.then, "function", "the custom view loader must wait for rendering");
        return pending.then(() => out);
    }
    return {data, section, pc, party};
}

test("player, new-player and review sections share one build and retain their own output", async () => {
    const {data, section} = fixture();
    data.people.push(page("People/PCs/Test/Friend.md", {player: "New Player", dm_owner: "tim",
        affiliations: [{org: "[[People/PCs/Test/Crew|Crew]]", title: "Companion"}]}));
    const [player, newPlayers, review] = await Promise.all([section({player: "Player"}), section({mode: "newPlayers"}),
        section({mode: "review", category: "pcs"})]);
    assert.equal(data.reads, 1);
    assert.equal(data.scans, 2);
    assert.deepEqual(player.headings, [[3, "PCs"]]);
    const row = player.tables[0].rows[0];
    assert.deepEqual([row[1], row[2], row[4]], ["Guest", "[[People/PCs/Test/Crew.md|Test Crew]]<br>[[Campaigns/Landing.md|The Campaign]]", "Player"]);
    assert.deepEqual(newPlayers.headings, [[2, "New Player"], [3, "Companions"]]);
    assert.equal(newPlayers.tables[0].rows[0].at(-1), "DM: tim");
    assert.deepEqual(review.messages, ["No metadata issues to review."]);
});

test("registry changes and Dataview's metadata revisions rebuild existing sections", async () => {
    const {data, section, pc} = fixture();
    await section({player: "Player"});
    data.registry.entries[0].campaignPage = "Campaigns/Moved.md";
    data.registryFile.stat.mtime++;
    const moved = await section({player: "Player"});
    assert.match(moved.tables[0].rows[0][2], /Campaigns\/Moved.md/);
    data.registry.entries[0].name = "Renamed campaign";
    pc.file.frontmatter.affiliations[0].title = "Regular";
    data.index.revision++;
    const updated = await section({player: "Player"});
    assert.equal(updated.tables[0].rows[0][1], "Regular");
    assert.match(updated.tables[0].rows[0][2], /Renamed campaign/);
    assert.equal(data.reads, 3);
});

test("collection fallback provides navigation only and tied parties or campaigns remain unresolved", async () => {
    const {data, section, party} = fixture();
    data.people = [page("People/PCs/Test/Guests/Unaffiliated.md", {player: "Player", dm_owner: "joint"})];
    const player = await section({player: "Player"});
    assert.deepEqual(player.headings, [[3, "Role to classify"]]);
    assert.match(player.tables[0].rows[0][1], /^⚠ Missing<br>\[\[Campaigns\/Landing.md/);
    data.parties.push(page("People/PCs/Other/Crew.md", {typeOf: "adventuring party"}));
    data.people[0].file.frontmatter.affiliations = ["Crew"];
    data.index.revision++;
    const roles = await section({mode: "roles"});
    assert.match(roles.tables[0].rows[0].at(-1), /Ambiguous adventuring-party affiliation/);
    data.people[0].file.frontmatter.affiliations = [party.file.path];
    data.registry.entries.push({...data.registry.entries[0], code: "other", name: "Other"});
    data.index.revision++;
    const tied = await section({mode: "review", category: "pcs"});
    assert.match(tied.tables[0].rows[0].at(-1), /Multiple campaigns match/);
});

test("a missing registered landing page and an unavailable registry do not create broken links", async () => {
    const {data, section} = fixture();
    data.files.clear();
    const missing = await section({player: "Player"});
    assert.match(missing.tables[0].rows[0][2], /The Campaign \(no campaign page\)$/);
    assert.doesNotMatch(missing.tables[0].rows[0][2], /Campaigns\/Landing/);
    const restored = data.registry;
    data.registry = null;
    data.index.revision++;
    const unavailable = await section({mode: "review", category: "pcs"});
    assert.match(unavailable.tables[0].rows[0].at(-1), /Campaign registry unavailable/);
    data.registry = restored;
    data.files.add("Campaigns/Landing.md");
    const recovered = await section({player: "Player"});
    assert.match(recovered.tables[0].rows[0][2], /Campaigns\/Landing.md/);
});

test("a registry entry without party or landing page cannot supply a campaign link from a folder name", async () => {
    const {data, section} = fixture();
    data.registry.entries = [{name: "Campaign without a landing page", code: "test", campaignPage: "", partyPage: ""}];
    data.people = [page("People/PCs/Other PCs/Campaign without a landing page/Unaffiliated.md", {player: "Player"})];
    const player = await section({player: "Player"});
    assert.deepEqual(player.headings, [[3, "Role to classify"]]);
    assert.equal(player.tables[0].rows[0][1], "⚠ Missing<br>—");
});
