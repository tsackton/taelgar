---
name: prepare-weather
description: Prepare or continue dated Taelgar weather at a map point or along a route using the shared local climate, regional circulation and preceding days.
---

Use the [shared prediction method](<../../../Background/Climate and Environment/Prediction Model/Point prediction.md>) for the seasonal baseline at the requested sites. Reuse an existing judgment for those sites and read the regional account in Prediction Model for the weather patterns that can occur in this season. The DM may give an episode or weather already experienced. This supplies the starting conditions.

For a fresh episode, include all known stops in the map query. Use `--season-map winter` or `summer` for the relevant northern circulation, or `both` for a transition. Open the returned image and trace the air reaching the numbered stops. Open the regional plate when it helps resolve a storm route, current or barrier. Reuse that reading when continuing the same episode at those sites.

Choose one plausible regional development over the dates, then follow it across the terrain and time. Changes in cloud, wind, daytime highs, overnight lows and rain should agree. A break in the rain can warm the afternoon while upstream runoff still keeps a crossing high. Distinguish inferred effects from measured river conditions. For an itinerary use the actual dates and locations supplied. If dates or travel times are unspecified, state the assumed schedule; widely separated waypoints need credible elapsed time.

Give a dated sequence with daily high and low, conditions and the travel-relevant effects. Conclude with enough state to continue: latest date and location, the weather system's direction or phase, and lingering water, snow or ground conditions. For a continuation use the earlier sequence (including previously generated seeded pilot weather if supplied), preserve any overlapping dates and carry its state forward. If an earlier episode cannot be retrieved, ask for its last days before claiming continuity. A seed alone cannot reproduce an LLM judgment. The DR calendar has 365 days and skips February 29. Provisional prep stays in the response unless the DM asks to save it.
