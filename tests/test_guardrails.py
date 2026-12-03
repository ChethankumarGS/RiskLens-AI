import json
import pytest
from risklens.guardrails import GuardrailError, extract_json, validate

SRC = "Two instalments were overdue by 45 days.  A lien is registered on the plant."


def good(**kw):
    d = {"summary": "s", "risk_level": "high",
         "findings": [{"issue": "overdue", "citation": "Two instalments were overdue by 45 days."}]}
    d.update(kw)
    return d


def test_extract_json_from_fenced_prose():
    raw = 'Sure! ```json\n{"a": {"b": "}"}}\n``` hope that helps'
    assert extract_json(raw) == {"a": {"b": "}"}}


def test_extract_json_rejects_text():
    with pytest.raises(GuardrailError):
        extract_json("no json here")


def test_valid_output_passes():
    assert validate(good(), SRC)["risk_level"] == "high"


def test_citation_whitespace_and_case_are_normalised():
    d = good(findings=[{"issue": "x", "citation": "a LIEN is registered   on the plant."}])
    assert validate(d, SRC)["findings"][0]["issue"] == "x"


def test_invented_citation_rejected():
    d = good(findings=[{"issue": "x", "citation": "The auditor resigned."}])
    with pytest.raises(GuardrailError):
        validate(d, SRC)


def test_bad_risk_level_rejected():
    with pytest.raises(GuardrailError):
        validate(good(risk_level="severe"), SRC)


def test_missing_citation_rejected():
    with pytest.raises(GuardrailError):
        validate(good(findings=[{"issue": "x"}]), SRC)
