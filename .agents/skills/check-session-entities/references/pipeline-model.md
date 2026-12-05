# Validating existing v7 session files

Use this reference for an existing v7 `session.json`. The validator reads the
candidate and the polished transcript registered in its session YAML. It checks
the links between records, quoted text, and UID coverage.

For current session work, see the [entity map](format.md), the
[exchange format](../../extract-entity-passages/references/format.md), and the
[structured extraction workflow](../../extract-session-structure/SKILL.md).
The session YAML owns campaign metadata, dates, PC roles, and source registration.

## Source references

The only implemented source kind is a YAML-registered polished transcript:

```json
{
  "kind": "transcript",
  "sourceId": "transcriptProcessing.artifacts.polishedMarkdown",
  "startUid": "u0013",
  "endUid": "u0137"
}
```

`sourceId` is the dotted YAML artifact key. Artifact paths are bundle-relative.
Ranges are inclusive and contiguous in transcript order and respect both whole
polished turns and whole UIDs. A turn combining UIDs cannot be split; turns
sharing one UID remain together. Original character offsets do not authorize
invented sub-turn locators. Recording timestamps are not in-world times.
Other source kinds would need explicit locators and readers before use.

Scene membership does not classify every passage as played action: one site/time
span can contain chatter, recaps, or hypotheticals. Context blocks and reduction
snips are not blanket extraction exclusions. Inspect individual passages before
inferring visits, presence, events, or dialogue.

## Final session.json v7

[session.schema.json](session.schema.json) is the normative structural definition.
[session_model.py](../scripts/session_model.py) adds source-aware checks against
the registered transcript. The schema version belongs to this file format.

| Root field | Required? | Purpose |
| --- | --- | --- |
| `schemaVersion` | Yes | Exactly `7`. |
| `sessionYaml` | Yes | Vault-relative canonical manifest reference. |
| `locations` | No | Deduplicated visited vault place paths, independently reviewed. |
| `scenes` | No | Indexed ranges of played material with optional dates, locations, and narrative times. |
| `contextBlocks` | No | Indexed contextual passages retaining recap/lore/chatter framing. |
| `entities` | No | Entity records defined below. |
| `interactions` | No | Entity/party interactions with scene/context anchors. |
| `review` | No | Aggregate consistency with YAML metadata and reviewed visited locations. |
| `sceneReview` | No | Overall scene division and source accounting review. |

Do not copy campaign names, session numbers/dates, PCs, source registries, or an
aggregate date span from YAML. Unknown properties are rejected. Optional arrays
may be absent/empty; optional note/place/date/time values may be absent/null,
not empty strings. Minimal validity does not mean readiness: a document containing
only `schemaVersion: 7` and a valid `sessionYaml` passes partial validation.

### Scene and contextual anchors

Scenes may include independent `timeStart` and `timeEnd` text endpoints beside
`dateStart` and `dateEnd`. Relative or approximate wording is allowed for the
times. Unknown endpoints may be absent or null. The single `time` field is retired.

Context blocks require `index`, `kind`, and `source`, with an optional
`aiSummary` of at most 25 words. Kinds are `recap | loreDiscussion | tableChatter`.
Scene and context indexes are positive, ordered, and unique in separate namespaces.

Ranges cannot overlap within or across those collections. Complete accounting
means every UID belongs to one scene or context block; it does not require an
interaction for every block. Partial candidates can leave UIDs unaccounted.

### Entities and review

Required entity fields: `id`, `kind`, `label`. Kinds are
`npc | divine | item | organization`. Optional fields:

- `note`: verified vault-relative `.md` path or null.
- `importance`: `star | supporting | cameo`, assessed across this session relative
  to other non-PC entities. Optional in v7. Absence means unassessed, never cameo.
- `examinedInMirrorOfPast`: optional boolean, only valid on items. A positive value
  records that this specific item was examined in the Mirror of the Past during
  the session. Absence means unrecorded.
- `aiSummary`: one entity/session overview, at most two sentences.
- `aiSuggestedFeaturedQuotes`: IDs of that entity's existing quotes.
- `review`: whole-record confidence and status.

The entity map stores `occurrences`, `names`, `candidates`, and `identifiedLater`.
The v7 entity schema excludes these fields. An interaction can record the
session-era name in `knownAs`.

Review objects contain `confidence: high | medium | low` and
`status: unreviewed | automatedReviewed | humanReviewed`. Confidence covers the
whole decision. Automated review requires a semantic pass. Human review requires
a decision on that record.

### Interactions

Required: `id`, `entity` (an existing entity ID), `interaction`, and at least one
nonempty anchor array: `scenes` or `contexts`. Anchor arrays contain existing,
ordered, unique indexes. Interaction types:

| Value | Meaning |
| --- | --- |
| `interacted` | Meaningful direct exchange/action. |
| `observed` | The party observes the entity without a direct exchange. |
| `present` | The entity is known to be around but does not otherwise act. |
| `mentioned` | Discussion without establishing current participation. |

Any nonempty `contexts` array requires `mentioned`, even with scene anchors.
Separate a played exchange from related postgame commentary; context-only
mentions need no invented scene. In-scene recollections and hypotheticals also
use `mentioned`. Scene anchors alone do not prove presence.

The same vocabulary applies to divine entities. Prayer, invocation, belief, and
attributed intervention alone are mentions. An explicitly played manifestation
can be observed/present; a supported direct exchange can be interacted. Divine
kind allows separate religious views without another interaction taxonomy.

Optional interaction fields: `knownAs`
(source-specific name), `aiSummary` (at most one sentence), `passages`, `quotes`,
and `review`. New authoring uses `entities[*].importance` for importance in this
session, not a permanent entity attribute. The former interaction-level
`importance` field remains accepted for legacy v7 data but is deprecated; do not
populate it in new work or infer a session tier from it. See the
[importance calibration](importance.md).
Preserve a whole conversation through brief interruptions, even across scenes.
There is no separate `fought` type.

### Passages and quotations

A passage requires `source`; optional fields are
`relevance: primary | supporting` and `aiSummary` (at most one sentence). Usually
one primary passage suffices, with additional passages for meaningful discontinuous
portions. Do not copy whole scenes or add a `purpose` field.

A quote requires `id`, `type`, `text`, and `source`. Types:

- `introduction`: wording introducing the entity, spoken by a PC or DM.
- `color`: a memorable line spoken by the entity.
- `whole`: the entire meaningful exchange is a short quotable passage, spoken by a PC or DM.

Quote IDs are session-unique. Featured-quote IDs must belong to that entity.
Quotes must be verbatim polished-source text, never reduction labels or fragments
joined across snips. There is no separate attribution field. Significant entities
may have several quotes.

Passages/quotes must fit inside the union of their interaction's scene/context
anchors without unlinked gaps. Passages are ordered and non-overlapping. A quote
can select part of a turn's text, but its locator still respects whole turns/UIDs.
Speaker/type interpretation and sentence limits require semantic review; the
mechanical validator does not establish them.

## Run the validator

Install the [requirements](../requirements.txt) and run from the vault root.

```bash
python3 -B .agents/skills/check-session-entities/scripts/session_model.py validate PATH_TO_SESSION_JSON --require-coverage
```

The command prints a JSON report. By default it accepts partial candidates and
reports the number of unaccounted UIDs. With `--require-coverage`, every UID must
belong to exactly one scene or context block. The report always returns
`publicationReady: false`. Editorial review is a separate decision.
