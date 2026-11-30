---
tags: [meta, status/check/ai]
---
# Calendar Backend Progress

As of November 30, 2026, the date backend converts DR, CY, and modern Sembaran regnal dates. It also computes full and dark lunar phases, the Festival of Rebirth, and the scepter’s period of greatest strength. The examples below use the adopted vault definitions.

## Where the definitions live

[Calendar Definitions.json](../../Background/Calendar%20Definitions.json) owns the calendar IDs, boundaries, month lengths, names, weekday anchor, reign starts, lunar cycle, and named observance and ritual rules. Add an entry here to register another fixed-year or regnal calendar. A calendar that counts time in a different way needs a new adapter in `taelgarverse-core`. Its `docs/architecture.md` describes the schema and conversion API. Its `docs/vault.md` covers the Obsidian queries.

## Implemented

| Capability | Behavior |
|---|---|
| CY clock | Hour zero is the beginning of CY 1. Years are exactly 8,760 hours. CY has five 73-day cycles. DR 1748-03-17 begins CY 5881. DR starts at year 1 and is undefined before then. |
| Conversion and uncertainty | A scalar frontmatter year or date defaults to DR. An explicit prefix selects another reckoning. A bare year or year-month covers every possible hour in the source period. A conversion reports partial, unavailable, or ambiguous coverage where appropriate and preserves separate possible intervals. |
| Sembaran regnal dates | The register covers Cece I from DR 1648-12-11, Robert I from 1713-09-12, Elaine II from 1720-03-26, and Arryn III from 1745-08-06. Years turn on the accession anniversary. Earlier reigns have no adopted conversion. |
| Calendar display | Fixed calendars can supply their own month names, weekday names, and weekday anchor. The optional Obsidian month view uses the DR campaign calendar, campaign date markers, and lunar phase icons. It reloads edited vault definitions. |
| Lunar phases | One cycle is 708 hours. Full and dark each last 64 hours. The reference full window begins DR 1748-07-01 at 16:00. Its midpoint is midnight opening July 3. The current icon samples at noon. The backend can query individual instants, windows, crossings, and the first geometric moonrise in a window. |
| Festival of Rebirth | Select the first full midpoint after the March 21 spring reference. The second local sunset within that full phase starts the vigil. The following civil day is the feast. This gives April 5–6 in DR 1748 and March 25–26 in DR 1749. |
| Scepter ritual | The interval extends 40 hours on each side of fullness. In DR 1748 it runs from December 24 at 00:00 up to December 30 at 00:00, covering the December 24–25 immersion. |

With the calendar enabled in Obsidian, `TaelgarverseCalendar.convertDate('1748-03', 'CY')` returns the range from CY 5880-05-58 through CY 5881-01-15. `TaelgarverseCalendar.observanceInYear('Festival of Rebirth', 1749).feastDate` returns `1749-03-26`. See [[Calendar Calibration in Play]] for the dated comparisons, including the remaining differences in Robin’s lantern scene and the DR 1749 May and August lunar descriptions.

## Still open

- **Additional reckonings.** Dunmari year names, earlier Sembaran rulers, Hkaran dates and other eras need adopted boundaries or counting rules. Some can be useful with only partial coverage.
- **Display and queries across the vault.** Inline rendering such as `((DR:: 1748-03-17, format:CY))`, season-level precision, and calendar-aware comparisons across headers, timelines, the website and Dataview remain future work. Authors can continue using ordinary scalar DR frontmatter.
- **General event expressions.** The named lunar rules cover the adopted cases. Arbitrary combinations of events, solar calendars, year filters, and relative expressions such as “two weeks after the Feast of Bhishma in DR 1711” still need an event system. Bhishma’s recurrence has competing descriptions.
- **Local sky and interfaces.** The calculations use an equinox reference clock with 18:00 sunset. Location-specific daylight, terrain and observer locations are unmodeled. The month view does not yet show festival or ritual overlays. A website calendar and an Obsidian release carrying these changes are separate delivery steps.

The earlier [[Taelgar Calendar Plugin Proposal]] records wider design ideas. This note tracks the implemented backend.
