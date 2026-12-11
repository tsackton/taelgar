// Dataview view shared by the AI and lint review dashboards. All controls are local to this pane.
const {kind, refreshLabel, render} = input;
const sourcePath = dv.current().file.path;

// This view only reads vault files. UI preferences stay in this window's session storage.
const root = dv.container;
const doc = root.ownerDocument;
// Dataview also reports its wrapped lists as arrays; unwrap them before native array operations.
const values = v => v == null ? [] : typeof v.array === "function" ? Array.from(v.array()) : Array.isArray(v) ? Array.from(v) : [v];
const make = (tag, parent, text, css) => {
    const el = doc.createElement(tag);
    if (text !== undefined) el.textContent = String(text);
    if (css) el.style.cssText = css;
    parent.appendChild(el);
    return el;
};
const link = (parent, path, label) => {
    const el = make("a", parent, label);
    el.className = "internal-link";
    el.setAttribute("href", path);
    el.setAttribute("data-href", path);
    return el;
};
// Render only text, wikilinks, emphasis, and inline code; never execute embedded queries or HTML.
const inline = (parent, text, origin = sourcePath) => {
    const pattern = /\[\[([^\]\n]+)\]\]|`([^`\n]+)`|\*\*([^*\n]+)\*\*/g;
    let end = 0;
    for (const match of text.matchAll(pattern)) {
        parent.appendChild(doc.createTextNode(text.slice(end, match.index)));
        if (match[1]) {
            const [target, ...alias] = match[1].split("|");
            const resolved = target.startsWith("#") ? {path: origin} : dv.app.metadataCache.getFirstLinkpathDest(target.split("#")[0], origin);
            const hash = target.includes("#") ? "#" + target.split("#").slice(1).join("#") : "";
            link(parent, resolved ? resolved.path + hash : target, alias.join("|") || target);
        } else make(match[2] ? "code" : "strong", parent, match[2] || match[3]);
        end = match.index + match[0].length;
    }
    parent.appendChild(doc.createTextNode(text.slice(end)));
};
const byName = (a, b) => String(a.p.name || a.p.file.name).localeCompare(String(b.p.name || b.p.file.name));
const nameMatches = (p, query) => [p.file.name, p.name, ...values(p.aliases)]
    .some(v => String(v ?? "").toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
const fmt = n => n.toLocaleString();
let storage;
try { storage = doc.defaultView?.sessionStorage; } catch (_) { /* Optional in restricted renderers. */ }
const storageKey = "taelgar-review:" + dv.app.vault.getName() + ":" + kind;
let saved = {};
try { saved = JSON.parse(storage?.getItem(storageKey) || "{}"); } catch (_) { /* Storage may be unavailable. */ }
let pageNumber = Number.isInteger(saved.page) && saved.page >= 0 ? saved.page : 0;
const fields = {};
const cards = make("div", root, undefined, "display:flex;flex-wrap:wrap;gap:0.65em;margin:1em 0");
const controls = make("div", root, undefined, "display:flex;flex-wrap:wrap;align-items:end;gap:0.8em;padding:1em;border:1px solid var(--background-modifier-border);border-radius:10px;background:var(--background-secondary)");
const field = (key, label, options, initial = "") => {
    const wrap = make("label", controls, undefined, "display:flex;flex-direction:column;gap:0.3em;max-width:100%;font-size:var(--font-smaller)");
    make("span", wrap, label);
    const el = make(options ? "select" : "input", wrap);
    if (options) for (const [value, title] of options) {
        const option = make("option", el, title);
        option.value = value;
    }
    else { el.type = "search"; el.placeholder = label; }
    el.style.maxWidth = "100%";
    const value = saved[key] ?? initial;
    el.value = !options || options.some(o => o[0] === value) ? value : initial;
    fields[key] = el;
    return el;
};
const remember = () => {
    try { storage?.setItem(storageKey, JSON.stringify({page: pageNumber,
        ...Object.fromEntries(Object.entries(fields).map(([key, el]) => [key, el.value]))})); } catch (_) { /* Optional. */ }
};
const summary = make("p", root, "Loading notes…", "color:var(--text-muted);font-size:var(--font-smaller)");
const navigation = make("div", root, undefined, "display:flex;flex-wrap:wrap;align-items:center;gap:0.8em;margin:1em 0");
const previous = make("button", navigation, "Previous");
const position = make("span", navigation);
const next = make("button", navigation, "Next");
const reset = make("button", navigation, "Reset filters");
const refresh = refreshLabel && make("button", navigation, refreshLabel);
const output = make("div", root, undefined, "overflow-x:auto");
const cardButtons = [];
const card = (key, label, active, action) => {
    const button = make("button", cards, undefined, "display:flex;flex-direction:column;align-items:flex-start;gap:0.3em;height:auto;white-space:normal;text-align:left;padding:0.7em 1em;border-radius:9px;min-width:125px");
    const count = make("strong", button, "0", "display:block;font-size:1.5em;line-height:1.2");
    make("span", button, label, "font-size:var(--font-smaller)");
    button.addEventListener("click", () => { action(); pageNumber = 0; render(); });
    cardButtons.push({key, button, count, active});
};
const countCards = count => {
    for (const card of cardButtons) card.count.textContent = fmt(count(card.key));
};
const badge = (parent, text, severity = "") => {
    const color = {error: "var(--text-error)", warning: "var(--text-warning)", suggestion: "var(--text-muted)"}[severity] || "var(--text-muted)";
    return make("span", parent, text, `display:inline-block;font-size:var(--font-smaller);padding:0.1em 0.45em;margin:0.15em 0.3em 0.15em 0;border:1px solid var(--background-modifier-border);border-radius:5px;color:${color}`);
};
const table = titles => {
    output.replaceChildren();
    const el = make("table", output, undefined, "width:100%;font-size:var(--font-smaller)");
    el.className = "dataview table-view-table";
    const tr = make("tr", make("thead", el));
    titles.forEach(t => make("th", tr, t));
    return make("tbody", el);
};
const paginate = rows => {
    const size = Number(fields.size.value);
    const count = Math.max(1, Math.ceil(rows.length / size));
    pageNumber = Math.min(pageNumber, count - 1);
    previous.disabled = pageNumber === 0;
    next.disabled = pageNumber === count - 1;
    const start = pageNumber * size;
    position.textContent = rows.length ? `Showing ${fmt(start + 1)}–${fmt(Math.min(start + size, rows.length))} of ${fmt(rows.length)} notes · Page ${pageNumber + 1} of ${count}` : "0 matching notes";
    for (const c of cardButtons) {
        const active = c.active();
        c.button.setAttribute("aria-pressed", String(active));
        c.button.style.background = active ? "var(--background-modifier-hover)" : "var(--background-primary)";
        c.button.style.border = `1px solid ${active ? "var(--interactive-accent)" : "var(--background-modifier-border)"}`;
    }
    remember();
    return rows.slice(start, start + size);
};
const wire = defaults => {
    if (refresh) refresh.addEventListener("click", render);
    for (const el of Object.values(fields)) el.addEventListener(el.tagName === "INPUT" ? "input" : "change", () => { pageNumber = 0; render(); });
    previous.addEventListener("click", () => { pageNumber--; render(); });
    next.addEventListener("click", () => { pageNumber++; render(); });
    reset.addEventListener("click", () => {
        Object.entries(fields).forEach(([key, el]) => { el.value = defaults[key] ?? ""; });
        pageNumber = 0; render();
    });
};

// Preserve source order while limiting concurrent vault reads. One unreadable note stays in the queue.
function load(pages, transform) {
    const rows = new Array(pages.length);
    let index = 0;
    function readNext() {
        if (index >= pages.length) return;
        const i = index++, p = pages[i];
        return Promise.resolve().then(() => {
            const file = dv.app.vault.getAbstractFileByPath(p.file.path);
            if (!file) throw new Error("File not found");
            return dv.app.vault.cachedRead(file);
        }).then(text => { rows[i] = {p, ...transform(text)}; })
          .catch(() => { rows[i] = {p, unreadable: true}; })
          .then(readNext);
    }
    return Promise.all(Array.from({length: Math.min(8, pages.length)}, readNext)).then(() => rows);
}
function gameFilter(rows) {
    const helpers = {};
    return dv.view("_tools/Scripts/view/review-dm-filter", helpers).then(() => {
        const games = helpers.forRows?.(rows, r => r.p.file.path);
        if (!games) return () => true;
        fields.excludeGames = games.select(controls, saved.excludeGames);
        return row => games.includes(row, fields.excludeGames.value);
    });
}
Object.assign(input, {root, doc, values, make, link, inline, byName, nameMatches, fmt, saved, fields,
    field, summary, output, card, countCards, badge, table, paginate, wire, load, gameFilter});
