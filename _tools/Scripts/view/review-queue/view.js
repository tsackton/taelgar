// Dataview entry point for read-only MoC review tables.
const {id, rows, columns, filters = [], detailsKey, searchKeys = []} = input;
const doc = dv.container.ownerDocument;
const root = doc.createElement("section");
root.className = "taelgar-review-queue";
dv.container.appendChild(root);
const storageKey = "taelgar-review:" + dv.app.vault.getName() + ":" + id;
let storage;
let saved = {};
try {
    storage = doc.defaultView.sessionStorage;
    saved = JSON.parse(storage.getItem(storageKey)) || {};
} catch (_) { /* Preferences are optional. */ }

const make = (parent, tag, text) => {
    const el = doc.createElement(tag);
    parent.appendChild(el);
    if (text !== undefined) el.textContent = text;
    return el;
};
const list = value => value == null ? [] : Array.isArray(value) ? value : [value];
const labelOf = value => typeof value === "object" && value !== null
    ? value.label || value.path || "" : String(value ?? "");
const compare = new Intl.Collator(undefined, {numeric: true, sensitivity: "base"}).compare;
const folderOf = row => row.path.includes("/") ? row.path.split("/")[0] : "(vault root)";
const remember = () => {
    try { storage?.setItem(storageKey, JSON.stringify(state)); } catch (_) {}
};
const appendValue = (parent, value) => {
    const items = list(value).filter(item => item !== "" && item != null);
    if (!items.length) { make(parent, "span", "—").className = "rq-muted"; return; }
    for (const item of items) {
        const line = make(parent, "div");
        if (typeof item !== "object" || !item.path) { line.textContent = labelOf(item); continue; }
        const anchor = make(line, "a", labelOf(item));
        anchor.className = "internal-link";
        anchor.href = item.path;
        anchor.dataset.href = item.path;
        anchor.addEventListener("click", event => {
            event.preventDefault();
            event.stopPropagation();
            void dv.app.workspace.openLinkText(item.path, dv.currentFilePath, event.metaKey || event.ctrlKey);
        });
    }
};

const controls = make(root, "div");
controls.className = "rq-filters";
function field(title, tag) {
    const label = make(controls, "label");
    make(label, "span", title);
    return make(label, tag);
}
const state = {search: typeof saved.search === "string" ? saved.search : "", page: Number.isSafeInteger(saved.page) && saved.page >= 0 ? saved.page : 0};
const search = field("Search", "input");
search.type = "search";
search.placeholder = "Name, alias, or queue details";
search.value = state.search;
const selectors = [];
function select(key, title, options, initial, required) {
    const control = field(title, "select");
    if (!required) make(control, "option", "All").value = "";
    for (const {value, label} of options) make(control, "option", label).value = value;
    const values = Array.from(control.options, o => o.value);
    const fallback = values.includes(String(initial ?? "")) ? String(initial ?? "") : values[0] ?? "";
    state[key] = values.includes(saved[key]) ? saved[key] : fallback;
    control.value = state[key];
    selectors.push({key, control, fallback});
    control.addEventListener("change", () => { state[key] = control.value; restart(); });
}
function optionsFor(values) {
    const unique = [...new Set(values.filter(v => v != null && v !== "").map(String))];
    return unique.sort(compare).map(value => ({value, label: value}));
}
for (const filter of filters) {
    const counts = new Map();
    for (const row of rows) {
        for (const value of new Set(list(row[filter.key]).map(String))) {
            counts.set(value, (counts.get(value) || 0) + 1);
        }
    }
    const options = filter.options ?? optionsFor([...counts.keys()]);
    const counted = options.map(({value, label}) => ({
        value, label: label + " (" + (counts.get(String(value)) || 0).toLocaleString() + ")",
    }));
    select(filter.key, filter.label, counted, filter.defaultValue, filter.required);
}
let gameFilter;
select("topFolder", "Top-level folder", optionsFor(rows.map(folderOf)));
const orders = [{value:"name", label:"Name"}, {value:"folder", label:"Folder, then name"}];
if (input.order) orders.unshift({value:"newest", label:input.order.label});
select("sort", "Order", orders, input.order ? "newest" : "name", true);
select("size", "Per page", [10,25,50,100].map(n => ({value:String(n), label:String(n)})), "10", true);

const pager = make(root, "div");
pager.className = "rq-pager";
const summary = make(pager, "span");
summary.setAttribute("role", "status");
const prev = make(pager, "button", "Previous");
const next = make(pager, "button", "Next");
const reset = make(pager, "button", "Reset filters");
const result = make(root, "div");
result.className = "rq-results";
const searchFields = [...new Set(["name", "path", "aliases", ...columns.map(c => c.key), ...searchKeys, detailsKey].filter(Boolean))];
const searchable = rows.map(row => searchFields.flatMap(key => list(row[key]).map(labelOf)).join(" ").toLocaleLowerCase());

function render() {
    const words = state.search.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
    const chosen = rows.filter((row, i) =>
        (!gameFilter || gameFilter.includes(row, state.excludeGames)) &&
        (!state.topFolder || folderOf(row) === state.topFolder) &&
        filters.every(f => !state[f.key] || list(row[f.key]).some(v => String(v) === state[f.key])) &&
        words.every(word => searchable[i].includes(word)));
    chosen.sort((a,b) => (state.sort === "newest" ? b[input.order.key] - a[input.order.key] : 0) ||
        (state.sort === "folder" ? compare(a.folder ?? "", b.folder ?? "") : 0) ||
        compare(a.name, b.name) || compare(a.path, b.path));
    const size = Number(state.size);
    const pageCount = Math.max(1, Math.ceil(chosen.length / size));
    state.page = Math.min(state.page, pageCount - 1);
    const start = state.page * size;
    summary.textContent = chosen.length
        ? `${start + 1}–${Math.min(start + size, chosen.length)} of ${chosen.length.toLocaleString()} · Page ${state.page + 1} of ${pageCount}`
        : "0 matching notes";
    prev.disabled = state.page === 0;
    next.disabled = state.page === pageCount - 1;
    result.replaceChildren();
    if (!chosen.length) {
        make(result, "p", rows.length ? "No notes match these filters." : input.emptyText || "There are no notes in this queue.").className = "rq-muted";
    } else {
        const table = make(result, "table");
        const head = make(make(table, "thead"), "tr");
        for (const text of ["Note", ...columns.map(c => c.label)]) make(head, "th", text).scope = "col";
        const body = make(table, "tbody");
        for (const row of chosen.slice(start, start + size)) {
            const tr = make(body, "tr");
            const cell = make(tr, "td");
            appendValue(cell, {path:row.path, label:row.name});
            make(cell, "small", row.folder ?? row.path.split("/").slice(0,-1).join("/"));
            if (detailsKey && list(row[detailsKey]).length) {
                const details = make(cell, "details");
                make(details, "summary", "Details");
                appendValue(details, row[detailsKey]);
            }
            for (const col of columns) appendValue(make(tr, "td"), row[col.key]);
        }
    }
    remember();
}
function restart() { state.page = 0; render(); }
search.addEventListener("input", () => { state.search = search.value; restart(); });
prev.addEventListener("click", () => { if (state.page > 0) state.page--; render(); });
next.addEventListener("click", () => { state.page++; render(); });
reset.addEventListener("click", () => {
    state.search = search.value = "";
    for (const {key,control,fallback} of selectors) state[key] = control.value = fallback;
    restart();
});
if (input.excludeGames) {
    const helpers = {};
    return dv.view("_tools/Scripts/view/review-dm-filter", helpers).then(() => {
        gameFilter = helpers.forRows?.(rows);
        if (gameFilter) {
            const control = gameFilter.select(controls, saved.excludeGames);
            state.excludeGames = control.value;
            selectors.push({key: "excludeGames", control, fallback: ""});
            control.addEventListener("change", () => { state.excludeGames = control.value; restart(); });
        }
        render();
    });
}
render();
