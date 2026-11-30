---
name: local-climate
description: Estimate seasonal climate at a Taelgar map point, hex, named settlement or route using the readable prediction reference, the master map and global Earth land normals. Use for typical temperature, rainfall and blind point comparisons.
---

Use the [prediction method](<../../../Background/Climate and Environment/Prediction Reference/Climate at a point.md>) and its seasonal circulation and map-evidence notes. Run the following from the vault root.

```sh
~/.local/miniforge3/envs/taelgar/bin/python _scripts/predict_climate.py --route Darba Tokra --month 7
```

Use `--place NAME`, `--hex REF`, `--point X Y` in native MapV4 pixels, or `--route` for a sequence of names or hexes. An unregistered name needs map coordinates or a hex. Use `--month` for selected months and `--json` for all twelve months and the geographic and circulation-conditioned samples. `--spot-checks` runs a ready-made review across several parts of the continent.

Report typical high and overnight low (normally whole °F), monthly precipitation and what the flow implies. Identify the month. Explain that the range describes Earth places and flag sparse samples, uncertain boundaries, or an important unknown height. Open water receives a qualitative circulation account. An elevation bracket supplied independently can be tested with `--elevation LOW_M HIGH_M`. Briefly explain the difference between the geographic comparison and the rainfall-conditioned one when it affects the answer.

For blind trials use only the working reference, its map and the calculated Earth comparison. Keep previously played weather and the target's atlas, Gazetteer and habitat descriptions for review after generation. If a spot seems wrong, trace shared assumptions and test other coordinates before proposing a model revision. Dated weather and habitat still have separate pilot workflows.
