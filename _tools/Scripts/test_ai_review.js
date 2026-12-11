const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const {execFileSync} = require("node:child_process");

global.window = {require};
function helper(name) {
    const source = fs.readFileSync(path.join(__dirname, "customJS", name + ".js"), "utf8");
    return new (Function("return (" + source + ")")())();
}
const changes = helper("AIReviewChanges");
test("AI Review matches Git spoiler placeholders after normalizing line endings", () => {
    for (const example of require("./tests/fixtures/spoiler-placeholders.json")) {
        if (example.reject) {
            assert.throws(() => changes.safeSource(example.source), error => !error.message.includes("HIDDEN"), example.name);
            continue;
        }
        assert.equal(changes.safeSource(example.source), example.clean.replace(/\r\n?/g, "\n"), example.name);
    }
});
const tag = "status/check/ai";
// The runtime injects Obsidian's YAML parser. Fixtures use just scalar, flow,
// and block-list tags so the isolated vault test needs only Node and Git.
function fixtureYaml(yaml) {
    const field = /^tags: *(.*)$/m.exec(yaml);
    if (!field) return {};
    const value = field[1].trim();
    if (value.startsWith("[")) return {tags: value.slice(1, -1).split(",").map(x => x.trim()).filter(Boolean)};
    if (value) return {tags: value};
    return {tags: [...yaml.slice(field.index + field[0].length).matchAll(/^\s*- ([^\n]+)$/gm)].map(m => m[1])};
}
const front = (body, tags = "reference") => "---\ntags: [" + tags + "]\n---\n" + body;
const compare = (before, after) => changes.compare(front(before), front(after, "reference, " + tag), fixtureYaml);
const tagged = source => changes.tagged(source, fixtureYaml);

test("only the exact frontmatter tag opens review", () => {
    assert.equal(tagged(front("tags: [status/check/ai]\n#status/check/ai")), false);
    assert.equal(tagged(front("note", tag + "/child")), false);
    assert.equal(tagged("---\ntags:\n- reference\n- status/check/ai\n---\nnote"), true);
    assert.equal(tagged("---\ntags: status/check/ai\n---\nnote"), true);
    assert.equal(changes.frontmatter("Paragraph\n---\ntags: [status/check/ai]\n---").yaml, "");
    assert.equal(compare("same", "same").verdict, "No remaining content difference");
});

test("one word, punctuation, link labels and mixed edits receive full review", () => {
    for (const [a, b] of [
        ["The hall is old.", "The hall is new."], ["Really?", "Really."],
        ["[[A]]", "[[B]]"], ["[[A|Port]]", "[[A|Ports]]"],
        ["[Port](old address)", "[Port](new address)"],
        ["# Port", "## Port"], ["`[[A|Port]]`", "`[[B|Port]]`"],
        ["```js\n[[A|Port]] %%note%%\n```", "```js\n[[B|Port]] %%note%%\n```"],
        ["> [!info]\n> My text", "> [!info]\n> New text"],
    ]) assert.equal(compare(a, b).verdict, "Full review", a);
    const mixed = compare("We sail to [[A|Port]].", "We sailed to [[B|Port]]. %% changed %%");
    assert.deepEqual(mixed.badges.sort(), ["Comments", "Link wording or destinations"]);
    assert.equal(mixed.verdict, "Full review");
    const parts = changes.words("We sail to Port.", "We sailed to Port.");
    assert.deepEqual(parts[1].filter(p => p.changed).map(p => p.text), ["sailed"]);
});

test("link-only changes retain destinations and exact displayed wording", () => {
    for (const [a, b] of [
        ["Port", "[[Port]]"], ["[[Port]]", "Port"], ["[[Old#A|Port]]", "[[New#^b|Port]]"],
        ["[Port](https://old/item(2))", "[Port](https://new/item(3))"],
        ["<https://example.org>", "[https://example.org](https://example.org)"],
        ["[[#Port]]", "Port"], ["[[Folder/Port#Hall]]", "Folder/Port > Hall"],
        ["| [[Old\\|Port]] |", "| [[New\\|Port]] |"],
    ]) assert.equal(compare(a, b).verdict, "Links only", a);
    const [hunk] = compare("[[Old#A|Port]]", "[[New#B|Port]]").groups[0].hunks;
    assert.equal(hunk.links[0].before[0].target, "Old#A");
    assert.equal(hunk.links[0].after[0].target, "New#B");
    assert.equal(compare("[[A|Port]] %%old%%", "[[B|Port]] %%new%%").verdict, "Links + Comments");
});

test("ordinary comments and conditional visibility", () => {
    for (const [a,b] of [
        ["# Note\nFact.", "# Note\nFact.\n\n%% Sources:\n- [[X]]\n%%"],
        ["Fact.", "Fact. %% aside %%"],
        ["Fact.\n\nNext.", "Fact.\n\n%% aside %%\n\nNext."],
        ["Sails %%old%% east.", "Sails %%new%% east."],
        ["Janet sails east.", "Janet %%note%% sails east."],
        ["First.\n%%same%%\nSecond.", "First.\nSecond.\n%%same%%"],
    ]) assert.equal(compare(a, b).verdict, "Comment only", b);
    assert.equal(compare("A fact.", "%%A fact.%%").verdict, "Full review");
    const wrap = (gate, content) => "%%^" + gate + "%% " + content + " %%^End%%";
    for (const [a, b] of [
        [wrap("Date:1748", "Fact"), wrap("Date:1748b", "Fact")],
        [wrap("Campaign:dufr", "Fact"), wrap("Campaign:clee", "Fact")],
        ["Fact", wrap("Campaign:none", "Fact")],
        [wrap("Campaign:none", "Fact"), wrap("Campaign:dufr", "Fact")],
        [wrap("Campaign:dufr", "Old"), wrap("Campaign:dufr", "New")],
    ]) assert.equal(compare(a, b).verdict, "Full review");
    assert.equal(compare(wrap("Campaign:none", "Old"), wrap("Campaign:none", "New")).verdict, "Behind the Curtain");
    const gated = compare("%%^Campaign:dufr%%\nOld.\n%%^End%%", "%%^Campaign:dufr%%\nNew.\n%%^End%%");
    assert.deepEqual(gated.groups[0].hunks[0].scopes, ["Campaign:dufr"]);
    for (const bad of ["%%^Other%% text %%^End%%", "%%^Date:1748a%% nope %%^End%%", "%%unfinished"])
        assert.throws(() => compare("Fact.", bad));
});

test("Markdown reference links keep their destinations and embedded references receive full review", () => {
    const linked = (body, dest) => body + "\n\n[port]: " + dest;
    assert.equal(compare("Home", linked("[Home][port]", "/old")).verdict, "Links only");
    assert.equal(compare(linked("[Home][port]", "/old"), linked("[Home][port]", "/new")).verdict, "Links only");
    assert.equal(compare(linked("[Home][port]", "/old"), linked("[Ports][port]", "/new")).verdict, "Full review");
    const embedded = compare(linked("![Map][port]", "/old.png"), linked("![Map][port]", "/new.png"));
    assert.equal(embedded.verdict, "Full review");
    assert.ok(embedded.badges.includes("Embeds"));
});

test("embeds, persistent blocks, generated headers, and metadata", () => {
    for (const [a, b] of [
        ["[[Map]]", "![[Map]]"], ["![[Map|100]]", "![[Map|200]]"],
        ["![[Note#A]]", "![[Note#B]]"], ["![Map](one.jpg)", "![Map](two.jpg)"],
    ]) assert.ok(compare(a, b).badges.includes("Embeds"), b);
    for (const name of ["Metadata:map:v1", "Metadata:map:v2", "povNotes:v1", "Lint"]) {
        const block = text => "# N\n\n%%^" + name + "%%\n" + text + "\n%%^End%%\n";
        assert.equal(compare(block("old"), block("new")).verdict, name);
    }
    assert.equal(compare("# N\n> [!taelgar-header]\n> A", "# N\n> [!taelgar-header]\n> B").verdict, "Generated header");
    const metadata = changes.compare("---\nname: Old\n---\nX", "---\nname: New\ntags: [status/check/ai]\n---\nX", fixtureYaml);
    assert.equal(metadata.verdict, "Frontmatter");
    assert.doesNotMatch(JSON.stringify(metadata.groups), /status\/check\/ai/);
    const secret = "%%SECRET DM text%%";
    const safe = changes.safeSource(front("text " + secret)).replace("reference", "reference, " + tag);
    assert.doesNotMatch(safe, /DM text/);
    assert.equal(changes.compare(safe, changes.safeSource(safe), fixtureYaml).verdict, "No remaining content difference");
    const yaml = changes.safeSource("---\nwhere: Hidden  ##secret\n---\nFact.");
    assert.match(yaml, /###secret\[v2:/);
    assert.doesNotMatch(yaml, /Hidden/);
});

function repo(t) {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), "ai-review-"));
    t.after(() => fs.rmSync(root, {recursive: true, force: true}));
    const git = (...args) => execFileSync("git", ["-c", "core.hooksPath=/dev/null", ...args], {cwd: root, encoding: "utf8"}).trim();
    git("init", "-q", "-b", "main");
    git("config", "user.name", "Review Test");
    git("config", "user.email", "review@example.invalid");
    const write = (p, source) => fs.writeFileSync(path.join(root, p), source);
    const commit = message => { git("add", "-A"); git("commit", "-qm", message); return git("rev-parse", "HEAD"); };
    const h = helper("AIReviewHistory");
    const baseline = async p => h.baseline(root, await h.head(root), p, tagged);
    return {root, git, write, commit, baseline};
}

test("cumulative Git baseline includes opening edit, later commits, and saved working tree", async t => {
    const {git, write, commit, baseline, root} = repo(t);
    const p = "A [literal] 'name'.md";
    write(p, front("Original"));
    const parent = commit("before");
    write(p, front("Opening", tag));
    const opening = commit("open");
    write(p, front("Committed later", tag));
    commit("later");
    write(p, front("Staged", tag));
    git("add", "--", p);
    write(p, front("Saved later", tag));
    const b = await baseline(p);
    assert.equal(b.revision, parent);
    assert.equal(b.opened, opening);
    assert.equal(b.source, front("Original"));
    assert.equal(changes.compare(b.source, fs.readFileSync(path.join(root, p), "utf8"), fixtureYaml).groups[0].hunks[0].after[0], "Saved later");

    write(p, front("Human reviewed"));
    const reviewed = commit("closed");
    write(p, front("Reopened", tag));
    assert.equal((await baseline(p)).opened, "working copy");
    const reopened = commit("reopened");
    assert.equal((await baseline(p)).revision, reviewed);
    assert.equal((await baseline(p)).opened, reopened);
});

test("unborn, untracked, created tagged, and staged and committed renames", async t => {
    const {git, write, commit, baseline} = repo(t);
    write("Old.md", front("Before"));
    assert.equal((await baseline("Old.md")).kind, "new");
    const initial = commit("root");
    write("Untracked.md", front("New", tag));
    assert.equal((await baseline("Untracked.md")).kind, "new");
    write("Old.md", front("After", tag));
    const opened = commit("added and opened");
    assert.equal((await baseline("Untracked.md")).opened, opened);
    git("mv", "Old.md", "New.md");
    assert.equal((await baseline("New.md")).revision, initial);
    commit("rename");
    const b = await baseline("New.md");
    assert.equal(b.path, "Old.md");
    assert.equal(b.opened, opened);
});

test("a first-parent merge opens review when the incoming branch carries the tag", async t => {
    const {git, write, commit, baseline} = repo(t);
    write("Page.md", front("Before"));
    commit("before");
    git("checkout", "-qb", "side");
    write("Page.md", front("Changed", tag));
    commit("opened on side");
    git("checkout", "-q", "main");
    write("Other.md", "Unrelated");
    const parent = commit("main");
    git("merge", "-q", "--no-ff", "side", "-m", "merge");
    const b = await baseline("Page.md");
    assert.equal(b.revision, parent);
    assert.equal(b.opened, git("rev-parse", "HEAD"));
});

test("a shallow boundary cannot turn an unknown baseline into a new note", async t => {
    const {root, git, write, commit} = repo(t);
    write("Page.md", front("Before"));
    commit("before");
    write("Page.md", front("Changed", tag));
    commit("opened");
    const copy = path.join(root, "shallow");
    git("clone", "-q", "--depth=1", "file://" + root, copy);
    const h = helper("AIReviewHistory");
    await assert.rejects(h.baseline(copy, await h.head(copy), "Page.md", tagged));
});
