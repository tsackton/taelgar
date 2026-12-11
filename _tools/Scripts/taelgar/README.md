# Shared vault readers

Python commands and session skills import these modules from `_tools/Scripts`.
The library uses the Python standard library and PyYAML. Each command still
decides which files to read, which findings to report, and when to write.

| Module | Responsibility |
| --- | --- |
| `frontmatter` | Read a YAML header without reading the body, or split a note for editing. Use `tolerant=True` only for indexing. |
| `notes` | Normalize tags and aliases and match names to notes. A unique alias can identify a note whose filename needs a path. |
| `links` | Resolve filenames, vault paths, relative paths and partial paths within a supplied file inventory. Return every match so callers can report ambiguity. |
| `blocks` | Mask examples without changing offsets and read structured comments outside lint reports. |
| `lint_reports` | Locate the final Lint block, read its sections and identify open findings. Refuse ambiguous replacements. |
| `maps` | Validate versioned map records and select a world locator. Cartography supplies the coordinate functions from Taelgarverse Core. |
| `calendar` | Validate complete DR dates and resolve Date block cutoffs against the vault calendar. Use the returned date for comparison and display only. |
| `campaigns` | Read campaign IDs and index notes and check that bundle directories do not overlap. |
| `lint_yaml` | Interpret historical YAML scalars, completion timestamps and lint versions. |
| `lint_targets` | Apply the same path eligibility and completion rules to selection and batch review. |
| `sessions` | Resolve numbered bundles and manifests, preserve point sessions such as `12.10`, and parse generated component slots. |

For an authored link, remove its label and fragment, then pass the path to
`PathIndex.authored`. Decode a Markdown URL once. Keep percent characters
literal in filenames, wikilinks and optional `image` values. The latter may
be plain filenames or wikilinks. A note's body controls its illustrations.

The first match follows Obsidian's path order. Exact vault paths win, then
matching suffixes near the source, then shorter paths in inventory order.
An initial slash requires a root match. Use `./` and `../` for relative paths.
Review tools retain duplicate bare names and competing suffixes. The asset
planner can hold a move based on a stale path, missing extension or encoded
spelling without treating it as a valid link. An alias alone is a diagnostic in the
integrity audit. Use `NoteIndex.resolve` for names or aliases in prose.

Import campaign registry functions from `taelgar.campaigns`.
`session_bundles.py` keeps existing bundle imports working and provides the
command `python3 _tools/Scripts/session_bundles.py`.

## Runtime boundaries

The validator and cartography reader share the map v2 YAML loader and
[map examples](../tests/fixtures/map-locator-records.json). Lint commands use
`lint_note_model.ParsedNote` to retain source offsets, encoding errors, and
original body bytes for proposed edits. The lint index keeps filename matches
separate from name and alias matches for relationship checks.

Lint accepts `YYYY`, `YYYY-MM` and `YYYY-MM-DD` in Date blocks, optionally
followed by `b` for the before-state. A partial cutoff starts on the first
day of the period. DR February always has 28 days. An incomplete session
source date still has no inferred day.

Campaign IDs start with a lowercase letter and contain only lowercase
letters and digits. Each ID owns one distinct Markdown index with a name.
Index and directory paths use vault-relative forward slashes. Readers reject
duplicate IDs and paths with empty, `.` or `..` segments. Registered article
folders can nest. Session bundle roots must be disjoint even when compared
without regard to case. Both directory fields are optional.

Older lint reports may give the former Ruby command for discussion research.
Run the Python command from the vault root with the same target path.

```sh
python3 _tools/Scripts/generate_worldbuilding_discussion_index.py --query "PATH/TO/NOTE.md"
```

Use `--no-cache` for a read-only query. The first ordinary query refreshes
the local cache when the implementation digest changes.

The Git filter processes raw bytes without a YAML dependency. It shares
[spoiler examples](../tests/fixtures/spoiler-placeholders.json) with the
JavaScript review dashboard and Core publisher. Mark only a complete
single-line YAML value with `##secret`. A continuation would remain visible
after replacing the marked line, so the readers reject that input. Spoiler
blocks in the body still support several lines.

Templater runs in Obsidian, so the component
tests pass the same slot examples through both Python and JavaScript.
The speaker review page gets readiness and verification samples from the
same Python code that checks VTT export.

Run the [isolated regression suite](../tests/README.md) after changing
these rules. Keep working notes and generated reports out of test fixtures.
