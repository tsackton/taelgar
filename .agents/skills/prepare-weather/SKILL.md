---
name: prepare-weather
description: Generate or continue dated Taelgar weather in the Dunmar and Chardon prototype, including coherent weather along an itinerary and the effects of preceding days.
---

Run the shared environment engine from the vault using Tim’s taelgar Python environment.

```sh
~/.local/miniforge3/envs/taelgar/bin/python _scripts/environment.py weather --place Tokra --date 1752-07-15 --days 5 --seed 1
```

Use an existing run’s seed when continuing or comparing points. If none is supplied, choose a seed and give it to the DM with the dates. Continue from the next DR date. The calendar has 365 days and skips February 29. Overlapping requests with the same model and seed reproduce the same weather. A new seed produces an alternative. Generation is provisional prep.

Accept a named settlement, native pixel pair (`--point X Y`), hex reference (`--hex REF`), or an ordered `--route WAYPOINT ...`. For a route, `--days` is time at each waypoint and defaults to one. For unequal stops, query each dated leg with the same seed. Give each date’s modeled high and overnight low alongside the weather and any ground or river effects. Use the reader’s preferred unit, defaulting to whole degrees Fahrenheit. Mention the regional episode when it explains a change. Stay within the engine output during blind trials; report unsupported coverage directly. [Engine and review sheet](../../../_scripts/taelgar_environment/README.md).

When the DM asks whether a place’s seasonal temperatures make sense, add `--temperature-check`. Compare the monthly climate normals with the Earth reference and give its sample coverage. A single hot afternoon or cold night belongs to the seeded weather sequence. Keep that distinction when discussing an unusual month.
