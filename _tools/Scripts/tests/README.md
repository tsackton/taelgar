# Regression tests and vault diagnostics

Any working vault note, template, campaign registry, or generated index can be
edited, rewritten, renamed, or deleted. Those changes must not change whether
the code's regression tests pass. Tests may read implementation files and
explicit test fixtures. AI Review, Lint Review and Campaign Timeline contain
executable dashboards. Their tests render synthetic notes and reports. Never seed a
temporary vault from working data.

Use inline synthetic inputs or files under `tests/fixtures` or `tests/data`.
The linter suites share [lint_fixture_vault.py](../lint_fixture_vault.py), which copies the small
test-owned governance declarations and generates their catalog in each temporary
vault. These declarations are not synchronized with the working `_vault` notes.
The six-note trial JSON is also an independent fixture, not a live note lookup.
The Python finalizer and both Dataview dashboards use the same
[Lint report cases](fixtures/lint-reports.json). To check those cases against
Name Explorer as well, point `TAELGARVERSE_CORE` at a Core checkout with its
Node dependencies installed. The isolated runner inherits this setting. To
run just the shared dashboard and editor checks, use

```sh
TAELGARVERSE_CORE=/path/to/taelgarverse-core node --test _tools/Scripts/test_review_evidence.js
```

The dashboards display all open rules. Name Explorer can resolve a narrower
set of name and pronunciation rules and declines ambiguous edits. The fixtures
record those differences. All edits in this test operate on strings in memory.

With `TAELGARVERSE_CORE` set, [the Core checks](../test_core_contracts.js)
also exercise [Date blocks](fixtures/date-blocks.json),
[campaign registrations](fixtures/campaign-registry.json),
[spoiler filtering](fixtures/spoiler-placeholders.json) and
[map records](fixtures/map-locator-records.json). Core keeps a frozen copy
of the map cases for its independent suite. Update both copies together.

The [authored link cases](fixtures/obsidian-links.json) record the link style,
authored text inside the delimiters (or the entire image property), and first
destination from Obsidian 1.15.1's metadata parser and link resolver. Plain
image strings go directly to the resolver. Inventory order decides equal
ranks. Python also tests the extra candidates retained for manual review.
The Core check verifies its frozen copy and the shared destinations.
Run the targeted checks with a Node version supported by Core.

The [session numbers](fixtures/session-numbers.json) list pairs of input and
canonical identifiers in session order. Python tests bundle lookup and ordering.
The JavaScript tests render a synthetic Templater note and run Campaign Timeline
with the older plugin API. Setting `TAELGARVERSE_CORE` also checks the shared
Core comparator in the timeline.

```sh
TAELGARVERSE_CORE=/path/to/taelgarverse-core node --test _tools/Scripts/test_core_contracts.js _tools/Scripts/test_session_numbers.js
```

Run all vault regression tests without copying any working notes, templates,
registries, generated indexes, or skill prose:

```sh
PYTHONPATH=.agents/skills/process-transcript/scripts python3 _tools/Scripts/tests/run_isolated.py
```

This runner discovers the Python and JavaScript tests in the first-party
code directories and runs them in a temporary tree with the source, test
fixtures, and required code resources. It runs Python tests through pytest,
which collects both standalone test functions and `unittest.TestCase` methods.
The relative `PYTHONPATH` lets the transcript tests import their scripts inside
that copy. Python needs pytest, PyYAML, Pillow, jsonschema, NumPy, SciPy, and
Markdown. The JavaScript tests use Node.js. Use `--python` or `--node` to select runtimes.
The caller's environment is inherited, so Python packages
can also be supplied through `PYTHONPATH`. This is data isolation for regression
testing, not an operating-system sandbox against arbitrary file access.

Test behaviors such as stale indexes, missing inputs, invalid declarations,
and unresolved references by changing fixtures inside the temporary vault.
Do not lock tests to current note counts, campaign lists, prose, model choices,
or template section order. The session-component suite tests generated slot
content; the Dunmar template's layout is freely editable.

## Optional live diagnostics

These existing read-only commands check the current vault. Their results can
legitimately change after an edit, and they are not regression tests:

```sh
python3 _tools/Scripts/generate_taelgar_lint_values.py --check --root .
python3 _tools/Scripts/generate_language_pronunciation_analogues.py --check --root .
python3 _tools/Scripts/generate_language_pronunciation_analogues.py --audit --root .
python3 _tools/Scripts/generate_worldbuilding_discussion_index.py --check --root .
```

Use a diagnostic when its generated data is needed, and review its report in
that context. A stale index is maintenance work, not evidence that a regression
test should enforce the current contents of an editable note.

The Worldbuilding discussion index is a Git-ignored local cache. Its `--check`
diagnostic never writes and may report a missing or stale cache. Ordinary
`--query "PATH/TO/NOTE.md"` calls refresh it automatically from source content
and canonical identities, excluding Staging and `Worldbuilding/Agentic Review`.
Add `--no-cache` to query fresh data entirely in memory. Batch check-only lint
uses that same read-only behavior; write lint may refresh the local cache.
