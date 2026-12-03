"""LLM clients. The default one is offline and deterministic, so the service and tests run with no API key.
HTTPChatClient talks to any OpenAI-compatible chat endpoint when RISKLENS_LLM_URL is set."""
import json
import os
import re
from typing import Protocol

RISK_TERMS = {
    "default": 3, "overdue": 3, "delinquent": 3, "lien": 3, "litigation": 3, "fraud": 3,
    "breach": 2, "waiver": 2, "restructur": 2, "downgrade": 2, "shortfall": 2, "write-off": 3,
    "concentration": 2, "unsecured": 2, "sanction": 3, "covenant": 1, "late": 1, "decline": 1,
}


class LLMClient(Protocol):
    def complete(self, prompt: str, source_text: str) -> str: ...


def split_sentences(text: str):
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if len(p.strip()) > 15]


class ExtractiveClient:
    """Picks the sentences with the most risk terms and returns them as JSON findings."""

    def complete(self, prompt: str, source_text: str) -> str:
        scored = []
        for s in split_sentences(source_text):
            low = s.lower()
            pts = sum(w for t, w in RISK_TERMS.items() if t in low)
            if pts:
                scored.append((pts, s))
        scored.sort(key=lambda x: -x[0])
        top = scored[:5]
        total = sum(p for p, _ in top)
        level = "high" if total >= 9 else "medium" if total >= 4 else "low"
        if not top:
            first = split_sentences(source_text)[:1] or [source_text.strip()]
            return json.dumps({"summary": "No risk terms found.", "risk_level": "low",
                               "findings": [{"issue": "no risk language detected", "citation": first[0]}]})
        return json.dumps({
            "summary": f"{len(top)} risk-related statements found.",
            "risk_level": level,
            "findings": [{"issue": "risk language: " + ", ".join(t for t in RISK_TERMS if t in s.lower()),
                          "citation": s} for _, s in top],
        })


class HTTPChatClient:
    def __init__(self, url=None, key=None, model=None):
        self.url = url or os.environ["RISKLENS_LLM_URL"]
        self.key = key or os.environ.get("RISKLENS_LLM_KEY", "")
        self.model = model or os.environ.get("RISKLENS_LLM_MODEL", "gpt-4o-mini")

    def complete(self, prompt: str, source_text: str) -> str:
        import httpx
        r = httpx.post(self.url, timeout=60,
                       headers={"Authorization": f"Bearer {self.key}"},
                       json={"model": self.model, "temperature": 0,
                             "messages": [{"role": "system", "content": prompt},
                                          {"role": "user", "content": source_text}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


def default_client():
    return HTTPChatClient() if os.environ.get("RISKLENS_LLM_URL") else ExtractiveClient()
