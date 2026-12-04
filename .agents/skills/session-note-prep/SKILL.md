---
name: session-note-prep
description: Run or resume transcript cleanup, entity mapping, and exchange extraction for a prepared Taelgar session. Route requests for a written-source recap to generate-legacy-recap and requests for the full structured review to extract-session-structure.
---

# Session note prep

For a recorded session, finish with the registered polished transcript, a current entity map, and the extracted exchanges. Resolve the campaign and session through the registry and use the existing bundle's single cleaned session manifest. [Prepare session source](../prepare-session-source/SKILL.md) owns bundle creation.

Use [process-transcript](../process-transcript/SKILL.md) to check status. Reuse finalized, current outputs. Otherwise resume cleanup, polishing, and review from the bundle. Surface consequential unresolved decisions through that skill's review and resume there when answered. Continue once status reports `finalized: true` and `outputsCurrent: true`. Retain accepted uncertainty.

Select the extraction the user requested.

- **Default session prep.** Use [check-session-entities](../check-session-entities/SKILL.md), then [extract-entity-passages](../extract-entity-passages/SKILL.md). A session prep request covers meaningful exchanges across the session. Use the passage skill's whole-session mode unless the user names a narrower scope. Inspect and validate existing products first. A valid partial collection may still need additional exchanges. Preserve stable IDs, human decisions, comments, exclusions, and reviewed passages. Follow the owning skill's procedure for changed inputs.
- **Full structured extraction.** Go directly from the finalized transcript to [extract-session-structure](../extract-session-structure/SKILL.md). Its shared reading pass includes entities and interactions. For a review-only request, use its review-only mode directly.

Report what was finalized, reused, or extracted and any material open questions. An ordinary run ends at the exchanges. Follow the requested scope for individual stages or a batch.

## Recaps and written sessions

For a recap request, use [generate-legacy-recap](../generate-legacy-recap/SKILL.md) with the available sources. This is also the default for session-note preparation from authored email turns, player accounts, or raw notes without a polished transcript. For a Cleenseau email handoff, use the authored turns and follow [cleenseau-note](../cleenseau-note/SKILL.md) for editorial decisions and the requested final note. An explicit request for entities from a prepared narrative goes directly to check-session-entities. Transcript exchange extraction requires a polished transcript.
