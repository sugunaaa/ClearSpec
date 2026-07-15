#!/usr/bin/env python3
"""Tests for the deterministic verification guardrail.

The most important property of the whole product: a fabricated quote must be
dropped, and a real quote (even with whitespace drift) must be kept.
Runnable directly (`python tests/test_verify.py`) or via pytest.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clearspec.schema import Flag
from clearspec.verify import quote_exists, verify_flags

_SOURCE = (
    "The profile page should load quickly even on mobile.\n"
    "Users upload a new profile photo from their gallery."
)


def test_real_quote_is_found():
    assert quote_exists("The profile page should load quickly even on mobile.", _SOURCE)


def test_whitespace_drift_is_tolerated():
    assert quote_exists("The profile page should load   quickly even on mobile.", _SOURCE)


def test_fabricated_quote_is_rejected():
    assert not quote_exists("The system encrypts all data at rest using AES-256.", _SOURCE)


def test_verify_drops_fabricated_flag():
    flags = [
        Flag("vague_term", "Performance",
             "The profile page should load quickly even on mobile.",
             "r", "q", "medium"),
        Flag("missing_edge_case", "Security",
             "The system encrypts all data at rest using AES-256.",
             "r", "q", "high"),
    ]
    kept = verify_flags(flags, _SOURCE)
    assert len(kept) == 1
    assert kept[0].issue_type == "vague_term"
    assert kept[0].verified is True


def test_contradiction_requires_both_quotes():
    real = "The profile page should load quickly even on mobile."
    fake = "Profiles are private by default."
    good = [Flag("contradiction", "X", real, "r", "q", "high",
                 quote_secondary="Users upload a new profile photo from their gallery.")]
    bad = [Flag("contradiction", "X", real, "r", "q", "high", quote_secondary=fake)]
    assert len(verify_flags(good, _SOURCE)) == 1
    assert len(verify_flags(bad, _SOURCE)) == 0


def _run():
    passed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("  ok  {}".format(name))
            passed += 1
    print("\n{} test(s) passed.".format(passed))


if __name__ == "__main__":
    _run()
