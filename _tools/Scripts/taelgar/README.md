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
| `calendar` | Validate complete DR dates against the vault calendar. Use the returned date for sorting and display only. |
| `campaigns` | Read campaign IDs and index notes and check that bundle directories do not overlap. |
| `lint_yaml` | Interpret historical YAML scalars, completion timestamps and lint versions. |
| `lint_targets` | Apply the same path eligibility and completion rules to selection and batch review. |
| `sessions` | Resolve numbered bundles and manifests, preserve point sessions such as `12.10`, and parse generated component slots. |

For an existing wikilink, use `PathIndex.notes`. A bare target names a file.
An alias alone is a diagnostic in the integrity audit. For a name in prose,
use `NoteIndex.resolve` to find a matching filename or alias. The asset move
planner also checks the basename of a missing path so it can hold a move for
review. The image repair command requires a valid path or unique filename.

`campaign_registry.py` and `session_bundles.py` keep existing imports working.
The bundle command still runs at `python3 _tools/Scripts/session_bundles.py`.

## Runtime boundaries

The validator and cartography reader share the map v2 YAML loader and
[map examples](../tests/fixtures/map-locator-records.json). Lint commands use
`lint_note_model.ParsedNote` to retain source offsets, encoding errors, and
original body bytes for proposed edits. The lint index keeps filename matches
separate from name and alias matches for relationship checks.

Older lint reports may give the former Ruby command for discussion research.
Run the Python command from the vault root with the same target path.

```sh
python3 _tools/Scripts/generate_worldbuilding_discussion_index.py --query "PATH/TO/NOTE.md"
```

Use `--no-cache` for a read-only query. The first ordinary query refreshes
the local cache when the implementation digest changes.

The Git filter
processes raw bytes without a YAML dependency. It shares
[spoiler examples](../tests/fixtures/spoiler-placeholders.json) with the
JavaScript review dashboard. Templater runs in Obsidian, so the component
tests pass the same slot examples through both Python and JavaScript.
The speaker review page gets readiness and verification samples from the
same Python code that checks VTT export.

Run the [isolated regression suite](../tests/README.md) after changing
these rules. Keep working notes and generated reports out of test fixtures.
