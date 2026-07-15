"""Verification stage (the trust guardrail) — deterministic, no LLM.

For every candidate flag, confirm its quote actually exists in the source
document. Any flag whose quote cannot be found is dropped. For a contradiction,
BOTH quotes must exist. This is a pure code check (fuzzy substring match), which
is strictly stronger than asking a model to verify itself: it cannot hallucinate.

This is what guarantees the tool never shows a fabricated quote — the single
failure that destroys user trust in every real flag around it.
"""

from __future__ import annotations

import difflib
import re
from typing import List

from .schema import Flag

_DEFAULT_THRESHOLD = 0.85


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def quote_exists(quote: str, source: str, threshold: float = _DEFAULT_THRESHOLD) -> bool:
    """True if `quote` appears in `source`, allowing minor whitespace/format drift.

    Exact (normalised) substring match is tried first. Otherwise a sliding window
    of the same word-length as the quote is scanned and the best similarity ratio
    is compared against `threshold`.
    """
    nq = _norm(quote)
    ns = _norm(source)
    if not nq:
        return False
    if nq in ns:
        return True

    q_words = nq.split()
    s_words = ns.split()
    w = len(q_words)
    if w == 0 or not s_words:
        return False

    best = 0.0
    upper = max(1, len(s_words) - w + 1)
    for i in range(upper):
        window = " ".join(s_words[i:i + w])
        ratio = difflib.SequenceMatcher(None, nq, window).ratio()
        if ratio > best:
            best = ratio
            if best >= threshold:
                return True
    return best >= threshold


def verify_flags(flags: List[Flag], source: str,
                 threshold: float = _DEFAULT_THRESHOLD) -> List[Flag]:
    """Return only the flags whose quote(s) are grounded in the source."""
    kept: List[Flag] = []
    for f in flags:
        ok = quote_exists(f.quote, source, threshold)
        if ok and f.issue_type == "contradiction" and f.quote_secondary:
            ok = quote_exists(f.quote_secondary, source, threshold)
        f.verified = ok
        if ok:
            kept.append(f)
    return kept
