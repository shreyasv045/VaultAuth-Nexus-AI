"""Transparent baseline. Confidence is an index, never calibrated probability."""

import math
from app.services.cross_modal_consistency_service import evaluate as consistency

LOGIN_RISK_LIMIT = 50

WEIGHTS = {
    "voice": 2,
    "face": 2,
    "gesture": 2,
    "phrase": 1,
    "audioQuality": 1,
    "voiceLiveness": 1,
    "faceLiveness": 1,
    "gestureLiveness": 1,
}


def evaluate(signals, gates, required, failures=0):
    if any(not gates.get(gate, False) for gate in required):
        return {
            "decision": False,
            "riskScore": 100,
            "riskLevel": "CRITICAL",
            "recommendedAction": "BLOCK",
            "identityConfidence": None,
            "explanations": ["Required challenge gate failed"],
            "mode": "RULE_BASED",
        }
    values = {k: float(v) for k, v in signals.items() if k in WEIGHTS and v is not None}
    if not values or any(
        not math.isfinite(v) or not 0 <= v <= 1 for v in values.values()
    ):
        raise ValueError("Invalid fusion signals")
    confidence = sum(v * WEIGHTS[k] for k, v in values.items()) / sum(
        WEIGHTS[k] for k in values
    )
    cross = consistency(values)
    risk = min(
        100, (1 - confidence) * 100 + min(failures, 5) * 3 + cross["riskContribution"]
    )
    reasons = [f"{k}: measured signal {v:.3f}" for k, v in values.items()]
    if cross["reason"]:
        reasons.append(cross["reason"])
    return {
        "decision": risk < LOGIN_RISK_LIMIT,
        "riskScore": round(risk, 2),
        "riskLevel": "LOW"
        if risk < 25
        else "MEDIUM"
        if risk < LOGIN_RISK_LIMIT
        else "HIGH",
        "recommendedAction": "ALLOW"
        if risk < 25
        else "MONITOR"
        if risk < LOGIN_RISK_LIMIT
        else "BLOCK",
        "identityConfidence": round(confidence, 4),
        "confidenceKind": "uncalibrated rule-based index",
        "explanations": reasons,
        "mode": "RULE_BASED",
        "crossModal": cross,
    }
