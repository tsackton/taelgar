const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");

const read = name => fs.readFileSync(path.join(__dirname, "../../..", name), "utf8");
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;

// This fixture models text, element nesting, form values and click/input events only.
class Element {
    constructor(doc, tag) {
        this.ownerDocument = doc;
        this.tagName = tag.toUpperCase();
        this.children = [];
        this.style = {};
        this.attributes = {};
        this.listeners = {};
        this.value = "";
        this.text = "";
    }
    appendChild(el) { this.children.push(el); return el; }
    replaceChildren() { this.children = []; this.text = ""; }
    set textContent(value) { this.replaceChildren(); this.text = String(value); }
    get textContent() { return this.text + this.children.map(el => el.textContent).join(""); }
    setAttribute(name, value) { this.attributes[name] = value; }
    addEventListener(name, callback) { this.listeners[name] = callback; }
    dispatch(name) { this.listeners[name](); }
    all(tag) { return this.children.flatMap(el => [...(el.tagName === tag ? [el] : []), ...el.all(tag)]); }
    get options() { return this.all("OPTION"); }
    contains(node) { return this === node || this.children.some(el => el.contains(node)); }
}

function fixture(rows, saved = new Map(), maps = []) {
    const doc = {
        createElement: tag => new Element(doc, tag),
        createTextNode: text => Object.assign(new Element(doc, "text"), {text}),
        defaultView: {sessionStorage: {getItem: k => saved.get(k), setItem: (k, v) => saved.set(k, v)}},
    };
    const root = doc.createElement("div");
    const files = rows.map(({name, folder = "People"}) => ({path: folder + "/" + name + ".md", basename: name, parent: {path: folder}}));
    const row = file => rows[files.indexOf(file)];
    const canvases = maps.map(({folder, name, nodes}) => ({path: folder + "/" + name + ".canvas", extension: "canvas",
        basename: name, parent: {path: folder}, source: nodes ? JSON.stringify({nodes}) : "bad JSON"}));
    let dashboard, pending;
    const dv = {
        container: root, current: () => ({file: {path: "_review/Queue.md"}}),
        app: {vault: {
            getName: () => "fixture", getMarkdownFiles: () => files, getAbstractFileByPath: path => files.find(f => f.path === path),
            getFiles: () => [...files, ...canvases],
            cachedRead: async file => {
                if (file.extension === "canvas") return file.source;
                if (row(file).unreadable) throw new Error();
                return row(file).source;
            }, adapter: {},
        }, metadataCache: {
            getFileCache: file => ({frontmatter: row(file).fm}), resolvedLinks: {},
            getFirstLinkpathDest: target => files.find(f => f.basename === target),
        }},
        page: () => ({linterVersion: "1"}),
        pages: () => ({array: () => files.map(file => ({name: row(file).fm.name, aliases: row(file).fm.aliases,
            file: {path: file.path, name: file.basename, folder: file.parent.path, inlinks: [], etags: row(file).etags ?? []}}))}),
        view: async (name, input) => {
            if (name.endsWith("/campaign-registry")) {
                input.registry = {
                    entries: [{dm: "Tim Sackton", dmNotesPaths: ["_DM_/Private.md", "_dm_notes/First"]}],
                    forSource: () => undefined,
                };
                return;
            }
            // Mirror the installed Dataview loader, including its async custom-view wrapper.
            const code = read(name + ".js");
            await new Function("dv", "input", code.includes("await") ? "(async () => {" + code + "})()" : code)(dv, input);
            if (name.endsWith("/review-dashboard")) dashboard = input;
        },
    };
    return {
        root, dv, saved, get ui() { return dashboard; },
        async open(note) {
            const block = read("_review/" + note + " Review.md").match(/^\x60{3}dataviewjs\n([\s\S]*?)^\x60{3}$/m);
            assert.ok(block, "Dashboard must have an executable Dataview block");
            const run = new AsyncFunction("dv", "window", "setTimeout", "clearTimeout", block[1]);
            await run(dv, {}, cb => { pending = cb; return 1; }, () => { pending = undefined; });
        },
        async finishHistory() { if (pending) await pending(); },
        notes() { return root.all("TBODY")[0].children.map(tr => tr.children[0].all("A")[0].textContent); },
        button(label) {
            const button = root.all("BUTTON").find(el => el.textContent === label || el.all("SPAN")[0]?.textContent === label);
            assert.ok(button, label); return button;
        },
        change(key, value) {
            const el = dashboard.fields[key]; el.value = value; el.dispatch(el.tagName === "INPUT" ? "input" : "change");
        },
    };
}

const ai = "status/check/ai", lint = "status/check/lint";
test("AI uses exact YAML membership, hides private preview text and keeps its own actions", async () => {
    const f = fixture([
        {name: "Author", fm: {tags: [ai]}, etags: ["#" + ai, "#" + lint],
            source: "# Author\nVisible [[Target|there]].\n%%SECRET never display this%%\n%%^Campaign:none%%\nDM draft\n%%^End%%"},
        {name: "Private", folder: "_DM_", fm: {tags: [ai]}, source: "# Private\nOther."},
        {name: "Target", fm: {tags: []}, etags: ["#" + ai], source: "Inline-only tag"},
        {name: "Nested", fm: {tags: [ai + "/child"]}, source: "Child tag"},
    ]);
    await f.open("AI");
    assert.deepEqual(f.notes().sort(), ["Author", "Private"]);
    assert.doesNotMatch(f.root.textContent, /never display this|DM draft/);
    assert.ok(f.root.all("A").some(el => el.textContent === "there" && el.attributes.href === "People/Target.md"));
    f.button("Open lint too").dispatch("click");
    assert.deepEqual(f.notes(), ["Author"]);
    f.button("Reset filters").dispatch("click");
    f.change("excludeGames", "tim-dm");
    assert.deepEqual(f.notes(), ["Author"]);
    assert.ok(f.root.textContent.includes("Open note for review"));
    f.button("Refresh changes").dispatch("click");
    await f.finishHistory();
    assert.match(f.root.textContent, /Baseline unavailable/);
});

test("AI filters Staging and adventure prep independently, including card counts, restore and reset", async () => {
    const maps = [{folder: "_dm_notes/First/Arc 2", name: "03 Scenes - Fort",
        nodes: [{type: "file", file: "_dm_notes/First/Arc 2/Scenes/Scene.md"}]}];
    const rows = [
        ["Draft", "Worldbuilding/Staging"],
        ["Nested", "Worldbuilding/Staging/People"],
        ["Local", "_DM_/Staging"],
        ["Scene", "_dm_notes/First/Arc 2/Scenes"],
        ["02 Backstory - Fort", "_dm_notes/First/Arc 2"],
        ["Other", "_dm_notes/First/Arc 2"],
        ["Idea", "Worldbuilding/Staging Ideas"],
    ].map(([name, folder]) => ({name, folder, fm: {tags: [ai]}, source: "Text"}));
    const f = fixture(rows, new Map(), maps);
    await f.open("AI");
    assert.equal(f.notes().length, rows.length);
    f.change("staging", "only");
    assert.deepEqual(f.notes(), ["Draft", "Local", "Nested"]);
    f.change("area", "worldbuilding");
    assert.deepEqual(f.notes(), ["Draft", "Nested"]);
    f.change("area", "all");
    f.change("staging", "exclude");
    assert.deepEqual(f.notes(), ["02 Backstory - Fort", "Idea", "Other", "Scene"]);
    f.change("prep", "only");
    assert.deepEqual(f.notes(), ["02 Backstory - Fort", "Scene"]);
    f.change("prep", "exclude");
    assert.deepEqual(f.notes(), ["Idea", "Other"]);
    assert.equal(f.button("Awaiting AI review").all("STRONG")[0].textContent, "2");
    const reopened = fixture(rows, f.saved, maps);
    await reopened.open("AI");
    assert.deepEqual(reopened.notes(), ["Idea", "Other"]);
    reopened.button("Reset filters").dispatch("click");
    assert.equal(reopened.notes().length, rows.length);
    reopened.change("prep", "exclude");
    assert.deepEqual(reopened.notes(), ["Draft", "Idea", "Local", "Nested", "Other"]);
});

test("adventure prep recognizes template structure and playable cards, not campaign or folder membership", async () => {
    const folder = "_DM_/Unregistered/Adventure";
    const note = (name, source, dir = folder) => ({name, source, folder: dir, fm: {tags: [ai]}});
    const core = "## Scene core\n- **Purpose:** Find it\n- Entry: Gate\n- Situation: Locked\n- Pressure: Time\n- Ends when: Open";
    const f = fixture([
        note("01 Overview - Draft", "## Inertia\nDelay\n## Momentum\nClues"),
        note("02 Backstory - Draft", "## Sources and anchors\nCastle"),
        note("04 Appendix - Draft", "## Index\nNPCs\n## Entries\nGuide"),
        note("Draft scene", core),
        note("Gate", "The gate opens.", folder + "/Scene Templates"),
        note("Cellar", "A room.", folder + "/Scenes/Keep"),
        note("Guard", "An encounter.", folder + "/Encounter Drafts"),
        note("04 Encounter Packet - Keep", "Rooms"),
        note("Reference", "Details", folder + "/Scenes"),
        note("NPC list", "Details"),
        note("01 Overview - Other", "Unrelated notes"),
        note("Scene - Template", core, "_dm_notes/Adventure Design Templates/Scene Templates"),
        note("Private", "Ordinary DM note", "_DM_"),
        note("Unused", "## Scene core\n- Purpose:\n- Pressure:", folder + "/Scenes"),
    ], new Map(), [
        {folder, name: "03 Scenes - Keep", nodes: [
            {type: "file", file: folder + "/Scene Templates/Gate.md"},
            {type: "text", text: "## [[Guard|East wing]]\nSee [[Reference]]"},
            {type: "text", text: "## [[04 Encounter Packet - Keep#Rooms|Rooms]]"},
            {type: "file", file: folder + "/NPC list.md"},
        ]},
        {folder: folder + "/Scenes", name: "Keep - Dungeon", nodes: [
            {type: "file", file: folder + "/Scenes/Keep/Cellar.md"},
        ]},
        {folder, name: "Research", nodes: [{type: "file", file: folder + "/Scenes/Reference.md"}]},
        {folder, name: "03 Scenes - Broken"},
    ]);
    await f.open("AI");
    f.change("prep", "only");
    assert.deepEqual(f.notes().sort(), ["01 Overview - Draft", "02 Backstory - Draft", "04 Appendix - Draft",
        "04 Encounter Packet - Keep", "Cellar", "Draft scene", "Gate", "Guard"]);
    assert.match(f.ui.summary.textContent, /Could not read 1 scene map/);
    f.change("prep", "exclude");
    assert.deepEqual(f.notes().sort(), ["01 Overview - Other", "NPC list", "Private", "Reference", "Scene - Template", "Unused"]);
});

const report = (...rules) => ["%%^Lint%%", "### Open findings", ...rules.map(r => "- [ ] **Warning — " + r + ":** Prompt"), "%%^End%%"].join("\n");
test("lint keeps version, folder, mixed-findings and inspection filters independent", async () => {
    const f = fixture([
        {name: "Names", fm: {tags: lint, lintVersion: "1"}, source: report("pronunciation.missing")},
        {name: "Mixed", folder: "People/North", fm: {tags: [lint, ai], lintVersion: "1"}, source: report("pronunciation.missing", "temporal.conflict")},
        {name: "Stale", fm: {tags: [lint], lintVersion: "0"}, source: report("pronunciation.missing")},
        {name: "Broken", fm: {tags: [lint], lintVersion: "1"}, unreadable: true},
        {name: "Inline", fm: {tags: []}, etags: ["#" + lint], source: report("pronunciation.missing")},
    ]);
    await f.open("Lint");
    assert.deepEqual(f.notes().sort(), ["Broken", "Mixed", "Names"]);
    f.button("Names only").dispatch("click");
    assert.deepEqual(f.notes(), ["Names"]);
    f.change("only", "any");
    f.change("folder", "People/North");
    assert.deepEqual(f.notes(), ["Mixed"]);
    assert.match(f.root.textContent, /Read all 2 findings/);
    assert.match(f.root.textContent, /AI review too/);
    f.button("Reset filters").dispatch("click");
    f.button("Inspect report").dispatch("click");
    assert.deepEqual(f.notes(), ["Broken"]);
    f.button("All notes").dispatch("click");
    f.change("version", "older");
    assert.deepEqual(f.notes(), ["Stale"]);
    assert.deepEqual(f.root.all("BUTTON").filter(el => el.textContent === "Refresh changes"), []);
});

test("pagination restores the page per vault and dashboard, and searching resets it", async () => {
    const rows = Array.from({length: 12}, (_, i) => ({name: "Page " + String(i + 1).padStart(2, "0"),
        fm: {tags: [ai], aliases: [i === 3 ? "alias" : ""]}, source: "One word."}));
    const first = fixture(rows);
    await first.open("AI");
    first.button("Next").dispatch("click");
    assert.deepEqual(first.notes(), ["Page 11", "Page 12"]);
    const second = fixture(rows, first.saved);
    await second.open("AI");
    assert.deepEqual(second.notes(), first.notes());
    assert.ok(second.button("Next").disabled);
    second.change("name", "alias");
    assert.deepEqual(second.notes(), ["Page 04"]);
    second.button("Reset filters").dispatch("click");
    assert.equal(second.notes().length, 10);
    assert.ok(second.button("Previous").disabled);
    assert.ok(second.saved.has("taelgar-review:fixture:ai"));
    assert.ok(!second.saved.has("taelgar-review:fixture:lint"));
});

test("parallel reads stay bounded, retain source order and isolate individual failures", async () => {
    const f = fixture([]);
    const ui = {kind: "test", render() {}};
    await f.dv.view("_tools/Scripts/view/review-dashboard", ui);
    const pages = Array.from({length: 21}, (_, i) => ({file: {path: String(i)}}));
    Object.assign(f.dv.app.vault, {
        getAbstractFileByPath: path => path === "7" ? null : {path},
        async cachedRead(file) {
            maximum = Math.max(maximum, ++active);
            // The first read completes last in its group.
            await new Promise(done => setTimeout(done, file.path === "0" ? 10 : 0));
            active--;
            if (file.path === "9") throw new Error("Read failed");
            return file.path;
        },
    });
    let active = 0, maximum = 0;
    const result = await ui.load(pages, text => {
        if (text === "8") throw new Error("Cannot parse");
        return {text};
    });
    assert.equal(maximum, 8);
    assert.deepEqual(result.map(r => r.p.file.path), pages.map(p => p.file.path));
    assert.deepEqual(result.filter(r => r.unreadable).map(r => r.p.file.path), ["7", "8", "9"]);
    assert.equal(result.at(-1).text, "20");
});
