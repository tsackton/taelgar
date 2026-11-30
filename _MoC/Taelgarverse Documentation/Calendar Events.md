---
tags: [meta, status/check/ai]
---

# Calendar Events

Taelgarverse 3.4.1 reads event dates from note frontmatter in the Obsidian campaign calendar. Turn on **Enable campaign calendar** in the Taelgarverse settings and run **Taelgarverse: Open campaign calendar**. Select a date to see its events and sky details. Event titles link to their source notes.

Use `DR` and `DR_end` for a straightforward historical event. Use `calendarEvents` for a one-off in another reckoning, a recurring observance, or an entry with its own name or time of day.

## One-off events with DR and DR_end

Use the `event` tag and a complete DR date. The month grid accepts both `YYYY-MM-DD` and year/day-of-year, such as `"1749/202"`. `DR_end` is optional and inclusive. Omit it for a one-day event. This is the range on [[Chardon-Dunmar War]].

```yaml
tags: [event]
DR: 1747-05-28
DR_end: 1749-07-25
```

The explicit equivalent uses `once`. Give it a calendar ID and a complete start date. The optional end follows the same rules.

```yaml
calendarEvents:
  - once: { calendar: DR, start: "1747-05-28", end: "1749-07-25" }
```

Both forms can coexist on a note. If an explicit `once` entry covers the same dates as the note’s shortcut, the calendar shows the explicit entry once and uses its details. Recurring entries on the same note are independent.

`DR` and `DR_end` also serve as historical or session dates elsewhere in the vault. See [[Metadata Specification#Date Formats|Date Formats]] for those conventions and [[taelgar-events]] for chronological tables, which can also use year- or month-level dates. The campaign month grid places events on complete dates.

## Annual events

[[Jaankar]] runs July 21–22 in DR, so it can be written as follows.

```yaml
calendarEvents:
  - annual: { calendar: DR, start: "YR-07-21", end: "YR-07-22" }
```

`YR` stands for the year in the event’s own calendar. `"YR/202"` and `"YR/203"` give the same dates in DR. Ordinals start at 1 and include days outside months. An earlier end wraps into the next year. Omitting the end gives a single date.

Use the calendar that defines the observance. [[Festival of the New Dawn|New Dawn]] uses `calendar: DN` and `start: "YR-01-01"` because it follows Dunmari New Year. For dates expressed in a regnal reckoning such as SR, use its underlying civil calendar for the annual rule.

## Lunar events

First select a full or new phase, then place the event relative to that span. For [[Festival of Rebirth]], select the first full phase beginning from the spring equinox date. The vigil begins at its second sunset, and the feast falls on the following date.

```yaml
calendarEvents:
  - lunar:
      phase: full
      from: spring-equinox
      start: { sunset: 2 }
      durationDays: 2
    startAt: sunset
```

- `phase` accepts `full` or `new`.
- `from` names a one-day annual entry by its `id`, or gives an inline annual date such as `{ calendar: DR, date: "YR-08-01" }`. The cutoff is midnight opening that date. Use `{ after: festival-of-rebirth }` to count from midnight after the last date of a named event.
- `compareAt` defaults to `start`. Use `midpoint` or `end` to compare that point with the cutoff. `occurrence` defaults to `1`. Use `3` for the third phase that qualifies. The start and end rules read the selected span.
- `start` is required. Use `end` for a calculated last date, or `durationDays` for a positive count that includes the start date. With neither, the event occupies one date.

| Date rule for `start` or `end` | Date it gives |
| --- | --- |
| `{ point: start }` | The civil date of the phase start. Also accepts `midpoint` or `end`. |
| `{ sunset: 2 }` | The second sunset on or after phase start. |
| `{ sunset: 1, after: end }` | The first sunset strictly after phase end. |
| `{ night: 1, visible: none }` | The opening date of the first wholly moonless night overlapping the span. Use `night: last` for the last matching night and `visible: full` for nights when a full Moon is visible during the span. |

Any date rule can include a signed `offsetDays`. For example, `{ night: 1, visible: none, offsetDays: 1 }` picks the date after the first qualifying moonless night. Night and sunset counts start at 1. A sunset count yields a date even if it runs beyond the phase. The calendar reports that discrepancy along with invalid rules, missing anchors, and unavailable numbered nights under **Calendar event issues**.

The [[Feast of Bhishma]] combines a festival anchor, `occurrence: 3`, and `{ night: last, visible: none }`. Its `startAt: dawn` places the opening before sunset on that night’s civil date. Festival anchors, phase counts, and `night: last` require a plugin build with festival-relative recurrence support.

## Names, times, and solar anchors

- A single entry takes its name from the note’s `name` or filename. For a note with multiple entries, give each its own `name` and `id`. Explicit IDs are unique across calendar source notes.
- `startAt` and `endAt` set times on the chosen civil dates. Use `sunrise`, `sunset`, a quoted reference time such as `"14:30"`, or a watch name. The watches are **Dawn, Morning, Midday, Afternoon, Dusk, and Midnight**. A watch is a period. Write `"00:00"` for exact midnight. Omitted times are unspecified.
- Use `kind: solar`, an `id`, and a one-day `annual` rule to show a seasonal date under **Sky**. [[Seasonal Dates]] holds the four solar anchors. Other entries appear under **Events** and use the grid’s usual ticks.

The calendar calculates occurrences for the month being viewed. Keep event rules on their source notes in regular vault folders. The month view excludes `Worldbuilding`, dot- and underscore-prefixed folders, and folders marked `.nopublish`.
