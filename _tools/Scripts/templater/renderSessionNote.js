const COMPONENT_FILENAMES = [
    "01-session-info.md",
    "02-technical-updates.md",
    "03-narrative.md",
];
const SESSION_TEMPLATE_FRONTMATTER_KEY = "session-template";

function splitFrontmatter(text) {
    const lines = text.split(/\r?\n/);
    if (!lines.length || lines[0].trim() !== "---") {
        return { frontmatterText: "", bodyText: text };
    }

    for (let index = 1; index < lines.length; index += 1) {
        if (lines[index].trim() === "---") {
            return {
                frontmatterText: lines.slice(0, index + 1).join("\n"),
                bodyText: lines.slice(index + 1).join("\n"),
            };
        }
    }

    return { frontmatterText: "", bodyText: text };
}

function extractFrontmatterBody(frontmatterText) {
    if (!frontmatterText) {
        return "";
    }
    const lines = frontmatterText.split(/\r?\n/);
    if (lines.length < 2 || lines[0].trim() !== "---") {
        return "";
    }
    const bodyLines = lines.slice(1);
    if (bodyLines.length && bodyLines[bodyLines.length - 1].trim() === "---") {
        bodyLines.pop();
    }
    return bodyLines.join("\n");
}

function parseFrontmatterChunks(frontmatterText) {
    const body = extractFrontmatterBody(frontmatterText);
    if (!body.trim()) {
        return [];
    }

    const chunks = [];
    let currentChunk = null;
    for (const line of body.split(/\r?\n/)) {
        const keyMatch = line.match(/^([A-Za-z0-9_.-]+):(?:\s|$)/);
        if (keyMatch) {
            if (currentChunk) {
                chunks.push(currentChunk);
            }
            currentChunk = { key: keyMatch[1], lines: [line] };
            continue;
        }
        if (!currentChunk) {
            continue;
        }
        currentChunk.lines.push(line);
    }
    if (currentChunk) {
        chunks.push(currentChunk);
    }
    return chunks;
}

function stringifyFrontmatterChunks(chunks) {
    if (!chunks.length) {
        return "";
    }
    return ["---", ...chunks.flatMap((chunk) => chunk.lines), "---"].join("\n");
}

function stripWikilinks(text) {
    return String(text ?? "").replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (_match, target, alias) => {
        return String(alias || target || "").trim();
    });
}

function stripFrontmatterWikilinks(frontmatterText) {
    return stripWikilinks(frontmatterText);
}

function mergeFrontmatter(templateFrontmatterText, currentFrontmatterText) {
    const templateChunks = parseFrontmatterChunks(templateFrontmatterText);
    const currentChunks = parseFrontmatterChunks(currentFrontmatterText);
    const mergedChunks = [];
    const seenKeys = new Set();

    for (const chunk of templateChunks) {
        mergedChunks.push(chunk);
        seenKeys.add(chunk.key);
    }

    for (const chunk of currentChunks) {
        if (seenKeys.has(chunk.key)) {
            continue;
        }
        mergedChunks.push(chunk);
        seenKeys.add(chunk.key);
    }
    return stringifyFrontmatterChunks(mergedChunks);
}

function stripYamlScalar(value) {
    const trimmed = String(value ?? "").trim();
    if (!trimmed) {
        return "";
    }
    if ((trimmed.startsWith('"') && trimmed.endsWith('"')) || (trimmed.startsWith("'") && trimmed.endsWith("'"))) {
        return trimmed.slice(1, -1);
    }
    return trimmed;
}

function normalizeVaultPath(inputPath) {
    const normalized = String(inputPath ?? "").trim().replace(/\\/g, "/");
    if (!normalized) {
        throw new Error("Encountered an empty path while rendering the session note.");
    }

    if (!normalized.startsWith("/")) {
        return normalized;
    }

    const basePath = String(app.vault.adapter.basePath ?? "").trim().replace(/\\/g, "/");
    if (!basePath) {
        throw new Error(`Cannot resolve absolute vault path without adapter.basePath: ${normalized}`);
    }
    if (normalized === basePath) {
        return "";
    }
    if (normalized.startsWith(`${basePath}/`)) {
        return normalized.slice(basePath.length + 1);
    }
    throw new Error(`Path is outside the current vault: ${normalized}`);
}

function joinVaultPaths(...parts) {
    return parts
        .filter(Boolean)
        .map((part) => String(part).replace(/\\/g, "/").replace(/^\/+|\/+$/g, ""))
        .filter(Boolean)
        .join("/");
}

function normalizeSessionNumber(value) {
    const match = /^([0-9]+)(\.[0-9]+)?$/.exec(String(value ?? ""));
    if (!match) {
        throw new Error("Current note frontmatter must include a valid sessionNumber.");
    }
    return match[1].replace(/^0+(?=[0-9])/, "") + (match[2] ?? "");
}

function resolveTemplatePath(sessionTemplateValue) {
    const template = String(sessionTemplateValue ?? "").trim();
    if (!template) {
        throw new Error("Current note frontmatter must include session-template.");
    }
    if (template.includes("/") || template.includes("\\")) {
        return normalizeVaultPath(template);
    }
    return joinVaultPaths("_tools/Templates", "session-notes", template.endsWith(".md") ? template : `${template}.md`);
}

function extractSlots(markdownText, sourcePath) {
    const slots = Object.create(null);
    const lines = markdownText.split(/\r\n?|\n/);
    let open = null;
    function fail(reason, index) {
        throw new Error(reason + " in " + sourcePath + " at line " + (index + 1));
    }
    for (const [index, line] of lines.entries()) {
        const start = /^\s*<!--\s*SLOT:\s*([A-Za-z0-9._-]+)\s*-->(.*)$/.exec(line);
        if (start) {
            const [, name, rest] = start;
            if (open || Object.hasOwn(slots, name)) fail("Nested or duplicate slot " + name, index);
            if (!rest.trim()) {
                open = {name, index};
                continue;
            }
            const inline = /^(.*?)<!--\s*\/SLOT\s*-->\s*$/.exec(rest);
            if (!inline || /<!--\s*\/?SLOT\b/.test(inline[1])) fail("Malformed inline slot", index);
            slots[name] = inline[1];
        } else if (/^\s*<!--\s*\/SLOT\s*-->\s*$/.test(line)) {
            if (!open) fail("Unexpected slot end", index);
            slots[open.name] = lines.slice(open.index + 1, index).join("\n").replace(/^\n+|\n+$/g, "");
            open = null;
        } else if (/<!--\s*\/?SLOT\b/.test(line)) {
            fail("Malformed slot marker", index);
        }
    }
    if (open) fail("Unclosed slot " + open.name, open.index);
    return slots;
}

function mergeSlots(target, incoming, sourcePath) {
    for (const [slotName, slotBody] of Object.entries(incoming)) {
        if (Object.prototype.hasOwnProperty.call(target, slotName)) {
            throw new Error(`Slot '${slotName}' was defined more than once while loading ${sourcePath}.`);
        }
        target[slotName] = slotBody;
    }
}

function renderPlaceholders(text, slots) {
    const sourceText = String(text ?? "");
    const placeholderPattern = /\{([A-Za-z0-9._-]+)\}/g;
    const referencedSlots = new Set();
    let match = placeholderPattern.exec(sourceText);

    while (match) {
        referencedSlots.add(match[1]);
        match = placeholderPattern.exec(sourceText);
    }

    for (const slotName of referencedSlots) {
        if (slotName === "session.related_writings" && !Object.prototype.hasOwnProperty.call(slots, slotName)) {
            slots[slotName] = "";
        }
        if (!Object.prototype.hasOwnProperty.call(slots, slotName)) {
            throw new Error(`Template references unknown or missing slot '{${slotName}}'.`);
        }
    }

    return sourceText.replace(placeholderPattern, (_fullMatch, slotName) => slots[slotName]);
}

async function readVaultText(vaultPath, label) {
    const normalizedPath = normalizeVaultPath(vaultPath);
    const target = app.vault.getAbstractFileByPath(normalizedPath);
    if (!target || !target.path) {
        throw new Error(`${label} not found at ${normalizedPath}.`);
    }
    return app.vault.adapter.read(target.path);
}

function hasSessionContextToken(text) {
    return /<[^<>\n]+>/.test(String(text ?? ""));
}

function slotsContainSessionContextTokens(slots) {
    return Object.values(slots).some((slotBody) => hasSessionContextToken(slotBody));
}

function normalizeTargetDateCandidate(value) {
    if (value === undefined || value === null) {
        return undefined;
    }
    if (typeof value === "object") {
        return value;
    }
    const text = stripYamlScalar(value);
    if (!text || text.includes("{")) {
        return undefined;
    }
    const normalized = text.trim().toLowerCase();
    if (normalized === "none" || normalized === "unknown") {
        return undefined;
    }
    return text;
}

function inferSessionTargetDate(slots, frontmatter) {
    const candidates = [
        slots["session.dr_end"],
        slots["session.dr_start"],
        frontmatter?.DR_end,
        frontmatter?.DR,
    ];
    for (const candidate of candidates) {
        const normalized = normalizeTargetDateCandidate(candidate);
        if (normalized !== undefined) {
            return normalized;
        }
    }
    return undefined;
}

function findClosingContextParen(text, openIndex) {
    let depth = 0;
    let insideToken = false;
    for (let index = openIndex; index < text.length; index += 1) {
        const char = text[index];
        if (char === "<") {
            insideToken = true;
            continue;
        }
        if (char === ">" && insideToken) {
            insideToken = false;
            continue;
        }
        if (insideToken) {
            continue;
        }
        if (char === "(") {
            depth += 1;
            continue;
        }
        if (char === ")") {
            depth -= 1;
            if (depth === 0) {
                return index;
            }
        }
    }
    return -1;
}

function formatSessionContextTokens(contextText, target, {queries, sourcePath, date}) {
    try {
        const linkPath = target.split("#", 1)[0];
        const file = app.metadataCache.getFirstLinkpathDest(linkPath, sourcePath);
        if (!file) {
            return undefined;
        }
        return queries.formatNoteText(contextText, file.path, {date})?.trim();
    } catch (error) {
        console.warn(`Could not format session context for '${target}'.`, error);
        return undefined;
    }
}

function expandSessionContextTokens(text, context) {
    const sourceText = String(text ?? "");
    if (!hasSessionContextToken(sourceText)) {
        return sourceText;
    }

    const wikilinkPattern = /\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g;
    let output = "";
    let outputIndex = 0;
    let match = wikilinkPattern.exec(sourceText);

    while (match) {
        const linkEnd = wikilinkPattern.lastIndex;
        let contextStart = linkEnd;
        while (contextStart < sourceText.length && /[ \t]/.test(sourceText[contextStart])) {
            contextStart += 1;
        }

        if (sourceText[contextStart] !== "(") {
            match = wikilinkPattern.exec(sourceText);
            continue;
        }

        const contextEnd = findClosingContextParen(sourceText, contextStart);
        if (contextEnd === -1) {
            match = wikilinkPattern.exec(sourceText);
            continue;
        }

        const contextText = sourceText.slice(contextStart + 1, contextEnd);
        if (!hasSessionContextToken(contextText)) {
            wikilinkPattern.lastIndex = contextEnd + 1;
            match = wikilinkPattern.exec(sourceText);
            continue;
        }

        const formattedContext = formatSessionContextTokens(contextText, match[1].trim(), context);
        output += sourceText.slice(outputIndex, linkEnd);
        if (formattedContext === undefined) {
            output += sourceText.slice(linkEnd, contextEnd + 1);
        } else if (formattedContext) {
            output += `${sourceText.slice(linkEnd, contextStart)}(${formattedContext})`;
        }

        outputIndex = contextEnd + 1;
        wikilinkPattern.lastIndex = contextEnd + 1;
        match = wikilinkPattern.exec(sourceText);
    }

    output += sourceText.slice(outputIndex);
    return output;
}

function expandSessionContextTokensInSlots(slots, context) {
    for (const [slotName, slotBody] of Object.entries(slots)) {
        slots[slotName] = expandSessionContextTokens(slotBody, context);
    }
    return slots;
}

async function renderSessionNote(tp) {
    try {
        const currentFile = app.workspace.getActiveFile();
        if (!currentFile) {
            throw new Error("No active file is open.");
        }

        const cache = app.metadataCache.getFileCache(currentFile) ?? {};
        const frontmatter = cache.frontmatter ?? {};
        const number = normalizeSessionNumber(frontmatter.sessionNumber);
        const templatePath = resolveTemplatePath(frontmatter[SESSION_TEMPLATE_FRONTMATTER_KEY]);
        const api = globalThis.Taelgarverse;
        const queries = api?.apiVersion === 1 ? await api.getNoteQueries() : null;
        if (!queries?.getCampaigns || !queries.formatNoteText) {
            throw new Error("Rendering session notes requires Taelgarverse with the note query API.");
        }
        const campaign = queries.getCampaigns().find(
            (entry) => entry.code === frontmatter.campaign
        );
        if (!campaign?.campaignRoot) {
            throw new Error(`No registered campaign directory for campaign: ${frontmatter.campaign ?? "(missing)"}`);
        }

        const currentText = await app.vault.adapter.read(currentFile.path);
        const currentParts = splitFrontmatter(currentText);
        const componentDir = joinVaultPaths(
            campaign.campaignRoot, "_generated", "session-notes", `${campaign.code}-session-${number}`
        );
        const slots = Object.create(null);

        const templateText = await readVaultText(templatePath, "Session note template");
        for (const componentFilename of COMPONENT_FILENAMES) {
            const componentPath = joinVaultPaths(componentDir, componentFilename);
            const componentText = await readVaultText(componentPath, "Session note component");
            mergeSlots(slots, extractSlots(componentText, componentPath), componentPath);
        }
        slots["session.session_number"] = number.includes(".") ? JSON.stringify(number) : number;

        if (slotsContainSessionContextTokens(slots)) {
            expandSessionContextTokensInSlots(slots, {
                queries,
                sourcePath: currentFile.path,
                date: inferSessionTargetDate(slots, frontmatter),
            });
        }

        const renderedTemplate = renderPlaceholders(templateText, slots);
        const templateParts = splitFrontmatter(renderedTemplate);
        const renderedBody = templateParts.bodyText
            .replace(/^(?:[ \t]*\r?\n)+/, "")
            .replace(/(?:\r?\n[ \t]*)+$/, "");
        const mergedFrontmatter = stripFrontmatterWikilinks(
            mergeFrontmatter(templateParts.frontmatterText, currentParts.frontmatterText)
        );
        const normalizedFrontmatter = mergedFrontmatter.replace(/\s+$/, "");
        const normalizedBody = renderedBody.replace(/^\s+/, "").replace(/\s+$/, "");
        const output = normalizedFrontmatter
            ? `${normalizedFrontmatter}\n${normalizedBody}\n`
            : `${normalizedBody}\n`;

        await app.vault.adapter.write(currentFile.path, output);
        new Notice(`Rendered session note from ${templatePath}.`);
        return "";
    } catch (error) {
        console.error(error);
        new Notice(`Session note render failed: ${error.message}`, 10000);
        throw error;
    }
}

module.exports = renderSessionNote;
module.exports._test = {
    extractSlots,
    expandSessionContextTokens,
    expandSessionContextTokensInSlots,
    findClosingContextParen,
    formatSessionContextTokens,
    inferSessionTargetDate,
    joinVaultPaths,
    mergeFrontmatter,
    normalizeTargetDateCandidate,
    parseFrontmatterChunks,
    resolveTemplatePath,
    renderPlaceholders,
    slotsContainSessionContextTokens,
    splitFrontmatter,
    stripFrontmatterWikilinks,
    stripWikilinks,
    stringifyFrontmatterChunks,
};
