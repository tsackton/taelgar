# Played-weather observations

During the coordinator’s sequential read, retain weather the table established at a particular place and time. The DM describing fog outside a stationary inn counts. So do an accepted description of the wind through a mountain crossing and a later correction about when snow became rain. Keep related evidence in one observation. Split when conditions, location, or time change enough to matter for a future session. A journey may have just one entry. A complete read may have none.

Keep the precision of the account. “The following morning” or “sometime on the crossing” can be the best date. Name the supported site, region or stretch of route in words. Leave an unknown date or place open. Use the prose itself to distinguish a range of possible dates from a storm that lasted the whole range. Attribute a dated report when the table establishes only what someone reported. Keep the effects actually seen, such as ice at the landing. Puddles alone do not establish when it rained. Exclude unused prep, forecasts by characters, unaccepted suggestions, real-world chatter and general claims about a region’s climate. A magical storm can qualify at the time and place it was experienced.

## Save the extraction

Use the coordinator’s existing session manifest. From the vault root, use a temporary path outside the bundle for the working copy. For an isolated trial, pass the same separate `--output-dir DIRECTORY` to both commands.

```sh
python3 .agents/skills/extract-session-structure/scripts/weather_observations.py SESSION_YAML --prepare > WORKING_JSON
python3 .agents/skills/extract-session-structure/scripts/weather_observations.py SESSION_YAML --save WORKING_JSON
```

Fill `document.observations` in the working copy. Keep `previousSha256` and the generated source provenance. An optional vault-relative `document.sessionNote` names the campaign note with matching campaign ID and session number. Otherwise the entry links to the session’s registered polished transcript. For a partial read, use `document.limitations` to identify the missing coverage. Ordinary full runs save `cleaned/<stem>-weather-observations.json`, including an empty observations list when appropriate.

Each row has a stable local `id` such as `w01`, one-line `date`, `place`, and `weather` fields, `review` (initially `proposed`), and a nonempty `evidence` list. List observations in source order. Each evidence object holds `startUid`, `endUid` and an exact contiguous `quote` from one polished turn. Use the complete shared-UID group boundaries. Additional passages can establish location, time, acceptance or a correction. Preserve both sides of a correction on the affected row. State what survived the correction in the one-line entry. When disagreement remains, qualify that line. Use optional `note` for the basis of inferred or YAML-derived dates, DM review comments, or a remaining question. The entry must be usable with no location or time marker file.

For example, with the session’s site already anchored by the cited passage, an observation might read:

```json
{
  "id": "w01",
  "date": "The morning after the council",
  "place": "harbor inn",
  "weather": "Fog hid the harbor through breakfast.",
  "evidence": [
    {"startUid": "u0124", "endUid": "u0125", "quote": "The morning after the council, you're still at the harbor inn. The fog holds through breakfast."}
  ],
  "review": "proposed"
}
```

Add optional `forecastDay` only when the table or DM establishes that the particular saved day was used. Give the vault-relative Markdown `path` under `Background/Climate and Environment/Weather Prep/`, its exact dated `heading`, and either `evidence` (same quote format) or `dmConfirmation` (the DM’s explicit confirmation). Check the episode and day against that evidence. Matching dates, routes or weather alone cannot establish use. Record any difference between prep and play in favor of the played description.

## Review and reruns

The structured review renders the proposed ledger line next to its status and evidence UIDs. When the DM accepts, edits or declines a proposal, prepare a fresh working copy, retain its ID, and save the reviewed wording and `review: accepted` or `declined` with `--review w01` (repeat for other selected IDs). Use `deferred` for human-reviewed wording or an open question that the DM wants to hold for later. It stays visible in the review and is protected on reruns. Keep material DM qualifications with the row. Use the [ledger handoff](weather-ledger.md) for approved additions.

On a rerun start from the existing working copy. Match the episode and evidence to the old ID before adding anything. Preserve reviewed wording, qualifications, citations and declined rows. If new evidence conflicts with a human decision, show it to the DM. Only an explicit human decision authorizes the corresponding `--review ID`, including when adding a DM confirmation of forecast use. A stale working copy cannot overwrite a newer one. If the manifest or polished transcript changed, `--prepare` also reports `currentProvenance`. Recheck affected dates, UID groups, exact wording, corrections and decisions before copying that binding to the document. Rebuild the review after saving.
