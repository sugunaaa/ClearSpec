#!/usr/bin/env python3
"""Evaluation harness — this is what makes detection *robust*, not the prompts.

Runs the pipeline over a labelled dataset and reports precision / recall / F1
PER ISSUE TYPE and overall. Per-category numbers matter because a single global
figure hides a category (e.g. contradictions) performing badly while others do well.

Usage:
    python eval/harness.py                 # uses the mock provider (offline baseline)
    python eval/harness.py --provider gemini
"""

from __future__ import annotations

import argparse
import difflib
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clearspec.dotenv import load_env
from clearspec.pipeline import analyze
from clearspec.schema import ISSUE_TYPES

_DATASET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dataset")
_QUOTE_THRESHOLD = 0.6


def _norm(s: str) -> str:
    return " ".join((s or "").split()).lower()


def _quote_overlap(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def _matches(pred, gold) -> bool:
    if pred.issue_type != gold.get("issue_type"):
        return False
    if _quote_overlap(pred.quote, gold.get("quote", "")) >= _QUOTE_THRESHOLD:
        return True
    return _norm(pred.location) == _norm(gold.get("location", ""))


def _prf(tp: int, fp: int, fn: int):
    precision = 1.0 if (tp + fp) == 0 else tp / (tp + fp)
    recall = 1.0 if (tp + fn) == 0 else tp / (tp + fn)
    f1 = 0.0 if (precision + recall) == 0 else 2 * precision * recall / (precision + recall)
    return precision, recall, f1


def evaluate(provider=None):
    label_files = sorted(glob.glob(os.path.join(_DATASET_DIR, "*.labels.json")))
    if not label_files:
        print("No labelled specs found in {}".format(_DATASET_DIR))
        return 1

    # counts[issue_type] = [tp, fp, fn]
    counts = {t: [0, 0, 0] for t in ISSUE_TYPES}

    print("Evaluating {} spec(s) with provider '{}'...\n".format(
        len(label_files), provider or os.environ.get("CLEARSPEC_PROVIDER", "mock")))

    for label_path in label_files:
        base = label_path[: -len(".labels.json")]
        doc_path = base + ".md"
        name = os.path.basename(base)
        with open(label_path, encoding="utf-8") as fh:
            labels = json.load(fh)
        with open(doc_path, encoding="utf-8") as fh:
            text = fh.read()

        report = analyze(text, doctype=labels.get("doctype", "feature_prd"), provider=provider)
        gold = list(labels.get("issues", []))
        preds = list(report.flags)

        matched_pred = set()
        # true positives + false negatives
        for g in gold:
            hit = None
            for idx, p in enumerate(preds):
                if idx in matched_pred:
                    continue
                if _matches(p, g):
                    hit = idx
                    break
            if hit is not None:
                matched_pred.add(hit)
                counts[g["issue_type"]][0] += 1  # tp
            else:
                counts[g["issue_type"]][2] += 1  # fn
        # false positives
        for idx, p in enumerate(preds):
            if idx not in matched_pred:
                bucket = counts.setdefault(p.issue_type, [0, 0, 0])
                bucket[1] += 1  # fp

        print("  {:<16} gold={:<2} predicted={:<2}".format(name, len(gold), len(preds)))

    print("\n{:<22} {:>5} {:>5} {:>5} {:>8} {:>8} {:>6}".format(
        "issue_type", "TP", "FP", "FN", "prec", "recall", "F1"))
    print("-" * 62)
    tot = [0, 0, 0]
    for t in ISSUE_TYPES:
        tp, fp, fn = counts[t]
        tot[0] += tp; tot[1] += fp; tot[2] += fn
        p, r, f1 = _prf(tp, fp, fn)
        print("{:<22} {:>5} {:>5} {:>5} {:>8.2f} {:>8.2f} {:>6.2f}".format(
            t, tp, fp, fn, p, r, f1))
    print("-" * 62)
    p, r, f1 = _prf(*tot)
    print("{:<22} {:>5} {:>5} {:>5} {:>8.2f} {:>8.2f} {:>6.2f}".format(
        "OVERALL", tot[0], tot[1], tot[2], p, r, f1))
    return 0


def main(argv=None) -> int:
    load_env()
    parser = argparse.ArgumentParser(description="Evaluate ClearSpec detection quality.")
    parser.add_argument("--provider", "-p", default=None,
                        choices=["mock", "gemini", "ollama"])
    args = parser.parse_args(argv)
    return evaluate(provider=args.provider)


if __name__ == "__main__":
    raise SystemExit(main())
