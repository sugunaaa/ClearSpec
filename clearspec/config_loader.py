"""Loads the rubric and doc-type definitions from config/*.json.

The rubric is data, not code: tuning detection means editing config/rubric.json,
and the change is picked up here with no logic changes.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Dict

_CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


@lru_cache(maxsize=None)
def load_rubric() -> Dict:
    with (_CONFIG_DIR / "rubric.json").open(encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=None)
def load_doctypes() -> Dict:
    with (_CONFIG_DIR / "doctypes.json").open(encoding="utf-8") as fh:
        return json.load(fh)


def rubric_version() -> str:
    return str(load_rubric().get("version", "unknown"))
