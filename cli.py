#!/usr/bin/env python3
"""ClearSpec command-line interface.

Examples:
    python cli.py --file eval/dataset/profile_page.md --doctype feature_prd
    python cli.py --file spec.md --provider gemini --format checklist
    python cli.py --file spec.md --glossary "cold start, p95, tenant"
"""

from __future__ import annotations

import argparse
import os
import sys

# Make the project importable no matter where the script is run from.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from clearspec.dotenv import load_env
from clearspec.llm import LLMError
from clearspec.pipeline import analyze
from clearspec import report as report_render

_RENDERERS = {
    "full": report_render.render_full,
    "table": report_render.render_table,
    "json": report_render.render_json,
    "checklist": report_render.render_checklist,
    "summary": report_render.render_summary,
}


def main(argv=None) -> int:
    load_env()
    parser = argparse.ArgumentParser(description="Audit a requirements document for ambiguity gaps.")
    parser.add_argument("--file", "-f", required=True, help="Path to the document (markdown/plain text).")
    parser.add_argument("--doctype", "-d", default="feature_prd",
                        choices=["feature_prd", "full_spec", "change_request"],
                        help="Document type (default: feature_prd).")
    parser.add_argument("--provider", "-p", default=None,
                        choices=["mock", "gemini", "ollama"],
                        help="LLM provider (default: env CLEARSPEC_PROVIDER, else mock).")
    parser.add_argument("--glossary", "-g", default=None,
                        help="Comma-separated domain terms, or a path to a glossary file.")
    parser.add_argument("--format", default="full", choices=list(_RENDERERS),
                        help="Output format (default: full).")
    args = parser.parse_args(argv)

    if not os.path.exists(args.file):
        print("Error: file not found: {}".format(args.file), file=sys.stderr)
        return 2
    with open(args.file, encoding="utf-8") as fh:
        text = fh.read()

    glossary = args.glossary
    if glossary and os.path.exists(glossary):
        with open(glossary, encoding="utf-8") as fh:
            glossary = fh.read()

    try:
        report = analyze(text, doctype=args.doctype, glossary=glossary, provider=args.provider)
    except LLMError as exc:
        print("LLM error: {}".format(exc), file=sys.stderr)
        return 1
    except ValueError as exc:
        print("Error: {}".format(exc), file=sys.stderr)
        return 2

    print(_RENDERERS[args.format](report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
