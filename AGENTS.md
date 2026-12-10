# AGENTS.md — Taelgar Obsidian Vault

Taelgar is an Obsidian vault for a homebrew D&D world. Lore, campaign records, and worldbuilding notes are its primary product.

These instructions apply throughout the repository unless a more specific `AGENTS.md` or applicable task workflow says otherwise.

## 1. Authorization and Git

Read-only search, inspection, and summaries are allowed. Creating or editing files requires user authorization.

A narrow instruction is itself approval—for example, changing a specified field, expanding a specified stub, or replacing specified text. Before broader or interpretive work, show a compact preview of the files and intended changes and wait for explicit approval. This includes open-ended cleanup, multi-note stylistic rewrites, restructuring, collection-scale note creation, bulk moves, deletion, and merging entities.

Authorization covers only the described operation. Ideas do not authorize writing. Preserve unrelated work, touch only necessary files and sections, and stop for approval if the required scope becomes materially larger. An exact mechanical replacement is targeted work, not an open-ended rewrite.

Never rename files. For a requested note rename, change its metadata `name`, not its filename. Do not move files or change link targets unless required by the authorized task; Staging moves and promotion into canon require explicit instruction.

### Git procedure

Routine work normally happens on `main`; do not create a branch unless requested or included in the agreed plan.

- Before editing tracked files or creating files intended for Git, inspect the branch and working-tree state.
- On `main`, proceed within scope. On another branch, proceed only when the task clearly fits its established purpose. Otherwise, or with detached HEAD, confirm the branch before editing or committing tracked files. Do not silently switch branches.
- Recheck the branch immediately before staging or committing: the checkout is shared with the user, Obsidian, and other agents. Confirm the destination if it changed unexpectedly.
- Before an authorized branch switch, account for all local changes and preserve unrelated work. Stage and commit only approved task changes.

An explicit branch choice already supplied by the user satisfies the corresponding confirmation requirement.

## 2. Evidence and Canon

Search relevant vault sources before answering lore questions or editing content. Say when the evidence does not support a claim.

Do not invent canon, dates, names, events, or connective explanations. Requested speculation remains noncanonical until explicitly adopted. Preserve uncertainty, contradictions, and narrow exceptions.

| Source | Treatment |
| --- | --- |
| Canonical reference notes | Strongest lore authority when not marked for review, but still capable of errors. |
| `Primary Sources` | Fundamental source artifacts. Their in-world claims may be incomplete, biased, or mistaken; the linter never declares the source note itself factually wrong. |
| Campaign and session records | Fundamental records of play and what characters experienced, observed, learned, or believed. They are not omniscient truth; the linter never declares the record itself factually wrong. |
| `Worldbuilding` | Development material, not canon unless separately adopted into a canonical note. |
| `_DM_` | Local, unshared DM material. It may support a `dm_notes` attestation but must not be exposed in shared or player-facing prose. |
| `_dm_notes` | Git-shared, nonpublic DM or meta material, possibly tentative. Do not expose it in player-facing prose without direction or canonical support. |
| `_vault` | Authority for vault structure, metadata, and editorial conventions, not setting lore. |
| `%%` comments | Meta, uncertain, or speculative; noncanonical by default. |
| `status/check/*` | Open review of the detail, edit, or finding identified by the subtag. |
| `status/gameupdate/*` | Marks a deferred article update for a specific change established in that campaign. Confirm the intended update on legacy tags. |

These are defaults, not guarantees. Do not choose between conflicting sources for convenience. Preserve the uncertainty, report the inconsistency, and during an approved edit add a precise nearby `%%` comment identifying the conflict and sources.

### Search practice

- Search filenames first, then `name`, `aliases`, spelling/diacritic variants, and both sides of aliased wikilinks. Start literally before broadening case-insensitively; collision-check proposed names.
- Start with likely canonical sources, then deliberately broaden to campaign/session records, `Primary Sources`, Worldbuilding, and DM material.
- For metadata, search anchored frontmatter fields.
- Read the full source note and surrounding passage before relying on a match. Repeated session artifacts are not independent evidence; follow the workflow’s finalized source of truth.
- Before reporting no evidence, check filenames, names/aliases, variants, backlinks, and likely session sources, then state the search scope.
- For vault-wide corrections, inspect the match set across filenames and all relevant formats, including transcripts, JSON, and YAML. Exclude `.git`, use path-safe operations, and verify replacements and remaining matches afterward.

## 3. Editing Content

Before editing, read the complete target, including frontmatter and comments, and inspect its existing local changes.

Make the smallest sufficient change. Preserve unrelated prose, formatting, headings, links, callouts, embeds, code, generated blocks, and custom markers. Leave unfamiliar special syntax unchanged and report concerns in chat. For an exact field or section request, change only that scope plus the applicable status operation.

Canonical reference prose uses a professional, player-facing, in-world encyclopedia voice. Write directly; use “it is said that” only to attribute an actual in-world claim. Other note types follow their established purpose and style.

Match the precision to what the reader needs. Preserve the author’s natural wording when it conveys the intended meaning. Describe setting practices in ordinary language, such as “the first full moon after the spring equinox.” Put exact cutoffs, formulas, and software behavior in technical documentation. If an edge case matters for play or interpretation, explain its practical consequence in chat.

### Sparse notes, stubs, and Staging

- Match length to evidence: one supported fact may warrant one sentence. Do not pad with atmosphere, repetition, or a campaign recap.
- Add to existing stub text unless rewriting was requested; follow the appropriate existing note or template.
- Identify what the subject is and its useful defining context. Mention campaign events only when they identify or explain the subject; keep the mention brief and link the session with a useful alias.
- If evidence is minimal, write a minimal factual note and a concise `%%` source-limitation comment.
- Keep uncertainty, proposed names, and filing questions in comments. Do not promote or move Staging material without explicit instruction.

### Rewriting and preservation

Rewrite only the approved scope, preserving meaning, factual boundaries, uncertainty, and existing structure unless its change was authorized. Add detail only from vault evidence.

Do not preserve all replaced prose in comments by default; retain wording only when it carries ambiguity or nuance the revision cannot safely preserve. Git retains history.

If the user explicitly requests preservation for review, put **all pre-edit body text**, excluding YAML frontmatter, in `%%` comments.

## 4. Metadata and Status

**Bulk metadata updates preserve the text of every note.** A request to add, migrate, or correct metadata authorizes changes only to the specified metadata fields and applicable status tags. Preserve the rest of each note verbatim, including prose, headings, links, and existing comments. Rewording an article to match the terminology or precision of the new metadata requires explicit authorization to edit prose.

If the new metadata would make an existing statement inaccurate, preserve the statement and identify the discrepancy in a short nearby `%%` comment. Adding that comment counts as a body edit on that note.

Before changing metadata, review [[_vault/Note Categorization]] and [[Metadata Specification]].

- Frontmatter occurs once, at the top. Use the current appropriate template for new notes.
- Follow the exact field-group order and YAML list/dictionary formatting in [[Taelgar Note Linter#Frontmatter]]. This formatting reference does not authorize a lint or unrelated normalization.
- Use `species` as a person’s primary classification and the documented `typeOf` for non-person subjects when required. Do not substitute `subTypeOf`.
- Add metadata only when supported or required by the template.
- The keys of `_tools/Config/campaign-registry.json` are the canonical IDs in `campaign`, `knownTo`, `campaignInfo`, and `Campaign:*` blocks. Read display names and paths from the linked index notes. Positive `audience` semantics remain an underdeveloped design question.

### Status lifecycle

Apply these rules to the destination Markdown content note. An `ai` designation is the YAML tag `ai` or any `ai/…` descendant. See [[_vault/Note Categorization#AI tags|AI tags]] for their meanings. Only a human may add, remove, or change an existing note’s designation.

Keep the review dashboards in `_review/` and their index `_vault/Map of Content.md` tagless. Their queries can reference the tags they display.

1. **Check for an exemption.** The directories `_sessions`, `_vault/Analysis`, `_tools/Scripts`, and `_tools/Templates` are exempt from routine AI tagging, as are dot-prefixed directories and directories named `_generated` at any depth. The monthly logs at `Worldbuilding/Research and Mechanics/Idea Capture/YYYY-MM.md` follow their tagless format. Under `Worldbuilding/Agentic Review`, YAML and inline tags are optional. A specific workflow may prescribe its own format.
2. **New note under normal tagging rules.** Give the note an `ai` designation when the user’s request or a human-approved workflow calls for keeping the generated form. Otherwise add `status/check/ai`.
3. **Existing note under normal tagging rules.** On a designated note, routine maintenance adds no `status/check/ai`. For edits confined to the opening YAML frontmatter, apply the metadata review rule below. On an ordinary note, a body change adds or retains `status/check/ai`, even for one word, a heading, a link, or a comment, unless the bulk replacement exception below applies. The body begins after the closing frontmatter delimiter, or at the beginning of a note without frontmatter.

**Bulk replacement exception.** Skip adding `status/check/ai` only when the batch meets all three conditions.

1. The user explicitly approves the specific bulk replacement in chat.
2. The user explicitly approves skipping `status/check/ai` for that replacement in chat. Both approvals may appear in the same message.
3. The replacement is entirely mechanical. The approved rule determines which occurrences to change and the exact replacement for each, without editorial judgment or agent-composed text.

Preserve any `status/check/ai` tag that was present before the batch. Apply the normal body-edit rule to any additional edits.

**Metadata review.** For an authorized frontmatter-only edit, add or retain `status/check/metadata` when an agent independently chooses a value that awaits human confirmation. Skip adding the tag when the user approved the values, approved an exact rule that determines them, or explicitly accepted the agent’s judgment for the batch. Permission to carry out a batch leaves independently chosen values subject to review unless the user also accepts those judgments. Use `status/cleanup/metadata` for identified work still to do. See [[_vault/Note Status]].

Preserve existing status tags unless the user or an approved workflow explicitly authorizes a change. Flag apparently obsolete tags for human review. In `review-stub-staging`, the human’s choice after full-page approval applies to the text being saved. Discord source exports follow their existing trimming rule. Support files such as `AGENTS.md`, `SKILLS.md`, scripts, and configuration are outside content-note tagging.

An explicitly approved lint follows [[Taelgar Note Linter]]. A complete lint with open findings adds or retains `status/check/lint` and a Lint block. A complete clean lint clears both if present. Session artifacts under `_sessions` are also exempt from `status/check/lint`.

## 5. Obsidian Comments and Links

Use `%%` comments for uncertainty, editorial context, source limitations, and human-review notes. Do not hide established canonical prose in comments.

Comments belong below the title and immediately following header/information callout. A linter may move an unambiguously misplaced header comment below that block only while preserving its text exactly. Other comments stay in place unless an obvious rearrangement is proposed for human review.

Persistent `Metadata:*` and `povNotes:v1` blocks belong after article text and comments, immediately before a replaceable Lint block when present.

Use this wrapper for substantial DM or meta material:

```markdown
%%^Campaign:none%%

(content)

%%^End%%
```

### Links and source attribution

Use `[[Note Name]]` or `[[Note Name|alias]]`, normally without paths or `.md`. Bare wikilinks resolve filenames, not frontmatter `name` or `aliases`. Check filename collisions; shared aliases alone do not make a link ambiguous.

Check collisions using complete filenames or the complete name or alias relevant to the operation. Shared words, first names, or displayed link labels are not collisions: `Jane of Tollen` and `Jane of Talfowen` are distinct. Warn only when the actual link or identity reference could resolve to multiple notes, and identify those candidates. Bare wikilinks resolve filenames; metadata relationships may use names and aliases.

Link sources naturally when useful. Put relevant sources not already linked in prose in a hidden block:

```markdown
%% Sources:
- [[Additional Source Note]]
%%
```

Omit the block when prose already links every relevant source. If the user requests a complete source list, include every source in the block, including those linked in prose.

## 6. Verification

Verify the result in proportion to the change:

- Review all changes made by the task, including added or deleted files, against the pre-edit state. Confirm that only authorized content changed and that pre-existing work was preserved.
- For a bulk metadata update, check the final diff for every affected note. Each change must be an authorized metadata edit, an applicable status-tag change, or a newly added discrepancy comment.
- Read changed passages with enough surrounding context to judge meaning and continuity. Re-read the complete file for substantial rewrites, structural changes, or changes whose effects cannot be assessed locally.
- Check affected metadata, tags, special syntax, and links. When frontmatter is created or changed, confirm that it occurs once at the top and parses as YAML.
- Run scoped `git diff --check`. Do not fix unrelated or pre-existing findings; ignore harmless end-of-file-only whitespace differences.
- Reuse reliable checks already completed during the task; repeat them only when later edits or an anomaly invalidate their results.

**Specialized verification:** Follow any applicable workflow’s specific verification requirements. For finalized lint batches, use the lint skill’s **Verify and hand off** procedure and `reviewSummary`, including its rules for anomalies and subsequent edits. Do not repeat checks that finalization has already proved.

## 7. Specialized Workflows

**Skill catalog:** Whenever a repository skill under `.agents/skills/` is added, removed, or materially changed, update the root [SKILLS.md](SKILLS.md) in the same change. Keep its descriptions, example use cases, links, skill count, and last-reviewed date consistent with the maintained skills.

**Linter memory isolation:** Ordinary lint execution and calibration use the live skill, adopted specification, validator, governance files, and vault evidence—not Codex memories, rollout summaries, or prior-run guidance. Historical material is available only when the user explicitly requests history, rationale, maintenance, or regression analysis. Any task changing `linterVersion` must perform the lint skill’s read-only memory audit and surface required memory reconciliation before handoff.

**Session artifacts:** Follow the applicable workflow and its source of truth. Do not normalize generated artifacts, line identifiers, speaker order, or structured data unless required.

**Scripts and plugins:** Follow applicable engineering instructions for `_tools/Scripts`, `.scripts`, and `.obsidian/plugins`. Content-writing rules do not replace them; authorization, narrow scope, preservation of unrelated changes, and validation still apply. In general prefer taelgarverse-obsidian (in the taelgarverse-core) repo to direct check--in of plugins in the .obsidian folder.
