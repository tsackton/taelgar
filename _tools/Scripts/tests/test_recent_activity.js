const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const {execFileSync} = require("node:child_process");
const test = require("node:test");

const script = fs.readFileSync(path.join(__dirname, "../view", "recent-activity.js"), "utf8");
const today = new Date(2026, 10, 2, 12); // Around the fall clock change in US time zones.
const daysAgo = (days, hour = 12) => new Date(2026, 10, 2 - days, hour).getTime();
class FixedDate extends Date {
    constructor(...args) { super(...(args.length ? args : [today.getTime()])); }
}
const file = (path, ctime, mtime) => ({path, basename: path.split("/").pop().slice(0,-3), stat: {ctime, mtime}});
const live = [
    file("People/B.md", daysAgo(0, 9), daysAgo(0, 10)),
    file("People/A.md", daysAgo(365), daysAgo(0, 11)),
    file("Gazetteer/Boundary.md", daysAgo(13, 0), daysAgo(13, 0)),
    file("Gazetteer/Outside.md", daysAgo(13, 0) - 1, daysAgo(13, 0) - 1),
    file("Gazetteer/Old.md", daysAgo(90), daysAgo(90)),
    file("People/Future.md", daysAgo(-1), daysAgo(-1)),
    file("Worldbuilding/Chats and Emails/Letter.md", daysAgo(1), daysAgo(1)),
    ...["_vault/Note Status.md", "_sessions/source.md", "_DM_/Private.md", "_dm_notes/Plan.md",
        "Campaigns/A/_generated/Recap.md", "Worldbuilding/Agentic Review/Draft.md",
        "assets/Table.md", "Background/Climate/AGENTS.md", "SKILLS.md", ".trash/Old.md"]
        .map(name => file(name, daysAgo(0, 9), daysAgo(0, 9))),
];

async function rows(kind, git = null) {
    let result;
    const dv = {
        app: {vault: {getMarkdownFiles: () => live}, metadataCache: {getFileCache: f =>
            ({frontmatter: f.basename === "A" ? {name: "Alternate name", tags: ["person", "status/stub"]} : {}})}},
        paragraph: text => { assert.match(text, /local file times/); },
        view: async (view, config) => {
            if (view === "_tools/Scripts/view/activity-history") config.gitActivity = async () => git;
            else { assert.equal(view, "_tools/Scripts/view/review-queue"); result = config; }
        },
    };
    await new Function("dv", "input", "Date", script)(dv, {kind}, FixedDate);
    return result;
}

test("creation and modification use independent local file times", async () => {
    const modified = await rows("modified"), created = await rows("created");
    assert.deepEqual(modified.order, {key: "timestamp", label: "Newest first"});
    assert.equal(created.order.key, "timestamp");
    const a = modified.rows.find(r => r.path === "People/A.md");
    assert.equal(a.name, "Alternate name");
    assert.deepEqual(a.statuses, ["stub"]);
    assert.equal(a.timestamp, daysAgo(0,11));
    assert(!created.rows.some(r => r.path === a.path));
    assert.equal(created.rows.find(r=>r.path === "People/B.md").timestamp, daysAgo(0,9));
});

test("local calendar boundaries, correspondence and scope are explicit", async () => {
    const {rows: notes, filters} = await rows("modified");
    assert.equal(notes.length,5);
    assert.deepEqual(notes.find(r => r.name === "Boundary").windows, ["14","30","90"]);
    assert.deepEqual(notes.find(r => r.name === "Outside").windows, ["30","90"]);
    assert.equal(notes.find(r => r.name === "Letter").source, "correspondence");
    assert.equal(filters.find(f=>f.key==="windows").defaultValue, "14");
    assert.equal(filters.find(f=>f.key==="source").defaultValue, "content");
    assert(!notes.some(r => /\b(?:Old|Future|Private|Draft)\.md$/.test(r.path)));
});

test("desktop history preserves additions across renames and separates current work", async t => {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), "taelgar-activity-"));
    t.after(() => fs.rmSync(root, {recursive: true, force: true}));
    function git(args, days = 0) {
        const date = new Date(daysAgo(days)).toISOString();
        return execFileSync("git", args, {cwd:root, encoding:"utf8",
            env:{...process.env, GIT_AUTHOR_DATE:date, GIT_COMMITTER_DATE:date}});
    }
    git(["init", "-q"]); git(["config", "user.name", "Review test"]); git(["config", "user.email", "test@example.org"]);
    fs.mkdirSync(path.join(root, "People"));
    fs.writeFileSync(path.join(root, "People", "Old.md"), "An older note.\n");
    git(["add", "."]); git(["commit", "-qm", "Before the window"], 125);
    fs.writeFileSync(path.join(root, "People", "B.md"), "A new note.\n");
    fs.writeFileSync(path.join(root, "People", "Other.md"), "Another note.\n");
    git(["add", "."]); git(["commit", "-qm", "Add two people"], 7);
    git(["mv", "People/Old.md", "People/A.md"]); git(["commit","-qm","Move the older person"], 5);
    git(["mv", "People/Other.md", "People/Future.md"]);
    fs.mkdirSync(path.join(root, "Gazetteer")); fs.writeFileSync(path.join(root, "Gazetteer", "Boundary.md"), "New.\n");
    const helpers = {}, vault = {adapter:{getBasePath:()=>root}};
    let logReads = 0;
    const win = {require: () => ({execFile: (cmd, args, opts, cb) => {
        if (args.includes("log")) logReads++;
        return require("node:child_process").execFile(cmd,args,opts,cb);
    }})};
    const history = fs.readFileSync(path.join(__dirname, "../view", "activity-history.js"), "utf8");
    new Function("dv","input","window",history)({app:{vault}},helpers,win);
    const snapshots = await Promise.all([helpers.gitActivity(daysAgo(89,0)),helpers.gitActivity(daysAgo(89,0))]);
    assert.equal(logReads,1);
    const snapshot = snapshots[0];
    assert(!snapshot.history.get("People/A.md").added);
    assert.equal(snapshot.history.get("People/A.md").last.subject, "Move the older person");
    assert.equal(snapshot.working.get("People/Future.md").from, "People/Other.md");
    const additions = (await rows("created",snapshot)).rows;
    assert(!additions.some(r=>r.name === "Alternate name"));
    const b = additions.find(r=>r.name === "B");
    assert.equal(b.timestamp, daysAgo(7)); assert.equal(b.commitSize, "2–10");
    assert.equal(additions.find(r=>r.name === "Future").timestamp, daysAgo(7));
    assert.equal(additions.find(r=>r.name === "Boundary").state,"Untracked");
    const changed = (await rows("modified", snapshot)).rows;
    const a = changed.find(r=>r.name === "Alternate name");
    assert.equal(a.action, "Renamed"); assert.equal(a.timestamp, daysAgo(5));
});
