# File selected regional evidence

The DM can select entries by description or by environment ID in a session review. “Record this session’s oak-woodland and coppicing entries” authorizes both the review decisions and filing those two entries. “Accept” on its own records the review decision. Resolve environmental IDs within their session and product, since the entity map also uses e IDs.

1. Read the selected [environment observations](environment-observations.md), their quoted passages and the destination’s regional section. Route climate and biome to **Climate by Place** and human use to **Agriculture and Seasonal Landscapes**. A claim about a dated storm follows the [weather handoff](weather-ledger.md). Use an existing regional heading where it fits. For new coverage use the place or region supported by the passage.
2. Apply any approved wording to the owning JSON and mark just the selected rows accepted using the observation save procedure. Preserve the scope in the entry itself, including who reported something, what part of the route it describes and any uncertain date or identification. A settlement’s irrigated fields identify a practice. They do not establish how much rain the settlement receives.
3. Compare with nearby prose and citations. If a row adds a source for a fact already recorded, attach its transcript link and UIDs to the existing sentence. If it overlaps only in part, keep the distinct observation visible. For a manual merge, retain the entry marker printed by the preview with its citation so a later refresh can find it. If the same evidence is already there, report that. Where accounts disagree, preserve both readings with their sources and flag the difference.
4. For distinct entries, group the selected IDs by destination and regional heading. From the vault root, preview each group:

   ```sh
   python3 .agents/skills/extract-session-structure/scripts/environment_ledger.py SESSION_YAML e01 e03 --section "Dunmar and the Nevos"
   ```

   Inspect the printed text. For an authorized addition, repeat that command with `--apply PREVIEW_TOKEN`. If the preview changed, inspect it again first. The helper validates the transcript and dispositions, identifies entries by campaign, session and observation ID, and preserves existing Markdown. An entry that was merged into prose or moved prompts comparison with that passage. Verify the final section, refresh the session review if its dispositions changed, and report the destinations and any unresolved entries. Filing affects only the evidence notes.
