const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");

const read = file => fs.readFileSync(path.join(__dirname, "../..", file), "utf8");
const checkView = new Function("dv", "input", read("_tools/Scripts/view/check-queues.js"));
const sharedEvidence = new Function("dv", "input", read("_tools/Scripts/view/review-evidence.js"));

test("human name checks, provisional filenames and assigned errors stay distinct", async () => {
    const samples = [
        ["Gazetteer/Note", {tags: ["status/check/name"], aliases: ["Old name"]},
            "%% Naming discussion: consider [[Discussion]]. %%\n%%SECRET\nSecret name.\n%%"],
        ["Worldbuilding/Tentative/~Unnamed~", {}, ""],
        ["People/Named", {name: "~New~", tags: ["status/check/name"]}, ""],
        ["People/Shared", {tags: "status/check/mike, status/check/tim"}, "%% @check/tim please confirm %%"],
        ["History/Battle", {tags: ["status/check/errors", "status/check/mike"]}, ""],
        ["Things/Fake", {tags: ["status/check/errors/extra"]}, "#status/check/name"],
        ["_DM_/Private", {tags: ["status/check/errors"]}, "%% check private lore %%"],
        ["Gazetteer/Discussion", {}, ""],
    ];
    const files = samples.map(([name]) => ({path: name + ".md", basename: name.split("/").pop(),
        parent: {path: name.split("/").slice(0, -1).join("/")}}));
    let result;
    const dv = {app: {
        vault: {getMarkdownFiles: () => files, cachedRead: async file => {
            assert.ok(!file.path.startsWith("_DM_/"));
            return samples[files.indexOf(file)][2];
        }},
        metadataCache: {getFileCache: file => ({frontmatter: samples[files.indexOf(file)][1]}),
            getFirstLinkpathDest: target => files.find(f => f.basename === target)}
    }, view: async (name, input) => {
        if (name.endsWith("/review-evidence")) sharedEvidence(dv, input);
        else result = input;
    }};
    await checkView(dv, {queue: "names"});
    assert.deepEqual(result.rows.map(r => r.name), ["Note", "~Unnamed~", "~New~"]);
    assert.deepEqual(result.rows[0].sources, [{path: "Gazetteer/Discussion.md", label: "Discussion"}]);
    assert.deepEqual(result.rows[0].aliases, ["Old name"]);
    assert.doesNotMatch(result.rows[0].reminder, /Secret/);
    assert.ok(result.rows[1].groups.includes("Untagged placeholder"));
    assert.ok(result.rows[2].groups.includes("Tagged placeholder"));
    await checkView(dv, {queue: "reviewers"});
    assert.deepEqual(result.rows.map(r => r.name), ["Shared", "Battle", "Private"]);
    assert.deepEqual(result.rows[1].groups, ["Mike", "Factual errors"]);
    assert.equal(result.rows[0].assignment, "Mike and Tim");
    assert.equal(result.rows[0].context, "Has reminder");
    assert.equal(result.rows[1].context, "No matching reminder");
    assert.equal(result.rows[2].context, "Private note");
});

// Evaluate the same parser and YAML membership functions embedded in the lint dashboard.
const dashboard = read("_review/Lint Review.md");
const fragment = (start, end) => {
    const a = dashboard.indexOf(start), b = dashboard.indexOf(end, a + start.length);
    assert.ok(a >= 0 && b > a);
    return dashboard.slice(a, b);
};
const parseReport = new Function(fragment("const category = ", "const rows = (await load(pages, parse))") + "return parse;")();
const lintTagged = new Function(fragment("const values = ", "const make = ") +
    fragment("const noteTags = ", "const backlinks = ") + "return has;")();
const finding = (rule, note) => "- [ ] **Warning — " + rule + ":** " + note;
const fence = String.fromCharCode(96).repeat(4);

test("fenced candidate markup remains inside its original finding", () => {
    const note = [fence + "markdown", "%%^Lint%%", fence, "%%^Lint%%", "### Open findings",
        finding("coverage.later_material_change", "A literal example follows."), fence + "markdown",
        "%%^End%%", "### Open findings", finding("fake", "literal task"), fence.slice(1), fence,
        "- [x] **Warning — resolved:** Resolved.", finding("pronunciation.missing_or_exception", "Review."),
        "### DM evidence", "Other section.", "%%^End%%"].join("\r\n");
    const result = parseReport(note);
    assert.equal(result.problem, "");
    assert.deepEqual(result.findings.map(f => f.rule), ["coverage.later_material_change", "pronunciation.missing_or_exception"]);
    assert.match(result.findings[0].text, /literal task/);
    assert.equal(result.findings[1].category, "names");
    assert.doesNotMatch(result.findings[1].text, /DM evidence/);
    assert.match(parseReport(note.slice(0, -8)).problem, /incomplete/);
    assert.match(parseReport(note + "\n" + note).problem, /Multiple/);
});

test("lint membership requires the exact YAML tag", () => {
    const has = tags => lintTagged({file: {frontmatter: {tags}, etags: ["#status/check/lint"]}}, "status/check/lint");
    assert.equal(has(undefined), false);
    assert.equal(has(["status/check/lint/child"]), false);
    assert.equal(has("place, #status/check/lint"), true);
});

test("Obsidian cache changes immediately update lint membership", () => {
    const collect = new Function("dv", fragment("const values = ", "const make = ") +
        fragment("const noteTags = ", "const backlinks = ") +
        fragment("const pages = [];", "const category = ") + "return pages;");
    const files = ["Old", "New"].map(name => ({path: name + ".md", basename: name}));
    const frontmatter = [{tags: ["status/check/lint"]}, {tags: []}];
    const dv = {app: {vault: {getMarkdownFiles: () => files}, metadataCache: {
        getFileCache: file => ({frontmatter: frontmatter[files.indexOf(file)]}),
        resolvedLinks: {"Source.md": {"New.md": 3}, "Other.md": {"New.md": 1}},
    }}};
    assert.deepEqual(collect(dv).map(p => p.file.name), ["Old"]);
    frontmatter[0].tags = [];
    frontmatter[1] = {name: "Newly reviewed", tags: ["status/check/lint"], lintVersion: "3.5", aliases: ["New"]};
    const pages = collect(dv);
    assert.deepEqual(pages.map(p => p.file.name), ["New"]);
    assert.equal(pages[0].name, "Newly reviewed");
    assert.deepEqual(pages[0].aliases, ["New"]);
    assert.equal(pages[0].lintVersion, "3.5");
    assert.equal(pages[0].backlinkCount, 2);
});
