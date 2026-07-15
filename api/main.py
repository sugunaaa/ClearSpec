"""Optional stateless HTTP API (Phase 4 scalability path).

This turns the engine into a service so thin clients (a web UI, a Slack bot, a
Jira action) can call it. It is OPTIONAL and requires extra packages:

    pip install fastapi uvicorn
    uvicorn api.main:app --reload

The core engine, CLI, tests, and eval harness do NOT need this file or its deps.
"""

from __future__ import annotations

import os
import sys
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from fastapi import FastAPI, HTTPException
    from pydantic import BaseModel
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "The API layer needs FastAPI. Install it with:\n"
        "    pip install fastapi uvicorn\n"
        "The core engine (cli.py, tests, eval) works without it."
    ) from exc

from clearspec.dotenv import load_env
from clearspec.llm import LLMError
from clearspec.pipeline import analyze

load_env()
app = FastAPI(title="ClearSpec", version="1.0.0")


class AnalyzeRequest(BaseModel):
    text: str
    doctype: str = "feature_prd"
    glossary: Optional[str] = None
    provider: Optional[str] = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/analyze")
def analyze_endpoint(req: AnalyzeRequest):
    try:
        report = analyze(req.text, doctype=req.doctype,
                         glossary=req.glossary, provider=req.provider)
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return report.to_dict()
