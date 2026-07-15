"""Output renderers — the three surfaces of the product, one verified dataset.

  - render_table    : human review (Markdown table)
  - render_json     : machine-readable path a future integration consumes
  - render_checklist: copy-ready clarifying questions to send to the author
  - render_full     : health summary + table + checklist
"""

from __future__ import annotations

import json

from .schema import Report, SEVERITY_RANK

_TYPE_LABEL = {
    "vague_term": "Vague term",
    "untestable_statement": "Untestable",
    "contradiction": "Contradiction",
    "missing_edge_case": "Missing edge case",
    "undefined_term": "Undefined term",
}


def _truncate(text: str, n: int = 70) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1] + "…"


def render_summary(report: Report) -> str:
    s = report.summary
    bs = s.get("by_severity", {})
    return (
        "Health summary: {total} issue(s) across {sections} section(s) "
        "— {high} high, {medium} medium, {low} low.".format(
            total=s.get("total", 0),
            sections=s.get("section_count", report.section_count),
            high=bs.get("high", 0),
            medium=bs.get("medium", 0),
            low=bs.get("low", 0),
        )
    )


def render_table(report: Report) -> str:
    if not report.flags:
        return "No issues found. The document passed the audit."
    header = "| Severity | Type | Location | Quote | Suggested question |"
    divider = "|---|---|---|---|---|"
    rows = [header, divider]
    for f in report.flags:
        quote = _truncate(f.quote)
        if f.quote_secondary:
            quote += " ↔ " + _truncate(f.quote_secondary)
        rows.append(
            "| {sev} | {typ} | {loc} | {quote} | {q} |".format(
                sev=f.severity,
                typ=_TYPE_LABEL.get(f.issue_type, f.issue_type),
                loc=f.location,
                quote=quote,
                q=_truncate(f.suggested_question, 90),
            )
        )
    return "\n".join(rows)


def render_checklist(report: Report) -> str:
    if not report.flags:
        return "No clarifying questions needed."
    ordered = sorted(report.flags, key=lambda f: SEVERITY_RANK.get(f.severity, 1))
    lines = [
        "[ ] {}".format(f.suggested_question) for f in ordered if f.suggested_question
    ]
    return "\n".join(lines)


def render_json(report: Report) -> str:
    return json.dumps(report.to_dict(), indent=2)


def render_full(report: Report) -> str:
    parts = [
        render_summary(report),
        "",
        "## Flags",
        render_table(report),
        "",
        "## Clarifying questions (copy-ready)",
        render_checklist(report),
    ]
    return "\n".join(parts)
