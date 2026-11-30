"""Attach an optional Earth comparison to an already-generated Taelgar climate."""
from functools import lru_cache


@lru_cache(maxsize=1)
def _open_reference(directory, file_version):
    # Reopen after an atomic index rebuild, including in a running review server.
    from .earth import EarthReference

    return EarthReference(directory)


def check_temperatures(atlas, geography, climate):
    from .earth_index import BUILD_COMMAND, directory_path

    directory = directory_path()
    try:
        stat = (directory / "index.npz").stat()
    except FileNotFoundError:
        return {"status": "unavailable", "reason": "The local Earth reference index is missing. "
                f"From the vault root run python -m _scripts.taelgar_environment.earth_index fetch, then {BUILD_COMMAND}."}
    except OSError as exc:
        return {"status": "unavailable", "reason": f"Cannot read the local Earth reference index: {exc}"}
    try:
        reference = _open_reference(directory, (stat.st_ino, stat.st_size, stat.st_mtime_ns))
        exposure = atlas.exposure(geography["x"], geography["y"])
        return reference.check(geography, exposure, climate)
    except (OSError, ValueError, RuntimeError) as exc:
        return {"status": "unavailable", "reason": str(exc)}
