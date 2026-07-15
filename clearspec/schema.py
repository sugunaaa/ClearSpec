"""Core data models shared across every pipeline stage.

Uses standard-library dataclasses only so the engine has zero dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional

# The gap taxonomy. Detection, verification, and reporting all agree on these ids.
ISSUE_TYPES = [
    "vague_term",
    "untestable_statement",
    "contradiction",
    "missing_edge_case",
    "undefined_term",
]

SEVERITIES = ["high", "medium", "low"]

# Lower rank sorts first (high severity shown at the top of the report).
SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}


@dataclass
class Section:
    """A labeled slice of the source document."""

    id: str
    heading: str
    text: str
    start: int = 0

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class Flag:
    """A single detected issue.

    `quote` is the exact span from the source that anchors the flag. For a
    contradiction, `quote_secondary` holds the conflicting second span. Both
    must survive deterministic verification (see verify.py).
    """

    issue_type: str
    location: str
    quote: str
    rationale: str
    suggested_question: str
    severity: str = "medium"
    quote_secondary: Optional[str] = None
    verified: bool = False

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class Report:
    """The full audit result for one document."""

    doctype: str
    section_count: int
    flags: List[Flag] = field(default_factory=list)
    summary: Dict = field(default_factory=dict)
    rubric_version: str = ""
    provider: str = ""

    def to_dict(self) -> Dict:
        return {
            "doctype": self.doctype,
            "section_count": self.section_count,
            "rubric_version": self.rubric_version,
            "provider": self.provider,
            "summary": self.summary,
            "flags": [f.to_dict() for f in self.flags],
        }
