---
tags: [meta, status/check/ai]
---
# Session Statistics Utility Proposal

> [!info] Implementation proposal · 11 December 2026
> Deferred until after the current cleanup. The command below is a proposed interface. No utility has been implemented.

## Questions to answer

How much of a session goes to exploration, social interaction, planning or combat? How often do sessions have no combat? How long does a recorded round take when four or five PCs participate? A DM should be able to ask these questions across campaigns or over time using the transcripts and structured extractions already on disk.

## First version

Build an on-demand Python command backed by a small module in `_tools/Scripts/taelgar/`. For example, a Dunmari Frontier export would use

```sh
python3 _tools/Scripts/session_stats.py --campaign dufr --output /tmp/dufr-stats
```

Accept repeated campaign IDs and an optional session number for a single campaign. Write two tables to the chosen directory and print a coverage summary. Leave session preparation, source bundles and existing reports untouched. No new transcription, AI extraction or Obsidian session is needed.

| File | One row per | Fields |
| --- | --- | --- |
| `sessions.csv` | Registered session with a manifest | Campaign, session number, play date, source type, listed PC count, recording length, elapsed time by segment class, unclassified gaps, combat share, encounter and round counts, coverage and limitations |
| `encounters.csv` | Recorded combat segment | Campaign, session number, encounter ID and title, segment ID, start and end UIDs, elapsed time, recorded rounds, matching PCs with regular turns, minutes per round and minutes per round per participating PC |

Keep source paths and fingerprints with the rows. A fight that continues into the next session yields two records. A reader can follow the evidence before treating them as one encounter.

## How to calculate the numbers

1. Follow [[_vault/Campaign Registry#Session bundles and notes|the registry conventions]] through `taelgar.campaigns` and `taelgar.sessions`. Use the actual manifest stem for adjacent files. Preserve point identifiers such as `12.10` and sort them with `session_sort_key`.
2. Validate the transcript, segment and combat references against their source files. Report missing or stale inputs by session and identify the affected measures. Keep valid independent results. A verified session with no combat has zero encounters. Missing evidence leaves the corresponding value blank.
3. Share the timing calculation with [the session review renderer](../../.agents/skills/extract-session-structure/scripts/render_review.py). Move its timing functions into a shared module and expose elapsed time per segment as well as category totals. Count internal pauses, assign overlap once to the earlier block, and report gaps separately. Keep legacy gameplay totals intact when finer classifications are unavailable.
4. Divide combat time by recording length and by classified elapsed time in separately labeled columns. Divide encounter duration by recorded rounds for average pace. For the per-PC measure, divide again by the number of distinct roster PCs matched to regular turns. Flag uncertain matches and leave undefined ratios blank. Individual rounds have no measured start and end times.

## What stays specific to a study

Character levels, split-party exceptions, in-person gatherings, enemy rosters and exclusions from speed comparisons need human judgment. A study can join reviewed annotations by campaign, session and encounter ID. Keep its filters, graphs and conclusions with that study. The basic export should work without any of them.

## Verification

Start with synthetic bundles covering point sessions, overlapping timestamps, gaps, missing and stale artifacts, a session without combat and a partial final round. Check that encounter durations sum to classified combat time and that the session review and export agree. Repeating an export on the same inputs should produce identical rows.

For a read-only comparison, use the [November 2026 combat study](../Analysis/sessions/combat/report.md) and its [encounter table](../Analysis/sessions/combat/encounters.csv). The study covered 160 sessions and 150 combat records across five campaigns. Compare matching records and explain differences from later classifications. Preserve the original snapshot.

The study's reproduction instructions refer to the retired [analyzer at vault commit 87d09c2b4](https://github.com/tsackton/taelgar/blob/87d09c2b439255fc0d6a15a3efeb23cede55f088/_vault/Analysis/sessions/combat/analyze.py). It depended on the former scene mapper. Use the current transcript reader and provenance checks when implementing this proposal.

## Possible extension for vault word counts

How much text is in the vault, and how much of it repeats across notes? Allow a count over a selected folder, a campaign's session notes or the whole vault. This should work on Markdown alone, even when there are no transcripts.

Report two figures for the same set of files. Count all words in the selected text, then count them again with each distinct line included only once across the entire selection. A five-word line that appears in ten notes contributes 50 words to the first figure and five to the second. Adding up separate folder counts would miss repetitions across folders.

For comparison with the retired `count_words.py`, exclude opening YAML frontmatter and blockquote or callout lines from both counts. Use the shared frontmatter reader, split words on whitespace and ignore trailing whitespace when comparing lines. Report the scope, exclusions and any unreadable files with the totals. The difference measures exact line repetition. Rewrapping a paragraph can change it.
