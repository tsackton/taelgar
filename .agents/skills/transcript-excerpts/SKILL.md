---
name: transcript-excerpts
description: Pull verbatim exchanges, quotes, and audio highlight candidates directly from a polished RPG transcript. Works with a session bundle or a standalone transcript and can save selected mapped excerpts.
---

# Transcript excerpts and highlights

Use the registered polished Markdown for a Taelgar bundle, or the supplied standalone polished transcript. The user can name an exchange, person, theme, UID range, or ask for highlights across the whole session. Find candidates in the polished speech. When available, current interactions, segments, or time and location markers can help find a passage. Check it in the original polished text before quoting. For whole-session highlights, read across the whole session. Match the requested count when the material supports it.

From the vault root, use the helper to retrieve complete mapped turns:

```sh
python3 -B .agents/skills/transcript-excerpts/scripts/excerpt.py --session-yaml "$MANIFEST" --uids u0031 u0038
python3 -B .agents/skills/transcript-excerpts/scripts/excerpt.py --transcript "$POLISHED" --uids u0031 u0038
```

Omit `--uids` to read all turns. The helper prints verbatim Markdown, including corrected speakers, uncertainty, and original character spans. It reports the actual UID bounds separately and includes adjacent turns that share a boundary UID. Distinguish that surrounding context from the passage selected. Prefer the bundle reader for registered files so its fingerprints and cleaned-source coverage are checked. For standalone prose without UID comments, copy the original wording directly and cite real line numbers or a heading and speaker. Preserve unresolved speakers and wording.

## Deliver the requested selection

- **Exchange or quotation.** Show the exact passage or short quote, attributed to its polished speaker, with the source and inclusive range. Keep each speaker's words distinct. Give only enough surrounding exchange to make the selection intelligible.
- **Audio highlights.** Offer a short label, speaker(s), source range, and why each clip is worth hearing. Use verified recording times when available. UID offsets measure text, not audio time. For requested listening pages use the [audio review workflow](../process-transcript/references/audio-review.md).
- **Saved work.** For a requested bundle excerpt, add `--save-as faldrak-exchange`. This writes `cleaned/transcript-excerpts/faldrak-exchange-transcript.md` and preserves an identical file on rerun. Inspect any differing existing file before an authorized refresh with `--expect-sha256 HASH`. If asked to save highlight candidates, keep the selections and source ranges in `cleaned/transcript-excerpts/highlights.md`. Read existing candidates and preserve their IDs and decisions on updates. Otherwise return the selection in chat.

Existing recap pull quotes, audio selections, and older files in `cleaned/beat-transcripts/` may contain human edits. Leave them in place. Apply a requested adjustment only to the selected entries. Verify reported wording, speakers and ranges against the polished source. Route a requested source correction through [correct-transcript](../correct-transcript/SKILL.md) before refreshing a saved excerpt.
