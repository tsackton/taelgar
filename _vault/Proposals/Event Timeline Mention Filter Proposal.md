---
tags: [meta, status/check/ai]
---
# Event Timeline Mention Filter Proposal

> [!info] Deferred proposal · 11 December 2026

The chronology in [[Arcus]] draws on dated entries in other notes. For example, [[Dee Wildcloak]] records both the party leaving Chardon with Arcus and its later arrival at Stormcaller Tower after they parted ways. Only the departure belongs in his chronology. The existing [[taelgar-events]] source selectors can select Dee’s note, but they select both entries.

Add an optional per-event filter to `taelgar-events`. One possible spelling is `mentions: "[[Arcus]]"`. A dated entry would match if it links to Arcus, including through a display alias, or mentions his name in plain text. Dee’s departure entry uses plain text. A link elsewhere on the page would not qualify an unrelated entry. Before extending plain-text matching to other aliases, decide how to handle names shared by multiple notes.

Use the existing timeline date window, ordering and source links. Each host should keep its current visibility rules. On the website, that includes the reader’s campaign and date and any conditions on the original passage.

Use Arcus as the first check. A test of the Dataview query returned nine rows, including the March 15 attack described in [[Devana]]. When the publisher copied that list into Arcus’s page at build time, a reader set to February 1 could see the March attack. Check that the proposed filter includes Dee’s departure, skips the later tower entry, and keeps the March attack hidden in the February view.
