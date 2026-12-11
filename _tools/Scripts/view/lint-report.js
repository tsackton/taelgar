// Lint reports use exact frontmatter tags from Obsidian's live metadata cache.
const values = v => v == null ? [] : Array.isArray(v) ? v : typeof v.array === "function" ? v.array() : [v];
const noteTags = p => values(p.file.frontmatter?.tags).flatMap(t => String(t).toLowerCase().split(/[#,\s]+/));
const has = (p, tag) => noteTags(p).includes(tag);
function collectPages() {
    const pages = [];
    const byPath = new Map();
    for (const file of dv.app.vault.getMarkdownFiles()) {
        const frontmatter = dv.app.metadataCache.getFileCache(file)?.frontmatter;
        if (!frontmatter) continue;
        const page = {name: frontmatter.name, aliases: frontmatter.aliases, lintVersion: frontmatter.lintVersion,
            file: {path: file.path, name: file.basename, folder: file.parent?.path ?? "", frontmatter}, backlinkCount: 0};
        if (!has(page, "status/check/lint")) continue;
        pages.push(page);
        byPath.set(file.path, page);
    }
    // Each source file contributes one backlink, even if it links to a target more than once.
    for (const destinations of Object.values(dv.app.metadataCache.resolvedLinks)) {
        for (const path of Object.keys(destinations)) {
            const page = byPath.get(path);
            if (page) page.backlinkCount++;
        }
    }
    return pages;
}

const category = rule => {
    if (/^(pronunciation\.|metadata\.(names(?:_|\.)|pronunciation|language)|correctness\.name(?:$|_))/.test(rule)) return "names";
    if (/^(correctness\.|temporal\.)/.test(rule) || /(?:conflict|mismatch|chronology)/.test(rule)) return "conflicts";
    if (/^coverage\.(established_fact_missing|later_material_change)/.test(rule)) return "coverage";
    return "other";
};
const parse = text => {
    // A proposed passage can contain a complete Date block, a heading, or a task.
    // Use the original lines for display and only unfenced lines for structure.
    const lines = text.split(/\r?\n/);
    let fence = "";
    const structure = lines.map(line => {
        const marker = line.match(/^\s*(`{3,}|~{3,})(.*)$/);
        if (fence) {
            if (marker && marker[1].startsWith(fence) && !marker[2].trim()) fence = "";
            return "";
        }
        if (marker) {
            fence = marker[1];
            return "";
        }
        return line.trimEnd();
    });
    const starts = structure.flatMap((line, i) => line === "%%^Lint%%" ? [i] : []);
    if (starts.length !== 1) return {findings: [], problem: starts.length ? "Multiple Lint blocks" : "Missing or incomplete Lint block"};
    const end = structure.indexOf("%%^End%%", starts[0] + 1);
    if (end < 0) return {findings: [], problem: "Missing or incomplete Lint block"};
    const headings = structure.flatMap((line, i) => i > starts[0] && i < end && line === "### Open findings" ? [i] : []);
    if (headings.length !== 1) return {findings: [], problem: "Missing or repeated Open findings heading"};
    const next = structure.findIndex((line, i) => i > headings[0] && /^#{1,3}\s/.test(line));
    const limit = next >= 0 ? Math.min(next, end) : end;
    const tasks = [];
    for (let i = headings[0] + 1; i < limit; i++) {
        if (/^- \[[ xX]\] /.test(structure[i])) tasks.push(i);
    }
    const findings = tasks.flatMap((i, n) => {
        if (!structure[i].startsWith("- [ ] ")) return [];
        const body = lines.slice(i, tasks[n + 1] ?? limit).join("\n").slice(6).trim();
        const match = body.match(/^\*\*(Error|Warning|Suggestion)\s*[—–-]\s*([^:*]+):\*\*\s*([\s\S]*)/i);
        if (!match) return {severity: "unknown", rule: "Unparsed finding", category: "other", text: body};
        const rule = match[2].trim();
        return {severity: match[1].toLowerCase(), rule, category: category(rule), text: match[3].trim()};
    });
    const problem = !findings.length ? "No open tasks found" : findings.some(f => f.severity === "unknown") ? "Unrecognized finding format" : "";
    return {findings, problem};
};
Object.assign(input, {has, collectPages, parse});
