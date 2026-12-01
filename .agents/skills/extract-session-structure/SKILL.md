---
name: extract-session-structure
description: Extract time, locations, weather, climate, biome, human land use, entities, interactions, segments and combat from played sessions. Build the structured review and file selected evidence in Weather in Play, Climate by Place or Agriculture and Seasonal Landscapes.
---

# Structured transcript extraction coordinator

Use these instructions for each extraction’s inclusion rules, format, evidence, and verification. This coordinator owns the played-weather and environmental observations.

- [Time](../extract-time-markers/SKILL.md)
- [Location](../extract-location-markers/SKILL.md)
- [Played weather](references/played-weather.md)
- [Climate, biome and human use](references/environment-observations.md)
- [Entities](../check-session-entities/SKILL.md)
- [Interactions](../extract-entity-passages/SKILL.md)
- [Classification](../classify-transcript-segments/SKILL.md)
- [Combat](../extract-combat/SKILL.md)

Read the component skills and their required format references before extraction. Keep the eight JSON products independently usable. Only human review can resolve conflicting evidence by changing the owning structured JSON. The agent may infer from compatible evidence, preserve an unresolved reading, and flag a conflict. Follow the same boundary when rebuilding a review. A full run ends with two derived products, `cleaned/<stem>-structured-data-review.md` and `cleaned/<stem>-time-watches.json`.

**Review only.** When asked to summarize existing structured data or refresh the review, go directly to [Build the session review](references/session-review.md). Use the available extractions, retained evidence and interaction text. Check relevant transcript passages only where needed. Report missing or stale inputs by component. An older bundle can receive a review without backfilling weather or environment.

**File selected evidence.** A request such as “record the coppicing entry and the two habitat entries from this session” goes directly to the [regional notes handoff](references/environment-ledger.md). Use the [weather handoff](references/weather-ledger.md) for particular days’ weather. Resolve the named entries from the existing review.

## Prepare once

Use a registered numbered bundle and resolve the polished transcript through its session YAML. Parse its existing UID mappings once and retain exact original text for evidence and excerpt assembly. Bind all outputs to the same source revision. Inspect existing same-session outputs and durable human decisions, and earlier entity maps as required by the entity skill. Do not reread earlier transcripts as a default.

For a comparison trial, use an explicitly separate output directory and fingerprint the existing outputs before starting. Do not rewrite source manifests to register experiments. Record experimental reading measurements separately from the output schemas. Mechanical source parsing is not a semantic read.

## Shared sequential read

Read the complete transcript in source order, using manageable windows and respecting shared-UID turn groups. Before advancing each window:

- Draft sparse time markers for established anchors, elapsed gameplay, and shifts of narrated time. Apply the time skill’s inclusion rules in each window. Attach later confirmations and corrections to the affected marker, retaining their source UIDs. Leave other gameplay unassigned, including split-party actions whose timing the table leaves open. Record supported values and exact evidence during this read.
- Draft location markers and dictionary entries at the narrated scale, retaining supported enclosing sites/regions, containment evidence, and verified vault identities as well as local rooms. Keep journeys together when appropriate; repeated descriptions or dictionary parents do not automatically create new markers.
- Draft sparse [played-weather observations](references/played-weather.md) as you read, including stationary scenes. Keep date or range, place or route, conditions and exact UID-backed quotations together. Attach later corrections to that observation.
- Capture [environmental evidence](references/environment-observations.md) in the same read. A marsh seen on a journey, a boatman's account of the usual floods, and farmers cutting reeds yield different claims. Keep each at the place, time and level of certainty the speaker supports. A shower on the journey belongs in played weather. A statement about the usual rainy season can support a separate climate entry.
- Extend the segment classification, carrying open segments across reading windows. Classification boundaries are not scenes and do not control which other facts may be extracted.
- Record entity candidates, identity-bearing occurrences, meaningful exclusions, and provisional importance. Defer final identity matching and whole-session importance until the full read is complete.
- When combat actions are already being read closely, retain an action draft with its citations. It remains provisional until the mandatory dedicated combat pass; drafting during the shared read does not satisfy that requirement.
- Retain candidate complete interaction ranges and their focal entities, including pending exchanges continuing beyond the window. Representative entity occurrences alone are insufficient to recover these ranges later.

Temporary working notes can carry unresolved references, open exchanges, split-party context, and evidence needing focused checking. They are working state, not a new maintained extraction format. Do not substitute a prose summary for source evidence. Do not skip combat, table talk, or session framing when extracting time, places, weather, or entities.

## Complete the dependent work

After the shared read, resolve entity identities with vault evidence and finalize importance and exclusions. Preserve decisions already applied through human review in the owning extraction. A separate file reporting a decision cannot authorize an agent to apply it. Finalize classification, time relationships and YAML assessment, and location references. Assess session-time coverage regardless of narration order; retrospective session events are not automatically excluded. Do not use YAML end dates to fill missing elapsed time or label missing coverage a contradiction.

After classification is finalized, perform the combat skill's **mandatory dedicated second pass**: reopen and read the original polished text of every labeled combat segment in full, even when a shared-read action draft exists. Use the classification's UID ranges as the worklist, not candidate action citations or keyword matches. Apply the combat format's detail and sequence checks while reconciling the draft, including enemy turns, saving throws, advantage/disadvantage, concrete benefits, and retrospectively corrected reactions. Adjacent source may settle boundaries. Do not substitute spot checks or a review of the draft JSON for this source pass. Preserve the continuous ordered-turn encounter and prioritize correct actions over inferred round placement.

Extract interactions from the candidate exchanges, binding them to the finalized entity map and copying retained source wording mechanically. Reopen wider source when the candidate boundary is inadequate; never force an exchange into an incomplete candidate range.

The full combat-segment reread is required; other focused reads depend on the work remaining. Avoid a second complete transcript read for each component solely because its skill is separately callable. The shared read satisfies an initial complete-source reading requirement only when it actually covered every turn with that component's extraction rules in mind; it never replaces the dedicated combat pass.

## Verify and hand off

Run each component's structural and source checks. Check references across files only where their schemas define a dependency: entities to interactions, classification to combat, and optional time links in location. All must share the same session and source revision. Do a substantive check of uncertain decisions and boundaries; validation does not establish semantic completeness or human review.

After verifying all eight extractions, [build the session review](references/session-review.md). Deliver the review page and its watch data alongside the source products. Show environmental and weather proposals with their source and destination. Use the appropriate handoff above when the DM asks to file them. The page groups time evidence by working campaign date and inferred or stated watch, and shows the named settings of played locations. Use the time skill’s per-marker table when a detailed timing audit is requested.

Use the owning validators without changing installed code. If a validator hard-codes ordinary output locations, an isolated trial harness may bind its in-memory bundle to the explicit trial path while preserving every other check. Disclose that adaptation; do not write experimental files to ordinary locations just to satisfy it.

On a rerun, inspect changed source or decisions before updating hashes. Revisit affected dependent outputs; do not automatically rerun independent ones when their evidence remains current. This is not permission to bypass an owning skill's source-change confirmation or human-review protections.

For a trial report, compare only products for which a prior baseline exists. Separate schema/skill changes from effects of sharing a read, and distinguish actual observed source-window use from theoretical token savings. Report omissions and necessary rereads, not just valid JSON. Prior exposure to the same transcript makes this an operational trial, not a blind quality comparison.
