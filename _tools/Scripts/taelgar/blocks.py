"""Read Obsidian structured comments, ignoring examples but preserving source offsets."""
import re

from .frontmatter import HEADER


def mask_examples(text, *, mask_header=True):
    """Keep example markers in Markdown code, frontmatter and HTML comments inert."""
    def blank(match):
        return re.sub(r"[^\r\n]", " ", match[0])

    if mask_header:
        text = HEADER.sub(blank, text, count=1)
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
    return re.sub(r"<!--.*?(?:-->|$)", blank, "".join(lines), flags=re.S)


_STRUCTURED_MARKER = re.compile(r"%%\^([^%\r\n]+)%%")
_REPORT_MARKER = re.compile(r"^[ \t]*" + _STRUCTURED_MARKER.pattern + r"[ \t]*\r?$", re.M)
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
        if name == "lint":
            # The lint report may contain complete replacement blocks for a human to copy.
            depth = 1
            for nested in _REPORT_MARKER.finditer(masked, marker.end()):
                depth += -1 if nested[1].strip().lower() == "end" else 1
                if not depth:
                    end = nested.end()
                    break
            else:
                raise ValueError("Unclosed lint report")
            continue
        closing = _STRUCTURED_MARKER.search(masked, marker.end())
        if not closing or closing[1].strip().lower() != "end":
            raise ValueError("Invalid structured comment")
        end = closing.end()
        yield name, text[marker.end():closing.start()]
