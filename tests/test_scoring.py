from risklens.scoring import Transaction, score_transaction


def tx(**kw):
    base = dict(txn_id="t1", card_id="c1", amount=1000.0)
    base.update(kw)
    return Transaction(**base)


def test_plain_transaction_is_low():
    r = score_transaction(tx())
    assert r.score == 0 and r.band == "low" and r.reasons == []


def test_large_amount_adds_points_and_reason():
    r = score_transaction(tx(amount=150000))
    assert r.score == 40 and "large amount" in r.reasons[0]


def test_high_risk_country_and_night_is_medium():
    r = score_transaction(tx(country="KP", hour=2))
    assert r.score == 50 and r.band == "medium"


def test_velocity_pushes_to_high():
    r = score_transaction(tx(amount=150000, country="IR"), recent_by_card=6)
    assert r.band == "high" and r.score == 100


def test_non_positive_amount_is_rejected_as_high():
    assert score_transaction(tx(amount=0)).band == "high"


def test_cross_border_small_bump():
    assert score_transaction(tx(country="US")).score == 10
