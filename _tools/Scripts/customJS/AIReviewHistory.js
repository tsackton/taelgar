class AIReviewHistory {
    constructor() {
        this.baselines = new Map();
    }

    git(root, args) {
        const {execFile} = window.require("child_process");
        return new Promise((resolve, reject) => {
            execFile("git", ["--no-optional-locks", "--literal-pathspecs", ...args],
                {cwd: root, encoding: "utf8", timeout: 20000, maxBuffer: 24 * 1024 * 1024},
                (error, stdout) => error ? reject(error) : resolve(stdout));
        });
    }

    async head(root) {
        try {
            return (await this.git(root, ["rev-parse", "--verify", "-q", "HEAD"])).trim();
        } catch (error) {
            if (error.code !== 1) throw error;
            await this.git(root, ["rev-parse", "--git-dir"]);
            return null; // A repository with no commits.
        }
    }

    async blob(root, revision, path) {
        const entry = await this.git(root, ["ls-tree", "-z", revision, "--", path]);
        if (!entry) return null;
        const match = /^100[0-7]{3} blob ([a-f0-9]+)\t/.exec(entry);
        if (!match) throw new Error("The historical path is not a regular file.");
        return this.git(root, ["cat-file", "blob", match[1]]);
    }

    async renamedFrom(root, revisions, path) {
        // Rename detection needs the whole tree, including the old path.
        const output = await this.git(root, ["diff", "--no-ext-diff", "--no-textconv", "-M",
            "--diff-filter=R", "--name-status", "-z", ...revisions, "--"]);
        const fields = output.split("\0");
        for (let i = 0; i + 2 < fields.length; i += 3) {
            if (fields[i + 2] === path) return fields[i + 1];
        }
        return null;
    }

    async baseline(root, head, path, tagged) {
        if (!head) return {kind: "new", opened: "working copy", source: ""};
        const key = JSON.stringify([root, head, path]);
        if (this.baselines.has(key)) return this.baselines.get(key);
        let oldPath = path;
        let source = await this.blob(root, head, path);
        if (source === null) {
            oldPath = await this.renamedFrom(root, ["--cached", head], path);
            if (!oldPath) return {kind: "new", opened: "working copy", source: ""};
            source = await this.blob(root, head, oldPath);
        }
        const result = tagged(source)
            ? await this.walk(root, head, oldPath, tagged)
            : {kind: "existing", revision: head, opened: "working copy", path: oldPath, source};
        // Staged renames can change without a commit. Cache only committed path lookups.
        if (path === oldPath) {
            if (this.baselines.size >= 200) this.baselines.delete(this.baselines.keys().next().value);
            this.baselines.set(key, result);
        }
        return result;
    }

    async walk(root, revision, path, tagged) {
        // Jump between path changes, always comparing against the actual first parent.
        // Reading the commit object also distinguishes a shallow boundary from a root.
        while (revision) {
            const log = await this.git(root, ["log", "--first-parent", "--full-history", "-12",
                "--format=%H", revision, "--", path]);
            if (!log.trim()) break;
            for (const opened of log.trim().split("\n")) {
                const commit = await this.git(root, ["cat-file", "-p", opened]);
                const parent = /^parent ([a-f0-9]+)$/m.exec(commit.split("\n\n", 1)[0])?.[1];
                if (!parent) return {kind: "new", opened, source: ""};
                let source = await this.blob(root, parent, path);
                let oldPath = path;
                if (source === null) {
                    oldPath = await this.renamedFrom(root, [parent, opened], path);
                    if (!oldPath) return {kind: "new", opened, source: ""};
                    source = await this.blob(root, parent, oldPath);
                }
                if (!tagged(source)) return {kind: "existing", revision: parent, opened, path: oldPath, source};
                revision = parent;
                if (oldPath !== path) {
                    path = oldPath;
                    break; // The rest of this page of history belongs to the newer path.
                }
            }
        }
        throw new Error("The start of the current tag run could not be identified.");
    }
}
