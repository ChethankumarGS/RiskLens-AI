"""Rule based transaction risk scoring. Every point added to the score has a named reason."""
from dataclasses import dataclass, field
from typing import List

HIGH_RISK_COUNTRIES = {"KP", "IR", "SY", "MM"}
LARGE_AMOUNT = 100_000.0
VELOCITY_LIMIT = 5          # transactions per card in the history window
NIGHT_HOURS = range(0, 5)   # 00:00 to 04:59


@dataclass
class Transaction:
    txn_id: str
    card_id: str
    amount: float
    currency: str = "INR"
    country: str = "IN"
    hour: int = 12


@dataclass
class RiskResult:
    txn_id: str
    score: int
    band: str
    reasons: List[str] = field(default_factory=list)


def band_for(score: int) -> str:
    if score >= 70:
        return "high"
    if score >= 35:
        return "medium"
    return "low"


def score_transaction(tx: Transaction, recent_by_card: int = 0) -> RiskResult:
    """recent_by_card is how many earlier transactions this card has in the current window."""
    score, reasons = 0, []
    if tx.amount <= 0:
        return RiskResult(tx.txn_id, 100, "high", ["non-positive amount"])
    if tx.amount >= LARGE_AMOUNT:
        score += 40
        reasons.append(f"large amount ({tx.amount:,.0f} >= {LARGE_AMOUNT:,.0f})")
    elif tx.amount >= LARGE_AMOUNT / 4:
        score += 15
        reasons.append("elevated amount")
    if tx.country.upper() in HIGH_RISK_COUNTRIES:
        score += 40
        reasons.append(f"high-risk country {tx.country.upper()}")
    elif tx.country.upper() != "IN":
        score += 10
        reasons.append("cross-border")
    if recent_by_card >= VELOCITY_LIMIT:
        score += 30
        reasons.append(f"velocity: {recent_by_card} earlier transactions in window")
    if tx.hour in NIGHT_HOURS:
        score += 10
        reasons.append("night-time transaction")
    score = min(score, 100)
    return RiskResult(tx.txn_id, score, band_for(score), reasons)
