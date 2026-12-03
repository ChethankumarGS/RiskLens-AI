from fastapi.testclient import TestClient
from risklens.api import create_app
from risklens.audit import AuditLog
from risklens.llm import ExtractiveClient


def make():
    audit = AuditLog()
    return TestClient(create_app(ExtractiveClient(), audit)), audit


def test_score_velocity_counts_per_card():
    c, _ = make()
    last = None
    for i in range(7):
        last = c.post("/score", json={"txn_id": f"t{i}", "card_id": "cardA", "amount": 500}).json()
    assert "velocity" in " ".join(last["reasons"])


def test_analyze_and_audit_roundtrip():
    c, _ = make()
    doc = open("data/sample_credit_memo.txt").read()
    r = c.post("/analyze", json={"doc_id": "memo-1", "text": doc}).json()
    assert r["risk_level"] == "high" and r["findings"]
    rows = c.get("/audit", params={"subject": "memo-1"}).json()
    assert len(rows) == 1 and rows[0]["kind"] == "analyze"


def test_empty_document_rejected():
    c, _ = make()
    assert c.post("/analyze", json={"doc_id": "x", "text": "  "}).status_code == 422


def test_audit_index_is_used():
    _, audit = make()
    plan = " ".join(audit.explain("score"))
    assert "idx_audit_kind_ts" in plan


def test_home_page_is_served():
    c, _ = make()
    r = c.get("/")
    assert r.status_code == 200 and "RiskLens-AI" in r.text
