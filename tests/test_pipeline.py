#!/usr/bin/env python3
"""End-to-end pipeline tests using the offline Mock provider.

Verifies the mock finds the four planted issues in the sample spec, that a
clean spec yields no flags, and that the glossary suppresses false positives.
Runnable directly (`python tests/test_pipeline.py`) or via pytest.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clearspec.pipeline import analyze

_DATASET = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "eval", "dataset")


def _read(name):
    with open(os.path.join(_DATASET, name), encoding="utf-8") as fh:
        return fh.read()


def test_sample_spec_finds_all_four_categories():
    report = analyze(_read("profile_page.md"), doctype="feature_prd", provider="mock")
    found = {f.issue_type for f in report.flags}
    for expected in ["vague_term", "untestable_statement", "contradiction", "missing_edge_case"]:
        assert expected in found, "missing {}".format(expected)


def test_every_flag_is_verified():
    report = analyze(_read("profile_page.md"), provider="mock")
    assert report.flags, "expected some flags"
    assert all(f.verified for f in report.flags)


def test_clean_spec_has_no_flags():
    report = analyze(_read("clean_spec.md"), doctype="feature_prd", provider="mock")
    assert report.flags == [], "clean spec should produce no flags, got {}".format(
        [f.issue_type for f in report.flags])


def test_summary_counts_match_flags():
    report = analyze(_read("profile_page.md"), provider="mock")
    assert report.summary["total"] == len(report.flags)


def test_glossary_suppresses_false_positive():
    spec = "# Spec\n\n## Perf\nThe job must handle a cold start quickly.\n"
    with_gloss = analyze(spec, provider="mock", glossary="quickly")
    # 'quickly' treated as a defined term -> not flagged as vague
    assert all(f.issue_type != "vague_term" for f in with_gloss.flags)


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
