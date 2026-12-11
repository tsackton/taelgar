#!/usr/bin/env python3
"""Plan filename-preserving image/audio moves. Never modify the vault.

Requires PyYAML. Write the unedited proposal outside the vault and consumer
roots, then use move_assets.py to apply approved entries.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import unquote

from taelgar.campaigns import load_campaigns
from taelgar.frontmatter import read_header
from taelgar.links import PathIndex, key as normalize
from taelgar.notes import normalize_tag_list

SCHEMA_VERSION = 3
CORE_INPUTS = ("src", "obsidian", "packages", "scripts", "public", "schemas",
               "config.json", "config.local.json", "wrangler.json")
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif", ".bmp", ".tif", ".tiff", ".heic"}
AUDIO_EXTS = {".mp3", ".m4a", ".wav", ".ogg", ".flac", ".aac", ".opus", ".webm", ".aif", ".aiff"}
TEXT_EXTS = {".md", ".canvas", ".json", ".yaml", ".yml", ".html", ".css", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".py", ".rb", ".sh", ".ps1", ".txt", ".svg"}
EXCLUDED_ASSET_DIRS = ("assets/_incoming", "assets/pc-references")
BUCKETS = {"campaign": "campaign", "dm": "dm", "worldbuilding": "worldbuilding", "unlinked": "_unlinked"}
SKIP_DIRS = {".git", ".backups", ".secrets", ".secrets-v2", ".trash", ".venv", "node_modules", "__pycache__", ".pytest_cache"}
CODE_EXTS = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".py", ".rb", ".sh", ".ps1", ".css", ".txt"}
WIKI = re.compile(r"!?\[\[([^\]\n]+)\]\]")
MARKDOWN = re.compile(r"!?\[[^\]\n]*\]\((<[^>\n]+>|[^)\n]+)\)")
MARKDOWN_REFERENCE = re.compile(r"^\s*\[[^\]\n]+\]:\s*(<[^>\n]+>|\S+)")
HTML = re.compile(r"\b(?:src|href|poster)\s*=\s*['\"]([^'\"]+)['\"]", re.I)
CSS = re.compile(r"url\(\s*(['\"]?)([^)\n]+?)\1\s*\)", re.I)
FIELD = re.compile(r"^\s*(?:-\s*)?[^:\n]+:\s*(.+?)\s*$")
JSON_VALUE = re.compile(r'"[^"\n]+"\s*:\s*("(?:[^"\\]|\\.)*")')
EXTENSION = re.compile(r"\.(?:png|jpe?g|gif|webp|svg|avif|bmp|tiff?|heic|mp3|m4a|wav|ogg|flac|aac|opus|webm|aiff?)\b", re.I)


def under(path: str, directory: str) -> bool:
    return path == directory or path.startswith(directory + "/")


def encoded(value: object) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def write_receipt(path: Path, state: dict, *, create: bool = False) -> None:
    """Create the first receipt exclusively and replace each subsequent checkpoint atomically."""
    data = encoded(state)
    if create:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf8") as stream:
            stream.write(data)
        return

    with tempfile.TemporaryDirectory(prefix=".asset-receipt-", dir=path.parent) as directory:
        checkpoint = Path(directory) / path.name
        checkpoint.write_text(data, encoding="utf8")
        checkpoint.chmod(path.stat().st_mode & 0o777)
        checkpoint.replace(path)


def digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def outside_scan(path: Path, vault: Path, consumer_roots: list[Path]) -> None:
    resolved = path.resolve()
    for root in [vault, *consumer_roots]:
        root = root.resolve()
        if resolved == root or resolved.is_relative_to(root):
            raise ValueError("Write review files outside the vault and consumer roots to avoid private-data leaks and self-references.")


def walk_files(root: Path, *, external: bool = False):
    if root.is_file():
        yield root
        return
    def fail(error):
        raise error
    for directory, dirs, files in os.walk(root, onerror=fail, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not (Path(directory) / d).is_symlink())
        if external:
            dirs[:] = [d for d in dirs if d not in {"docs", "taelgar-static", ".website-build"}]
        for name in sorted(files):
            yield Path(directory) / name


def is_source(path: Path, relative: str) -> bool:
    if path.suffix.lower() not in TEXT_EXTS or path.is_symlink():
        return False
    if relative == "_tools/Config/metadata.json":
        return False
    if relative.startswith(".obsidian/workspace"):
        return False
    return not (relative.startswith(".obsidian/plugins/") and re.fullmatch(r"data .*\.json", path.name))


def proposal_checksum(plan: dict) -> str:
    payload = {key: value for key, value in plan.items() if key != "proposalSha256"}
    return hashlib.sha256(encoded(payload).encode()).hexdigest()


def landing_pages(vault: Path) -> set[str]:
    result = {"Campaigns/Campaigns.md", "Campaigns/Current Games.md", "Campaigns/Campaign Archive.md"}
    registered_folders = set()
    registry = vault / "_tools/Config/campaign-registry.json"
    if registry.exists():
        for entry in load_campaigns(vault).values():
            if folder := entry.get("campaignDirectory"):
                registered_folders.add(Path(folder))
            if page := entry.get("campaignPage"):
                result.add(Path(page).as_posix())
    # Unregistered campaign and one-shot folders may still have a same-name hub.
    for pattern in ("Campaigns/*/*.md", "Campaigns/One Shots/*/*.md"):
        for path in vault.glob(pattern):
            relative = path.relative_to(vault)
            if relative.parent not in registered_folders and relative.stem == relative.parent.name:
                result.add(relative.as_posix())
    return result


def source_category(relative: str, text: str, landings: set[str]) -> str:
    top = relative.split("/")[0]
    if top in {"_DM_", "_dm_notes"}:
        return "dm"
    if top == "Worldbuilding":
        return "worldbuilding"
    if top == "_sessions" or relative.startswith("Campaigns/") and "/_generated/session-notes/" in relative:
        return "campaign"
    if top.startswith(("_", ".")) or top == "assets":
        return "support"
    if relative in landings:
        return "campaign"
    if text.startswith(("---", "\ufeff---")):
        metadata = read_header(StringIO(text), tolerant=True)
        if "session-note" in normalize_tag_list(metadata.get("tags")):
            return "campaign"
    return "regular"


def ignored_paths(vault: Path, paths: list[str]) -> set[str]:
    if not (vault / ".git").exists() or not paths:
        return set()
    result = subprocess.run(["git", "check-ignore", "--no-index", "-z", "--stdin"], cwd=vault,
                            input="\0".join(paths) + "\0", capture_output=True, text=True)
    if result.returncode not in (0, 1):
        raise ValueError(result.stderr.strip())
    return set(filter(None, result.stdout.split("\0")))


def core_checkout(requested: Path | None, vault: Path) -> Path | None:
    configured = requested or os.environ.get("TAELGARVERSE_CORE")
    candidates = [Path(configured).expanduser()] if configured else [
        vault.resolve().parent / "taelgarverse-core", Path.home() / "RPGs/taelgarverse-core"]
    for root in candidates:
        if (root / "src/folder-exclusions.mjs").is_file() and (root / "src/content-store.mjs").is_file():
            return root.resolve()
    if configured:
        raise ValueError(f"Core publication modules are missing in {configured}")
    return None


def publication_states(vault: Path, core: Path | None, moves: list[dict]) -> dict:
    paths = sorted({move[key] for move in moves for key in ("source", "destination")})
    if core is None or not paths:
        return dict.fromkeys(paths)
    helper = Path(__file__).with_name("asset_publication.mjs")
    result = subprocess.run(["node", str(helper), str(core), str(vault)], input=json.dumps(paths),
                            capture_output=True, text=True)
    if result.returncode:
        raise ValueError(f"Core publication check failed in {core}: {result.stderr.strip()}")
    states = json.loads(result.stdout)
    if set(states) != set(paths) or not all(isinstance(value, bool) for value in states.values()):
        raise ValueError("Incomplete result from the Core publication check")
    return states


def scan(vault: Path, *, media: str = "all", consumer_roots: list[Path] | None = None,
         core_root: Path | None = None) -> dict:
    vault = vault.resolve()
    consumers = set(p.resolve() for p in (consumer_roots or []))
    if core_root is not None:
        core_root = core_root.resolve()
        consumers.update(core_root / p for p in CORE_INPUTS if (core_root / p).exists())
    consumers = sorted(consumers, key=str)
    if media not in {"all", "images", "audio"}:
        raise ValueError("media must be all, images, or audio")
    if not (vault / "assets").is_dir():
        raise ValueError(f"No assets directory in {vault}")
    if any(not p.exists() for p in consumers):
        raise ValueError("A consumer root no longer exists")
    selected_exts = IMAGE_EXTS | AUDIO_EXTS if media == "all" else IMAGE_EXTS if media == "images" else AUDIO_EXTS
    files = list(walk_files(vault))
    assets = {}
    note_stems = {normalize(p.stem) for p in files if p.suffix.lower() == ".md"}
    for path in files:
        if path.suffix.lower() not in IMAGE_EXTS | AUDIO_EXTS:
            continue
        relative = path.relative_to(vault).as_posix()
        assets[relative] = {"source": relative, "references": [], "mentions": []}
    index = PathIndex(assets)
    by_name = index.names
    names = re.compile(r"(?<![\w.-])(?:" + "|".join(re.escape(n) for n in sorted(by_name, key=lambda n: (-len(n), n))) + r")(?![\w.-])") if by_name else None

    def resolve(raw: str, source: str, style: str):
        target = raw.strip().strip('<>"\'').strip("[]").split("|")[0].rstrip("\\").split("#")[0].strip()
        if style in {"markdown", "markdown-reference", "html", "css"}:
            target = unquote(target.split("?")[0])
        if target.startswith("file://"):
            target = target[7:]
        elif re.match(r"^[a-z][a-z0-9+.-]*:|^//", target, re.I):
            return [], "external", target
        target = target.replace("\\", "/")
        if target.startswith(str(vault) + "/"):
            target = target[len(str(vault)) + 1:]
        if "/" in target:
            matches = index.matches(target, source)
            if matches:
                return matches, "path" if len(matches) == 1 else "ambiguous", target
        # Report stale references as blockers even when their original path no longer resolves.
        basename = Path(target).name
        if not Path(target).suffix and normalize(basename) in note_stems:
            return [], "note", target
        matches = index.matches(basename, source)
        # A shorthand mention can still make an unattended move unsafe.
        if not matches and not Path(target).suffix:
            matches = index.stems.get(normalize(basename), [])
            if matches:
                return matches, "ambiguous" if len(matches) > 1 else "missing-extension", target
        if matches:
            ambiguous = len(matches) != 1
            return matches, "ambiguous" if ambiguous else "stale-path" if "/" in target else "bare", target
        return [], "missing", target

    sources = {p.relative_to(vault).as_posix(): (p, False) for p in files if is_source(p, p.relative_to(vault).as_posix())}
    for root in consumers:
        for path in walk_files(root, external=True):
            if is_source(path, path.name):
                if not path.is_relative_to(vault):
                    sources[str(path)] = (path, True)
    landings = landing_pages(vault)
    hashes, drawing_stems = {}, set()
    for source, (path, external) in sorted(sources.items()):
        raw = path.read_bytes()
        text = raw.decode("utf8", errors="replace")
        category = "support" if external else source_category(source, text, landings)
        code = external or path.suffix.lower() in CODE_EXTS or source.startswith((".obsidian/", "_tools/Scripts/", ".agents/"))
        if path.suffix.lower() == ".md" and "excalidraw" in text[:2000].lower():
            drawing_stems.add(normalize(path.stem.removesuffix("-details").removesuffix(".excalidraw")))
        found = False
        for number, line in enumerate(text.splitlines(), 1):
            if "[[" not in line and not EXTENSION.search(unquote(line)):
                continue
            spans = []
            tokens = []
            for style, pattern in [("wiki", WIKI), ("markdown", MARKDOWN), ("markdown-reference", MARKDOWN_REFERENCE), ("html", HTML), ("css", CSS), ("json", JSON_VALUE), ("field", FIELD)]:
                for match in pattern.finditer(line):
                    value = match.group(2) if style == "css" else match.group(1)
                    if style == "json":
                        try:
                            value = json.loads(value)
                        except json.JSONDecodeError:
                            value = value[1:-1].replace("\\/", "/")
                    if style == "markdown" and not value.startswith("<"):
                        value = re.split(r"\s+['\"]", value, maxsplit=1)[0]
                    if style == "wiki" or EXTENSION.search(unquote(value)):
                        tokens.append((match.start(), match.end(), style, value))
            for start, end, style, value in tokens:
                if any(a <= start and end <= b for a, b in spans):
                    continue
                matches, resolution, target = resolve(value, source, style)
                if not matches and resolution == "missing" and style in {"wiki", "field", "json"} and "%" in target:
                    # An old URL-encoded reference is evidence for review only.
                    matches, _, _ = resolve(unquote(target), source, style)
                    resolution = "stale-path"
                if matches or resolution in {"external", "note"}:
                    spans.append((start, end))
                for relative in matches:
                    found = True
                    assets[relative]["references"].append({"source": source, "line": number, "category": category,
                        "style": style, "target": target, "resolution": resolution, "code": code})
            remaining = list(line)
            for start, end in spans:
                remaining[start:end] = " " * (end - start)
            if names:
                for match in names.finditer(normalize("".join(remaining))):
                    for relative in by_name[match.group()]:
                        found = True
                        assets[relative]["mentions"].append({"source": source, "line": number, "category": category})
        if found:
            hashes[source] = hashlib.sha256(raw).hexdigest()

    moves, held, summary = [], [], Counter()
    for relative, item in sorted(assets.items()):
        if not under(relative, "assets") or Path(relative).suffix.lower() not in selected_exts:
            continue
        if any(under(relative, directory) for directory in EXCLUDED_ASSET_DIRS):
            summary["excluded"] += 1
            continue
        refs = item["references"]
        mentions = item["mentions"]
        for field in ("references", "mentions"):
            item[field] = sorted({json.dumps(r, sort_keys=True): r for r in item[field]}.values(), key=lambda r: (r["source"], r["line"], json.dumps(r, sort_keys=True)))
        refs, mentions = item["references"], item["mentions"]
        roles = {r["category"] for r in refs} - {"support"}
        category = "regular" if "regular" in roles else next(iter(roles)) if len(roles) == 1 else "mixed" if roles else "support" if refs or mentions else "unlinked"
        summary[category] += 1
        current = Path(relative).parts[1] if len(Path(relative).parts) > 2 else ""
        destination = None
        if category in BUCKETS and current != BUCKETS[category]:
            destination = f"assets/{BUCKETS[category]}/{Path(relative).name}"
        elif category in {"regular", "mixed"} and current in BUCKETS.values():
            destination = f"assets/{Path(relative).name}"
        elif category == "support" and current == "_unlinked":
            destination = f"assets/{Path(relative).name}"
        if destination is None:
            continue
        blockers = []
        if category == "support":
            blockers.append("support-only-use-needs-review")
        if len(by_name[normalize(Path(relative).name)]) != 1:
            blockers.append("duplicate-filename")
        if any(r["resolution"] != "bare" or r["style"] in {"markdown", "markdown-reference", "html", "css"} for r in refs):
            blockers.append("path-dependent-or-ambiguous-reference")
        if any(r["code"] for r in refs):
            blockers.append("code-or-config-reference")
        if mentions:
            blockers.append("unparsed-filename-mention")
        if any(normalize(Path(relative).stem).startswith(stem) for stem in drawing_stems) or "/excalidraw/" in relative:
            blockers.append("editable-drawing-relationship")
        source_path = vault / relative
        if source_path.is_symlink() or any(parent.is_symlink() for parent in source_path.parents if parent != vault and parent.is_relative_to(vault)):
            blockers.append("symlink")
        if (vault / destination).exists():
            blockers.append("destination-exists")
        if any(r["source"] == relative for asset in assets.values() for r in asset["references"]):
            blockers.append("asset-has-outgoing-references")
        evidence = {"references": refs, "mentions": mentions,
                    "sourceHashes": {s: hashes[s] for s in sorted({r["source"] for r in refs + mentions})}}
        move = {"source": relative, "destination": destination, "category": category,
                "media": "image" if source_path.suffix.lower() in IMAGE_EXTS else "audio",
                "bytes": source_path.stat().st_size, "sha256": digest_file(source_path),
                "evidenceSha256": hashlib.sha256(encoded(evidence).encode()).hexdigest(),
                "references": refs, "mentions": mentions}
        if blockers:
            held.append({**move, "blockers": sorted(set(blockers))})
        else:
            moves.append(move)
    ignored = ignored_paths(vault, [p for move in moves for p in (move["source"], move["destination"])])
    for move in moves[:]:
        if move["source"] in ignored and move["destination"] not in ignored:
            moves.remove(move)
            held.append({**move, "blockers": ["would-expose-git-ignored-asset"]})
    review = moves + held
    publication = publication_states(vault, core_root, review)
    for move in review:
        move["publication"] = {"before": publication[move["source"]], "after": publication[move["destination"]]}
    pairs = {}
    for name in assets:
        path = Path(name)
        if under(name, "assets") and path.suffix.lower() in {".png", ".svg"}:
            pairs.setdefault((path.parent, normalize(path.stem)), []).append(name)
    proposed = {move["source"] for move in review}
    groups = [sorted(members) for members in pairs.values() if proposed.intersection(members)
              and len({Path(name).suffix.lower() for name in members}) == 2]
    plan = {"schemaVersion": SCHEMA_VERSION, "vault": str(vault),
            "policy": {"media": media, "excludedAssetDirs": list(EXCLUDED_ASSET_DIRS),
                       "coreRoot": str(core_root) if core_root else None, "consumerRoots": [str(p) for p in consumers]},
            "companionGroups": sorted(groups),
            "summary": dict(sorted(summary.items())), "moves": moves,
            "held": sorted(held, key=lambda m: m["source"])}
    plan["proposalSha256"] = proposal_checksum(plan)
    return plan


def review_lines(plan: dict):
    rows = {m["source"]: m for m in plan["moves"] + plan["held"]}
    def describe(name):
        move = rows.get(name)
        if move is None:
            return f"{name} (stays in place)"
        before, after = move["publication"]["before"], move["publication"]["after"]
        if before is None:
            label = "publication unchecked"
        elif before != after:
            label = "BECOMES ELIGIBLE for publication" if after else "BECOMES EXCLUDED from publication"
        else:
            label = "eligible for publication" if after else "excluded from publication"
        status = "held: " + ", ".join(move["blockers"]) if move.get("blockers") else "proposed"
        return f"{name} -> {move['destination']} ({status}, {label})"

    if plan["policy"]["coreRoot"] is None:
        yield "Core checkout unavailable. Core references and publication eligibility are unchecked."
    paired = set()
    for members in plan["companionGroups"]:
        yield "PNG/SVG companions"
        for name in members:
            paired.add(name)
            yield "  " + describe(name)
    for name in sorted(rows.keys() - paired):
        yield describe(name)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True, help="JSON move proposal outside the vault")
    parser.add_argument("--media", choices=("all", "images", "audio"), default="all")
    parser.add_argument("--core-root", type=Path, help="Publisher checkout (default: TAELGARVERSE_CORE or local taelgarverse-core)")
    parser.add_argument("--consumer-root", type=Path, action="append", default=[], help="Also search an external code directory or config file; repeatable")
    args = parser.parse_args()
    try:
        core = core_checkout(args.core_root, args.vault)
        outside_scan(args.output, args.vault, args.consumer_root + ([core] if core else []))
        result = scan(args.vault, media=args.media, consumer_roots=args.consumer_root, core_root=core)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded(result), encoding="utf8")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Scan failed: {error}\n")
    print(*review_lines(result), sep="\n")
    print(f"{len(result['moves'])} proposed moves; {len(result['held'])} held for review. {args.output}")


if __name__ == "__main__":
    main()
