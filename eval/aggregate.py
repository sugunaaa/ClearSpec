#!/usr/bin/env python3
"""Multi-run aggregate evaluation — measures BOTH quality and consistency.

A single run against a non-deterministic model is a noisy measurement. This
runs the whole dataset N times and reports:
  - average precision / recall / F1 (a stable quality estimate)
  - per-spec false-positive count per run (the precision/"nagging" signal)
  - flag-count variance per spec (the consistency/trust signal)

Usage:
    python eval/aggregate.py --provider gemini --runs 3
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from typing import Dict, List

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)                      # so `harness` resolves from any cwd
sys.path.insert(0, os.path.dirname(_HERE))     # so `clearspec` resolves

from clearspec.dotenv import load_env
from clearspec.pipeline import analyze

# Reuse the exact matching logic from the single-run harness.
from harness import _matches, _prf, _DATASET_DIR  # noqa: E402


def _load_specs():
    specs = []
    for label_path in sorted(glob.glob(os.path.join(_DATASET_DIR, "*.labels.json"))):
        base = label_path[: -len(".labels.json")]
        with open(label_path, encoding="utf-8") as fh:
            labels = json.load(fh)
        with open(base + ".md", encoding="utf-8") as fh:
            text = fh.read()
        specs.append((os.path.basename(base), text, labels))
    return specs


def _score(preds, gold):
    tp = fp = fn = 0
    matched = set()
    for g in gold:
        hit = None
        for i, p in enumerate(preds):
            if i in matched:
                continue
            if _matches(p, g):
                hit = i
                break
        if hit is not None:
            matched.add(hit)
            tp += 1
        else:
            fn += 1
    fp = len(preds) - len(matched)
    return tp, fp, fn


def main(argv=None) -> int:
    load_env()
    parser = argparse.ArgumentParser(description="Aggregate multi-run evaluation.")
    parser.add_argument("--provider", "-p", default=None,
                        choices=["mock", "gemini", "ollama"])
    parser.add_argument("--runs", "-n", type=int, default=3)
    args = parser.parse_args(argv)

    specs = _load_specs()
    provider = args.provider or os.environ.get("CLEARSPEC_PROVIDER", "mock")
    print("Aggregating {} run(s) over {} spec(s) with provider '{}'...\n".format(
        args.runs, len(specs), provider))

    totals = {"tp": 0, "fp": 0, "fn": 0}
    per_spec_counts: Dict[str, List[int]] = {name: [] for name, _, _ in specs}
    per_spec_fp: Dict[str, List[int]] = {name: [] for name, _, _ in specs}

    for r in range(args.runs):
        for name, text, labels in specs:
            report = analyze(text, doctype=labels.get("doctype", "feature_prd"),
                             provider=args.provider)
            tp, fp, fn = _score(report.flags, labels.get("issues", []))
            totals["tp"] += tp
            totals["fp"] += fp
            totals["fn"] += fn
            per_spec_counts[name].append(len(report.flags))
            per_spec_fp[name].append(fp)
        print("  run {} done".format(r + 1))

    p, rec, f1 = _prf(totals["tp"], totals["fp"], totals["fn"])
    print("\nAverage over {} run(s):".format(args.runs))
    print("  precision = {:.2f}   recall = {:.2f}   F1 = {:.2f}".format(p, rec, f1))
    print("  (TP={} FP={} FN={} summed across runs)".format(
        totals["tp"], totals["fp"], totals["fn"]))

    print("\nPer-spec — false positives per run  |  flag-count spread (consistency):")
    for name, _, labels in specs:
        gold_n = len(labels.get("issues", []))
        fps = per_spec_fp[name]
        counts = per_spec_counts[name]
        spread = "{}..{}".format(min(counts), max(counts)) if counts else "-"
        tag = "  <- clean spec (want 0 FPs)" if gold_n == 0 else ""
        print("  {:<16} gold={:<2} FPs={:<12} flags={}{}".format(
            name, gold_n, str(fps), spread, tag))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
