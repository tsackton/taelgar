# Date Review

Open a source line to correct an inline event date. Use an end field for the second date in a range, such as `(DR:: 1720-03-12) - (DR_end:: 1720-03-18)`. The calendar IDs available in this vault are registered in [[Calendar Definitions.json|Calendar Definitions]].

The queue checks the same source notes as [[taelgar-events]]. It updates after a source note or the calendar definitions change.

```taelgar-date-review
```
