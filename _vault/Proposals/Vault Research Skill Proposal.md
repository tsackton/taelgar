---
tags: [meta, status/check/ai]
---
# Vault Research Skill Proposal

> [!info] Implementation proposal · 11 December 2026
> Deferred until after the current cleanup.

## What question would it answer?

A DM developing an article might ask, “What did we discuss about Amberglow's defenses, and which details appeared in play?” A search for Amberglow can turn up a dedicated conversation, a passing comparison, and several copies of the same exchange. Reading all of them consumes tokens. Selecting a few files by title can miss the answer.

Build a read-only skill that takes a question and, optionally, a note or campaign to establish scope. Its answer should give the relevant passages, their sources, and enough context to tell what was discussed, what was adopted, and what remains uncertain. A topic without a corresponding vault page should also be searchable.

## First version

1. Resolve the subject against filenames, names, aliases and linked display text. Search the specified folders for these forms and for distinctive terms from the question. Return ambiguous identities as separate candidates.
2. Extract short passages around matched lines. Keep the heading, vault-relative path, line range, and speaker or date when available. For a conversation, include enough of the preceding question and subsequent reply to preserve qualifications or rejection of an idea. Reuse existing link readers and evaluate the lint batch's private DM excerpt and duplicate-grouping code before writing another extractor.
3. Give the reviewer the passages that address the question first. Group repeated copies and keep their source pointers. Let the reviewer expand context, follow a reference or try another search term when a passage is inconclusive. Report the scope searched and the number of matches omitted when the excerpt budget is reached.
4. Answer with short citations to the passages used. Preserve conflicting accounts and identify questions the search leaves open.

## Sources and audience

Search `Worldbuilding` for development history, including ideas that were revised or rejected. Consult campaign records or canonical notes when the question asks what happened in play or which version is established. A repeated proposal can still be provisional.

For private DM research, include local `_DM_` material and Git-shared, nonpublic `_dm_notes` when relevant. Keep each passage's source and visibility attached through retrieval and summarization. Deliver private results in the DM conversation. For a player-facing answer, assemble the evidence from sources appropriate to that audience before sending excerpts to the reviewer.

## How to judge a trial

Try the Amberglow question, a topic with mostly incidental mentions, and a question whose answer appears only in private prep. Have a DM identify the passages that matter. Compare the skill with ordinary agent-led vault search on the same questions. Record which relevant passages each found or missed, how many full notes the reviewer opened, and how many input tokens the retrieved text consumed. Check that the citations recover the original context and that player-facing results use only shareable evidence.

Start with on-demand search. Use the trial to decide whether maintaining a persistent index would save enough repeated work to justify it.
