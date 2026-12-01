---
name: vault-catch-up
description: Give a Git-based briefing on what happened in the Taelgar vault since the reader last checked. Use for a broad catch-up from a date, the reader’s last commit, or another checkpoint, with emphasis on lore and notes awaiting review.
---

# Vault catch-up

Return a read-only briefing in chat. A reader should come away knowing what changed in Taelgar, which pages deserve a look, and what changed about using the vault.

## Establish the range and audience

- Use the checkpoint the reader supplies. Resolve a date in the reader’s timezone. For “since November 20,” include November 20 by taking the branch snapshot immediately before local midnight as the baseline. Use the first-parent history for branch snapshots so a later merge is counted when it reached the branch. If the range predates the first commit, include the initial additions.
- For “my last commit,” identify the reader’s Git author identity from the conversation, local Git configuration, and reachable history. Check aliases if needed. Find their latest authored commit reachable from the requested endpoint, verify its identity, and use its resulting tree as the baseline. Include later work by **all** contributors unless the reader also asks for an author filter.
- Accept a hash, tag, branch, previous briefing’s ending SHA, or identifiable event such as “after the climate atlas landed.” Verify the commit behind a named event. If “last checked” has no identifiable checkpoint, ask for one. Clarify ambiguous identities, events, or diverged histories when the choice changes the answer.
- Use the checked-out branch’s committed `HEAD` as the default endpoint. State the checkpoint, branch, and ending short SHA so the reader can reuse it next time. If asked to include current edits, describe staged, unstaged, and relevant untracked changes separately.
- Follow the reader’s choice of regular vault, DM notes, or a mix, including a named campaign or relative emphasis. When asking for a checkpoint, invite that preference in the same question. If the checkpoint is clear and no focus was given, lead with the regular vault and keep DM coverage brief. For player-facing output, omit private and unpublished details. Git tracks shared DM material in `_dm_notes/`; the vault ignores local `_DM_/`. If private changes are requested, say which history is available. File timestamps cannot establish what text changed.

## Read what changed

Start with `git diff --name-status -M BASE END` and the scoped commit log. Inventory added, changed, moved, and deleted files across the vault, including support files. Read the endpoint patches and both versions of relevant notes with `git diff -M BASE END -- <paths>` and `git show REV:path`. Inspect earlier commits when needed to explain a move, restoration, or review decision. Report the net result once. Commit messages and generated headers alone cannot establish a lore change.

Read frontmatter tags at the relevant revisions, including inline YAML lists and block lists. For deleted pages use the baseline, and for moved pages follow the old and new paths. A tag mentioned in a dashboard query, comment, or lint report does not tag that note.

## Write the briefing

- **Lead with lore and play.** Group related pages by the person, place, event, or campaign they change. Say what the reader would now understand differently. For a correction, give the old and new claims when both matter. Distinguish established reference lore, events or beliefs recorded in play, and ideas still in development. Metadata that changes a fact, such as a death date or allegiance, belongs here.
- **Draw attention to review decisions.** Among changed notes, call out those carrying `status/check/*`, including flags already present at the baseline. Link the note, name the flag, and identify the specific passage, field, or question when the note supplies one. For `status/check/ai` alone, identify the edit awaiting human review. Group routine cases when appropriate. Mention a cleared flag as a change in review state when useful. Omit `status/check/lint` from review callouts, even on mixed-tag pages, while still reporting their other checks and substantive lore.
- **Keep AI-designated notes brief.** Give a short line or group related notes tagged `ai` or `ai/…` unless the reader asks for more. A separate non-lint check on such a page still gets a specific review callout. The tag `status/check/ai` alone carries no AI designation.
- **Close with vault upkeep.** Briefly describe meaningful tooling, administrative metadata, and organizational changes, grouped by what the reader can now do or where they will find things. Distinguish moving existing material from adding lore. If the interval contains only upkeep, say so.

Link findings to the pages worth opening, or identify the revision and former path for a deletion. Before sending, check substantive claims against the scoped diffs, review flags against note YAML, and private details against the intended audience. An empty range warrants a single sentence.
