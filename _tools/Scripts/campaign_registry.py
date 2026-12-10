"""Read campaign index frontmatter, keyed by the ID in the vault registry."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml


def _unique_entries(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    entries = {}
    for key, value in pairs:
        if key in entries:
            raise ValueError(f"duplicate key {key!r}")
        entries[key] = value
    return entries


def _read_index_note(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8-sig") as note:
        if note.readline().rstrip() != "---":
            raise ValueError("missing opening frontmatter delimiter")
        lines = []
        for line in note:
            if line.rstrip() == "---":
                break
            lines.append(line)
        else:
            raise ValueError("missing closing frontmatter delimiter")

    fields = yaml.safe_load("".join(lines))
    if not isinstance(fields, dict):
        raise ValueError("expected a frontmatter mapping")
    if not isinstance(fields.get("name"), str) or not fields["name"].strip():
        raise ValueError("missing campaign name")
    return fields


def load_campaigns(vault_root: Path) -> dict[str, dict[str, Any]]:
    """Load all registered campaigns. Session configuration is optional."""
    vault_root = vault_root.resolve()
    registry_path = vault_root / "_tools/Config" / "campaign-registry.json"
    try:
        entries = json.loads(registry_path.read_text(encoding="utf-8"), object_pairs_hook=_unique_entries)
    except (OSError, ValueError) as exc:
        raise ValueError(f"{registry_path}: {exc}") from exc
    if not isinstance(entries, dict) or not entries:
        raise ValueError(f"{registry_path}: expected a nonempty mapping of IDs to index notes")

    campaigns = {}
    owners = {}
    bundle_roots = {}
    for campaign_id, target in entries.items():
        if not re.fullmatch(r"[a-z][a-z0-9]*", campaign_id):
            raise ValueError(f"{registry_path}: invalid campaign ID {campaign_id!r}")
        if not isinstance(target, str) or Path(target).is_absolute() or Path(target).suffix != ".md":
            raise ValueError(f"{campaign_id}: expected a vault-relative Markdown path, got {target!r}")
        path = (vault_root / target).resolve()
        if not path.is_relative_to(vault_root):
            raise ValueError(f"{campaign_id}: {target} points outside the vault")
        if path in owners:
            raise ValueError(f"{campaign_id}: {target} already belongs to {owners[path]}")
        try:
            campaigns[campaign_id] = _read_index_note(path)
        except (OSError, ValueError, yaml.YAMLError) as exc:
            raise ValueError(f"{campaign_id}: {target}: {exc}") from exc
        directory = campaigns[campaign_id].get("sessionBundleDirectory")
        if directory:
            root = (vault_root / directory).resolve()
            if Path(directory).is_absolute() or vault_root not in root.parents:
                raise ValueError(f"{campaign_id}: invalid vault-relative bundle directory {directory!r}")
            for other, owner in bundle_roots.items():
                if root == other or root in other.parents or other in root.parents:
                    raise ValueError(f"Overlapping session bundle directories for {campaign_id} and {owner}")
            bundle_roots[root] = campaign_id
        owners[path] = campaign_id
    return campaigns


def containing_vault(path: Path) -> Path | None:
    return next((p for p in (path, *path.parents)
                 if (p / "_tools/Config/campaign-registry.json").is_file()), None)


def campaign_bundle_directory(
    vault: Path, campaign: str, *, campaigns: dict | None = None
) -> Path:
    if campaigns is None:
        campaigns = load_campaigns(vault)
    if campaign not in campaigns:
        raise ValueError(f"Unknown campaign ID: {campaign}")
    directory = campaigns[campaign].get("sessionBundleDirectory")
    if not directory:
        raise ValueError(f"No sessionBundleDirectory configured for {campaign}")
    return vault / directory


def bundle_owner(vault: Path, bundle: Path, *, campaigns: dict | None = None) -> str | None:
    directory = bundle.parent.resolve()
    if campaigns is None:
        campaigns = load_campaigns(vault)
    for key, row in campaigns.items():
        root = row.get("sessionBundleDirectory")
        if root and (vault / root).resolve() == directory:
            return key
    return None
