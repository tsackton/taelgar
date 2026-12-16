---
name: vault-research
description: Answer Taelgar lore questions, find missing lore, or review a single note for DM notes cleanup and visibility, a play/canon check, or a brainstorming and source-link check. Compare recaps, transcripts, connected vault notes, DM material and discussions. Recommend changes in chat, read-only.
---

# Vault research

Answer the question in chat. An article, a campaign or a topic without a page can all be starting points. Use the vault's evidence rules. Do not write research files, change notes, run a lint or promote an idea into canon.

## Choose the audience first

Use `--audience dm` for private research with the DM. For player-facing work start fresh with `--audience player` and only terms the audience can know. Add `--campaign` with a registered ID for that party. Without it, player retrieval excludes campaign records. If the party is unclear, use general material or clarify.

Player mode is conservative. It excludes private folders, conversations, raw transcripts, comments, restricted or undated-view blocks, and notes with publication exclusions. A matching campaign can contribute recaps and matching campaign blocks. Review actual shareability, point in time and party knowledge before answering. A visible page or `knownTo` entry alone cannot establish what a party learned. Keep hidden leads, paths, proposals and counts out of player results. For player follow-ups inspect only audience-filtered passages. Never pass a DM result to a player-facing reviewer.

## Frame the question

Start with the specific question asked. For a focused question, follow the relevant evidence without expanding into a review of the entire subject.

For **“What lore is known about this subject that is missing from their note?”**, compare all four sources against the note. Draw on the reviews below where relevant. Lead with the gaps. Reserve detailed editorial proposals for cleanup or review requests.

### Single-note reviews

For private DM work, infer the review from the request and read the linked instructions before searching. Combine reviews when asked, sharing one investigation and one set of proposals. These choices guide judgment and reporting. They require no extra command-line flags.

| When the user wants to… | Read |
| --- | --- |
| Recover DM material, assess secrets and comments, or decide what can be brought forward | [DM notes cleanup](references/dm-notes-cleanup.md) |
| Check a note against play, find missed developments or investigate a deferred campaign update | [Play / canon check](references/play-canon-check.md) |
| Recover ideas and their sources, propose a noncanonical section or improve worldbuilding links | [Brainstorming check](references/brainstorming-check.md) |

Consider all four sources, spending time where the answer depends on them. A focused review can follow a lead in another source without expanding into a second full review. Keep player-facing requests within the permitted view, even when the question involves a note comparison.

Check visibility for each proposed destination, including links and source labels. Keep local material and private citations in the DM conversation. Base shared or public drafts on evidence cleared for that audience. Flag any decision needed to release additional material. Verify publication safety independently of the helper's retrieval labels.

### Compare against the note

- Resolve the exact target and use `--note` to anchor the search. If there is no identifiable note, explain that limitation before reporting what is known. Do not treat everything found as missing.
- For DM research, read the full target first, including frontmatter, campaign and date blocks, private material and comments. For player research compare only against the permitted view. Record what the note already covers, its point in time and any qualifications. Treat lint reports as leads to verify.
- Look beyond topics already mentioned on the page. Search the subject across all four sources, then follow names, events and relationships found elsewhere. For DM cleanup, track which original prep passages contain unique material and which repeat the same idea.
- Compare claims by meaning. Skip restatements unless duplication or visibility is under review. For partial coverage, identify the extra detail and cite both the existing passage and the new evidence. Distinguish a genuine omission from something already present only in metadata, a restricted block or a comment. Flag later developments separately from contradictions. Keep unused prep and proposals in their own sections even if they appear nowhere else.
- Prioritize consequential details about the subject. Report when no substantive gap surfaced within the search scope. Discovery leaves decisions about inclusion, publication and retiring prep to the DM.

## Search, then follow the evidence

Run from the vault root with Python 3 and PyYAML. The helper prints JSON and keeps no index.

```sh
python3 -B .agents/skills/vault-research/scripts/research.py Amberglow --audience dm --focus defen --focus refuge --focus protect
```

1. Translate the question into a subject and a few distinctive `--focus` terms. These boost matches. `--also` adds another literal phrase to search for, including names discovered in the first pass. Matching ignores case and diacritics. Check exact spellings, variants and both sides of links. Inspect `identities` before combining hits. A display label is a lead. With collisions, investigate each candidate separately using `--note 'vault/relative/path.md'` and check who each passage means. A unique anchor adds its filename, name and aliases. With no page, keep searching the topic directly.
2. Look at each relevant source below. Follow a mechanism, participant, place, or distinctive phrase across sources, including linked pages that never mention the starting subject. Check the anchor's outgoing links and incoming references. Compare real-world dates separately from in-world chronology. Avoid inferring which version inspired another from a shared phrase.
3. Narrow a second pass with repeatable `--source dm|discussion|play|vault` or `--folder 'path'` (also accepts a file). Folders limit passage retrieval after identity lookup. `--campaign dufr` keeps general material and filters identified campaigns using the registry, declared campaign and registered directories. Unassigned material still needs review. Use `--only recap` or `--only transcript` to inspect one kind of play.
4. Expand promising results with `--context N` neighboring nonblank lines or turns on each side. Check the full source note and surrounding exchange before relying on it. Check preceding questions, corrections, later replies and rejected suggestions across heading boundaries. For transcripts verify the mapped exchange with [transcript-excerpts](../transcript-excerpts/SKILL.md) using the indicated UID bounds. Keep uncertainty, speaker labels and split turns intact.
5. Check `scope`, `skipped`, and each category's `omittedUnits`. Defaults are four passages per category and 16,000 serialized passage characters overall. Increase `--limit` or `--budget`, reduce context or narrow scope when strong leads are missing. Oversize exchanges may be omitted. Counts refer to matching lines, chat messages, heading leads or linked turn groups, including copies. They do not count independent sources. For a negative claim check alternate names, backlinks and likely session sources directly within the allowed audience. State coverage gaps.

## Distinguish four sources

| Source | How to read it |
| --- | --- |
| DM notes | Distinguish local `_DM_` and `SECRET`, Git-shared nonpublic `_dm_notes`, and reader-revealable `Campaign:none` on published pages. Identify private constraints, unused options and plans. Check any apparent record of play against the session evidence. |
| Discussions and worldbuilding | Look for who suggested, qualified, rejected or adopted an idea. Include chats, emails, brainstorming, tentative pages and ordinary comments. Follow up on any apparent played exchange in correspondence. Repetition does not establish adoption. |
| Play | Session recaps, including email play recorded in session notes, and registered polished transcripts both count. Use recaps even without recordings. Cite them as recaps. Use transcripts for precise wording and speaker attribution. Group by campaign and session, preserve discrepancies, and separate table discussion, character reports and observed events. A recap and transcript of one session describe one event. |
| Vault connections | Trace links through reference notes, primary sources and authored stories. Identify what each note actually says and any open checks. Attribute in-world accounts. An authored story has the vault's assigned canonical weight even when it describes a scene outside play. |

These labels describe provenance. Verify how the passage was used. The helper searches Markdown in content folders, campaign notes, Worldbuilding and DM trees, plus registered polished speech for DM research. It skips AI review compilations, lint and metadata blocks, generated session copies, unprocessed recordings and prepared derivatives. Exact copies within compatible sources retain their citations. Compare near copies manually for changed qualifications.

## Build the report

Write for a DM who wants to recover the original material and judge it independently. Let the question and richness of the evidence determine depth and length. Retrieval limits control one search. Never turn them into a research deadline, word count or quota of sources. Respect a request for brevity.

- Reconstruct the strongest passages in context. Introduce the scene, question or decision, quote enough of the original exchange or text to preserve its meaning, then explain what it settles and what it leaves open. Include the follow-up that narrows a claim. Preserve voices, uncertainty and meaningful omissions. Mark cuts with […]. A paraphrase belongs outside quotation marks.
- Track how the idea developed. Use dated subheadings within each source class when helpful. Connect early alternatives to later decisions and actual play. Distinguish an in-world chronology from the order of drafting and play. When the history is uncertain, say so.
- Follow connected lore far enough to explain how the pieces fit. For example, when researching a defense, distinguish what keeps people out, what protects those inside and what happened when each was tested. Look for limits, exceptions and contrary evidence. Treat earlier research summaries as leads and verify against originals.
- Link the relevant passage beside each consequential claim or quotation with its path and line range. Identify the session and source form, transcript UIDs and speakers, or discussion date and participants. A list of links alone leaves the reader to do the research again.

Use this order, skipping empty or irrelevant sections. Title the report with the subject and make the question and audience clear.

1. **Summary** — Answer directly. For a note comparison, lead with the most important missing lore. Surface any limitation that changes the answer.
2. **Conflicts** — Include only when accounts disagree. Cite both sides and explain what remains incompatible after accounting for chronology and perspective.
3. **Established in play** — Group recaps and transcripts by session. Distinguish what the party witnessed from what they were told.
4. **Vault context** — Show what connected notes and in-world accounts add.
5. **DM notes** — Identify private guidance, plans and unused alternatives.
6. **Worldbuilding, brainstorming and chats** — Attribute ideas and track revisions, rejections and adoption.
7. **Proposed changes** — For reviews, group recommendations by destination. Give the current passage or insertion point, proposed wording or link, supporting evidence and reason. Separate any decision about adoption or disclosure from the prose it would allow. If nothing warrants a change, explain why. Leave files, metadata and source retirement untouched pending approval.
8. **Open questions** — End with material questions the evidence leaves unresolved, if any.

For each material conclusion, make clear whether it is established, probable, speculative or unresolved and explain why. A compact table can help when several sites or competing interpretations have different support. For a missing-lore report, show what the new evidence adds to the current wording and which prep still contains unique information. Avoid repeating the same finding in every section. Place any remaining search limits and omitted match counts near the relevant finding or before open questions, subject to audience restrictions.
