"""Read Obsidian structured comments, ignoring examples but preserving source offsets."""
import re

from .frontmatter import HEADER


def mask_examples(text, *, mask_header=True, mask_html=True):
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
        lines.append(re.sub(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)", blank, line))
    text = "".join(lines)
    return re.sub(r"<!--.*?(?:-->|$)", blank, text, flags=re.S) if mask_html else text


_STRUCTURED_MARKER = re.compile(r"%%\^([^%\r\n]+)%%")
_COMMENT_MARKER = re.compile(_STRUCTURED_MARKER.pattern + "|%%")
_LINE_END = re.compile(r"[ \t]*\r?$", re.M)


def mask_comments(masked):
    """Blank ordinary Obsidian comments while keeping structured delimiters intact."""
    result = []
    offset = 0
    inside = False
    for marker in _COMMENT_MARKER.finditer(masked):
        if marker[1]:
            continue
        if inside:
            result.append(re.sub(r"[^\r\n]", " ", masked[offset:marker.end()]))
            offset = marker.end()
        else:
            result.append(masked[offset:marker.start()])
            offset = marker.start()
        inside = not inside
    tail = masked[offset:]
    result.append(re.sub(r"[^\r\n]", " ", tail) if inside else tail)
    return "".join(result)


def marker_lines(text, masked, start=0):
    """Yield standalone structured tokens from a masked document."""
    for marker in _STRUCTURED_MARKER.finditer(masked, start):
        before = text[text.rfind("\n", 0, marker.start()) + 1:marker.start()]
        if re.fullmatch(r" {0,3}", before) and _LINE_END.match(text, marker.end()):
            yield marker


def lint_end(markers):
    """Pair a report with its End, recording any nested copy-ready examples."""
    depth = 0
    nested = []
    for marker in markers:
        if marker[1].strip().lower() == "end":
            if not depth:
                return marker, nested
            depth -= 1
            if not depth:
                nested.append((start, marker.end()))
        else:
            if not depth:
                start = marker.start()
            depth += 1
    raise ValueError("Unclosed lint report")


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
            closing, _ = lint_end(marker_lines(text, mask_comments(masked), marker.end()))
            end = closing.end()
            continue
        closing = _STRUCTURED_MARKER.search(masked, marker.end())
        if not closing or closing[1].strip().lower() != "end":
            raise ValueError("Invalid structured comment")
        end = closing.end()
        yield name, text[marker.end():closing.start()]
