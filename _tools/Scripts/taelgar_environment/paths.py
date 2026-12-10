"""Locate external climate inputs on this computer. The vault travels with the code."""
import os
from pathlib import Path
import tomllib

VAULT = Path(__file__).resolve().parents[3]
CLIMATE_MAPS = VAULT / "assets/climate-maps"
LOCAL = Path.home() / ".taelgar"


def local_path(key, default=None):
    variable = "TAELGAR_" + key.upper()
    if value := os.environ.get(variable):
        return Path(value).expanduser()
    config = LOCAL / "climate.toml"
    if config.is_file():
        with config.open("rb") as stream:
            value = tomllib.load(stream).get(key)
        if value is not None:
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Expected a path for {key} in {config}")
            return config.parent / Path(value).expanduser()
    if default is None:
        raise FileNotFoundError(f"Set {key} in {config} or set {variable}.")
    return default
