---
lintedAt: "2026-10-19T10:39:23-04:00"
lintVersion: "3.5"
tags: [background, religion/fivesiblings, status/check/lint, status/check/ai]
typeOf: holiday
calendarEvents:
  - { lunar: { phase: new, from: { after: festival-of-rebirth }, occurrence: 3, start: { night: last, visible: none }, durationDays: 2 }, startAt: dawn }
name: Feast of Bhishma
dm_owner: tim
dm_notes: color
POV: modern
---
# The Feast of Bhishma

%% The former calendar entry covered June 17–19 in DR 1748. [[Session 32 (DuFr)]] places the Shakun initiation on the evening of June 17 and the feast on June 18–19. The adopted rule counts from Rebirth and opens the feast at dawn on the date of the last moonless night. The earlier June-based rule and the eve-of-new-moon wording in [[Dunmari Festivals]] were superseded. %%

The Feast of Bhishma is a two-day festival. It begins at dawn on the date of the last moonless night of the third new lunar phase after the [[Festival of Rebirth]]. The feast marks the end of summer and the start of the monsoon season, usually around the summer solstice.

A celebration of Bhishma’s ascension to godhood, as well as the [[Founding of Dunmar]]. The first day is a day of remembrance, the second is a pure celebration, a feast and party holiday, usually celebrated with family and kin, not necessarily involving travel back to villages or temples. 

However, it was a time when the Mystai of Bhishma gathered for their annual council and gathering. 

The feast has three parts, traditionally:

Preparation: from dawn on the first day until the evening meal is a time of remembrance and preparation. Morning prayers are said for the deceased, and special shrines are constructed of mementos and other tokens of dead kin, as well as the gods, using the small tokens to the gods that most Dunmari carry as well as mementos that often substitute for graves. But ancestors can also be honored by imbuing their story into anything, and special food is often prepared for this purpose, a kind of sweet milk fudge that can be shaped and even painted.

Families stop traveling on this day, and there are several ritual prayers that must be said at dawn and throughout the day. Time not spent in prayer or preparation is often used to tell stories of the dead, and many families have their own traditions around this. Meals during the day are generally small and spare. In some villages there are traditions around public oration or public remembrances of those who died in the past year, but not all.

Evening: at sunset is the feast itself, which has three ritual parts. First, the story of Bhishma is told before food is eaten. Second, there are specific prayers said over the meal and after the meal, to tie the people into community with Bhishma and with Dunmar, its past and future. Part of this is tying individual family lines to Bhishma, and to the history of Dunmar.

After the last prayer comes the party. There are usually bonfires, and several traditional desserts and drinks -- the aforementioned milk fudge, also a fried dough kind of dessert, and honey cake. A mildly sweet, slightly effervescent wine is also served in large quantities.

Next day: the following day is strictly a day of rest. No work is done. Families tell stories, there is music and dancing, and often informal competitions (music, storytelling, dancing). At sunset, any of the special wine or food that was not consumed is given to the ancestors, and the shrines are packed up again.

%%^Metadata:names:v1%%
- {name: Feast of Bhishma, language: unknown, pronunciation: FEEST uhv BHEESH-ma, notes: "Proposed complete-name reading: ordinary English Feast of plus the accepted BHEESH-ma pronunciation in [[Bhishma]]. The language of this complete name form is not established.", status: proposed}
%%^End%%

%%^povNotes:v1%%
Temporal coverage: broadly modern recurring festival practices, with a historical reference to the former annual council of Bhishma's mystai.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Normalized frontmatter and added a broadly modern POV with temporal notes for the recurring festival.
- Added a name entry with a proposed complete pronunciation based on the accepted pronunciation in [[Bhishma]].
- Hyphenated “two-day” and removed the stray comma in “at sunset is the feast itself.”

### Validated judgments
- The note supplies a substantial account of remembrance, feasting, and the following day of rest; incidental events during a particular celebration need not be added to this general reference.
- Confirmed local source matches support the positive `dm_notes` attestation, which remains unchanged.

### Open findings

- [ ] **Warning — temporal.calendar_date_conflict:** `fc-date` starts the DR 1748 celebration on June 17, while [[Session 32 (DuFr)]] explicitly starts the Feast on June 18 and continues it on June 19. The narrative likewise places the Shakun initiation on the preceding evening. Confirm whether the calendar includes a separate vigil or is one day early; if it represents the two festival days described here, use `fc-date: {day: 18, month: 6, year: 1748}` and retain `fc-end: {day: 19, month: 6, year: 1748}`.
- [ ] **Warning — temporal.festival_recurrence_conflict:** The opening uses the day before the first new moon in June, whereas [[Dunmari Festivals]] uses the night before the third new moon after the Festival of Rebirth. These are different recurrence and start-time definitions whose equivalence is not established. Choose one authoritative rule and align the two notes; if this article's dawn preparation and June anchor are intended, the copy-ready opening is: `The Feast of Bhishma is a two-day festival beginning at dawn on the day before the night of the first new moon in June. It marks the end of summer and the start of the monsoon season, usually around the summer solstice.` Preserve the alternative as an unresolved source conflict until the rule is chosen.
- [ ] **Warning — metadata.names_unresolved_status:** Accept or revise `FEEST uhv BHEESH-ma`. This is a proposed complete-name reading using ordinary English “Feast of” and the explicitly accepted `BHEESH-ma` in [[Bhishma]], rather than deriving the deity's name anew from the broader Hindi or Persian analogue for Dunmari. If accepted, set `pronunciation: FEEST uhv BHEESH-ma` in frontmatter and change the name entry to `status: documented`; its language remains unknown until established.

### DM evidence
- [[_DM_/Timelines/Old Timeline (Table)]]
- [[_DM_/Timelines/Uncategorized Events]]
- [[_DM_/Timelines/Unified Timeline From OneNote]]
- [[_DM_/_Dunmari Frontier/Campaign Outline - Arcs and Levels]]
- [[_DM_/_Dunmari Frontier/Dunmari Frontier OneNote/Adventures/Into the Desert (Session 19-25)/Session 20]]
- [[_DM_/_Dunmari Frontier/Dunmari Frontier OneNote/Adventures/Shakun's Heart (Session 26-32)/Session 29]]
- [[_DM_/_Dunmari Frontier/Dunmari Frontier OneNote/Adventures/Shakun's Heart (Session 26-32)/Session 30/Agata's Lair, Revised]]
- [[_DM_/_Dunmari Frontier/Dunmari Frontier OneNote/Adventures/Shakun's Heart (Session 26-32)/Session 30/Session 30]]
- [[_DM_/_Dunmari Frontier/Dunmari Frontier OneNote/Adventures/Shakun's Heart (Session 26-32)/Session 31]]
- [[_DM_/_Dunmari Frontier/Dunmari Frontier OneNote/Adventures/Shakun's Heart (Session 26-32)/Session 32/Downtime Timeline]]
- [[_DM_/_Dunmari Frontier/Dunmari Frontier OneNote/Adventures/Shakun's Heart (Session 26-32)/Session 32/Downtime]]
- [[_DM_/_Dunmari Frontier/Dunmari Frontier OneNote/Adventures/Shakun's Heart (Session 26-32)/Session 32/Session 32]]
%%^End%%
