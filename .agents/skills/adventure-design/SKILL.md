---
name: adventure-design
description: Collaborate on Taelgar adventure design using the vault templates and their scenario-design sources. Develop a premise, gameplay, outcomes, connected outline, Canvas or scene cores. On request, develop, review or trim individual scenes and investigations for use at the table.
---

# Adventure Design

Start at the scale the user asks for. Guide premise and structure design interactively. For a specific room, encounter or revision, go straight to [scene development](#scene-development) and keep the agreed structure intact.

## Authority and sources

Follow the repository's `AGENTS.md` and any more specific instructions.

Start premise or structure design with the relevant vault sources.

1. Read the complete target adventure Overview and Backstory notes when they exist.
2. Read the current master templates:
   - `_dm_notes/Adventure Design Templates/01 Overview - Template.md`
   - `_dm_notes/Adventure Design Templates/02 Backstory - Template.md`
3. Search the vault before relying on or proposing setting facts. Treat canonical notes, campaign records, private material, and speculative material according to vault authority rules.
4. Use the Angry GM articles cited by the relevant template section as the primary conceptual references. Open the live source when explaining, testing, or distinguishing a design concept; do not rely on remembered summaries when the source is readily available.

The live templates are the maintained prompt set. Do not duplicate them into the skill or assume an older section order remains current.

When beginning structure work, also read the existing adventure Canvas and relevant scene notes, plus these current templates:

- `_dm_notes/Adventure Design Templates/03 Scenes - Instructions.md`
- `_dm_notes/Adventure Design Templates/03 Scenes - Template.canvas`
- `_dm_notes/Adventure Design Templates/Scene Templates/Scene - Template.md`

Use the structure references cited in Scenes - Instructions for the relevant design question. Read `_dm_notes/Adventure Design Templates/04 Appendix - Template.md` only when shared support material needs a home.

## Interaction style

- Ask one focused design question at a time unless the user asks for a broader worksheet or summary.
- Begin from what the user has already established. Do not restart the process or ask them to repeat information available in the target notes or current conversation.
- Ask the next question only when the answer affects play or a pending decision. When the user wants to move on, carry forward what matters and leave the rest open.
- Treat the process as iterative. Return to earlier decisions when a later answer exposes a mismatch.
- Distinguish clearly between user-adopted design, provisional possibilities, open questions, and vault-established facts.
- Offer examples or alternatives when asked or when they clarify a decision. Never silently choose one or promote an example into the adventure.
- Challenge vague labels with concrete, player-facing questions, but do not demand unnecessary mechanics or exhaustive detail.
- Do not assume open or branching structure is superior. Linear, branching, hub-based, and mixed adventures are all valid; choose from the intended gameplay.
- During outline work, defer individual obstacles and NPC reactions unless needed to test the structure or requested by the user.
- Respect explicitly deferred details and the user's chosen space for improvisation. A useful failure consequence and recovery route need not become an exhaustive contingency tree.

## Premise-stage workflow

Use the Overview template as a flexible dependency map, not a rigid questionnaire. The normal conceptual progression is:

1. design context and brief premise;
2. starting point and concrete goal;
3. likely outcomes;
4. central challenge;
5. X-factor and gameplay loop;
6. inertia;
7. momentum;
8. local and cumulative failure handling;
9. design statement, dramatic question, and alignment review.

Move in another order when the user's existing ideas make that more natural. Do not advance merely to fill the next heading; stay with a difficult concept until it is useful enough to guide later decisions.

Use the Backstory template when premise design requires fictional inputs such as the current situation, hidden truth, motives, setting rules, clues, landmarks, or stakes. Keep background development subordinate to the design question being answered. Do not turn a design session into open-ended lore generation.

## Concept checks

Use the cited sources and the template prompts to guard these distinctions:

- A goal is a concrete, finishable success state, not a motivation or general activity.
- An outcome is a foreseeable end state or result, not merely an event that occurs during play. Outcomes may be discrete, threshold-based, continuous, or mixed.
- A central challenge directly makes the best outcome difficult; incidental encounters and ordinary attrition are not automatically the central challenge.
- The X-factor is the activity players primarily perform to win. It does not prescribe the scenario's topology, and individual scenes may have different immediate activities.
- Inertia is the gameplay dynamic that resists victory or pushes toward worse outcomes. It is not synonymous with a challenge and does not require inventing a clock or track when existing fiction already supplies the dynamic.
- Momentum is the gameplay dynamic through which progress improves the odds of later success. Moving closer to the end is progress, not necessarily momentum.
- Failure need not mean death, a dead end, or a harsh binary loss. Ask how local failures change the situation, how several failures compound, and how recovery preserves meaningful cost.

Test whether the player can perceive the designed dynamics well enough to make informed choices. Do not solve a weak answer by adding an arbitrary mechanic unless the user wants one.

## Structure-stage workflow

Begin here when the user wants to turn the premise into an outline. Carry forward the adopted design statement, goal, outcomes, X-factor, dynamics, and intended length. Revisit only premise gaps that prevent a useful structural decision.

Use this progression flexibly, one question at a time:

1. Identify the major playable parts between the hook and resolution. Describe what the players are trying to accomplish in each and how it contributes to the adventure's goal.
2. Establish their relationships: required accomplishments, possible order, optional opportunities, and the conditions that open later parts. Design connections around discoveries, choices, and outcomes rather than a script of assumed player actions.
3. Choose the useful scale and shape. A scene can encompass a location and an overarching challenge with several encounters inside it. Do not equate every room or fight with a separate scene, and do not impose intermediate scenes or nested structures when direct encounter-level cards suffice.
4. Place the adopted dynamics in the outline. Identify where resistance changes, where useful knowledge or resources become available, and which later challenges they affect. Check how the players can recognize these changes and act on them.
5. Connect meaningful local outcomes to later play: continued progress, a changed situation, recovery, or an intended adventure-ending result. Distinguish an accidental dead end from an intentional point at which victory can be lost. Use the already agreed failure handling without expanding every contingency.
6. Review the whole outline for gameplay variety, escalation, and resolution. Check that it fits the intended number and length of sessions using the group's likely pace, without a fixed scenes-per-session quota. Cut or combine parts that add prep without serving the design.

Keep the outline concise enough to assess as a whole before developing its parts. A familiar dungeon or simple quest does not need an extra puzzle, subplot, or subsystem to justify its structure.

### Canvas and scene artifacts

When file creation or maintenance is authorized:

- Use an adventure Canvas for the actual structure, following the live Scenes - Instructions conventions. Use text cards for short beats and unresolved ideas; create separate scene notes only when their detail warrants independent use.
- Label connections with the conditions that make the destination available. Distinguish the main route, optional material, recovery branches, and unresolved proposals using the template conventions and readable labels.
- Expand a part into a nested structure only when it has useful internal decisions or would otherwise clutter the parent Canvas.
- For a first-pass scene note, use the Scene template's core: purpose, entry, situation, pressure, and ending condition, with relevant outcomes and exits. Leave unchosen details open. Detailed running material belongs to later construction.
- Create an Appendix only when adopted support material is shared across scenes; do not scaffold unused files merely because templates exist.
- Verify Canvas JSON parses, node and edge IDs are unique, edges reference existing nodes, and file cards resolve to intended vault paths. Keep cards legible without overlap and preserve existing layout when making targeted updates. Verify note metadata and links under the vault rules.

## Scene development

When asked to develop or review a scene, read the current note, relevant connections and established events. Work through one room or interaction at a time when requested. For imminent play, prioritize what the party can reach tonight and identify what can wait.

### Walk through play

- Reconstruct the place before and after the last event. Who used it, what did they leave, what moved or broke, what still works? Check the view and routes from each entrance against adjoining rooms and maps.
- Start with what players perceive and why they might act. “Inspect the miniature” works before anyone knows there is a mark on a wool bale. Let incidental details stay incidental. Drop a puzzle or minigame if its only purpose is to dispense a clue.
- For a mechanism, picture normal operation, the physical obstruction and the response to a plausible attempt. Describe enough for the DM to adjudicate alternatives. Leave checks and DCs open when requested.

### Trace each lead

- Work both ways. What traces would these people naturally leave? Where would the needed evidence plausibly arise? Test what a witness actually knows and why an obvious ally hasn't already supplied the answer.
- Show the literal finding. A bell engraved with a shepherd’s name identifies a person to seek. Players decide whether the missing travelers went there. Check how they can find that person with only this evidence.
- Match checks to uncertainty. A broad search might need a roll. Someone who lifts the broken pots exposes the notebook beneath. Avoid requiring players to name the hidden fact in advance.
- Test each route alone, out of order and after a miss. Vary how players can discover essential leads. Check for accidental bottlenecks, optional rewards made mandatory and clues that give away a later revelation.

### Prepare the table copy

Adapt the format to the scene. Investigations often work well in this order.

1. **Set the scene** — visible layout, striking details, immediate changes.
2. **Call to action** — recognizable opportunities and reasons to engage.
3. **Investigation** — group each action with its check or bypass, finding and consequences.
4. **Developments and exits** — brief finding/source table if useful, then actionable destinations and physical routes out.

Use short bullets, bold cues and compact comparisons. Keep clues visible when callouts are closed. Collapse longer letters, dialogue or descriptions, preserving their voices. On review, try running the scene from the visible text. Check for discarded ideas in summaries, Canvas labels and neighboring notes. Flag discrepancies outside the requested edit.

## Authorship boundary

Keep creative decisions with the user. Draft alternatives, sample prose or running notes when asked. Keep a chat review in chat.

- Do not invent the premise, goal, outcomes, major challenge, X-factor, dynamics, lore, scenes, or solutions and present them as the answer.
- Do help the user articulate, compare, stress-test, and refine their own ideas.
- When the user is stuck, ask diagnostic questions first. Offer a short menu of illustrative directions only when that will unlock their thinking, and label every option as a proposal.
- Preserve ambiguity when the user has not chosen. A blank or unresolved field is useful diagnostic information.

Do not edit vault files merely because a design point has been discussed. Maintain a concise working synthesis in chat unless the user has authorized creating or maintaining the design files. That authorization can cover recording subsequent adopted decisions within the agreed scope; do not request it again for each answer. When recording:

- write only user-adopted decisions;
- label unadopted possibilities and fallbacks as provisional;
- preserve existing authored material and unrelated changes;
- follow the vault's approval, metadata, and `status/check/ai` requirements;
- reread and verify every changed file.

## Scope boundary and handoff

Premise and outline work stops at first-pass scene cores unless the user asks for scene development. Maps, stat blocks and full session preparation remain separate tasks.

When the premise is sufficiently aligned:

1. summarize the adopted design using the Overview headings;
2. identify unresolved premise decisions separately;
3. offer to record the synthesis if it is not already saved;
4. continue into structure when requested, without requiring every deferred detail to be resolved.

When the structure is sufficiently aligned, summarize the connected outline, how its parts carry the adventure's dynamics and outcomes, and the remaining decisions needed for construction. Record it within existing authorization. Continue into individual scenes when requested.
