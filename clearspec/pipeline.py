"""Orchestration: the single analyze() entry point.

Wires the stages together in the order that makes the tool trustworthy:

    ingest -> detect -> verify -> rank -> summarise

Detection and verification are deliberately separate stages so a fabricated
quote can never survive. Everything downstream operates only on verified flags.
"""

from __future__ import annotations

import os
from typing import Dict, Optional

from .config_loader import load_doctypes, load_rubric, rubric_version
from .critique import critique_edge_cases
from .detect import detect
from .ingest import ingest
from .llm import BaseLLM, LLMError, get_llm
from .schema import Report
from .severity import build_summary, rank
from .verify import verify_flags


def _critique_enabled(override: Optional[bool]) -> bool:
    if override is not None:
        return override
    return os.environ.get("CLEARSPEC_CRITIQUE", "1").lower() not in ("0", "false", "no")


def analyze(text: str,
            doctype: str = "feature_prd",
            glossary: Optional[str] = None,
            provider: Optional[str] = None,
            llm: Optional[BaseLLM] = None,
            rubric: Optional[Dict] = None,
            doctypes: Optional[Dict] = None,
            critique: Optional[bool] = None) -> Report:
    """Audit a requirements document and return a verified, ranked Report.

    Args:
        text:     the raw document (markdown-style headings recommended).
        doctype:  one of the keys in config/doctypes.json.
        glossary: optional comma-separated domain terms to suppress false flags.
        provider: 'mock' | 'gemini' | 'ollama' (defaults via env, then 'mock').
        llm:      an explicit LLM client (overrides `provider`; used in tests).
    """
    rubric = rubric or load_rubric()
    doctypes = doctypes or load_doctypes()
    doctype_def = doctypes.get(doctype)
    if doctype_def is None:
        raise ValueError(
            "Unknown doctype '{}'. Known: {}".format(doctype, ", ".join(doctypes))
        )

    client = llm or get_llm(provider)

    sections = ingest(text)
    candidates = detect(sections, rubric, doctype_def, glossary, client)
    verified = verify_flags(candidates, text)
    if _critique_enabled(critique):
        verified = critique_edge_cases(verified, sections, client)
    ordered = rank(verified)
    summary = build_summary(ordered, section_count=len(sections))

    return Report(
        doctype=doctype,
        section_count=len(sections),
        flags=ordered,
        summary=summary,
        rubric_version=rubric_version(),
        provider=client.name,
    )


__all__ = ["analyze", "LLMError"]
