const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");

const helper = fs.readFileSync(path.join(__dirname, "view", "review-evidence.js"), "utf8");
const helpers = {};
const pages = {"Game Session": "Campaigns/Session.md", "Private file": "_DM_/Local.md"};
new Function("dv", "input", helper)({app: {metadataCache: {getFirstLinkpathDest(name) {
    return pages[name] && {path: pages[name], basename: name};
}}}}, helpers);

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
