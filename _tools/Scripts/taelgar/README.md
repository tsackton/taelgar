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
| `maps` | Validate versioned map records and select a world locator. Cartography supplies the coordinate functions from Taelgarverse Core. |
| `calendar` | Validate complete DR dates against the vault calendar. Use the returned date for sorting and display only. |
| `campaigns` | Read campaign IDs and index notes and check that bundle directories do not overlap. |
| `sessions` | Resolve numbered bundles and manifests, preserve point sessions such as `12.10`, and parse generated component slots. |

For an existing wikilink, use `PathIndex.notes`. A bare target names a file.
An alias alone is a diagnostic in the integrity audit. For a name in prose,
use `NoteIndex.resolve` to find a matching filename or alias. The asset move
planner also checks the basename of a missing path so it can hold a move for
review. The image repair command requires a valid path or unique filename.

`campaign_registry.py` and `session_bundles.py` keep existing imports working.
The bundle command still runs at `python3 _tools/Scripts/session_bundles.py`.

## Runtime boundaries

The Ruby validator and Python cartography reader share
[map examples](../tests/fixtures/map-locator-records.json). The Git filter
processes raw bytes without a YAML dependency. It shares
[spoiler examples](../tests/fixtures/spoiler-placeholders.json) with the
JavaScript review dashboard. Templater runs in Obsidian, so the component
tests pass the same slot examples through both Python and JavaScript.
The speaker review page gets readiness and verification samples from the
same Python code that checks VTT export.

Run the [isolated regression suite](../tests/README.md) after changing
these rules. Keep working notes and generated reports out of test fixtures.
