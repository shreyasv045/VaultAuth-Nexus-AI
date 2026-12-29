import numpy as np


def evaluate(signals, failures, settings):
    weights = np.array([float(x) for x in settings.risk_weights.split(",")])
    values = np.clip(np.array(signals), 0, 1)
    if values.shape != (6,) or not np.isfinite(values).all():
        raise ValueError("Invalid risk inputs")
    score = float(
        np.clip(
            100 * np.average(1 - values, weights=weights) + min(failures, 5) * 3, 0, 100
        )
    )
    return {
        "riskScore": round(score, 2),
        "riskLevel": "LOW"
        if score < 25
        else "MEDIUM"
        if score < 50
        else "HIGH"
        if score < 75
        else "CRITICAL",
        "decision": score <= settings.risk_threshold,
    }


def gates_pass(gates):
    required = ("phrase", "voice", "voiceLiveness", "gesture", "gestureLiveness")
    return all(gates.get(k) is True for k in required)
