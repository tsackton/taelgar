#!/usr/bin/env python3
"""Retrieve Taelgar evidence on demand. Run from the vault root."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys
import unicodedata

import yaml

sys.dont_write_bytecode = True
ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / "_tools/Scripts"), str(ROOT / ".agents/skills/process-transcript/scripts")]
import polished_source
from session_artifacts import read_manifest
from taelgar.blocks import mask_examples
from taelgar.campaigns import load_campaigns
from taelgar.frontmatter import HEADER, split_frontmatter
from taelgar.links import PathIndex
from taelgar.notes import normalize_tag_list, note_names
from taelgar.sessions import bundle_parts, numbered_bundles, session_manifest

SOURCES = ("dm", "discussion", "play", "vault")
PRIVATE = {"_DM_", "_dm_notes"}
REFERENCE = {"Background", "Cosmology", "Creatures", "Events", "Gazetteer", "Gods and Religions",
             "Groups", "History", "People", "Primary Sources", "Things"}
LINK = re.compile(r"\[\[([^\]|#\n]+)(?:#[^\]|\n]*)?(?:\|([^\]\n]+))?\]\]")
CHAT = re.compile(r"^\[\d{4}-\d\d-\d\d [^\]]+\] [^:\n]+:")
MARKER = re.compile(r"%%\^([^%\n]+)%%|%%")
LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def fold(value):
    return re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", value.casefold()))


@dataclass
class Note:
    path: str
    text: str
    start: int
    names: list
    kind: str
    subtype: str
    visibility: str
    info: dict


def owner(path, campaigns):
    matches = [(len(base), key) for key, data in campaigns.items()
               for base in [data.get("campaignDirectory"), *(data.get("dmNotesPaths") or [])]
               if base and (path == base or path.startswith(base + "/"))]
    return max(matches)[1] if matches else None


def inventory(root, campaigns, args, skipped):
    player = args.audience == "player"
    roots = REFERENCE | {"Campaigns"}
    if not player:
        roots = roots | PRIVATE | {"Worldbuilding"}
    for top in sorted(roots):
        for file in sorted((root / top).rglob("*.md")):
            rel = file.relative_to(root)
            path = rel.as_posix()
            if (any(p.startswith(".") or p in {"_generated", "_Index", "assets", "_assets", "Agentic Review"}
                    for p in rel.parts) or file.resolve() != file):
                continue
            discussion = top == "Worldbuilding" or "Chats" in rel.parts or "Raw Emails" in rel.parts
            if player and (discussion or any(p.startswith("_") for p in rel.parts)):
                continue
            if player and top == "Campaigns" and not args.campaign:
                continue
            try:
                raw = file.read_text(encoding="utf-8-sig")
                if top in PRIVATE and not HEADER.match(raw):
                    data, body = {}, raw
                else:
                    data, body = split_frontmatter(raw, loader=LOADER)
                tags = normalize_tag_list(data.get("tags"))
            except (OSError, ValueError, yaml.YAMLError):
                skipped["unreadable note or header"] += 1
                continue
            if player and ("##secret" in raw.casefold() or data.get("noPublish") or data.get("audience")
                           or set(tags) & {"status/stub", "meta", "search/exclude"}
                           or any((root / d / ".nopublish").exists() for d in rel.parents)):
                continue
            campaign = data.get("campaign") or owner(path, campaigns)
            if args.campaign and campaign and campaign != args.campaign:
                continue
            info = {}
            if campaign:
                info["campaign"] = campaign
            if data.get("realWorldDate"):
                info["date"] = str(data["realWorldDate"])
            if top in PRIVATE:
                kind, sub, visibility = "dm", top, "local DM" if top == "_DM_" else "shared DM"
            elif discussion:
                kind, sub, visibility = "discussion", "worldbuilding", "nonpublic"
                if "Chats" in rel.parts:
                    sub = "chat"
                elif "Emails" in rel.parts or "Raw Emails" in rel.parts:
                    sub = "email"
            elif "session-note" in tags or (top == "Campaigns" and "sessionNumber" in data
                                            and not {"source", "story"}.intersection(tags)):
                kind, sub, visibility = "play", "recap", "campaign"
                if data.get("sessionNumber") is not None:
                    info["session"] = str(data["sessionNumber"])
            else:
                kind, visibility = "vault", "reference" if top != "Campaigns" else "campaign"
                sub = "primary source" if top == "Primary Sources" or "source" in tags else "note"
                if "story" in tags:
                    sub = "authored story"
            if player and (top == "Campaigns" or kind == "play" or campaign):
                if not args.campaign or campaign != args.campaign:
                    continue
            if player and (not HEADER.match(raw) or not tags):
                continue
            if data.get("noPublish") or "status/stub" in tags:
                visibility = "unpublished"
            first = raw[:len(raw)-len(body)].count("\n") + 1
            yield Note(path, body, first, [file.stem, *note_names(data)], kind, sub, visibility, info)


def sections(note, args):
    """Split before matching, retaining original offsets. Never carry context across a marker."""
    body = note.text
    player = args.audience == "player"
    if player or "`" in body or "<!--" in body:
        body = mask_examples(body, mask_header=False)
        if player and body.count("%%") != note.text.count("%%"):
            return []
    stack = []
    comment = None
    start = 0
    line = note.start
    parts = []
    heading = ""
    for marker in [*MARKER.finditer(body), None]:
        end = marker.start() if marker else len(body)
        # In a chat the author can quote literal comment delimiters as inline code.
        # Use the masked view to locate real delimiters, retain the original DM excerpt.
        chunk = (body if player else note.text)[start:end]
        kind, sub, vis = note.kind, note.subtype, note.visibility
        hidden = False
        for token in stack:
            if token.startswith("campaign:") and token.partition(":")[2].strip() == "none":
                kind, sub = "dm", "Campaign:none"
                vis = "local DM" if note.subtype == "_DM_" else "shared DM"
            elif token.startswith("campaign:"):
                code = token.partition(":")[2].strip()
                if (player or args.campaign) and args.campaign != code:
                    hidden = True
                vis += " " + token
            elif token.startswith("date:"):
                hidden |= player
                vis += " " + token
            else:
                hidden = True
        if comment:
            hidden |= player
            if comment == "secret":
                kind, sub, vis = "dm", "SECRET", "local DM"
            elif kind not in ("discussion", "dm"):
                kind, sub, vis = "discussion", "comment", "nonpublic"
        if player and kind in ("discussion", "dm"):
            hidden = True
        if not hidden and chunk.strip():
            parts.append((line, chunk, kind, sub, vis, heading))
            if not stack and not comment:
                for h in re.finditer(r"^#{1,6}[ \t]+(.+)", chunk, re.M):
                    heading = h[1].strip()
        if not marker:
            break
        line += chunk.count("\n")
        start = marker.end()
        token = (marker[1] or "").strip().casefold()
        if token and not comment:
            if token == "end":
                if not stack:
                    if player:
                        return []
                else:
                    stack.pop()
            else:
                stack.append(token)
        elif not token:
            if comment:
                comment = None
            elif body.startswith("SECRET", start):
                comment = "secret"
                start += len("SECRET")
            else:
                comment = "comment"
    if player and (stack or comment):
        return []
    return parts


def identities(notes, args):
    """A display label is a lead to a target, never an alias assigned to every note."""
    subject = fold(args.subject.strip())
    paths = PathIndex(notes)
    candidates = {}
    for path, note in notes.items():
        if subject in map(fold, note.names):
            candidates[path] = "name or filename"
        if "[[" not in note.text or "|" not in note.text or subject not in fold(note.text):
            continue
        for _, chunk, *_ in sections(note, args):
            for link in LINK.finditer(chunk):
                if link[2] and fold(link[2]) == subject:
                    for target in paths.notes(link[1].strip(), path):
                        candidates.setdefault(target, "display text")
    if args.note:
        if args.note not in notes:
            raise ValueError("Anchor is unavailable in this audience or campaign")
        candidates.setdefault(args.note, "anchor")
    anchor = args.note or (next(iter(candidates)) if len(candidates) == 1 else None)
    terms = [args.subject, *args.also]
    if anchor:
        terms.extend(notes[anchor].names)
    return candidates, anchor, sorted({fold(term.strip()) for term in terms} - {""})


def in_scope(path, args):
    return not args.folder or any(path == d or path.startswith(d.rstrip("/") + "/") for d in args.folder)


def transcript_sections(root, campaigns, args, pattern, skipped, counts):
    if args.audience == "player" or "play" not in args.source or args.only == "recap":
        return
    for cid, fields in campaigns.items():
        folder = fields.get("sessionBundleDirectory")
        if not folder or (args.campaign and cid != args.campaign):
            continue
        if not (root / folder).is_dir():
            skipped["missing bundle directory"] += 1
            continue
        for bundle in numbered_bundles(root / folder):
            directory = bundle.relative_to(root).as_posix()
            if not in_scope(directory, args) and not any(f.startswith(directory + "/") for f in args.folder):
                continue
            try:
                manifest = session_manifest(bundle, required=False)
                if not manifest:
                    skipped["no manifest"] += 1
                    continue
                record = read_manifest(manifest, root)
                data = record["data"]
                if data.get("sourceType") != "transcript":
                    skipped["non-transcript bundle"] += 1
                    continue
                if str(data.get("sessionNumber")) != bundle_parts(bundle)[1]:
                    skipped["inconsistent session number"] += 1
                    continue
                artifact = data["transcriptProcessing"]["artifacts"]["polishedMarkdown"]
                file = polished_source.safe(bundle, artifact["path"])
                path = file.relative_to(root).as_posix()
                if not in_scope(path, args):
                    continue
                # Reject non-hits cheaply. Only release turns verified by the shared reader.
                if not pattern.search(fold(file.read_text(encoding="utf-8"))):
                    counts["transcript"] += 1
                    continue
                checked = polished_source.load_transcript(record, allow_unknown_dates=True)
                counts["transcript"] += 1
            except (KeyError, ValueError, OSError, TypeError, AttributeError):
                skipped["missing or invalid registered transcript"] += 1
                continue
            info = {"campaign": cid, "session": bundle_parts(bundle)[1]}
            if data.get("realWorldDate"):
                info["date"] = str(data["realWorldDate"])
            units = []
            for group in checked["groups"]:
                first = checked["lines"][group["startUid"]]
                raw = "".join(turn["raw"] for turn in group["turns"])
                text = "".join(turn["body"] for turn in group["turns"]).rstrip()
                units.append(Unit(first, first + raw.rstrip().count("\n"), text,
                                  group["startUid"], group["endUid"]))
            yield path, info, units


@dataclass
class Unit:
    start: int
    end: int
    text: str
    first: str = ""
    last: str = ""


def note_units(chunk, line, heading):
    units = []
    for n, text in enumerate(chunk.split("\n"), line):
        if not text.strip():
            continue
        if re.match(r"^#{1,6}\s+", text):
            if units:
                yield heading, units
            heading, units = text.strip("# "), []
        elif CHAT.match(text):
            units.append(Unit(n, n, text))
        elif units and CHAT.match(units[-1].text):
            prev = units[-1]
            prev.text += "\n" * (n - prev.end) + text
            prev.end = n
        else:
            units.append(Unit(n, n, text))
    if units:
        yield heading, units


def passages(path, kind, sub, vis, info, heading, units, pattern, focus, args):
    if kind not in args.source or (args.only and sub != args.only):
        return
    # One exchange or paragraph per hit. Union overlapping hits when still short.
    hits = []
    for i, unit in enumerate(units):
        normalized = fold(unit.text)
        if not pattern.search(normalized):
            continue
        radius = args.context
        if radius is None:
            radius = 2 if unit.first else 3 if CHAT.match(unit.text) else 0
        left, right = max(0, i-radius), min(len(units), i+radius+1)
        if hits and left < hits[-1][1] and right - hits[-1][0] <= 2*radius+4:
            hits[-1][1] = right
            hits[-1][2].append(i)
        else:
            hits.append([left, right, [i]])
    if not hits and heading and pattern.search(fold(heading)):
        # A section may use pronouns throughout. Show its opening as a lead.
        hits.append([0, min(len(units), (args.context or 0) + 1), [0]])
    for left, right, indices in hits:
        first, last = units[left], units[right-1]
        text = "\n".join(u.text for u in units[left:right])
        direct = fold(" ".join(units[i].text for i in indices))
        nearby = fold(text)
        score = sum(6 if word in direct else 3 if word in nearby else 0 for word in focus)
        score += 2 * min(3, len(set(pattern.findall(direct))))
        score += 3 * int(fold(args.subject.strip()) in direct)
        score += int(bool(pattern.search(fold(heading)))) + int(bool(pattern.search(fold(Path(path).stem))))
        score += int(bool(LINK.search(text))) + int(sub == "chat")
        if path == args.note or fold(Path(path).stem) == fold(args.subject):
            score += 2
        citation = {"path": path, "lines": [first.start, last.end], **info}
        if heading:
            citation["heading"] = heading
        if first.first:
            citation["uids"] = [first.first, last.last]
        yield score, len(indices), {"source": kind, "type": sub, "visibility": vis,
                                    "cite": citation, "text": text}


def select(matches, args):
    """Preserve changed wording, dates, provenance and distinct session accounts."""
    grouped = {}
    total = Counter()
    for score, count, row in matches:
        kind = row["source"]
        total[kind] += count
        cite = row["cite"]
        identity = () if kind == "dm" else (row["type"], str(cite.get("campaign")), cite.get("session"))
        key = (kind, row["visibility"], identity, " ".join(row["text"].split()))
        if key in grouped:
            best, n, old = grouped[key]
            old.setdefault("copies", []).append({"type": row["type"], **cite})
            grouped[key] = max(best, score), n + count, old
        else:
            grouped[key] = score, count, row
    lanes = defaultdict(list)
    for score, count, row in sorted(grouped.values(), key=lambda g: -g[0]):
        lane = row["type"] if row["source"] == "play" else row["source"]
        lanes[lane].append((count, row))
    selected = {s: [] for s in SOURCES if s in args.source}
    omitted = total.copy()
    size = 0
    # Round robin across sources, including both representations of play.
    for i in range(max(map(len, lanes.values()), default=0)):
        for lane in ("dm", "discussion", "recap", "vault", "transcript"):
            if i >= len(lanes[lane]):
                continue
            count, row = lanes[lane][i]
            kind = row["source"]
            cost = len(json.dumps(row, ensure_ascii=False))
            if len(selected[kind]) >= args.limit or size + cost > args.budget:
                continue
            size += cost
            selected[kind].append(row)
            omitted[kind] -= count
    return {kind: {"matchedUnits": total[kind], "omittedUnits": omitted[kind], "passages": rows}
            for kind, rows in selected.items()}, size


def search(root, args):
    campaigns = load_campaigns(root)
    if args.campaign and args.campaign not in campaigns:
        raise ValueError("Unknown campaign ID")
    skipped, counts = Counter(), Counter()
    notes = {note.path: note for note in inventory(root, campaigns, args, skipped)}
    candidates, anchor, terms = identities(notes, args)
    pattern = re.compile("|".join(map(re.escape, sorted(terms, key=len, reverse=True))))
    focus = set(map(fold, args.focus))
    matches = []
    for path, note in notes.items():
        if not in_scope(path, args):
            continue
        counts[note.subtype] += 1
        if not pattern.search(fold(note.text)):
            continue
        for line, chunk, kind, sub, vis, heading in sections(note, args):
            if not pattern.search(fold(chunk)):
                continue
            for heading, units in note_units(chunk, line, heading):
                matches.extend(passages(path, kind, sub, vis, note.info, heading, units, pattern, focus, args))
    for path, info, units in transcript_sections(root, campaigns, args, pattern, skipped, counts):
        matches.extend(passages(path, "play", "transcript", "private transcript", info, "",
                                units, pattern, focus, args))
    results, size = select(matches, args)
    return {"scope": {"audience": args.audience, "campaign": args.campaign, "folders": args.folder,
                      "sources": args.source, "limit": args.limit, "budget": args.budget,
                      "terms": terms, "focus": sorted(focus), "playType": args.only,
                      "inventory": dict(counts), "skipped": dict(skipped)},
            "identities": candidates, "anchor": anchor, "passageChars": size, "results": results}


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("subject", help="Entity name, label, or topic phrase")
    parser.add_argument("--note", help="Vault-relative note path to anchor an identity")
    parser.add_argument("--also", action="append", default=[], help="Additional search phrase (OR)")
    parser.add_argument("--focus", action="append", default=[], help="Promote passages containing this term")
    parser.add_argument("--source", action="append", choices=SOURCES)
    parser.add_argument("--only", choices=["recap", "transcript"], help="Restrict to this play source")
    parser.add_argument("--campaign", help="Registered ID. Keep general material and this campaign")
    parser.add_argument("--folder", action="append", default=[], help="Vault-relative folder or file")
    parser.add_argument("--audience", required=True, choices=["dm", "player"])
    parser.add_argument("--context", type=int, help="Neighboring nonblank lines or complete turns per side")
    parser.add_argument("--limit", type=int, default=4, help="Maximum passages per category")
    parser.add_argument("--budget", type=int, default=16000, help="Total serialized passage characters")
    args = parser.parse_args(argv)
    if not args.subject.strip() or args.limit < 1 or args.budget < 1 or (args.context or 0) < 0:
        parser.error("Provide a subject, positive limits and a nonnegative context")
    if args.only and args.source and args.source != ["play"]:
        parser.error("--only selects play")
    args.source = ["play"] if args.only else args.source or list(SOURCES)
    if args.audience == "player":
        if args.only == "transcript":
            parser.error("Transcripts are private")
        args.source = [s for s in args.source if s in ("vault", "play")]
    return args


if __name__ == "__main__":
    try:
        print(json.dumps(search(ROOT, arguments()), ensure_ascii=False, indent=2))
    except (ValueError, OSError) as error:
        sys.exit(str(error))

