"""Minimal .env loader (no third-party dependency).

Reads a `.env` file from the project root and populates os.environ for any
key that is not already set. Keeps secrets like GEMINI_API_KEY out of code.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional


def load_env(path: Optional[str] = None) -> None:
    """Load KEY=VALUE lines from a .env file if it exists.

    Existing environment variables are never overwritten, so an explicit
    `export FOO=bar` in the shell always wins over the file.
    """
    if path is None:
        # project root is one directory above this package
        path = str(Path(__file__).resolve().parent.parent / ".env")

    p = Path(path)
    if not p.exists():
        return

    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
