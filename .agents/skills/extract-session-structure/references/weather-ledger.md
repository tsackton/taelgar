# Add accepted entries to Weather in Play

A structured review proposes entries. When the DM asks to record particular entries, apply their wording and disposition to the owning weather JSON. Only selected `accepted` IDs are eligible for this handoff.

Read [Weather in Play](<../../../../Background/Climate and Environment/Weather in Play.md>) and compare the dates, place or route and conditions against each selected row. A longer entry can already cover the observation in different words, under another session link or campaign. Leave a covered observation in place. If a correction, new evidence or forecast-day link belongs on an existing entry, show the targeted revision and apply the approved wording there, preserving other session links and any existing hidden weather ID. Resolve differences with the DM at the level of detail established in play.

For entries that add a distinct observation, preview the selected IDs from the vault root. Substitute the session YAML, observation IDs and the token the preview prints.

```sh
python3 .agents/skills/extract-session-structure/scripts/weather_ledger.py SESSION_YAML w01 w03
python3 .agents/skills/extract-session-structure/scripts/weather_ledger.py SESSION_YAML w01 w03 --apply PREVIEW_TOKEN
```

Check the proposed campaign heading and lines against the approved additions. The helper finds the heading from the campaign index, or creates it for a first entry. It appends a hidden session/observation ID for retries. A changed entry with that ID or an existing matching date/place label needs comparison. A changed preview needs a fresh read of the affected material. After applying, inspect the additions in their section and check the scoped diff. The ordinary agent-edit status rule applies to the ledger.
