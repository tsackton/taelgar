# Climate, biome and human use in play

During the shared transcript read, collect place-specific descriptions that would help someone answer “What is this place like?” Record the smallest useful claim and keep the reach of its evidence. A stretch of orchard beside a road establishes an orchard there. Its fruit in a market elsewhere establishes only what was for sale. An account of one harvest does not establish an annual harvest date.

| Kind | Look for | Destination |
| --- | --- | --- |
| `climate` | A customary season, wind, flood cycle, drought or snow line explicitly tied to a place. A day of rain by itself belongs in played weather. | Climate by Place |
| `biome` | Described vegetation, habitat, ground cover, wetland, or a transition actually seen or described along a route. Use the extent the passage gives. | Climate by Place |
| `human-use` | Fields, crops, pasture, fisheries, managed woodland, settlements' use of water, or a seasonal practice that visibly shapes a landscape. | Agriculture and Seasonal Landscapes |

Keep a claim about a managed habitat with its human use. Split a passage only if it also establishes a distinct habitat or climate fact worth retrieving separately. One passage may also support a dated weather entry. Exclude predictions, unused prep, out-of-game analogies, unsupported crop calendars and model inferences.

## Record each claim

Save a stable local ID such as `e01`, a `kind`, and the narrowest supported `place`. Set `review` to `proposed`. Keep rows in source order. The one-line `description` must stand on its own when filed. Include material qualifications about date, reach, uncertainty and disagreement there. Optional `date` records the time or season at the precision established. Use optional `note` for review questions.

Choose the `basis` from the account:

- `observed` for conditions seen at a site or on a journey. “In early spring the party passed abandoned terraces” preserves both time and condition.
- `usual` for an explicit description of what is typical or customary. One day's weather or vegetation along one track cannot establish the general climate or biome of a region.
- `reported` for an in-world witness's claim, recollection, or belief. Include the speaker or source in `attribution`. The speaker can be unnamed. For a reported custom retain its frequency in the description.

Each row needs `evidence`, a list of objects with the complete polished group's `startUid` and `endUid` and an exact contiguous `quote` from a single turn. Cite further groups for identification, date, speaker, or a later correction when needed. Keep a conflict visible in the description until the source resolves it. An optional vault-relative `sessionNote` identifies the matching campaign and session. Filed lines always cite the polished transcript and UIDs.

```json
{
  "id": "e01",
  "kind": "human-use",
  "basis": "reported",
  "attribution": "the ferryman",
  "place": "North bank at the ferry",
  "description": "Villagers cut the willows here every third winter.",
  "evidence": [{"startUid": "u0021", "endUid": "u0021", "quote": "We cut those willows here every third winter."}],
  "review": "proposed"
}
```

## Save and review

Run from the vault root. Use a temporary working file outside the bundle. For comparison trials pass the same separate `--output-dir DIRECTORY` to both commands.

```sh
python3 .agents/skills/extract-session-structure/scripts/environment_observations.py SESSION_YAML --prepare > WORKING_JSON
python3 .agents/skills/extract-session-structure/scripts/environment_observations.py SESSION_YAML --save WORKING_JSON
```

Edit `document.observations` in the prepared copy. Preserve the source fingerprints. Full runs save `cleaned/<stem>-environment-observations.json`, including an empty list after a read with no qualifying evidence. Identify any partial coverage in `document.limitations`. Review-only runs can render an older bundle without this file.

On reruns, match existing IDs to their original claims. Assign new IDs above the highest existing ID. Preserve reviewed rows, including declines. Changing a review decision or a reviewed row requires the DM's explicit choice and `--review ID` on save. If `--prepare` reports changed provenance, recheck the affected passages, dates, quotes and prior decisions before using the new binding. Render the structured review after saving. Each proposal shows the destination, evidence basis, exact wording and UID references for review.
