"""Detection stage (prompt 1): find candidate gaps.

Builds the detection prompt from the rubric, doc-type, and optional glossary,
sends it to the selected LLM, and parses a strict JSON list of candidate flags.
No verification happens here — that is deliberately a separate, deterministic
stage (verify.py) so a single reasoning pass can never both invent and bless a
fabricated quote.
"""

from __future__ import annotations

import json
import re
from typing import Dict, List, Optional

from .llm import (
    BaseLLM, DOC_BEGIN, DOC_END, GLOSSARY_BEGIN, GLOSSARY_END, LLMError,
    SECTION_MARK,
)
from .schema import SEVERITIES, Section, Flag

_SYSTEM = (
    "You are a meticulous requirements reviewer. You find ambiguity in "
    "specification documents. You never invent text: every issue you raise must "
    "quote wording that appears verbatim in the document. You output only JSON "
    "in the exact schema requested, with no preamble and no closing commentary."
)


def _format_categories(rubric: Dict, emphasis: List[str]) -> str:
    lines = []
    for cat in rubric.get("categories", []):
        pos = cat.get("positive_examples", [""])[0]
        negs = cat.get("negative_examples", [])[:4]
        star = " (emphasise for this document type)" if cat["id"] in emphasis else ""
        block = [
            "- {id}{star}: {definition}".format(
                id=cat["id"], star=star, definition=cat["definition"]),
            "    FLAG example: \"{}\"".format(pos),
        ]
        for neg in negs:
            block.append("    DO NOT flag: \"{}\"".format(neg))
        guard = cat.get("guard")
        if guard:
            block.append("    Precision guard: {}".format(guard))
        lines.append("\n".join(block))
    return "\n".join(lines)


def _format_document(sections: List[Section]) -> str:
    parts = [DOC_BEGIN]
    for s in sections:
        parts.append("{} {}".format(SECTION_MARK, s.heading))
        parts.append(s.text)
    parts.append(DOC_END)
    return "\n".join(parts)


def build_prompt(sections, rubric, doctype_def, glossary):
    emphasis = (doctype_def or {}).get("emphasis", [])
    categories = _format_categories(rubric, emphasis)
    doc_block = _format_document(sections)

    glossary_block = ""
    if glossary:
        glossary_block = "\n{}\n{}\n{}\n".format(GLOSSARY_BEGIN, glossary, GLOSSARY_END)

    user = (
        "Document type: {doctype}. {desc}\n\n"
        "Review the document for issues in exactly these categories:\n{cats}\n\n"
        "Terms in the glossary are defined and correct — never flag them as vague "
        "or undefined.{gloss}\n\n"
        "For every issue, return a JSON array where each element has these keys:\n"
        '  "issue_type": one of {types}\n'
        '  "location": the section heading where the issue occurs\n'
        '  "quote": the exact text from the document, copied verbatim\n'
        '  "quote_secondary": for a contradiction, the exact conflicting text; '
        "otherwise null\n"
        '  "rationale": one sentence on why it is an issue\n'
        '  "suggested_question": one clarifying question to send to the author\n'
        '  "severity": one of {sev}\n\n'
        "Precision matters more than volume: a single false flag erodes trust in "
        "every real one. Only raise an issue you are confident is genuinely "
        "unresolved in the document. If a section already defines the relevant "
        "behavior, threshold, or term, do not flag it. When in doubt, leave it out.\n\n"
        "Rules: quote text exactly as written; do not raise an issue you cannot "
        "quote; if there are no issues, return []. Output only the JSON array.\n\n"
        "{doc}"
    ).format(
        doctype=(doctype_def or {}).get("name", "document"),
        desc=(doctype_def or {}).get("description", ""),
        cats=categories,
        gloss=glossary_block,
        types=ISSUE_TYPES_STR,
        sev=", ".join(SEVERITIES),
        doc=doc_block,
    )
    return _SYSTEM, user


ISSUE_TYPES_STR = "vague_term, untestable_statement, contradiction, missing_edge_case, undefined_term"


def _salvage_objects(s: str) -> List[Dict]:
    """Recover the individual JSON objects from a malformed array.

    Models occasionally emit a list whose brackets do not balance — a real
    observed case is an array opened with '[' but closed with '}'. The whole
    payload then fails json.loads even though every element in it is valid.
    Scanning for balanced top-level {...} spans (string- and escape-aware, so a
    brace inside a quoted rationale does not confuse the depth count) recovers
    the well-formed elements and discards only the damaged tail.
    """
    objects: List[Dict] = []
    depth = 0
    start = -1
    in_string = False
    escaped = False
    for idx, ch in enumerate(s):
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            if depth == 0:
                start = idx
            depth += 1
        elif ch == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start != -1:
                    try:
                        obj = json.loads(s[start:idx + 1])
                    except ValueError:
                        obj = None
                    if isinstance(obj, dict):
                        objects.append(obj)
                    start = -1
    return objects


def _extract_json_array(raw: str) -> List[Dict]:
    """Parse the model's reply into a list of candidate-flag dicts.

    Raises LLMError when the reply cannot be parsed at all. An unparseable
    response must never be reported as an empty list: that would render as
    "No issues found" and hand the user a clean bill of health for a document
    that was never actually reviewed.
    """
    if not raw or not raw.strip():
        raise LLMError("The model returned an empty response.")

    s = raw.strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\n?", "", s)
        s = re.sub(r"```$", "", s.strip())

    data = None
    candidates = [s]
    i, j = s.find("["), s.rfind("]")
    if i != -1 and j > i:
        candidates.append(s[i:j + 1])
    i, j = s.find("{"), s.rfind("}")
    if i != -1 and j > i:
        candidates.append(s[i:j + 1])

    for candidate in candidates:
        try:
            data = json.loads(candidate)
            break
        except ValueError:
            data = None

    if data is None:
        salvaged = _salvage_objects(s)
        if salvaged:
            return salvaged
        raise LLMError(
            "Could not parse a JSON array from the model response: {!r}".format(
                s[:200])
        )

    if isinstance(data, dict):
        data = data.get("flags") or data.get("issues") or []
    if not isinstance(data, list):
        raise LLMError(
            "Expected a JSON array of issues, got {}: {!r}".format(
                type(data).__name__, s[:200])
        )
    return data


def _to_flag(d: Dict) -> Optional[Flag]:
    if not isinstance(d, dict):
        return None
    quote = str(d.get("quote", "")).strip()
    if not quote:
        return None
    severity = d.get("severity")
    if severity not in SEVERITIES:
        severity = "medium"
    secondary = d.get("quote_secondary")
    secondary = str(secondary).strip() if secondary else None
    return Flag(
        issue_type=str(d.get("issue_type", "")).strip(),
        location=str(d.get("location", "")).strip() or "Unspecified",
        quote=quote,
        rationale=str(d.get("rationale", "")).strip(),
        suggested_question=str(d.get("suggested_question", "")).strip(),
        severity=severity,
        quote_secondary=secondary,
    )


def detect(sections, rubric, doctype_def, glossary, llm: BaseLLM) -> List[Flag]:
    system, user = build_prompt(sections, rubric, doctype_def, glossary)
    raw = llm.complete(system, user)
    items = _extract_json_array(raw)
    flags = [f for f in (_to_flag(d) for d in items) if f is not None]
    return flags
