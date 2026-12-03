"""Guardrails for LLM output: it must be JSON, match a fixed shape, and every citation must be a
verbatim sentence from the source document. Anything else is rejected."""
import json
import re
from typing import Dict, List

RISK_LEVELS = {"low", "medium", "high"}


class GuardrailError(ValueError):
    pass


def extract_json(raw: str) -> dict:
    """Models often wrap JSON in prose or code fences. Take the first balanced object."""
    start = raw.find("{")
    if start < 0:
        raise GuardrailError("no JSON object in output")
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(raw)):
        ch = raw[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(raw[start:i + 1])
                except json.JSONDecodeError as e:
                    raise GuardrailError(f"invalid JSON: {e}")
    raise GuardrailError("unbalanced JSON object")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def validate(output: dict, source_text: str) -> dict:
    """Return a cleaned copy of output or raise GuardrailError."""
    if not isinstance(output.get("summary"), str) or not output["summary"].strip():
        raise GuardrailError("summary missing")
    if output.get("risk_level") not in RISK_LEVELS:
        raise GuardrailError("risk_level must be low, medium or high")
    findings = output.get("findings")
    if not isinstance(findings, list) or not findings:
        raise GuardrailError("findings must be a non-empty list")
    src = _norm(source_text)
    cleaned: List[Dict] = []
    for f in findings:
        if not isinstance(f, dict) or not isinstance(f.get("issue"), str):
            raise GuardrailError("each finding needs an issue string")
        cite = f.get("citation")
        if not isinstance(cite, str) or not cite.strip():
            raise GuardrailError("finding without a citation")
        if _norm(cite) not in src:
            raise GuardrailError(f"citation is not in the source: {cite[:60]!r}")
        cleaned.append({"issue": f["issue"].strip(), "citation": cite.strip()})
    return {"summary": output["summary"].strip(), "risk_level": output["risk_level"], "findings": cleaned}
