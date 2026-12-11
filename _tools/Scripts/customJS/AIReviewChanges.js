class AIReviewChanges {
    frontmatter(source) {
        const match = /^(?:\uFEFF)?---[ \t]*\r?\n([\s\S]*?)^(?:---|\.\.\.)[ \t]*(?:\r?\n|$)/m.exec(source);
        if (match?.index === 0) return {yaml: match[1], body: source.slice(match[0].length)};
        if (/^\uFEFF?---[ \t]*(?:\r?\n|$)/.test(source)) throw new Error("Unclosed frontmatter.");
        return {yaml: "", body: source};
    }

    tags(yaml, parseYaml) {
        const tags = parseYaml(yaml)?.tags;
        if (tags == null) return [];
        if (typeof tags === "string") return [tags];
        if (!Array.isArray(tags)) throw new Error("Unrecognized YAML tags field.");
        return tags;
    }

    tagged(source, parseYaml) {
        return this.tags(this.frontmatter(source).yaml, parseYaml).includes("status/check/ai");
    }

    // Ignore the lifecycle tag for the summary. Preserve other YAML and show the
    // original tags field, including its layout, in the complete source diff.
    reviewMetadata(yaml, parseYaml) {
        const tags = this.tags(yaml, parseYaml).filter(tag => tag !== "status/check/ai");
        return yaml.replace(/^tags[ \t]*:[^\n]*(?:\n(?:[ \t]+[^\n]+|-[ \t]+[^\n]*))*(?:\n|$)/m, field => {
            const lines = tags.length ? ["tags: " + JSON.stringify(tags)] : [];
            lines.push(...(field.match(/(?:^|[ \t])#[^\n]*/gm) || []));
            return lines.length ? lines.join("\n") + "\n" : "";
        });
    }

    // Git stores spoilers as content-addressed placeholders. Compare like with
    // like, without displaying private text or invoking the sidecar-writing clean filter.
    safeSource(source) {
        const token = raw => "v2:" + window.require("crypto").createHash("sha256").update(raw).digest("hex").slice(0, 32);
        const text = source.replace(/%%SECRET(?!\[(?:v2:[a-f0-9]{32}|\d+)\]%%)[\s\S]*?(?:%%|$)/g,
            (raw, offset) => {
                if (!raw.endsWith("%%") || source.startsWith("%%SECRET", offset + raw.length - 2))
                    throw new Error("Unclosed SECRET block.");
                return "%%SECRET[" + token(raw) + "]%%";
            }).replace(/\r\n?/g, "\n");
        if (!text.includes("##secret")) return text;
        const {yaml} = this.frontmatter(text);
        if (!yaml) return text;
        const lines = yaml.split("\n");
        const sequence = /^[ \t]*-(?:[ \t]|$)/;
        const indent = line => line.match(/^[ \t]*/)[0].length;
        for (const [i, line] of lines.entries()) {
            const marker = /(?:^|[ \t])##secret(?:[ \t]|$)/.exec(line);
            if (!marker) continue;
            const scalar = /(?:^|[ \t])[|>][0-9+-]*[ \t]*$/.test(line.slice(0, marker.index));
            for (let j = i + 1; j < lines.length; j++) {
                const next = lines[j];
                if (!next.trim() || (!scalar && /^[ \t]*#/.test(next))) continue;
                if (indent(next) > indent(line) ||
                    (indent(next) === indent(line) && sequence.test(next) && !sequence.test(line)))
                    throw new Error("Secret frontmatter must be on one line.");
                break;
            }
            lines[i] = line.slice(0, indent(line)) + "###secret[" + token(line) + "]";
        }
        return text.replace(yaml, () => lines.join("\n"));
    }

    // Split the actual source, independent of the reviewer's active campaign/date.
    segments(body) {
        const visible = [], hidden = new Map();
        const put = (kind, raw) => visible.push({kind, raw, scope: active?.name});
        const hide = (group, raw) => {
            if (!hidden.has(group)) hidden.set(group, []);
            hidden.get(group).push(raw);
            visible.push({kind: "hidden", raw: "\0", group, source: raw});
        };
        const tokens = /^>[ \t]*\[!taelgar-header\][^\n]*(?:\n>[^\n]*)*|^(?: {0,3}>[ \t]?)* {0,3}(`{3,}|~{3,})[^\n]*|`+|%%/gmi;
        let start = 0, active = null, match;
        while ((match = tokens.exec(body))) {
            const at = match.index;
            if (!active?.group && at > start) put("text", body.slice(start, at));
            const raw = match[0];
            let end = tokens.lastIndex;
            if (match[1]) {
                const fence = match[1];
                const close = new RegExp("^(?: {0,3}>[ \\t]?)* {0,3}" + fence[0] + "{" + fence.length + ",}[ \\t]*$", "gm");
                close.lastIndex = end;
                const closing = close.exec(body);
                end = closing ? close.lastIndex : body.length;
                if (!active?.group) put("code", body.slice(at, end));
            } else if (raw.startsWith("`")) {
                const close = new RegExp("(?<!`)" + raw + "(?!`)", "g");
                close.lastIndex = end;
                const closing = close.exec(body);
                if (closing && !body.slice(end, closing.index).includes("\n")) end = close.lastIndex;
                if (!active?.group) put("code", body.slice(at, end));
            } else if (raw !== "%%") {
                if (!active?.group) hide("Generated header", raw);
            } else if (body.startsWith("%%^", at)) {
                const marker = /^%%\^([^%\n]+)%%/.exec(body.slice(at));
                if (!marker) throw new Error("Malformed structured marker.");
                const name = marker[1].trim();
                end = at + marker[0].length;
                if (/^End$/i.test(name)) {
                    if (!active) throw new Error("Unexpected block terminator.");
                    if (active.group) hide(active.group, body.slice(active.at, end));
                    else put("condition", marker[0]);
                    active = null;
                } else {
                    if (active) throw new Error("Nested structured markers.");
                    let group = null;
                    if (/^Campaign:\s*none$/i.test(name)) group = "Behind the Curtain";
                    else if (/^(?:Metadata:[^%]+|povNotes:[^%]+|Lint)$/i.test(name)) group = name;
                    else if (!/^(?:Campaign:\s*[\w-]+|Date:\s*\d{1,4}(?:-\d{1,2}){0,2}b?)$/i.test(name))
                        throw new Error("Unrecognized campaign, date, or persistent marker.");
                    active = {at, group, name};
                    if (!group) put("condition", marker[0]);
                }
            } else {
                const close = body.indexOf("%%", end);
                if (close < 0) throw new Error("Unclosed Obsidian comment.");
                end = close + 2;
                if (!active?.group) hide(body.startsWith("%%SECRET[", at) ? "Private block" : "Comments", body.slice(at, end));
            }
            start = tokens.lastIndex = end;
        }
        if (active) throw new Error("Unclosed structured block.");
        if (start < body.length) put("text", body.slice(start));
        return {visible, hidden};
    }

    // Match inline Markdown links with balanced destination parentheses.
    markdownLink(line, start) {
        const label = /^\[((?:\\.|[^\[\]\\])*)\]\(/.exec(line.slice(start));
        if (!label) return null;
        const from = start + label[0].length;
        let depth = 1;
        for (let i = from; i < line.length; i++) {
            if (line[i] === "\\") { i++; continue; }
            if (line[i] === "(") depth++;
            if (line[i] === ")" && --depth === 0) {
                const target = line.slice(from, i);
                // An unquoted space between bare URL words makes the whole
                // construct visible literal Markdown in Obsidian.
                if (!/^(?:<[^<>]*>|[^\s<>]*)(?:\s+(?:"[^"]*"|'[^']*'|\([^()]*\)))?$/.test(target.trim())) return null;
                return {raw: line.slice(start, i + 1), label: label[1], target};
            }
        }
        return null;
    }

    links(text, add, definitions) {
        const starts = /!?\[|<(?=[a-z][\w+.-]*:)/gi;
        let end = 0, match;
        while ((match = starts.exec(text))) {
            const at = match.index;
            if (at > 0 && text[at - 1] === "\\") continue;
            const embed = match[0][0] === "!";
            const start = at + Number(embed);
            let link;
            if (text[start] === "<") {
                const auto = /^<([a-z][\w+.-]*:[^<>\s]+)>/i.exec(text.slice(start));
                if (!auto) continue;
                link = {raw: auto[0], label: auto[1], target: auto[1]};
            } else if (text.startsWith("[[", start)) {
                const close = text.indexOf("]]", start + 2);
                if (close < 0) continue;
                const inner = text.slice(start + 2, close).replace(/\\\|/g, "|");
                if (inner.includes("[") || inner.includes("]")) continue;
                const [target, ...aliases] = inner.split("|");
                const label = aliases.join("|") || target.replace(/^#/, "").replace(/#/g, " > ");
                if (!target || !label) continue;
                link = {target, label, raw: text.slice(start, close + 2)};
            } else {
                link = this.markdownLink(text, start);
                if (!link && definitions.size) {
                    const ref = /^\[([^\[\]\\]+)\](?:\[([^\[\]\\]*)\])?/.exec(text.slice(start));
                    const target = ref && definitions.get(this.referenceKey(ref[2] || ref[1]));
                    if (target) link = {raw: ref[0], label: ref[1], target, reference: true};
                }
                if (!link) continue;
            }
            add("text", text.slice(end, at));
            add(embed ? "embed" : "link", (embed ? "!" : "") + link.raw, link);
            end = starts.lastIndex = start + link.raw.length;
        }
        add("text", text.slice(end));
    }

    referenceKey(id) {
        return id.trim().replace(/\s+/g, " ").toLowerCase();
    }

    lines(visible, reveal) {
        // Resolve single-line Markdown reference definitions across the note,
        // using only complete unprotected lines. Footnotes are ordinary content.
        const parts = [[]];
        for (const segment of visible) {
            const raw = reveal && reveal === segment.group ? segment.source : segment.raw;
            raw.split("\n").forEach((line, i) => {
                if (i) parts.push([]);
                if (line) parts.at(-1).push({...segment, raw: line});
            });
        }
        const definitions = new Map(), definitionLines = new Map();
        parts.forEach((line, i) => {
            if (line.length !== 1 || line[0].kind !== "text" || line[0].scope) return;
            const match = /^ {0,3}\[([^\[\]^\\]+)\]:[ \t]+(<[^>\n]+>|\S+)(?:[ \t]+(?:"[^"]*"|'[^']*'|\([^)]*\)))?[ \t]*$/.exec(line[0].raw);
            if (!match) return;
            const id = this.referenceKey(match[1]);
            if (!definitions.has(id)) definitions.set(id, match[2]);
            definitionLines.set(i, line[0].raw);
        });
        const rows = [];
        let row;
        const fresh = () => ({raw: "", display: "", links: [], embed: [], condition: [], scopes: new Set()});
        row = fresh();
        const add = (kind, raw, link) => {
            row.raw += raw;
            row.display += kind === "link" ? link.label :
                kind === "embed" && link.reference ? raw + "\u0001" + link.target : raw;
            if (kind === "link") row.links.push(link);
            if (kind === "embed") row.embed.push(link.reference ? raw + " → " + link.target : raw);
            if (kind === "condition") row.condition.push(raw);
        };
        const finish = () => {
            if (!row.raw.includes("\0") || row.raw.replace(/[\s\0]/g, "")) {
                const omit = value => value.replace(/(?<=\S) \0+$|^\0+ (?=\S)/g, "")
                    .replace(/ \0+ (?=\S)/g, " ").replace(/\0/g, "");
                row.raw = omit(row.raw);
                row.display = omit(row.display);
                rows.push(row);
            } else rows.push(null);
            row = fresh();
        };
        parts.forEach((line, i) => {
            if (definitionLines.has(i)) add("hidden", "\0");
            else for (const {kind, raw, scope} of line) {
                if (scope) row.scopes.add(scope);
                if (kind === "text") this.links(raw, add, definitions);
                else add(kind, raw);
            }
            finish();
        });
        // Drop a standalone hidden block and one redundant paragraph separator
        // when it sits between blank lines. Keep authored blank lines elsewhere.
        const article = [];
        let omitted = false;
        for (const line of rows) {
            if (!line) { omitted = true; continue; }
            if (!(omitted && !line.raw && article.at(-1)?.raw === "")) article.push(line);
            omitted = false;
        }
        const first = article.findIndex(line => line.raw !== "");
        while (article.length && !article.at(-1).raw) article.pop();
        return {article: first === -1 ? [] : article.slice(first), definitions: [...definitionLines.values()]};
    }

    // LCS over the changed middle only. A large rewrite falls back to one complete
    // replacement instead of allocating an unbounded matrix on the UI thread.
    align(left, right, key = value => value) {
        const a = left.map(key), b = right.map(key), edits = [];
        const emit = (type, i, j) => edits.push({type, i, j});
        let i = 0, j = 0, n = a.length, m = b.length;
        while (i < n && j < m && a[i] === b[j]) emit("same", i++, j++);
        while (n > i && m > j && a[n - 1] === b[m - 1]) { n--; m--; }
        const start = i, offset = j, width = m - j + 1;
        if (i < n && j < m && (n - i + 1) * width <= 1500000) {
            const matrix = new Uint32Array((n - i + 1) * width);
            for (let x = n - 1; x >= i; x--) {
                for (let y = m - 1; y >= j; y--) {
                    const k = (x - start) * width + y - offset;
                    matrix[k] = a[x] === b[y] ? 1 + matrix[k + width + 1] : Math.max(matrix[k + 1], matrix[k + width]);
                }
            }
            while (i < n && j < m) {
                const k = (i - start) * width + j - offset;
                if (a[i] === b[j]) emit("same", i++, j++);
                else if (matrix[k + width] >= matrix[k + 1]) emit("remove", i++, j);
                else emit("add", i, j++);
            }
        }
        while (i < n) emit("remove", i++, j);
        while (j < m) emit("add", i, j++);
        while (i < a.length) emit("same", i++, j++);
        return edits;
    }

    hunks(left, right, key, onSame) {
        const result = [];
        let hunk;
        for (const {type, i, j} of this.align(left, right, key)) {
            if (type === "same") {
                hunk = null;
                if (onSame) onSame(left[i], right[j], i, j);
            } else {
                if (!hunk) {
                    hunk = {i, j, before: [], after: []};
                    result.push(hunk);
                }
                if (type === "remove") hunk.before.push(left[i]);
                else hunk.after.push(right[j]);
            }
        }
        return result;
    }

    textHunks(before, after) {
        const split = value => value ? value.split("\n") : [];
        return this.hunks(split(before), split(after));
    }

    words(before, after) {
        const split = text => text.match(/[\p{L}\p{M}\p{N}_]+|\s+|[^\s]/gu) || [];
        const a = split(before), b = split(after);
        const left = [], right = [];
        for (const {type, i, j} of this.align(a, b)) {
            if (type !== "add") left.push({text: a[i], changed: type === "remove"});
            if (type !== "remove") right.push({text: b[j], changed: type === "add"});
        }
        return [left, right];
    }

    compare(oldSource, newSource, parseYaml) {
        const old = this.frontmatter(oldSource), current = this.frontmatter(newSource);
        const a = this.segments(old.body), b = this.segments(current.body);
        const beforeNote = this.lines(a.visible), afterNote = this.lines(b.visible);
        const left = beforeNote.article, right = afterNote.article;
        const groups = [], badges = new Set(), linkHunks = [];
        const article = this.hunks(left, right, line => line.display, (before, after, i, j) => {
            if (before.raw === after.raw) return;
            linkHunks.push({i, j, before: [before.raw], after: [after.raw],
                scopes: [...new Set([...before.scopes, ...after.scopes])],
                links: this.hunks(before.links, after.links, link => link.raw)});
        });
        linkHunks.push(...this.hunks(beforeNote.definitions, afterNote.definitions));
        const changes = (field, h) => {
            const collect = rows => JSON.stringify(rows.flatMap(row => row[field]));
            return collect(h.before) !== collect(h.after);
        };
        let headings = 0;
        for (const h of article) {
            if (changes("embed", h)) badges.add("Embeds");
            if (changes("condition", h)) badges.add("Campaign or date visibility");
            h.scopes = [...new Set([...h.before, ...h.after].flatMap(row => [...row.scopes]))];
            if (h.before.length && h.after.length && changes("links", h)) badges.add("Link wording or destinations");
            const oldHeadings = new Set(h.before.map(r => r.raw));
            headings += h.after.filter(r => /^#{1,6}\s/.test(r.raw) && !oldHeadings.has(r.raw)).length;
            const nearby = right.slice(0, h.j + 1).reverse().find(r => /^#{1,6}\s/.test(r.raw));
            h.heading = nearby?.raw;
            h.context = right[h.j + h.after.length]?.raw || left[h.i - 1]?.raw;
            h.before = h.before.map(row => row.raw);
            h.after = h.after.map(row => row.raw);
        }
        if (headings) badges.add(headings + (headings === 1 ? " heading added" : " headings added"));
        if (article.length) groups.push({name: "Article", hunks: article});
        if (linkHunks.length) groups.push({name: "Links", hunks: linkHunks});
        for (const name of new Set([...a.hidden.keys(), ...b.hidden.keys()])) {
            let hunks = this.textHunks((a.hidden.get(name) || []).join("\n"), (b.hidden.get(name) || []).join("\n"));
            if (!hunks.length && !article.length && old.body !== current.body) {
                // Same hidden text can move to a different passage. Compare its
                // placement with ordinary link destinations projected away.
                const positioned = side => this.lines(side.visible, name).article.map(row => row.display);
                hunks = this.hunks(positioned(a), positioned(b));
            }
            if (hunks.length) groups.push({name, hunks});
        }
        const metadata = this.textHunks(this.reviewMetadata(old.yaml, parseYaml), this.reviewMetadata(current.yaml, parseYaml));
        if (metadata.length) groups.push({name: "Frontmatter", hunks: metadata});
        if (!groups.length && old.body !== current.body) {
            // A moved comment or formatting discarded by a projection is still inspectable.
            groups.push({name: "Source layout", hunks: this.textHunks(old.body, current.body)});
        }
        let verdict = "No remaining content difference";
        if (article.length) verdict = "Full review";
        else if (groups.length === 1) {
            const name = groups[0].name;
            verdict = name === "Comments" ? "Comment only" : name === "Links" ? "Links only" : name;
        } else if (groups.length) verdict = groups.map(g => g.name).join(" + ");
        if (article.length) groups.slice(1).forEach(g => badges.add(g.name));
        return {verdict, badges: [...badges], groups};
    }
}
