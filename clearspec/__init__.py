"""ClearSpec — a PRD ambiguity auditor.

Detects gaps in requirements documents (vague terms, untestable statements,
contradictions, missing edge cases, undefined terms), verifies every flagged
quote actually exists in the source, and renders a review-ready report.

The core engine depends only on the Python standard library.
"""

from .schema import Section, Flag, Report, ISSUE_TYPES, SEVERITIES
from .pipeline import analyze

__version__ = "1.0.0"
__all__ = ["analyze", "Section", "Flag", "Report", "ISSUE_TYPES", "SEVERITIES"]
