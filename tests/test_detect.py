#!/usr/bin/env python3
"""Tests for parsing the model's reply into candidate flags.

The property that matters: an unparseable response must never degrade into an
empty list. "[]" means the document is clean; a mangled reply means the document
was not reviewed. Reporting the second as the first hands the user a clean bill
of health for a document nobody audited.
Runnable directly (`python tests/test_detect.py`) or via pytest.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clearspec.detect import _extract_json_array
from clearspec.llm import LLMError

_ONE_FLAG = """[
  {
    "issue_type": "vague_term",
    "location": "Throughput",
    "quote": "The service should scale to handle a large volume of notifications.",
    "quote_secondary": null,
    "rationale": "No measurable threshold.",
    "suggested_question": "How many per second?",
    "severity": "medium"
  }
]"""

# Verbatim shape of a real Gemini reply: the array is opened with '[' and closed
# with '}'. Every element is valid; only the closing bracket is wrong.
_WRONG_CLOSER = _ONE_FLAG[:-1] + "}"


def test_parses_a_clean_array():
    items = _extract_json_array(_ONE_FLAG)
    assert len(items) == 1
    assert items[0]["issue_type"] == "vague_term"


def test_parses_a_fenced_array():
    items = _extract_json_array("```json\n" + _ONE_FLAG + "\n```")
    assert len(items) == 1


def test_empty_array_means_a_clean_document():
    assert _extract_json_array("[]") == []


def test_salvages_an_array_closed_with_the_wrong_bracket():
    items = _extract_json_array(_WRONG_CLOSER)
    assert len(items) == 1
    assert items[0]["location"] == "Throughput"


def test_braces_inside_a_string_do_not_break_salvage():
    raw = _ONE_FLAG.replace("No measurable threshold.", "Use a {placeholder} here.")[:-1] + "}"
    items = _extract_json_array(raw)
    assert len(items) == 1
    assert "{placeholder}" in items[0]["rationale"]


def test_unparseable_reply_raises_instead_of_reporting_no_issues():
    for raw in ("", "   ", "I'm sorry, I cannot help with that.", "{{{"):
        try:
            _extract_json_array(raw)
        except LLMError:
            continue
        raise AssertionError("expected LLMError for {!r}".format(raw))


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
