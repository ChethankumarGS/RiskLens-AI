import os
from collections import defaultdict
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .analyzer import analyze_document
from .audit import AuditLog
from .llm import default_client
from .scoring import Transaction, score_transaction


class TxIn(BaseModel):
    txn_id: str
    card_id: str
    amount: float
    currency: str = "INR"
    country: str = "IN"
    hour: int = 12


class DocIn(BaseModel):
    doc_id: str
    text: str


def create_app(client=None, audit: Optional[AuditLog] = None) -> FastAPI:
    app = FastAPI(title="RiskLens-AI")
    audit = audit or AuditLog(os.environ.get("RISKLENS_DB", ":memory:"))
    client = client or default_client()
    seen = defaultdict(int)  # card_id -> transactions scored since start

    @app.post("/score")
    def score(tx: TxIn):
        res = score_transaction(Transaction(**tx.model_dump()), seen[tx.card_id])
        seen[tx.card_id] += 1
        audit.record("score", tx.txn_id, tx.model_dump_json(), res.band, {"score": res.score, "reasons": res.reasons})
        return res.__dict__

    @app.post("/analyze")
    def analyze(doc: DocIn):
        if not doc.text.strip():
            raise HTTPException(422, "empty document")
        res = analyze_document(doc.text, client)
        audit.record("analyze", doc.doc_id, doc.text, res["risk_level"],
                     {"attempts": res["attempts"], "source": res["source"], "rejected": res["rejected"],
                      "findings": len(res["findings"])})
        return res

    @app.get("/audit")
    def get_audit(kind: Optional[str] = None, subject: Optional[str] = None, limit: int = 50):
        return audit.query(kind, subject, limit)

    return app


app = create_app()
