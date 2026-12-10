```dataviewjs
//------------------------------------------------------------------
// 1) Gather & Filter Pages (convert to real array)
//------------------------------------------------------------------
const api = globalThis.Taelgarverse;
if (api?.apiVersion !== 1) {
    dv.paragraph("This query requires a Taelgarverse build with the note query API.");
    return;
}
const queries = await api.getNoteQueries();
let pages = dv.pages("#person").array(); // .array() converts Dataview's DataArray to a normal JS array

// Keep only those missing both ancestry & origin
let missingBoth = pages.filter(p => {
  let hasAncestry = !!p.ancestry;
  let hasOrigin = queries.getRecordedOrigin(p.file.path) !== null;
  return (!hasAncestry && !hasOrigin);
});

//------------------------------------------------------------------
// 2) Build a plain JS array of data
//------------------------------------------------------------------
function editorialStatus(page) {
  const tags = String(page.file.frontmatter?.tags ?? "").toLowerCase().split(/[#,\s]+/)
    .filter(tag => tag.startsWith("status/"));
  if (tags.includes("status/stub")) return "Stub";
  if (tags.includes("status/check/ai")) return "AI review";
  const inFamily = (tag, family) => tag === family || tag.startsWith(family + "/");
  if (tags.some(tag => inFamily(tag, "status/check/errors")
    || (!inFamily(tag, "status/check") && !inFamily(tag, "status/gameupdate")))) return "Needs work";
  if (tags.some(tag => inFamily(tag, "status/check") && tag !== "status/check/lint")) return "Check";
  if (tags.some(tag => inFamily(tag, "status/gameupdate"))) return "Updates pending";
  if (tags.includes("status/check/lint")) return "Lint";
  return "Complete";
}

let data = missingBoth.map(p => {
  return {
    person:   p.file.link,
    species:  p.species ?? "missing",
    status:   editorialStatus(p)
  };
});

//------------------------------------------------------------------
// 3) Sort: (1) status in custom order, (2) species alphabetically
//------------------------------------------------------------------
const statusOrder = ["Stub", "Needs work", "Check", "Lint", "AI review", "Updates pending", "Complete"];
function getStatusIndex(s) {
  let idx = statusOrder.indexOf(s);
  return idx >= 0 ? idx : statusOrder.length; 
}

data.sort((a, b) => {
  // Compare status by custom order
  let sCmp = getStatusIndex(a.status) - getStatusIndex(b.status);
  if (sCmp !== 0) return sCmp;

  // Then compare species alphabetically
  return a.species.localeCompare(b.species, undefined, { sensitivity: "base" });
});

//------------------------------------------------------------------
// 4) Render the table
//------------------------------------------------------------------
dv.table(["Person", "Species", "Status"], 
  data.map(row => [row.person, row.species, row.status])
);

```



