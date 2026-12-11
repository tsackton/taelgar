"""Read Obsidian structured comments, ignoring examples but preserving source offsets."""
import re

from .frontmatter import HEADER


def mask_examples(text, *, mask_header=True):
    """Keep example markers in Markdown code, frontmatter and HTML comments inert."""
    def blank(match):
        return re.sub(r"[^\r\n]", " ", match[0])

    if mask_header:
        text = HEADER.sub(blank, text, count=1)
    text = re.sub(r"<!--.*?(?:-->|$)", blank, text, flags=re.S)
    fence = None
    lines = []
    for line in text.splitlines(keepends=True):
        content = re.sub(r"^(?: {0,3}>[ \t]?)* {0,3}", "", line)
        candidate = re.match(r"`{3,}|~{3,}", content)
        if fence:
            if candidate and candidate[0].startswith(fence) and not content[candidate.end():].strip():
                fence = None
            lines.append(re.sub(r"[^\r\n]", " ", line))
            continue
        if candidate:
            fence = candidate[0]
            lines.append(re.sub(r"[^\r\n]", " ", line))
            continue
        lines.append(re.sub(r"(`+)[^`\n]*?\1", blank, line))
    return "".join(lines)


_STRUCTURED_MARKER = re.compile(r"%%\^([^%\r\n]+)%%")
_COMMENT_MARKER = re.compile(_STRUCTURED_MARKER.pattern + "|%%")


def structured_blocks(text):
    """Yield normalized marker names and verbatim payloads. Reject unpaired markers."""
    masked = mask_examples(text)
    end = 0
    while marker := _COMMENT_MARKER.search(masked, end):
        name = (marker[1] or "").strip().lower()
        if not name:
            end = masked.find("%%", marker.end())
            if end < 0:
                break
            end += 2
            continue
        closing = _STRUCTURED_MARKER.search(masked, marker.end())
        if not closing or closing[1].strip().lower() != "end":
            raise ValueError("Invalid structured comment")
        end = closing.end()
        yield name, text[marker.end():closing.start()]
