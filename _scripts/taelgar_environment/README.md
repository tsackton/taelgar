# Taelgar climate, weather and habitat

The three skills use [Point prediction](<../../Background/Climate and Environment/Prediction Model/Point prediction.md>) to interpret the map and Earth observations. To change what they predict, edit the relevant account in **Background/Climate and Environment/Prediction Model**. The [continental index](<../../Background/Climate and Environment/Prediction Model/Continental prediction index.md>) directs each query to its regional account. The [prediction maps section](<../../Background/Climate and Environment/Climate Maps.md#prediction-maps>) identifies the seven charts the skills use and when to open each one.

## Refresh the vault maps

After editing the MapV4 Photoshop master or the circulation artwork in `assets/climate-maps/Worldbuilding/`, run this command from the vault root using the Taelgar Python environment. The publisher uses Inkscape and writes seven PNGs to [assets/climate-maps/](../../assets/climate-maps/).

```sh
~/.local/miniforge3/envs/taelgar/bin/python _scripts/publish_prediction_maps.py
```

The skills add point and route markers to temporary copies of the published charts. For measurements at a location, the helper reads the live master and refreshes its terrain cache when the master changes.

## Gather evidence for a prediction

Run these commands from the vault root. Named queries read the Gazetteer note’s world-map locator. The shared hex grid resolves that locator to its center. Use a hex or native pixel coordinates for an unnamed location or a specific site within a hex.

```sh
ENV_PY="$HOME/.local/miniforge3/envs/taelgar/bin/python"
"$ENV_PY" _scripts/predict_climate.py --place Darba --season-map both
"$ENV_PY" _scripts/predict_climate.py --earth-point 29.95 -90.07 --month 1 7
```

The helper reports latitude, distances to mapped water, relief marks, coastal exposure, regional circulation and observations from comparable Earth locations. The skill judges the Taelgar temperatures, rain, weather or habitat. Use `--map-only` for map evidence alone. Use `--vegetation` to reveal the drawn cover after a blind habitat reading.

## Earth observations and local data

To prepare the Earth sources, run `"$ENV_PY" -m _scripts.taelgar_environment.earth_index fetch`. The first comparison builds the global index from the verified source files. A directional coastal comparison builds a second cache when needed. Direct Earth-coordinate lookups use the original WorldClim rasters.

The Python environment uses NumPy, SciPy, Pillow and PyYAML. Decoding the Photoshop master uses psd-tools 1.26.0. The HTML output also uses Python-Markdown. Set `TAELGAR_MAP_PSB` for the master, `TAELGAR_MAP_CORE` for the shared grid checkout, `TAELGAR_ENV_CACHE` for the terrain cache and `TAELGAR_EARTH_DIR` for the Earth sources and indices.
