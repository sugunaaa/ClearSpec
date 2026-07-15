"""Severity ranking and summary building.

Flags are ordered high -> medium -> low so the report leads with what matters.
The summary surfaces the top few and the counts, which is what lets a stressed,
time-poor user (the target persona) get value in the first thirty seconds
instead of facing a wall of issues.
"""

from __future__ import annotations

from typing import Dict, List

from .schema import Flag, SEVERITY_RANK


def rank(flags: List[Flag]) -> List[Flag]:
    return sorted(flags, key=lambda f: SEVERITY_RANK.get(f.severity, 1))


def build_summary(flags: List[Flag], section_count: int, top_n: int = 5) -> Dict:
    ordered = rank(flags)
    by_severity = {"high": 0, "medium": 0, "low": 0}
    for f in ordered:
        by_severity[f.severity] = by_severity.get(f.severity, 0) + 1
    top = [
        {"issue_type": f.issue_type, "location": f.location, "severity": f.severity}
        for f in ordered[:top_n]
    ]
    return {
        "total": len(ordered),
        "by_severity": by_severity,
        "top": top,
        "section_count": section_count,
    }
