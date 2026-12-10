---
name: generate-legacy-recap
description: Draft a Taelgar session recap from player accounts, played email turns, raw notes, polished speech, or mixed sources. Produces the established session-recap Markdown for human review and optional session-note rendering.
---

# Generate a legacy session recap

Start with the session and the material the user identifies. Read the primary play record in full. It can be an authored account, an email exchange, pasted notes, a partial transcript, or a combination. In an existing bundle, read the cleaned manifest for identity and dates, and use the archived local sources even when an older manifest records a path from another computer. Use supplements to fill gaps only where they record play. Adventure prep can clarify names and context. Keep planned events, DM-only information, disputed details, and guesses out of the player-facing account.

Write the requested draft directly. A brief exchange can occupy one titled passage. Divide a longer session at natural changes that help the reader. Keep a player's distinctive wording when their account is the source. Use the timeline for meaningful changes in time and distinguish people the party met from those only mentioned. List the actual sources under `## Source Files`. Use file paths, email subjects and authors, document headings, or genuine source ranges as available. Keep conflicting accounts attributed and flag material questions at handoff. Unknown dates can stay unknown.

## Use the existing recap format

Use [the starter recap](assets/recap.md) for the required Markdown headings and field spelling. Replace the example text. Include the summary, narrative, and supported cast and place details. Keep required empty sections and their subheadings empty. Add a timeline entry when useful and provide the narrative lengths the destination template displays. `recap-001` identifies a passage within this document. The reader accepts passages without beat IDs, transcript UIDs, or intermediate files. For a fuller example of cast history, visited places, and dated timeline entries see [Mawar 1](../../../_sessions/mawar/mawar-adventures-001/cleaned/mawar-adventures-001-session-recap.md). Its historic beat fields can be omitted.

For Cleenseau, read [cleenseau-note](../cleenseau-note/SKILL.md) before drafting. Its editorial choices, player-voiced long narrative, quote approvals, and source attribution apply. Use the authored turns for played email, and a Dreamwidth post when available. Leave separate writings linked as the campaign workflow directs.

A chat draft can begin from loose sources. For an authorized saved recap use the existing bundle's `cleaned/<bundle-stem>-session-recap.md` beside its session manifest. [Prepare session source](../prepare-session-source/SKILL.md) owns creating a missing bundle when needed. Treat an existing handed-off recap as human-owned. Limit revisions to the requested passages and retain choices about quotes, images, and omitted material.

For a newly drafted file, run the existing parser from the vault root:

```sh
python3 -B -c 'import sys; from pathlib import Path; sys.path.insert(0,"_tools/Scripts"); from session_recap import parse_recap_body; parse_recap_body(Path(sys.argv[1]).read_text(encoding="utf-8"))' "$RECAP"
```

Read the result against the source for accuracy and the intended template for completeness. For example, the Cleenseau note uses the timeline and its companion narrative uses `#### Long`. Hand off the recap and any open editorial questions. Component generation, rendering, and changes to the final note belong to a request for that work.
