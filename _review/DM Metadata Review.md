# DM Metadata Review

This list includes notes with a recorded `dm_owner`, `dm_notes`, or both. Each field is optional. **Fields to review** finds an entered field with a blank or unrecognized value. **Owner only** and **Attestation only** show notes where just one field is present. To browse notes where these fields could be added, see [[Missing DM Info]].

Combine **DM owner** and **DM notes** to find, for example, the reference notes where Mike has important private details. Campaigns, primary sources, and Worldbuilding have their own area filters.

An owner of `none` is an explicit choice. `dm_notes` records a human judgment about useful material held privately, including paper notes and unrecorded plans. This view reads the two fields using the vocabulary in [[_vault/Note Status#DM Frontmatter|DM frontmatter]].

```dataviewjs
await dv.view("_tools/Scripts/view/reference-queues", "dm");
```
