---
name: session-note-prep
description: Run or resume transcript cleanup and the full structured review for a prepared Taelgar session. Support explicitly requested individual stages and route written-source recaps to generate-legacy-recap.
---

# Session note prep

For a recorded session, finish with the registered polished transcript, the eight structured extractions, the Markdown review, and the time-watch data. Resolve the campaign and session through the registry and use the existing bundle's single cleaned session manifest. [Prepare session source](../prepare-session-source/SKILL.md) owns bundle creation.

Use [process-transcript](../process-transcript/SKILL.md) to check status. Reuse finalized, current outputs. Otherwise resume cleanup, polishing, and review from the bundle. Surface consequential unresolved decisions through that skill's review and resume there when answered. Continue once status reports `finalized: true` and `outputsCurrent: true`. Retain accepted uncertainty.

By default, go directly from the finalized transcript to [extract-session-structure](../extract-session-structure/SKILL.md). Its shared reading pass covers time, locations, played weather, environment, entities, interactions, segments, and combat. Inspect existing products for current provenance and adequate coverage, then reuse them where applicable. Follow the owning skills' procedures for changed inputs and preserve stable IDs, human decisions, and reviewed material.

For an explicitly narrower request, use the owning component skills. For entities and exchanges only, use [check-session-entities](../check-session-entities/SKILL.md) followed by [extract-entity-passages](../extract-entity-passages/SKILL.md). For a review-only request, use the structured coordinator's review-only mode directly.

Report what was finalized, reused, or extracted, link the review and watch data when produced, and surface material open questions.

## Recaps and written sessions

For a recap request, use [generate-legacy-recap](../generate-legacy-recap/SKILL.md) with the available sources. This is also the default for session-note preparation from authored email turns, player accounts, or raw notes without a polished transcript. For a Cleenseau email handoff, use the authored turns and follow [cleenseau-note](../cleenseau-note/SKILL.md) for editorial decisions and the requested final note. An explicit request for entities from a prepared narrative goes directly to check-session-entities. Transcript exchange extraction requires a polished transcript.
