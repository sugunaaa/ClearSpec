#!/usr/bin/env python3
"""Tests for the missing_edge_case self-critique pass (offline, mock provider).

A flag whose section already defines failure/retry behavior must be dropped as a
false alarm; a flag whose section genuinely lacks it must be kept.
Runnable directly (`python tests/test_critique.py`) or via pytest.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clearspec.critique import critique_edge_cases
from clearspec.ingest import ingest
from clearspec.llm import MockLLM
from clearspec.schema import Flag

_HANDLED = (
    "# Spec\n\n## Payment\n"
    "The client charges the card. If the charge fails, it retries once, then shows an error.\n"
)
_UNHANDLED = (
    "# Spec\n\n## Upload\n"
    "Users upload a new profile photo from their gallery and it appears immediately.\n"
)


def test_drops_flag_when_behavior_is_defined():
    sections = ingest(_HANDLED)
    flag = Flag("missing_edge_case", "Payment",
                "The client charges the card.", "r", "q", "high")
    kept = critique_edge_cases([flag], sections, MockLLM())
    assert kept == []  # section defines failure/retry -> false alarm dropped


def test_keeps_flag_when_behavior_is_absent():
    sections = ingest(_UNHANDLED)
    flag = Flag("missing_edge_case", "Upload",
                "Users upload a new profile photo from their gallery and it appears immediately.",
                "r", "q", "high")
    kept = critique_edge_cases([flag], sections, MockLLM())
    assert len(kept) == 1


def test_non_edge_flags_pass_through_untouched():
    sections = ingest(_HANDLED)
    flag = Flag("vague_term", "Payment", "The client charges the card.", "r", "q", "medium")
    kept = critique_edge_cases([flag], sections, MockLLM())
    assert len(kept) == 1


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
