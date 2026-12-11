const test = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const path = require("node:path");

const view = new Function("dv", "input", readFileSync(path.join(__dirname, "../view/reference-queues.js"), "utf8"));

test("DM metadata reviews only entered values and accepts either field alone", () => {
    const cases = {
        "Campaigns/Game/Recap.md": {},
        "People/Without DM fields.md": {tags: ["person"]},
        "People/Owner only.md": {dm_owner: "tim"},
        "People/Attestation only.md": {dm_notes: "important"},
        "People/Explicit none.md": {dm_owner: "none", dm_notes: "none"},
        "People/Blank and invalid.md": {dm_owner: null, dm_notes: "unknown"},
        "People/Invalid and blank.md": {dm_owner: ["tim"], dm_notes: "  "},
    };
    const files = Object.keys(cases).map(file => ({
        path: file, basename: path.basename(file, ".md"), parent: {path: path.dirname(file)},
    }));
    const result = view({
        app: {vault: {getMarkdownFiles: () => files}, metadataCache: {getFileCache: file => ({frontmatter: cases[file.path]})}},
        page: () => ({linterDmOwners: ["tim", "none"], linterDmNotes: ["important", "none"]}),
        view: (_name, config) => config,
    }, "dm");
    const rows = new Map(result.rows.map(row => [row.name, row]));
    assert.equal(rows.has("Recap"), false);
    assert.equal(rows.has("Without DM fields"), false);
    assert.deepEqual(rows.get("Owner only").group, ["Owner only"]);
    assert.deepEqual(rows.get("Attestation only").group, ["Attestation only"]);
    assert.deepEqual(rows.get("Explicit none").issues, []);
    assert.deepEqual(rows.get("Blank and invalid").issues, ["Blank owner", "Unrecognized attestation"]);
    assert.deepEqual(rows.get("Invalid and blank").issues, ["Blank attestation", "Unrecognized owner"]);
    assert.deepEqual(result.rows.filter(row => row.group.includes("Fields to review")).map(row => row.name),
        ["Blank and invalid", "Invalid and blank"]);
});
