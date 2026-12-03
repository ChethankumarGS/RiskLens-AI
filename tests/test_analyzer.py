import json
from risklens.analyzer import analyze_document
from risklens.llm import ExtractiveClient

DOC = open("data/sample_credit_memo.txt").read()


class Scripted:
    def __init__(self, *outs):
        self.outs, self.calls = list(outs), 0

    def complete(self, prompt, text):
        self.calls += 1
        return self.outs.pop(0)


def test_extractive_client_cites_real_sentences():
    res = analyze_document(DOC, ExtractiveClient())
    assert res["risk_level"] == "high" and res["attempts"] == 1
    assert any("overdue" in f["citation"] for f in res["findings"])


def test_bad_first_answer_is_retried_with_the_reason():
    bad = json.dumps({"summary": "s", "risk_level": "high",
                      "findings": [{"issue": "x", "citation": "made up sentence"}]})
    c = Scripted(bad, ExtractiveClient().complete("", DOC))
    res = analyze_document(DOC, c)
    assert c.calls == 2 and res["attempts"] == 2 and "not in the source" in res["rejected"][0]


def test_falls_back_after_repeated_failures():
    c = Scripted("garbage", "still garbage", "nope")
    res = analyze_document(DOC, c, max_retries=2)
    assert res["source"].endswith("(fallback)") and len(res["rejected"]) == 3


def test_client_exception_is_handled():
    class Boom:
        def complete(self, p, t):
            raise RuntimeError("timeout")
    res = analyze_document(DOC, Boom(), max_retries=0)
    assert res["source"].endswith("(fallback)") and "client error" in res["rejected"][0]
