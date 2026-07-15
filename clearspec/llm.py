"""Provider-agnostic LLM layer.

Three implementations behind one interface:
  - MockLLM   : deterministic, no network, no key. Lets the whole pipeline run
                out of the box and gives the eval harness a stable baseline.
  - GeminiLLM : Google Gemini API via REST (uses GEMINI_API_KEY). For dev/testing.
  - OllamaLLM : a local model (free, private) for confidential client documents.

Switching providers is a one-line change or a single env var; no other module
knows which provider is in use. Only the standard library is required.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Dict, List, Optional

# Markers the detection prompt wraps the document in. The Mock provider parses
# these; real models simply read them as labels.
DOC_BEGIN = "<<<BEGIN DOCUMENT>>>"
DOC_END = "<<<END DOCUMENT>>>"
GLOSSARY_BEGIN = "<<<BEGIN GLOSSARY>>>"
GLOSSARY_END = "<<<END GLOSSARY>>>"
SECTION_MARK = "[[SECTION]]"
# Present in a self-critique prompt (see critique.py) so the Mock provider can
# distinguish it from a detection prompt.
CRITIQUE_MARK = "<<<CRITIQUE>>>"


class LLMError(Exception):
    """Raised for any provider configuration or call failure."""


class BaseLLM:
    name = "base"

    def complete(self, system: str, user: str) -> str:
        raise NotImplementedError


# --------------------------------------------------------------------------- #
# Mock provider
# --------------------------------------------------------------------------- #

_QUALITY_WORDS = [
    "easy", "intuitive", "user-friendly", "user friendly", "seamless",
    "simple", "clean", "elegant", "smooth", "nice",
]
_VAGUE_WORDS = [
    "quickly", "quick", "fast", "slow", "soon", "many", "few", "several",
    "large", "small", "scalable", "robust", "a lot",
]
_ACTION_VERBS = [
    "upload", "submit", "delete", "remove", "save", "import", "export",
    "pay", "sync", "download",
]
_EDGE_SIGNALS = [
    "fail", "fails", "failed", "error", "invalid", "limit", "size", "retry",
    "retries", "timeout", "empty", "unavailable", "edge case",
]
_PUBLIC_WORDS = ["public", "visible", "everyone"]
_HIDDEN_WORDS = ["hidden", "private"]

_SEVERITY_BY_TYPE = {
    "vague_term": "medium",
    "untestable_statement": "medium",
    "contradiction": "high",
    "missing_edge_case": "high",
    "undefined_term": "low",
}
_RATIONALE = {
    "vague_term": "Uses an imprecise term with no measurable threshold, so two readers could disagree on whether it is met.",
    "untestable_statement": "Relies on a subjective quality with no observable pass/fail criterion, so it cannot be tested.",
    "contradiction": "Two statements about the same behavior appear to assert incompatible things.",
    "missing_edge_case": "An action is described but its failure, limit, or error behavior is left undefined.",
    "undefined_term": "A specialized term is used without a definition in the document or glossary.",
}
_QUESTION = {
    "vague_term": "What is the concrete, measurable threshold (a number, unit, or limit) that defines this?",
    "untestable_statement": "Which concrete, testable outcome defines success here — what task, in how many steps or seconds?",
    "contradiction": "These two statements appear to disagree — which is correct and what should the behavior be?",
    "missing_edge_case": "What should happen when this action fails, times out, is empty, or exceeds a limit?",
    "undefined_term": "How is this term defined for this project so everyone reads it the same way?",
}


def _has_word(text_low: str, words: List[str]) -> bool:
    for w in words:
        if " " in w or "-" in w:
            if w in text_low:
                return True
        elif re.search(r"\b" + re.escape(w) + r"\b", text_low):
            return True
    return False


def _sentences(text: str) -> List[str]:
    flat = re.sub(r"\s+", " ", text).strip()
    if not flat:
        return []
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", flat) if s.strip()]


def _extract_between(text: str, begin: str, end: str) -> str:
    i = text.find(begin)
    j = text.find(end)
    if i == -1 or j == -1 or j < i:
        return ""
    return text[i + len(begin):j].strip()


def _parse_sections(doc: str):
    """Parse the labelled document block into (heading, text) pairs."""
    parts = doc.split(SECTION_MARK)
    sections = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        lines = part.splitlines()
        heading = lines[0].strip() if lines else "Document"
        body = "\n".join(lines[1:]).strip()
        sections.append((heading, body))
    return sections


class MockLLM(BaseLLM):
    """A deterministic, dependency-free stand-in for a real model.

    It reproduces the detect->flags contract using transparent heuristics so the
    pipeline, CLI, tests, and eval harness all run without a key or a network.
    It is intentionally simple; the real detection quality comes from Gemini or
    a local model. The mock's value is a stable, offline baseline.
    """

    name = "mock"

    def complete(self, system: str, user: str) -> str:
        # A self-critique prompt is answered with a resolved:true/false verdict.
        if CRITIQUE_MARK in user:
            section = _extract_between(user, DOC_BEGIN, DOC_END)
            resolved = _has_word(section.lower(), _EDGE_SIGNALS)
            return json.dumps({"resolved": bool(resolved)})

        doc = _extract_between(user, DOC_BEGIN, DOC_END)
        glossary = _extract_between(user, GLOSSARY_BEGIN, GLOSSARY_END).lower()
        sections = _parse_sections(doc)

        flags: List[Dict] = []
        public_hits = []
        hidden_hits = []

        for heading, text in sections:
            section_low = text.lower()
            for sent in _sentences(text):
                low = sent.lower()
                if glossary and any(term and term in low for term in glossary.split(",")):
                    continue
                has_digit = any(ch.isdigit() for ch in sent)

                if not has_digit and _has_word(low, _QUALITY_WORDS):
                    flags.append(self._mk("untestable_statement", heading, sent))
                    continue
                if not has_digit and _has_word(low, _VAGUE_WORDS):
                    flags.append(self._mk("vague_term", heading, sent))
                    continue

                if _has_word(low, _PUBLIC_WORDS):
                    public_hits.append((heading, sent))
                if _has_word(low, _HIDDEN_WORDS):
                    hidden_hits.append((heading, sent))

                if _has_word(low, _ACTION_VERBS) and not _has_word(section_low, _EDGE_SIGNALS):
                    flags.append(self._mk("missing_edge_case", heading, sent))

        # Cross-section contradiction: a public-by-default claim conflicting
        # with a hidden-by-default claim.
        if public_hits and hidden_hits:
            h1, s1 = public_hits[0]
            h2, s2 = hidden_hits[0]
            if s1 != s2:
                loc = h1 if h1 == h2 else "{} / {}".format(h1, h2)
                flags.append(self._mk("contradiction", loc, s1, secondary=s2))

        return json.dumps(flags)

    @staticmethod
    def _mk(issue_type: str, location: str, quote: str, secondary: Optional[str] = None) -> Dict:
        return {
            "issue_type": issue_type,
            "location": location,
            "quote": quote,
            "rationale": _RATIONALE[issue_type],
            "suggested_question": _QUESTION[issue_type],
            "severity": _SEVERITY_BY_TYPE[issue_type],
            "quote_secondary": secondary,
        }


# --------------------------------------------------------------------------- #
# Gemini provider (REST, standard library only)
# --------------------------------------------------------------------------- #

class GeminiLLM(BaseLLM):
    name = "gemini"

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None,
                 temperature: float = 0.0, timeout: int = 60):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        if not self.api_key:
            raise LLMError(
                "GEMINI_API_KEY is not set. Export it or add it to a .env file "
                "before using --provider gemini."
            )
        self.model = model or os.environ.get("CLEARSPEC_GEMINI_MODEL", "gemini-flash-latest")
        self.temperature = temperature
        self.timeout = timeout

    def complete(self, system: str, user: str) -> str:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            "{model}:generateContent?key={key}".format(model=self.model, key=self.api_key)
        )
        payload = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": self.temperature,
                "responseMimeType": "application/json",
            },
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=data, headers={"Content-Type": "application/json"}, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise LLMError("Gemini API error {}: {}".format(exc.code, detail)) from exc
        except urllib.error.URLError as exc:
            raise LLMError("Could not reach Gemini API: {}".format(exc.reason)) from exc

        try:
            return body["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as exc:
            raise LLMError("Unexpected Gemini response shape: {}".format(body)) from exc


# --------------------------------------------------------------------------- #
# Ollama provider (local, free, private)
# --------------------------------------------------------------------------- #

class OllamaLLM(BaseLLM):
    name = "ollama"

    def __init__(self, model: Optional[str] = None, host: Optional[str] = None,
                 temperature: float = 0.1, timeout: int = 120):
        self.model = model or os.environ.get("CLEARSPEC_OLLAMA_MODEL", "llama3.1:8b")
        self.host = host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        self.temperature = temperature
        self.timeout = timeout

    def complete(self, system: str, user: str) -> str:
        url = self.host.rstrip("/") + "/api/generate"
        payload = {
            "model": self.model,
            "system": system,
            "prompt": user,
            "stream": False,
            "format": "json",
            "options": {"temperature": self.temperature},
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=data, headers={"Content-Type": "application/json"}, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise LLMError("Ollama error {}: {}".format(exc.code, detail)) from exc
        except urllib.error.URLError as exc:
            raise LLMError(
                "Could not reach Ollama at {}. Is `ollama serve` running? ({})".format(
                    self.host, exc.reason)
            ) from exc
        return body.get("response", "")


# --------------------------------------------------------------------------- #
# Factory
# --------------------------------------------------------------------------- #

def get_llm(provider: Optional[str] = None) -> BaseLLM:
    """Return an LLM client for the given provider.

    Resolution order: explicit argument -> CLEARSPEC_PROVIDER env var -> "mock".
    """
    provider = (provider or os.environ.get("CLEARSPEC_PROVIDER") or "mock").lower()
    if provider == "mock":
        return MockLLM()
    if provider == "gemini":
        return GeminiLLM()
    if provider == "ollama":
        return OllamaLLM()
    raise LLMError(
        "Unknown provider '{}'. Use one of: mock, gemini, ollama.".format(provider)
    )
