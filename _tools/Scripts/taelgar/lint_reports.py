"""Locate replaceable Lint reports and read open tasks without interpreting examples."""
from __future__ import annotations

from dataclasses import dataclass, field
import re

from .blocks import lint_end, marker_lines, mask_comments, mask_examples

TITLE = "## Taelgar note lint"
APPLIED = "### Applied changes"
JUDGMENTS = "### Validated judgments"
EDITORIAL = "### Editorial assessment"
OPEN = "### Open findings"
DM = "### DM evidence"
_HEADING = re.compile(r"^[ \t]*#{1,6}(?:[ \t]+.*|[ \t]*\r?$)", re.M)
_CHECKBOX = re.compile(r"^[ \t]*(?:[-+*]|\d+[.)])[ \t]+\[[^\]\r\n]?\]", re.M)
_TASK = re.compile(r"^( {0,3})- \[ \][ \t]+\*\*(?:Error|Warning|Suggestion) [—–-] "
                   r"([a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+):\*\*[ \t]+\S", re.M)


@dataclass
class Report:
    start: int
    end: int
    boundary_error: str = ""
    format_error: str = ""
    has_checked: bool = False
    rules: list[str] = field(default_factory=list)
    sections: dict[str, str] = field(default_factory=dict)
    offsets: dict[str, int] = field(default_factory=dict)

    def remove(self, source):
        if self.boundary_error:
            raise ValueError(self.boundary_error)
        return source[:self.start] + source[self.end:]


def read_report(source, *, masked=None):
    """Return None for no report. Keep unsafe boundaries separate from legacy layouts.

    Offsets refer to the supplied string. A caller that already split the YAML header
    supplies its masked body so a leading horizontal rule cannot hide a report.
    """
    if "%%^lint" not in source.lower():
        return None
    if masked is None:
        masked = mask_examples(source)
    masked = mask_comments(masked)
    markers = list(marker_lines(source, masked))
    starts = [i for i, m in enumerate(markers) if m[1].strip().lower() == "lint"]
    if not starts:
        return None
    index = starts[0]
    first = markers[index]
    report = Report(source.rfind("\n", 0, first.start()) + 1, len(source))
    if len(starts) != 1:
        report.boundary_error = "Multiple Lint blocks"
        return report
    depth = 0
    for marker in markers[:index]:
        depth += -1 if marker[1].strip().lower() == "end" else 1
        if depth < 0:
            break
    if depth:
        report.boundary_error = "Lint block overlaps an unbalanced structured comment"
        return report
    try:
        last, nested = lint_end(markers[index + 1:])
    except ValueError as exc:
        report.boundary_error = str(exc)
        return report
    if source[last.end():].strip():
        report.boundary_error = "Content follows the Lint block"
        return report
    report.end = last.end()
    # A copied block inside an old report does not contribute headings or tasks.
    for start, end in nested:
        masked = masked[:start] + re.sub(r"[^\r\n]", " ", masked[start:end]) + masked[end:]
    report.format_error = _read_sections(report, source, masked, first.end(), last.start())
    return report


def _read_sections(report, source, masked, start, end):
    headings = list(_HEADING.finditer(masked, start, end))
    names = [m[0].strip() for m in headings]
    if names.count(OPEN) != 1:
        return "Missing or repeated Open findings heading"
    for i, heading in enumerate(headings):
        limit = headings[i + 1].start() if i + 1 < len(headings) else end
        report.offsets[names[i]] = heading.start()
        report.sections[names[i]] = masked[heading.end():limit].strip()
    expected = [TITLE, APPLIED, JUDGMENTS]
    if EDITORIAL in names:
        expected.append(EDITORIAL)
    expected.append(OPEN)
    if DM in names:
        expected.append(DM)
    problem = ""
    if names != expected or masked[start:headings[0].start()].strip() or report.sections.get(TITLE):
        problem = "Expected one Taelgar note lint title and the required sections in order"
    elif any(not report.sections[name] for name in names[1:] if name != OPEN):
        problem = "Empty Lint report section"
    elif DM in names and any(not re.fullmatch(r"- \[\[_DM_/[^\]]+\]\]", line.strip())
                             for line in report.sections[DM].splitlines() if line.strip()):
        problem = "DM evidence must contain only one source link per list item"

    position = names.index(OPEN)
    lower = headings[position].end()
    upper = headings[position + 1].start() if position + 1 < len(headings) else end
    indent = None
    for checkbox in _CHECKBOX.finditer(masked, start, end):
        if not lower <= checkbox.start() < upper:
            problem = "Tasks belong only in Open findings"
            continue
        if checkbox[0].lower().endswith("[x]"):
            report.has_checked = True
            continue
        task = _TASK.match(source, checkbox.start(), upper)
        if not task:
            problem = "Each finding must be an unchecked task with severity, stable rule ID and evidence"
            continue
        if indent is None:
            indent = task[1]
        if indent != task[1]:
            problem = "Nested Lint tasks are ambiguous"
            continue
        report.rules.append(task[2])
    return problem or ("" if report.rules else "Missing unchecked task in Open findings")
