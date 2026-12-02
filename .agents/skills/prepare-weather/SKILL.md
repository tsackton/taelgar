---
name: prepare-weather
description: Prepare or continue dated Taelgar weather at a map point or along a route. Draw plausible new weather from the regional atlas, local climate and preceding conditions, and carry established weather forward.
---

Use the [shared prediction method](<../../../Background/Climate and Environment/Prediction Model/Point prediction.md>) for the seasonal baseline. Read the relevant Regional Atlas chapter for the systems that can occur this season. For an ordinary request, reuse an existing judgment for the requested sites. In an independent blind check, make a fresh baseline using the permitted physical evidence. If an unresolved geographic choice matters today, pick one plausible setting for the episode, state it briefly, and carry it through any continuation. The wider geography stays open until established.

For a fresh map reading, include all known stops in the query. Use `--season-map winter` or `summer` for the relevant northern circulation, or `both` for a transition. Open the circulation chart and local terrain sheet and trace the air reaching the numbered stops. Open the regional plate when it helps resolve a storm route, current or barrier. For a blind check, use plates that keep drawn cover hidden unless the check supplies other maps. Reuse that reading when continuing the same episode at those sites.

## Establish the starting weather

Use the DM's supplied conditions. For a dated campaign episode, follow **Weather for a campaign** in the shared method. Retrieve relevant played observations and saved forecasts before preparing a table. Played conditions take precedence. Use a prior forecast supplied in chat the same way. In a blind check, defer prior readings, predictions, and played and saved records until the comparison. Use the starting conditions and any other inputs explicitly supplied for the check.

Carry forward established weather, including an active or approaching system, its phase, and effects such as upstream runoff or snow already on the ground. For an ordinary request, use existing forecasts for the dates they cover. For a continuation beyond them, extend the established system and draw for unresolved developments, using the preceding weather to constrain the options. If the DM asks for an alternative to a forecast, draw for the unplayed dates while honoring played and supplied conditions, and present the result as an alternative. For fresh dates with no preceding conditions, include compatible preceding weather in the candidate plans.

## Prepare the entire table, then draw

Use the atlas, season, exposure, dates, and preceding conditions to write a small table for the request. Usually three or four genuinely different regional setups are enough. Include persistence or a quiet spell when supported. When one pattern dominates, use variants to explore its phase and how long it holds. Use one shared draw for a system that affects multiple stops. On a route spanning distinct systems, relate subsequent draws to the weather and timing already established along the route.

Assign each setup a positive integer weight based on relative seasonal plausibility. Give common setups more weight and include unusual ones only where the evidence supports them. Treat these weights as judgments for the draw. Put timing and strength variations of the same system under one setup so the number of variants does not increase that system's overall chance.

For each setup, write at least two substantively different variants when an unresolved starting phase, timing, strength, or duration would materially change the forecast. Use one variant when those details are fixed or have little effect. Weight the variants within their setup. Each variant binds those details together for the requested dates. Include any needed assumptions about the preceding days. Specify the timing within or around the requested window, including an ongoing spell if it outlasts the window. Check that each variant is internally consistent and compatible with known weather. Complete the setups, variants, weights, and concrete values before invoking the picker.

From the vault root, run `python3 .agents/skills/prepare-weather/scripts/draw_episode.py` and supply the entire table as JSON on standard input, for example with a quoted heredoc. The JSON is an array of setup objects. Each has a string `name`, a positive integer `weight`, and a nonempty `variants` array of objects with a string `plan` and a positive integer `weight`. The picker first validates the full table, then draws a setup and one of its variants. It returns the selected `setup`, `plan`, and `seed`. Use the returned plan, including quiet outcomes. If the input is invalid, fix it and retry. If the picker is unavailable, report that the draw could not be made.

Use a fresh draw for a new episode or when the DM asks for another plausible version. For an immediate reroll with identical inputs, use the same completed table with a fresh draw. A repeat is a valid result. Use `--seed` only to replay a completed table in the same order.

## Write the forecast

Follow the selected plan across terrain and time. Changes in cloud, wind, daytime highs, overnight lows, and rain should agree. A break in the rain can warm the afternoon while upstream runoff still keeps a crossing high. Distinguish inferred effects from measured river conditions. Match detail to the request. A quick travel question can focus on the crossing. For a detailed work or travel forecast, use the habitat reading to connect weather to the specific activity or route. Use supplied dates and locations. If dates or travel times are unspecified, state the assumed schedule and allow credible elapsed time between stops.

For a weather review, give the usual seasonal conditions, preceding conditions and their provenance, and the selected development. For connected sites, show how the same spell affects each one. Give a dated sequence with daily high and low, conditions, and travel-relevant effects. End with the latest date, location, system phase, and lingering effects. Show the candidate table and weights when asked how the result was drawn.

The DR calendar has 365 days and skips February 29. Save a forecast only when the DM asks. In the saved episode, record the selected setup and its timing and strength, the starting assumptions, and the ending state needed to continue it. Follow the shared method for location and dated headings.
