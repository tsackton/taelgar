const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const test = require("node:test");

const helper = fs.readFileSync(path.join(__dirname, "view", "review-evidence.js"), "utf8");
const helpers = {};
const pages = {"Game Session": "Campaigns/Session.md", "Private file": "_DM_/Local.md"};
const lintReport = new Function("dv", "input", fs.readFileSync(path.join(__dirname, "view", "lint-report.js"), "utf8"));
const reports = {};
lintReport({}, reports);
test.before(() => new Function("dv", "input", helper)({view: async (name, input) => {
    assert.equal(name, "_tools/Scripts/view/lint-report");
    lintReport({}, input);
}, app: {metadataCache: {getFirstLinkpathDest(name) {
    return pages[name] && {path: pages[name], basename: name};
}}}}, helpers));

const cases = JSON.parse(fs.readFileSync(path.join(__dirname, "tests/fixtures/lint-reports.json"), "utf8"));
for (const sample of cases) {
    test("shared Lint report — " + sample.name, () => {
        const parsed = reports.parse(sample.source);
        assert.deepEqual(parsed.findings.map(f => f.rule), sample.rules);
        assert.doesNotMatch(JSON.stringify(parsed.findings), /HIDDEN/);
        if (!sample.rules.length) assert.ok(parsed.problem);
        const evidence = helpers.readEvidence(sample.source);
        assert.equal(evidence.laterChange, sample.rules.includes("coverage.later_material_change"));
        assert.equal(evidence.laterChangeLinks, sample.laterLinks ?? "");
        assert.doesNotMatch(JSON.stringify(evidence), /HIDDEN|Private file/);
    });
}

// A vault checkout remains independently testable. With Core available, exercise
// its actual selective editor on the same strings, including its refusal cases.
if (process.env.TAELGARVERSE_CORE) {
    test("Name Explorer reads and selectively resolves the shared Lint cases", async () => {
        const file = path.resolve(process.env.TAELGARVERSE_CORE, "obsidian/taelgarverse/names/lint.mjs");
        const {readNameLint, resolveNameLint} = await import(pathToFileURL(file).href);
        for (const sample of cases) {
            const result = readNameLint(sample.source);
            assert.equal(result.hasReport, !sample.missing, sample.name);
            assert.equal(Boolean(result.problem), !!sample.coreProblem, sample.name + " " + result.problem);
            if (sample.coreProblem) {
                assert.throws(() => resolveNameLint(sample.source, ["stale"]), sample.name);
                continue;
            }
            const names = sample.nameRules ?? [];
            assert.deepEqual(result.findings.map(f => f.rule), names, sample.name);
            assert.equal(result.otherOpenCount, sample.rules.length - names.length, sample.name);
            if (!names.length) continue;
            const edited = resolveNameLint(sample.source, result.findings.map(f => f.id));
            const remaining = sample.rules.filter(rule => !names.includes(rule));
            assert.deepEqual(reports.parse(edited).findings.map(f => f.rule), remaining, sample.name);
            assert.equal(edited.includes("status/check/lint"), remaining.length > 0, sample.name);
            assert.equal(edited.includes("Preserve this sentence."), sample.source.includes("Preserve this sentence."));
        }
    });
}

test("reads shared instructions and separates temporal coverage", () => {
    const source = [
        "---", "tags: [status/review]", "---", "Public prose.",
        "%% status/review: confirm event in [[Game Session]]. %%",
        "%%^povNotes:v1%%", "Temporal coverage: Through the river expedition.", "%%^End%%"
    ].join("\n");
    const evidence = helpers.readEvidence(source);
    assert.deepEqual(evidence.comments, ["status/review: confirm event in [[Game Session]]."]);
    assert.equal(evidence.povNotes, "Through the river expedition.");
    assert.equal(evidence.publicText.trim(), "Public prose.");
});

test("keeps private, gated, generated and example text out of review excerpts", () => {
    const source = [
        "%%SECRET\nSECRET TEST SENTINEL\n%%", "%%SECRET[v2:123]%%",
        "%%^Campaign:None%%", "%% status/review: HIDDEN %%", "%%^Date:1749%%",
        "%% status/review: HIDDEN %%", "%%^End%%", "%%^End%%",
        '%%^Lint%%', '%% status/review: HIDDEN %%', '%%^End%%',
        "%% Sources: HIDDEN %%", "%% see [[_DM_/HIDDEN]] %%", "%% DM color: HIDDEN %%",
        "```markdown", "%% status/review: HIDDEN %%", "```",
        "<!-- status/review: HIDDEN -->", "> [!secret]", "> %% status/review: HIDDEN %%",
        "## DM Notes", "HIDDEN", "### Work", "%% HIDDEN %%", "## Article",
        "%%^Campaign:none%%", "## DM Notes", "%%^Date:1749%%", "## Elsewhere",
        "%%^End%%", "%% status/review: HIDDEN %%", "%%^End%%",
        "%% status/review: shared task %%", "Visible", "%%SECRET unterminated HIDDEN",
    ].join("\n");
    const evidence = helpers.readEvidence(source);
    assert.deepEqual(evidence.comments, ["status/review: shared task"]);
    assert.doesNotMatch(JSON.stringify(evidence), /HIDDEN|SENTINEL/);
    assert.match(evidence.publicText, /Visible/);
    assert.equal(helpers.readEvidence("---\nunterminated frontmatter").publicText, "");
});

test("links resolve relative to the note and suppress private and duplicate destinations", () => {
    const links = helpers.sourceLinks("[[Game Session#Finale|Played event]], [[Game Session]], [[Missing]], [[Private file]], [[_dm_notes/Foo]]", "Groups/Example.md");
    assert.deepEqual(links, [{path: "Campaigns/Session.md", label: "Played event"}]);
});
