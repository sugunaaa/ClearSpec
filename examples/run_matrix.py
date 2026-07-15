#!/usr/bin/env python3
"""Run the three example specs through the given providers and render EVERY format.

Runs analysis once per (file, provider) and renders all five formats from the
same Report, so the outputs are consistent and API calls are minimised.

Usage:
    python examples/run_matrix.py mock gemini
    python examples/run_matrix.py mock gemini ollama
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clearspec.dotenv import load_env
from clearspec.pipeline import analyze
from clearspec.llm import LLMError
from clearspec import report as R

_HERE = os.path.dirname(os.path.abspath(__file__))
FILES = [
    ("all_issues.md", "all issue categories"),
    ("partial_issues.md", "some issue categories"),
    ("no_issues.md", "no issues (clean)"),
]
FORMATS = [
    ("summary", R.render_summary),
    ("table", R.render_table),
    ("checklist", R.render_checklist),
    ("full", R.render_full),
    ("json", R.render_json),
]


def main(argv):
    load_env()
    providers = argv or ["mock", "gemini"]
    for provider in providers:
        print("\n" + "#" * 78)
        print("# PROVIDER: {}".format(provider.upper()))
        print("#" * 78)
        for fname, desc in FILES:
            path = os.path.join(_HERE, fname)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            print("\n" + "=" * 74)
            print("FILE: {}  ({})".format(fname, desc))
            print("=" * 74)
            try:
                report = analyze(text, doctype="feature_prd", provider=provider)
            except LLMError as exc:
                print("  [provider unavailable] {}".format(exc))
                continue
            for label, fn in FORMATS:
                print("\n----- format: {} -----".format(label))
                print(fn(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
