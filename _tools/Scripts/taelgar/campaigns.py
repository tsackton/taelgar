"""Read campaign index frontmatter, keyed by the ID in the vault registry."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from .frontmatter import read_markdown_frontmatter


def _unique_entries(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    entries = {}
    for key, value in pairs:
        if key in entries:
            raise ValueError(f"duplicate key {key!r}")
        entries[key] = value
    return entries


def _read_index_note(path: Path, loader) -> dict[str, Any]:
    fields = read_markdown_frontmatter(path, required=True, loader=loader)
    if not isinstance(fields.get("name"), str) or not fields["name"].strip():
        raise ValueError("missing campaign name")
    return fields


def _vault_path(value: Any) -> bool:
    """Check the authored spelling before pathlib can normalize away invalid segments."""
    return (isinstance(value, str) and not re.search(r"[\\\x00-\x1f]|^[A-Za-z]:", value)
            and all(part not in ("", ".", "..") and part == part.strip() for part in value.split("/")))


def _check_directories(vault: Path, campaigns: dict[str, dict[str, Any]]) -> None:
    bundles = {}
    for campaign_id, fields in campaigns.items():
        for key in ("campaignDirectory", "sessionBundleDirectory"):
            directory = fields.get(key)
            if directory is None or directory == "":
                continue
            if not _vault_path(directory):
                raise ValueError(f"{campaign_id}: invalid {key} {directory!r}")
            root = (vault / directory).resolve()
            if vault not in root.parents:
                raise ValueError(f"{campaign_id}: {key} points outside the vault")
            if key == "sessionBundleDirectory":
                # Article trees can nest. Each session bundle must have one owner.
                logical = Path(directory.lower())
                for owner, (other, resolved) in bundles.items():
                    if (root.is_relative_to(resolved) or resolved.is_relative_to(root)
                            or logical.is_relative_to(other) or other.is_relative_to(logical)):
                        raise ValueError(f"Overlapping session bundle directories for {campaign_id} and {owner}")
                bundles[campaign_id] = (logical, root)


def read_campaign_indexes(vault_root: Path, *, loader=yaml.SafeLoader) -> dict[str, dict[str, Any]]:
    """Validate registered identities and configured directories, which are optional."""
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
    resolved_owners = {}
    for campaign_id, target in entries.items():
        if not re.fullmatch(r"[a-z][a-z0-9]*", campaign_id):
            raise ValueError(f"{registry_path}: invalid campaign ID {campaign_id!r}")
        if not _vault_path(target) or Path(target).suffix != ".md":
            raise ValueError(f"{campaign_id}: expected a vault-relative Markdown path, got {target!r}")
        path = (vault_root / target).resolve()
        if not path.is_relative_to(vault_root):
            raise ValueError(f"{campaign_id}: {target} points outside the vault")
        owner = owners.get(target.lower()) or resolved_owners.get(path)
        if owner:
            raise ValueError(f"{campaign_id}: {target} already belongs to {owner}")
        try:
            campaigns[campaign_id] = _read_index_note(path, loader)
        except (OSError, ValueError, yaml.YAMLError) as exc:
            raise ValueError(f"{campaign_id}: {target}: {exc}") from exc
        owners[target.lower()] = campaign_id
        resolved_owners[path] = campaign_id
    _check_directories(vault_root, campaigns)
    return campaigns


def load_campaigns(vault_root: Path) -> dict[str, dict[str, Any]]:
    """Compatibility entry point for session tools."""
    return read_campaign_indexes(vault_root)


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
