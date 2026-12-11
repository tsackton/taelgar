const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const {pathToFileURL} = require("node:url");
const render = require("./templater/renderSessionNote");
const cases = require("./tests/fixtures/session-numbers.json");
const numbers = cases.map(([raw]) => raw);

test("Templater uses the canonical component folder and quotes only point sessions", async () => {
    const queries = {getCampaigns: () => [{code: "demo", campaignRoot: "Demo"}], formatNoteText() {}};
    globalThis.Taelgarverse = {apiVersion: 1, getNoteQueries: () => queries};
    globalThis.Notice = class {};
    for (const [raw, expected] of cases) {
        const frontmatter = {campaign: "demo", sessionNumber: raw, "session-template": "demo"};
        const template = "_tools/Templates/session-notes/demo.md";
        const folder = "Demo/_generated/session-notes/demo-session-" + expected + "/";
        let output;
        globalThis.app = {
            workspace: {getActiveFile: () => ({path: "note.md"})},
            metadataCache: {getFileCache: () => ({frontmatter})},
            vault: {
                getAbstractFileByPath: path => (path === template || path.startsWith(folder)) && {path},
                adapter: {
                    read: path => path === template ? "---\nsessionNumber: {session.session_number}\n---\n# Demo" : "",
                    write: (path, text) => { output = text; },
                },
            },
        };
        await render();
        const scalar = expected.includes(".") ? JSON.stringify(expected) : expected;
        assert.equal(output, "---\nsessionNumber: " + scalar + "\n---\n# Demo\n");
    }
});

const source = fs.readFileSync(path.resolve(__dirname, "../../Campaigns/Campaign Timeline.md"), "utf8");
const AsyncFunction = Object.getPrototypeOf(async () => {}).constructor;
const runTimeline = new AsyncFunction("dv", "app", "document", "globalThis",
    source.match(/```dataviewjs\r?\n([\s\S]*?)\r?\n```/)[1]);

async function timeline(values, compareSessionNumbers) {
    const tables = [], bars = [];
    const element = () => ({style: {}, append() {}, appendChild(child) {
        if (child.title) bars.push(child.title.split("\n")[0]);
    }});
    const pages = values.map(number => ({file: {path: String(number), name: String(number), link: number}}));
    const notes = new Map(values.map(sessionNumber => [String(sessionNumber),
        {frontmatter: {tags: ["session-note"], sessionNumber, campaign: "demo", DR: 1700}}]));
    const app = {vault: {getAbstractFileByPath: path => path}, metadataCache: {getFileCache: path => notes.get(path)}};
    const queries = {getCampaigns: () => [], normalizeDR: year => year && {year, sort: year}, compareSessionNumbers};
    const dv = {pages: () => ({array: () => pages}), header() {}, el: element, table: (_, rows) => tables.push(rows)};
    await runTimeline(dv, app, {createElement: element}, {Taelgarverse: {apiVersion: 1, getNoteQueries: () => queries}});
    return {latest: tables[0][0].at(-1), links: tables[1].map(row => row.at(-1)), bars};
}

async function checkTimeline(compare) {
    const ordered = [...numbers, null];
    const result = await timeline([...ordered].reverse(), compare);
    assert.deepEqual(result.links, ordered);
    assert.deepEqual(result.bars, ordered.map(n => n == null ? "null" : "#" + n + " " + n));
    assert.equal(result.latest, null); // The timeline has always placed unnumbered sessions last.
    const points = ["12.1", "12.2", "12.10"];
    assert.equal((await timeline(points, compare)).latest, "12.10");
    assert.equal((await timeline(points.reverse(), compare)).latest, "12.10");
}

test("Campaign Timeline orders tied dates with the older plugin API", () => checkTimeline(undefined));

if (process.env.TAELGARVERSE_CORE) {
    test("Core and Campaign Timeline agree on session identity and order", async () => {
        const file = path.resolve(process.env.TAELGARVERSE_CORE, "src/session-bundles.mjs");
        const {sessionNumber, compareCampaignSessionNumbers} = await import(pathToFileURL(file).href);
        for (const [raw, expected] of cases) assert.equal(sessionNumber(raw), expected);
        assert.deepEqual([...numbers].reverse().sort(compareCampaignSessionNumbers), numbers);
        await checkTimeline(compareCampaignSessionNumbers);
    });
}
