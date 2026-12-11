// Used by Dataview review queues. Never render note Markdown in the queue itself.
const privatePath = path => /(?:^|\/)(?:_dm_|_dm_notes|\.secrets[^/]*)(?:\/|$)/i.test(path);
const privateWording = /\b(?:secret|private|dm[ -]?notes?|dm[ -]?only|nonpublic|not for players)\b|(?:^|[\[/])_dm(?:_|_notes)\//i;

// Keep delimiters in private headings and callouts so nested blocks close in order.
const hiddenLine = "\u0000";
function sharedLines({masked, markers}) {
    const lines = masked.join("\n")
        .replace(/%%\s*SECRET\b[\s\S]*?(?:%%|$)/gi, text => text.replace(/[^\n]/g, " ")).split("\n");
    const scopes = [];
    let privateHeading = 0, privateQuote = false;
    return lines.map((line, i) => {
        // Headings inside a structured comment cannot change the enclosing article's visibility.
        if (markers.has(i)) {
            if (markers.get(i) !== "end") scopes.push(privateHeading);
            else if (scopes.length) privateHeading = scopes.pop();
        }
        const heading = line.match(/^(#{1,6})\s+(.+)/);
        if (heading) {
            if (privateHeading && heading[1].length <= privateHeading) privateHeading = 0;
            if (!privateHeading && /^(?:DM\b|GM\b|Private\b|Secrets?\b)/i.test(heading[2])) privateHeading = heading[1].length;
        }
        if (!/^\s*>/.test(line)) privateQuote = false;
        if (/^\s*>\s*\[!(?:secret|dm|gm|private)\b/i.test(line)) privateQuote = true;
        return (privateHeading || privateQuote ? hiddenLine : "") + line;
    });
}

function readEvidence(markdown) {
    const document = reports.prepare(markdown);
    const lines = sharedLines(document);
    const report = reports.readReport(document);
    // The report reader owns any nested examples. Keep them out of article excerpts.
    const source = lines.slice(0, report.start).join("\n");
    const comments = [], visible = [], blocks = [];
    let povNotes = "", cursor = 0, laterChange = false;
    const laterChangeLinks = new Set();
    const hiddenAt = pos => source[source.lastIndexOf("\n", pos - 1) + 1] === hiddenLine;
    function content(raw) {
        const text = raw.split("\n").filter((line, i) => !line.startsWith(hiddenLine) && !(i === 0 && hiddenAt(cursor))).join("\n");
        if (!blocks.length) visible.push(text);
        else if (blocks.at(-1).pov) blocks.at(-1).text += text;
    }
    if (report.start !== undefined && !lines[report.start].startsWith(hiddenLine)) {
        for (const finding of report.findings) {
            if (finding.rule !== "coverage.later_material_change") continue;
            // Only link from the visible task header. Proposals and DM evidence stay in the report.
            const line = document.structure[finding.line];
            if (!line.trim() || lines[finding.line].startsWith(hiddenLine)) continue;
            laterChange = true;
            if (!privateWording.test(line)) {
                for (const link of line.matchAll(/\[\[[^\]\n]+\]\]/g)) laterChangeLinks.add(link[0]);
            }
        }
    }
    while (cursor < source.length) {
        const begin = source.indexOf("%%", cursor);
        if (begin === -1) { content(source.slice(cursor)); break; }
        content(source.slice(cursor, begin));
        const end = source.indexOf("%%", begin + 2);
        if (end === -1) break;
        cursor = end + 2;
        const token = source.slice(begin + 2, end).trim();
        const hidden = hiddenAt(begin) || token.includes(hiddenLine);
        if (/^\^End$/i.test(token)) {
            const block = blocks.pop();
            if (block?.pov && !privateWording.test(block.text)) {
                const coverage = block.text.match(/^\s*Temporal coverage:\s*(.+)$/im);
                if (coverage) povNotes = coverage[1].trim();
            }
        } else if (token.startsWith("^")) {
            blocks.push({pov: !hidden && !blocks.length && /^\^povNotes:v1$/i.test(token),
                text: ""});
        } else if (!hidden && !blocks.length && token && !/^(?:Sources?:|DM\b|Meta\b|Notes\s*$|SECRET)/i.test(token)
            && !privateWording.test(token)) {
            comments.push(token);
        }
    }
    return {comments, publicText: visible.join("\n").trim(), povNotes, laterChange, laterChangeLinks: [...laterChangeLinks].join(" ")};
}

function sourceLinks(text, notePath) {
    const links = new Map();
    for (const match of String(text ?? "").matchAll(/!?\[\[([^\]\n]+)\]\]/g)) {
        const [address, alias] = match[1].split("|");
        const [name] = address.split("#");
        if (!name || privatePath(name)) continue;
        const dest = dv.app.metadataCache.getFirstLinkpathDest(name, notePath);
        if (!dest || !/\.md$/i.test(dest.path) || privatePath(dest.path) || links.has(dest.path)) continue;
        links.set(dest.path, {path: dest.path, label: alias || dest.basename || name.split("/").pop()});
    }
    return [...links.values()];
}

const reports = {};
return dv.view("_tools/Scripts/view/lint-report", reports).then(() => {
    Object.assign(input, {readEvidence, sourceLinks, privatePath});
});
