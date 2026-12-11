# Taelgar climate, weather and habitat

Open the [climate maps index](<Climate Maps.md>) in a copy of the vault to view all seven prediction charts. The local-environment and prepare-weather skills use the [shared prediction method](<Point prediction.md>) and the [same regional atlas as the DM](<Climate and Environment.md#find-a-region>). The helper gathers map and Earth evidence. The skill makes the climate, weather or habitat judgment.

## Set up another computer

| What you want to do | What you need |
| --- | --- |
| Read the maps and model | The vault, including its assets |
| Gather Taelgar point or route evidence | The Python environment below, the layered MapV4 Photoshop master and the shared square grid from [taelgarverse-core](https://github.com/msackton/taelgarverse-core) |
| Include Earth comparisons | Fetch the Earth sources once, as described below |
| Republish the seven prediction PNGs | The Python environment, the layered master, Inkscape and the SVGs already in the vault |

From the vault root, use Python 3.11 or newer. On macOS or Linux:

```sh
python3 -m venv "$HOME/.taelgar/venv"
. "$HOME/.taelgar/venv/bin/activate"
python -m pip install -r _tools/Scripts/taelgar_environment/requirements.txt
```

On Windows with PowerShell:

```powershell
py -3 -m venv "$HOME/.taelgar/venv"
& "$HOME/.taelgar/venv/Scripts/python.exe" -m pip install -r _tools/Scripts/taelgar_environment/requirements.txt
```

In the commands below, `python` means the environment’s interpreter. A skill running in a fresh shell can call `~/.taelgar/venv/bin/python` directly on macOS or Linux, or `& "$HOME/.taelgar/venv/Scripts/python.exe"` in PowerShell. An existing active environment with the same requirements also works.

Save the locations of the external inputs in **`~/.taelgar/climate.toml`**, in your home directory. For example, on a computer with the master under `Maps` and the grid checkout under `Projects`:

```toml
map_psb = '~/Maps/taelgar-basemap.psb'
map_core = '~/Projects/taelgarverse-core'
```

Use your own paths. On Windows, forward slashes work, including drive paths such as `D:/Maps/taelgar-basemap.psb`. Omit `map_core` if the core checkout is beside the vault, or if you only publish maps. Install Inkscape for publishing. If its executable is outside your PATH, add an `inkscape` entry with its full path in the same file.

The terrain cache defaults to `~/.taelgar/terrain`. The Earth sources and derived indices default to `~/.taelgar/earth`. To reuse existing directories, set `env_cache` and `earth_dir` in the file. An environment variable overrides its corresponding file entry for that run: `TAELGAR_MAP_PSB`, `TAELGAR_MAP_CORE`, `TAELGAR_INKSCAPE`, `TAELGAR_ENV_CACHE`, or `TAELGAR_EARTH_DIR`.

## Prepare Earth comparisons

```sh
python -m _tools.Scripts.taelgar_environment.earth_index fetch
```

This downloads and verifies the pinned Earth sources, reusing files that already match. The first comparison builds the global index. A directional coastal comparison builds a second index when needed. Direct Earth-coordinate lookups use the original WorldClim rasters. Use `--map-only` for map evidence alone.

## Refresh the vault maps

After editing the master or one of the seven circulation SVGs in `assets/climate-maps/atlas-figures`, run:

```sh
python _tools/Scripts/publish_prediction_maps.py
```

The publisher extracts terrain from the master on the first run and after the master changes. It renders all seven charts before replacing the published files in [assets/climate-maps](../../../assets/climate-maps). The skills add markers to temporary copies.

The five weather episodes use a separate Node builder and a full-extent basemap JPG. From the vault root:

```sh
npm ci --prefix _tools/Scripts/weather-episodes
node _tools/Scripts/weather-episodes/build.cjs path/to/taelgar-basemap.jpg
```

The builder prints the temporary directory containing the new maps, previews and manifest. To choose another destination, pass a new directory path as the second argument. The overlays use the original 1907 × 1280 reference frame. When the basemap changes, check their alignment before replacing any figures in `assets/climate-maps/weather-episodes`. The checked-in manifest includes the basemap hash and editorial review notes. Update those when adopting a rebuild.

## Gather evidence

Use `--grid` to sample the center of a square. Global `002.002` and atlas `01.01.11` both sample native `(60, 60)`. Either takes a fine-square suffix such as `/21`, with the row and column digits running from 0 to 3. Use `--point X Y` to sample exact native map coordinates. `--route` accepts a mix of square addresses, `X,Y` points and Gazetteer names in travel order. Quote names and coordinate pairs containing spaces.

`--place` uses the world entry's exact native coordinates or the center of its square locator in the Gazetteer note's `Metadata:map:v2` block. It also accepts a single current world square from a legacy v1 place entry. For a place without a usable locator, supply a confirmed square or native point. The helper reports latitude, distances to mapped water, relief marks, coastal exposure, regional circulation and Earth observations.

```sh
python _tools/Scripts/predict_climate.py --grid 117.125 --season-map both
python _tools/Scripts/predict_climate.py --route 117.125 12.13.75 "5034, 4786" --map-only
python _tools/Scripts/predict_climate.py --earth-point 29.95 -90.07 --month 1 7
```

With `--season-map` the helper also returns a local terrain sheet with each marker centered in 240 miles of physical geography. Open it to see the shapes of the hills, mountains and river corridors. It always hides vegetation. The automatic Earth lookup groups cells by geography and sometimes rainfall. For the monthly medians, middle 80% and elevation checks, add `--sample-details`. Use `--compare-earth LAT LON` to inspect a particular land cell alongside a Taelgar site.

Use `--vegetation` to reveal the drawn cover after a blind habitat reading.
