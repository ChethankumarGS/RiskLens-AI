import os
from collections import defaultdict
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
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

SAMPLE = (
    "Two instalments were overdue by more than 45 days in the last quarter. "
    "Management has requested a covenant waiver on the debt service ratio. "
    "A litigation claim from a former supplier is pending. Audited accounts show stable operating margins."
)

PAGE = """<!doctype html><meta charset=utf-8><title>RiskLens-AI</title>
<style>body{font:15px system-ui;max-width:760px;margin:2rem auto;padding:0 1rem}textarea{width:100%;height:120px}
pre{background:#f4f4f4;padding:.8rem;overflow:auto}button{margin:.3rem .3rem .3rem 0}</style>
<h1>RiskLens-AI</h1>
<p>Paste a financial document. Findings come back with the exact sentence they cite. Runs the offline extractive
client, so no API key is used here. Source: <a href="https://github.com/ChethankumarGS/RiskLens-AI">GitHub</a>.</p>
<textarea id=t>__SAMPLE__</textarea><br>
<button onclick="run()">Analyze document</button>
<button onclick="sc()">Score sample transaction (150000 INR, KP, 2am)</button>
<pre id=o>result appears here</pre>
<script>
async function run(){const r=await fetch('/analyze',{method:'POST',headers:{'content-type':'application/json'},
body:JSON.stringify({doc_id:'web-demo',text:document.getElementById('t').value})});
document.getElementById('o').textContent=JSON.stringify(await r.json(),null,2)}
async function sc(){const r=await fetch('/score',{method:'POST',headers:{'content-type':'application/json'},
body:JSON.stringify({txn_id:'web-'+Date.now(),card_id:'demo',amount:150000,country:'KP',hour:2})});
document.getElementById('o').textContent=JSON.stringify(await r.json(),null,2)}
</script>"""


def create_app(client=None, audit: Optional[AuditLog] = None) -> FastAPI:
    app = FastAPI(title="RiskLens-AI")
    audit = audit or AuditLog(os.environ.get("RISKLENS_DB", ":memory:"))
    client = client or default_client()
    seen = defaultdict(int)  # card_id -> transactions scored since start

    @app.get("/", response_class=HTMLResponse)
    def home():
        return PAGE.replace("__SAMPLE__", SAMPLE)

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
