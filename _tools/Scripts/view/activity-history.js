// Read a single branch-wide activity window. The current paths in this map
// survive moves; a deletion followed by an addition starts a new file lifetime.
function readLog(output, prefix) {
    const fields = output.split("\0"), history = new Map();
    let commit, changes = [];
    function apply() {
        if (commit) commit.files = changes.length; // One name-status record per Markdown change, including each rename.
        const moved = new Map();
        for (const {type, from} of changes) {
            if (type === "R" || type === "C") moved.set(from, history.get(from));
        }
        for (const {type, from} of changes) if (type === "R" || type === "D") history.delete(from);
        for (const {type, from, to} of changes) {
            if (type === "D" || !to.startsWith(prefix) || !/\.md$/i.test(to)) continue;
            let added = history.get(to)?.added;
            if (type === "A" || type === "C") added = commit;
            if (type === "R") added = moved.get(from)?.added;
            history.set(to, {added, last: commit, kind: {A: "Added", C: "Copied", R: "Renamed"}[type] || "Edited"});
        }
        changes = [];
    }
    for (let i = 0; i < fields.length;) {
        const field = fields[i++].replace(/^\n/, "");
        if (!field) continue;
        if (/^commit:\d+$/.test(field)) {
            apply();
            commit = {time: Number(field.slice(7)) * 1000, hash: fields[i++], subject: fields[i++]};
            continue;
        }
        if (!commit || !/^[ACDMRT]\d*$/.test(field)) throw Error("Invalid Git history record");
        const type = field[0], from = fields[i++];
        const to = type === "R" || type === "C" ? fields[i++] : from;
        if (!from || !to) throw Error("Incomplete Git history record");
        changes.push({type, from, to});
    }
    apply();
    return history;
}

function readStatus(output) {
    const fields = output.split("\0"), working = new Map();
    for (let i = 0; i < fields.length;) {
        const record = fields[i++];
        if (!record) continue;
        const xy = record.slice(0, 2), to = record.slice(3);
        if (record[2] !== " " || !to) throw Error("Invalid Git status record");
        const move = /[RC]/.test(xy);
        const from = move ? fields[i++] : to; // Porcelain v1 -z puts the destination first.
        const untracked = xy === "??", added = untracked || xy[0] === "A" || xy[0] === "C";
        let state = "Working tree";
        if (untracked) state = "Untracked";
        else if (xy[0] !== " ") state = xy[1] === " " ? "Staged" : "Staged and working";
        working.set(to, {from, state, added, rename: xy.includes("R")});
    }
    return working;
}

function gitActivity(cutoff) {
    const root = dv.app.vault.adapter?.getBasePath?.();
    if (!root || typeof window === "undefined" || !window.require) return Promise.resolve(null);
    const {execFile} = window.require("child_process");
    const git = args => new Promise((resolve, reject) => {
        execFile("git", ["--no-pager", "--no-optional-locks", "-c", "log.showSignature=false", ...args],
            {cwd: root, encoding: "utf8", timeout: 10000, maxBuffer: 24 * 1024 * 1024},
            (error, stdout) => error ? reject(error) : resolve(stdout));
    });
    // Resolve the revision first so concurrent commits cannot change a cached result.
    return Promise.all([
        git(["rev-parse", "--show-prefix", "--is-shallow-repository", "--revs-only", "HEAD"]),
        git(["status", "--porcelain=v1", "-z", "--untracked-files=all", "--renames", "--", "*.md"]),
    ]).then(([info, status]) => {
        const [prefix, shallow, head] = info.split("\n");
        if (shallow !== "false") throw Error("Full Git history unavailable");
        const working = readStatus(status);
        if (!head) return {history: new Map(), working, prefix};
        if (!/^[a-f0-9]{40,64}$/.test(head)) throw Error("Invalid Git revision");
        const cacheKey = Symbol.for("taelgar.review.activityHistory.v1");
        const key = head + ":" + cutoff;
        let cache = dv.app.vault[cacheKey];
        if (!cache || cache.key !== key) {
            const history = git(["log", "--first-parent", "--diff-merges=first-parent", "--reverse",
                "--since=@" + Math.floor(cutoff / 1000), "--format=format:%x00commit:%ct%x00%h%x00%s%x00",
                "--name-status", "--find-renames", "--no-ext-diff", "--no-textconv", "-z", head, "--", "*.md"])
                .then(output => readLog(output, prefix));
            cache = {key, history};
            dv.app.vault[cacheKey] = cache;
            history.catch(() => { if (dv.app.vault[cacheKey] === cache) delete dv.app.vault[cacheKey]; });
        }
        return cache.history.then(history => ({history, working, prefix}));
    });
}

input.gitActivity = gitActivity;
