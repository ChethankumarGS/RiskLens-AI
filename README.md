# RiskLens-AI

A small Python service for two jobs: scoring payment transactions for risk, and reading a financial document
and returning findings that each cite a sentence from it. Model output is never trusted: it has to pass a
guardrail check before it is returned.

## What the code does

* **Transaction scoring** (`risklens/scoring.py`). Rule based. Points are added for a large amount, an elevated
  amount, a high-risk or foreign country, card velocity and night-time hours. The result is a 0 to 100 score,
  a band (low, medium, high) and the list of reasons.
* **Document analysis** (`risklens/analyzer.py`). Asks an LLM client for one JSON object with a summary, a risk
  level and findings. Each finding has an issue and a citation.
* **Guardrails** (`risklens/guardrails.py`). Pulls the JSON out of the reply, checks its shape and risk level,
  and checks that every citation is a sentence that appears in the source document (whitespace and case are
  ignored). A rejected answer is retried with the reason added to the prompt. After the retries it falls back
  to the offline extractive client, so the caller always gets a validated result.
* **LLM clients** (`risklens/llm.py`). `ExtractiveClient` is offline: it ranks sentences by risk terms and needs
  no API key. It is what the tests and the default server use. `HTTPChatClient` calls any OpenAI-compatible chat
  endpoint when `RISKLENS_LLM_URL` is set. That client has not been run against a live model; only the offline
  client and scripted fake clients are covered by tests.
* **Audit log** (`risklens/audit.py`). Every score and analysis is written to SQLite with a hash of the input,
  the outcome and details. Two indexes (kind and time, subject) back the lookups; a test checks the query plan
  uses them. It is SQLite, not PostgreSQL.
* **API** (`risklens/api.py`, FastAPI): `POST /score`, `POST /analyze`, `GET /audit`, and `GET /` with a small demo page. `api/index.py` and `vercel.json` let Vercel serve it. On Vercel the audit log is in memory per instance, so it resets between cold starts.

## Run it

```
pip install -r requirements.txt
python -m pytest -q
uvicorn risklens.api:app --reload
curl -s localhost:8000/analyze -H 'content-type: application/json' \
  -d "{\"doc_id\":\"memo-1\",\"text\":$(python -c 'import json;print(json.dumps(open("data/sample_credit_memo.txt").read()))')}"
```

Set `RISKLENS_DB=audit.db` to keep the audit log on disk (default is in memory).

## Tests

22 tests: scoring rules, guardrail checks (fenced JSON, invented citations, bad levels), retry and fallback
behaviour, and the API round trip including the audit index.

## Limits

* The scoring rules and thresholds are simple examples, not a trained model.
* The extractive client only matches a fixed list of risk terms.
* Velocity is counted per process since start, not over a time window.
