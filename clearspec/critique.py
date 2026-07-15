"""Semantic self-critique — a narrow adversarial-verify pass for precision.

The deterministic guardrail (verify.py) proves a quote *exists*; it cannot judge
whether the flagged gap is *semantically* real. Real models occasionally flag an
action whose failure/timeout/retry behavior is actually already defined nearby
(over-reasoning about "what happens after retries are exhausted").

This stage runs ONLY on `missing_edge_case` flags — typically zero or one per
document, so the extra cost is minimal — and asks a skeptical second pass whether
the section already defines the behavior. If so, the flag is dropped as a false
alarm. It fails OPEN: any error or unparseable reply keeps the flag, so this can
only improve precision, never reduce recall.
"""

from __future__ import annotations

import re
from typing import List

from .llm import BaseLLM, DOC_BEGIN, DOC_END, CRITIQUE_MARK, LLMError
from .schema import Flag, Section

_SYSTEM = (
    "You verify whether a flagged 'missing edge case' is genuinely missing. Be "
    "skeptical of the flag. If the section already states what happens on failure, "
    "error, timeout, retry, limit, or empty input for the action, the flag is a "
    "FALSE ALARM. A bounded retry or timeout policy that gives a limit (a count or "
    "duration) AND a terminal outcome counts as fully defined. Only answer that the "
    "gap is real when the off-happy-path behavior is genuinely absent. Reply with "
    "JSON only."
)


def _norm(s: str) -> str:
    return " ".join((s or "").split()).lower()


def _section_text_for(flag: Flag, sections: List[Section]) -> str:
    """Best-effort: the section that contains the flagged quote."""
    nq = _norm(flag.quote)
    for s in sections:
        if nq and nq in _norm(s.text):
            return s.text
    loc = flag.location.split(" / ")[0].strip()
    for s in sections:
        if _norm(s.heading) == _norm(loc):
            return s.text
    return "\n".join(s.text for s in sections)


def _build_prompt(flag: Flag, section_text: str) -> str:
    return (
        "{mark}\n"
        "A reviewer flagged this action as missing its failure/limit/error behavior:\n"
        "Flagged text: \"{quote}\"\n\n"
        "Here is the full section it appears in:\n"
        "{begin}\n{section}\n{end}\n\n"
        "Does this section already define the failure, error, timeout, retry, limit, "
        "or empty-state behavior for that action? A bounded retry or timeout with a "
        "stated limit and a terminal fallback counts as defined.\n"
        "Return only: {{\"resolved\": true}} if the behavior IS already defined (a "
        "false alarm), or {{\"resolved\": false}} if it is genuinely missing."
    ).format(
        mark=CRITIQUE_MARK, quote=flag.quote, begin=DOC_BEGIN,
        section=section_text, end=DOC_END,
    )


def _parse_resolved(raw: str) -> bool:
    """True == the behavior is already defined (drop the flag). Defaults False."""
    if not raw:
        return False
    match = re.search(r'"?resolved"?\s*[:=]\s*(true|false)', raw, re.IGNORECASE)
    if match:
        return match.group(1).lower() == "true"
    return False


def critique_edge_cases(flags: List[Flag], sections: List[Section],
                        llm: BaseLLM) -> List[Flag]:
    kept: List[Flag] = []
    for f in flags:
        if f.issue_type != "missing_edge_case":
            kept.append(f)
            continue
        section_text = _section_text_for(f, sections)
        try:
            raw = llm.complete(_SYSTEM, _build_prompt(f, section_text))
            resolved = _parse_resolved(raw)
        except LLMError:
            resolved = False  # fail open: keep the flag, protect recall
        if not resolved:
            kept.append(f)
    return kept
