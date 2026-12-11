"""Validate versioned map metadata using the caller's world-grid coordinates."""
import math
import re

import yaml

from .blocks import structured_blocks


class _MapLoader(yaml.SafeLoader):
    """Read map data without accepting duplicate keys or YAML aliases."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise yaml.YAMLError("Aliases are not supported in map metadata")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep=deep)
        if len(result) != len(node.value):
            raise yaml.YAMLError("Duplicate map metadata key")
        return result


class _MapV2Loader(_MapLoader):
    """Limit v2 to YAML 1.2 core scalar resolution."""
    yaml_implicit_resolvers = {}

    def compose_document(self):
        event = self.peek_event()
        if event.version or event.tags:
            raise yaml.YAMLError("YAML directives are unsupported in map metadata v2")
        return super().compose_document()

    def compose_node(self, parent, index):
        if getattr(self.peek_event(), "tag", None):
            raise yaml.YAMLError("Explicit YAML tags are unsupported in map metadata v2")
        return super().compose_node(parent, index)

    def construct_yaml_int(self, node):
        value = self.construct_scalar(node)
        if value.startswith(("0x", "0o")):
            return int(value, 0)
        return int(value, 10)


_YAML_TAG = "tag:yaml.org,2002:"
_MapV2Loader.add_implicit_resolver(_YAML_TAG + "null", re.compile(r"^(?:~|null|Null|NULL)?$"), "~nN")
_MapV2Loader.add_implicit_resolver(_YAML_TAG + "null", re.compile(r"^$"), [""])
_MapV2Loader.add_implicit_resolver(_YAML_TAG + "bool", re.compile(r"^(?:[Tt]rue|TRUE|[Ff]alse|FALSE)$"), "tTfF")
_MapV2Loader.add_implicit_resolver(
    _YAML_TAG + "int", re.compile(r"^(?:[-+]?[0-9]+|0x[0-9a-fA-F]+|0o[0-7]+)$"), "-+0123456789")
_MapV2Loader.add_implicit_resolver(
    _YAML_TAG + "float",
    re.compile(r"^(?:[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?"
               r"|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$"),
    "-+.0123456789")
_MapV2Loader.add_constructor(_YAML_TAG + "int", _MapV2Loader.construct_yaml_int)


def _map_block(text):
    blocks = [(name, payload) for name, payload in structured_blocks(text)
              if name == "metadata:map" or name.startswith("metadata:map:")]
    if len(blocks) != 1:
        raise ValueError("Expected one map metadata block")
    name, payload = blocks[0]
    if name not in ("metadata:map:v1", "metadata:map:v2") or len(payload) > 262144:
        raise ValueError("Unsupported map metadata block")
    return int(name[-1]), payload


def _field_node(node, field):
    if isinstance(node, yaml.MappingNode):
        return next((value for key, value in node.value if key.value == field), None)


def _fields(value, allowed):
    return isinstance(value, dict) and set(value) <= set(allowed)


def _locator(value, node, map_id, coordinates, *, square_only=False):
    if map_id == "world" and isinstance(value, str) and value == value.strip() and node.style in ("'", '"'):
        coordinates().point_for_square(value)
        return value
    if not square_only and isinstance(value, dict) and set(value) == {"x", "y"}:
        point = value["x"], value["y"]
        if all(type(axis) in (int, float) and 0 <= axis < math.inf for axis in point):
            if map_id == "world":
                coordinates().square_at(*point)
            return point
    raise ValueError("Invalid map locator")


_MAP_FIELDS = ("map", "locator", "importance", "symbol", "label", "endpoints")
_MAP_SYMBOLS = ("auto", "square", "open-square", "diagonal-square", "crossed-square", "dot", "triangle", "gate")


def _v2_locators(data, node, place_type, coordinates):
    if not _fields(data, ("locations",)) or not isinstance(data.get("locations"), list) or not data["locations"]:
        raise ValueError("Expected a nonempty locations list")
    found = {}
    for entry, entry_node in zip(data["locations"], _field_node(node, "locations").value):
        if not _fields(entry, _MAP_FIELDS):
            raise ValueError("Unknown map location fields")
        map_id = entry.get("map")
        if not isinstance(map_id, str) or not map_id.strip() or map_id != map_id.strip() or map_id in found:
            raise ValueError("Expected a unique map name")
        locator = _locator(entry["locator"], _field_node(entry_node, "locator"), map_id, coordinates) if entry.get("locator") is not None else None
        found[map_id] = locator
        if entry.get("importance", "local") not in ("world", "continent", "regional", "realm", "local", "detail"):
            raise ValueError("Invalid map importance")
        if "symbol" in entry and (entry["symbol"] not in _MAP_SYMBOLS or not isinstance(locator, tuple)):
            raise ValueError("Map symbol requires an exact locator")
        if "label" in entry:
            label_value = entry["label"]
            if _fields(label_value, ("at", "angle")) and "at" in label_value:
                _locator(label_value["at"], _field_node(_field_node(entry_node, "label"), "at"), map_id, coordinates)
                angle = label_value.get("angle", 0)
                if type(angle) not in (int, float) or not -90 <= angle <= 90:
                    raise ValueError("Label angle must be a number between -90 and 90 degrees")
            elif label_value is not True or locator is None:
                raise ValueError("Map label requires a position")
        if "endpoints" in entry:
            _validate_endpoints(entry["endpoints"], _field_node(entry_node, "endpoints"), map_id, place_type, coordinates)
    return found


def _validate_endpoints(endpoints, node, map_id, place_type, coordinates):
    if not isinstance(endpoints, list) or len(endpoints) != 2 or not all(
            _fields(endpoint, ("role", "feature", "locator")) for endpoint in endpoints):
        raise ValueError("Expected two endpoint dictionaries")
    roles = [endpoint.get("role") for endpoint in endpoints]
    river = "source" in roles and "outlet" in roles
    road = all("role" not in endpoint for endpoint in endpoints)
    if not (road or river) or (place_type == "road" and not road) or (place_type == "waterway" and not river):
        raise ValueError("Invalid map endpoint roles")
    for endpoint, endpoint_node in zip(endpoints, node.value):
        if "feature" in endpoint and (not isinstance(endpoint["feature"], str) or not endpoint["feature"].strip()):
            raise ValueError("Expected a named endpoint feature")
        if endpoint.get("locator") is not None:
            _locator(endpoint["locator"], _field_node(endpoint_node, "locator"), map_id, coordinates)


def world_locator(text, place_type, *, coordinates):
    """Return a square address, an (x, y) point, or None. Load grid code only as needed."""
    version, payload = _map_block(text)
    loader = (_MapV2Loader if version == 2 else _MapLoader)(payload)
    try:
        node = loader.get_single_node()
        data = loader.construct_document(node) if node is not None else None
    finally:
        loader.dispose()
    if version == 2:
        return _v2_locators(data, node, place_type, coordinates).get("world")

    locations = data.get("locations") if isinstance(data, dict) else None
    if place_type in ("road", "waterway") or not isinstance(locations, list) or len(locations) != 1:
        return None
    entry = locations[0]
    if not isinstance(entry, dict) or entry.get("map") != "world" or entry.get("role") or entry.get("feature"):
        return None
    entry_node = _field_node(node, "locations").value[0]
    return _locator(entry.get("locator"), _field_node(entry_node, "locator"), "world", coordinates, square_only=True)
