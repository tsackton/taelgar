---
tags: [meta, status/check/ai]
---
# Vault Reference Exports Proposal

> [!info] Implementation proposal · 11 December 2026
> Deferred until after the current cleanup. The commands below illustrate a possible interface.

## What would be useful?

Given a dozen names from a transcript, which ones match people or places in the vault? Which are alternate names for the same person? For a pronunciation review, what are the language families and real-world analogues for the two or three languages in question? An LLM, a script or a human reviewer could start with a small, structured extract and open the relevant notes as needed.

The same data should be available as a complete reference for a program to search locally and as a much smaller selection to include in a prompt. Rebuild both from the vault. Correct errors in the source notes or the extraction code so the next rebuild keeps the correction.

## Where to start

| Reference | Source | What to return |
| --- | --- | --- |
| Names and tags | Reference note frontmatter, using [[_vault/Note Categorization]] and [[_vault/Metadata Specification]] | One record per note with its vault-relative path, name (defaulting to the filename stem), aliases and descriptive tags. Keep all matches when two notes share a name or alias. |
| Languages | [[Background/Languages]] and the existing [pronunciation guide generator](../../_tools/Scripts/generate_language_pronunciation_analogues.py) | Language, alternate lookup terms, family and analogue guidance. Distinguish guidance for the language itself from a fallback based on its parent or family. Include the source heading. |
| Controlled vocabulary | Declarations in the vault documentation, already collected by the [lint values generator](../../_tools/Scripts/generate_taelgar_lint_values.py) | A requested set of values and any recognized aliases. For example, a tool preparing a place note might need only the allowed place types. |

The March 2026 campaign glossary is a useful example of the first case. Its exporter kept only one tag per name and dropped duplicate names. Preserve the alternatives so the reader can use the surrounding passage to decide which note applies. A name or alias match suggests a candidate. Use the filename and path to resolve an actual wikilink.

## How to rebuild a reference

Add one command under `_tools/Scripts` with a short list of available references. Each entry names its source, the function that builds and validates its records, and any maintained output. Reuse `taelgar.frontmatter` and `taelgar.notes` for the name index. Initially, call the existing language and vocabulary builders directly. Keep their current JSON files in `_vault/Reference Data` and preserve the formats their readers expect.

```sh
python3 _tools/Scripts/vault_reference.py names --tag person --tag place --format json
python3 _tools/Scripts/vault_reference.py languages --lookup Dwarvish --format yaml
python3 _tools/Scripts/vault_reference.py languages --check
python3 _tools/Scripts/vault_reference.py languages --write
```

- Build the requested reference in memory. With no filters, return the full set. Repeated tags select any of those tags. Allow repeated `--lookup` terms so a single call can check all twelve names. Return each matching note once, show which terms matched it and flag missing or ambiguous terms.
- Write the selection to standard output as JSON or YAML, with diagnostics on standard error. Use the same records for both formats. Keep identifiers and spellings intact, including accents. Include the reference name, schema version and selection so a reader can tell what the extract covers.
- For a maintained file, `--check` rebuilds the complete reference and reports missing, invalid or stale output without writing. Only `--write` replaces it, after validation. Reject filters in either mode. Leave the last good file intact if a source is missing or malformed.

## When the general tool could replace the two generators

Keep both scripts for now. As the export command takes over each reference, its standalone generator could be retired. Move the reusable functions into shared modules and migrate the callers, tests and documented commands first.

- `generate_language_pronunciation_analogues.py` builds `language_pronunciation_analogues.json`. Preserve the language and family lookup used during batch preparation, the source of each analogue and the audit of name records with no matching language guidance.
- `generate_taelgar_lint_values.py` builds `taelgar_lint_values.json`. Preserve the validator's checks on accepted values, aliases and hashes of the source declarations.

Compare each replacement with the existing generator on the same inputs. Verify that the validator and batch linter can still read the resulting files and detect outdated references.

## What to maintain

Start with an on-demand name index and the existing language reference. Test duplicate names, shared aliases, missing frontmatter names, inherited language guidance and changed or deleted sources. Check that repeated builds give identical output, that JSON and YAML round-trip to the same records and that the current language reader still works.

Keep one-off extracts local. Limit each reference to the folders and fields it needs. Exclude private DM material, secrets and unpublished working notes from shared extracts. An alias alone can give away a character's identity. For player-facing use, apply the intended audience's visibility rules before selecting even the names and paths.

Add another reference to the same command when a specific task calls for it. A session index by campaign and date or a list of places by region might be useful. Record who uses it, which sources control it and how to rebuild it. Check in a generated reference only when a continuing consumer needs it between builds. When the last consumer goes away, review the entry for retirement. Keep any snapshot needed to document an earlier study with that study.
