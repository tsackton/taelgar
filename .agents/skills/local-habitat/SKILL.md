---
name: local-habitat
description: Predict a Taelgar habitat at a map point, named settlement, hex or route in the Dunmar and Chardon prototype. Compare model-only placement with the vegetation depicted on the map.
---

Run the habitat query from the vault with Tim’s taelgar Python environment.

```sh
~/.local/miniforge3/envs/taelgar/bin/python _scripts/environment.py habitat --point 5280 7200 --date 1752-07-15
```

Accept `--place NAME`, `--hex REF`, or `--route WAYPOINT ...` as alternative locators. Use a representative stated date if the request omits one. Start with vegetation hidden. The surrounding habitat comes from the modeled annual climate and relief; a channel or lake can support a local patch. Keep the physical map observation distinct from the predicted habitat.

For comparison with the artist’s vegetation, rerun at exactly the same point and date with `--vegetation`. Keep the climate-derived habitat in the answer. The plains symbol indicates open or partly open ground, from savanna to deep desert. The forest symbol indicates trees and can occur in sparse woods, upland pines, or dense jungle. Use the model’s climate and water evidence for ecological detail, and describe mixed symbols as neighborhood-scale patches. During blind testing, use only the engine’s results. Preserve unresolved land use and out-of-coverage points. [Engine and review sheet](../../../_scripts/taelgar_environment/README.md).

When the DM wants to check the temperatures behind a habitat, add `--temperature-check`. Report any unusual months in the geographic comparison. The Earth calculation compares monthly temperatures. Ground habitat descriptions in the Taelgar model and the mapped evidence.
