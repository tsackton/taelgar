const created = input.kind === "created";
if (!created && input.kind !== "modified") throw new Error("Unknown recent activity view");

const windows = [[1, "Today"], [7, "Last 7 days"], [14, "Last 14 days"], [30, "Last 30 days"], [90, "Last 90 days"]];
const now = new Date();
const cutoffs = windows.map(([days]) => {
    const midnight = new Date(now);
    midnight.setHours(0, 0, 0, 0);
    midnight.setDate(midnight.getDate() - days + 1);
    return midnight.getTime();
});
const format = new Intl.DateTimeFormat(undefined, {dateStyle: "medium", timeStyle: "short"});
const stamp = millis => Number.isFinite(millis) && millis > 0 ? format.format(millis) : "";
function activityFor(file, git) {
    if (!git) return {timestamp: created ? file.stat.ctime : file.stat.mtime, state: "Local file time"};
    const path = git.prefix + file.path;
    const work = git.working.get(path);
    const tracked = git.history.get(work?.rename ? work.from : path);
    if (work && (!created || work.added)) {
        return {timestamp: created ? file.stat.ctime : file.stat.mtime, state: work.state,
            action: work.added ? "Addition" : work.rename ? "Rename" : "Edit",
            commit: work.added ? null : tracked?.last};
    }
    const commit = created ? tracked?.added : tracked?.last;
    if (commit) return {timestamp: commit.time, state: "Committed", action: created ? "Added" : tracked.kind, commit};
}

function render(git) {
    const rows = [];
    for (const file of dv.app.vault.getMarkdownFiles()) {
        const path = file.path, parts = path.split("/"), folders = parts.slice(0, -1);
        if (folders.some(folder => /^[_.]/.test(folder)) || folders[0] === "assets"
            || /^Worldbuilding\/Agentic Review\//.test(path) || /^(?:AGENTS|SKILLS)\.md$/i.test(parts.at(-1))) continue;
        const activity = activityFor(file, git), timestamp = activity?.timestamp;
        if (!Number.isFinite(timestamp) || timestamp < cutoffs.at(-1) || timestamp > now.getTime()) continue;
        const fm = dv.app.metadataCache.getFileCache(file)?.frontmatter || {};
        const tags = Array.isArray(fm.tags) ? fm.tags : String(fm.tags ?? "").split(/[,\s]+/);
        const statuses = tags.filter(tag => typeof tag === "string" && /^#?status\//i.test(tag))
            .map(tag => tag.replace(/^#?status\//i, ""));
        const files = activity.commit?.files;
        const commitSize = activity.state !== "Committed" ? "Uncommitted" : files === 1 ? "1" : files <= 10 ? "2–10" : "11+";
        rows.push({
            path, name: fm.name || file.basename, aliases: fm.aliases || [], folder: folders.join("/"), timestamp,
            windows: windows.filter((_, i) => timestamp >= cutoffs[i]).map(([days]) => String(days)),
            source: path.startsWith("Worldbuilding/Chats and Emails/") ? "correspondence" : "content",
            date: stamp(timestamp), state: activity.state, action: activity.action, statuses, commitSize,
            commit: activity.commit ? activity.commit.hash + " · " + (activity.commit.subject || "(no subject)") +
                " (" + files + (files === 1 ? " Markdown file)" : " Markdown files)") : "",
        });
    }
    const columns = [["date", created ? "Added" : "Changed"]];
    const filters = [
        {key: "windows", label: "Time window", required: true, defaultValue: "14",
            options: windows.map(([days, label]) => ({value: String(days), label}))},
        {key: "source", label: "Notes", defaultValue: "content", options: [
            {value: "content", label: "Vault content"}, {value: "correspondence", label: "Worldbuilding chats and emails"}]},
    ];
    if (git) {
        columns.push(["state", "State"], ["action", "Change"], ["commit", created ? "Addition commit" : "Latest commit in window"]);
        filters.push({key: "state", label: "Git state"});
        filters.push({key: "commitSize", label: "Markdown files in activity commit",
            options: ["1", "2–10", "11+", "Uncommitted"].map(value => ({value, label: value}))});
    } else {
        columns[0][1] = created ? "File created" : "File modified";
        dv.paragraph("Git history is unavailable here. Showing local file times from this device.");
    }
    columns.push(["statuses", "Open status"]);
    return dv.view("_tools/Scripts/view/review-queue", {
        id: created ? "recent-created" : "recent-modified", rows, filters, excludeGames: true,
        columns: columns.map(([key, label]) => ({key, label})),
        order: {key: "timestamp", label: "Newest first"},
        emptyText: "No matching notes in the last 90 days.",
    });
}

const helpers = {};
return dv.view("_tools/Scripts/view/activity-history", helpers)
    .then(() => helpers.gitActivity(cutoffs.at(-1))).catch(() => null).then(render);
