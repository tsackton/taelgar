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
// Preserve line numbers for callers that apply their own visibility rules.
function prepare(markdown) {
    const lines = String(markdown ?? "").replace(/^\uFEFF/, "").split(/\r?\n/);
    let start = 0;
    if (/^---[ \t]*$/.test(lines[0])) {
        start = lines.findIndex((line, i) => i > 0 && /^(?:---|\.\.\.)[ \t]*$/.test(line)) + 1;
        if (!start) start = lines.length;
    }
    const blank = text => text.replace(/[^\n]/g, " ");
    let fence = "";
    const masked = lines.map((line, i) => {
        if (i < start) return "";
        const marker = line.match(/^(?: {0,3}>[ \t]?)* {0,3}(`{3,}|~{3,})(.*)$/);
        if (fence) {
            if (marker && marker[1].startsWith(fence) && !marker[2].trim()) fence = "";
            return "";
        }
        if (marker) {
            fence = marker[1];
            return "";
        }
        return line.replace(/(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)/g, blank);
    }).join("\n").replace(/<!--[\s\S]*?(?:-->|$)/g, blank).split("\n");
    const markers = new Map();
    const lastContent = lines.findLastIndex(line => line.trim());
    let comment = false;
    // Keep reminders for the evidence queues, but never count a task or display
    // a link in a comment as part of a finding. Preserve fenced proposals.
    const structure = masked.map((line, i) => {
        let begin = comment ? 0 : -1;
        const hide = end => {
            const spaces = " ".repeat(end - begin);
            lines[i] = lines[i].slice(0, begin) + spaces + lines[i].slice(end);
            line = line.slice(0, begin) + spaces + line.slice(end);
        };
        for (const token of line.matchAll(/%%\^([^%\n]+)%%|%%/g)) {
            if (!token[1]) {
                if (comment) hide(token.index + 2);
                else begin = token.index;
                comment = !comment;
            } else if (!comment && /^ {0,3}$/.test(line.slice(0, token.index)) && lines[i].trim() === token[0]) {
                markers.set(i, token[1].trim().toLowerCase());
            }
        }
        if (comment) hide(lines[i].length);
        return line;
    });
    return {lines, masked, markers, structure, lastContent};
}

function readReport({lines, structure, markers, lastContent}) {
    const fail = problem => ({findings: [], problem});
    const starts = [...markers].filter(([, name]) => name === "lint");
    if (starts.length !== 1) return fail(starts.length ? "Multiple Lint blocks" : "Missing or incomplete Lint block");
    const start = starts[0][0];
    const headings = [], tasks = [];
    let depth = 0, end = -1;
    for (let i = 0; i < lines.length; i++) {
        if (i === start && depth) return fail("Lint block overlaps another block");
        if (markers.has(i)) {
            depth += markers.get(i) === "end" ? -1 : 1;
            if (depth < 0) return fail("Unmatched End marker");
            if (i > start && !depth) { end = i; break; }
        } else if (i > start && depth === 1) {
            if (/^\s*#{1,6}(?:\s|$)/.test(structure[i])) headings.push(i);
            if (/^\s*(?:[-+*]|\d+[.)])\s+\[[^\]]?\]/.test(structure[i])) tasks.push(i);
        }
    }
    if (end < 0) return fail("Missing or incomplete Lint block");
    if (end !== lastContent) return fail("Content follows the Lint block");
    const open = headings.filter(i => structure[i].trim() === "### Open findings");
    if (open.length !== 1) return fail("Missing or repeated Open findings heading");
    const limit = headings.find(i => i > open[0]) ?? end;
    const findings = [];
    let problem = "", indent;
    for (const [n, i] of tasks.entries()) {
        if (i <= open[0] || i >= limit) { problem = "Task outside Open findings"; continue; }
        if (/^\s*- \[[xX]\]/.test(structure[i])) continue;
        const match = lines[i].match(/^( {0,3})- \[ \][ \t]+\*\*(Error|Warning|Suggestion) [—–-] ([a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+):\*\*[ \t]+(\S.*)$/);
        if (!match) { problem = "Unrecognized finding format"; continue; }
        indent ??= match[1];
        if (indent !== match[1]) { problem = "Nested lint tasks"; continue; }
        const rule = match[3];
        // A proposed passage may itself contain complete headings, blocks or tasks.
        const tail = lines.slice(i + 1, Math.min(tasks[n + 1] ?? limit, limit));
        findings.push({severity: match[2].toLowerCase(), rule, category: category(rule),
            text: [match[4], ...tail].join("\n").trim(), line: i});
    }
    return {findings, start, problem: problem || (findings.length ? "" : "No open tasks found")};
}

const parse = text => readReport(prepare(text));
Object.assign(input, {has, collectPages, parse, prepare, readReport});
