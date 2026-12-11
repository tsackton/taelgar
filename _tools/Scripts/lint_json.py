"""Keep the JSON serialization used by the vault's existing lint sidecars."""

import json


def compact_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def pretty_json(value):
    """Return two-space JSON with the generators' established empty-container layout."""
    return _pretty(value, "") + "\n"


def _pretty(value, indent):
    child_indent = indent + "  "
    if isinstance(value, dict):
        members = [
            child_indent + compact_json(key) + ": " + _pretty(item, child_indent)
            for key, item in value.items()
        ]
        ending = "\n" if members else ""
        return "{\n" + ",\n".join(members) + ending + indent + "}"
    if isinstance(value, (list, tuple)):
        members = [child_indent + _pretty(item, child_indent) for item in value]
        return "[\n" + ",\n".join(members) + "\n" + indent + "]"
    return compact_json(value)
