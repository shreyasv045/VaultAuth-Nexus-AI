def evaluate(signals):
    present = {
        k: v
        for k, v in signals.items()
        if k in ("voice", "face", "gesture") and v is not None
    }
    spread = max(present.values()) - min(present.values()) if len(present) > 1 else 0
    return {
        "disagreement": round(spread, 4),
        "riskContribution": min(20, spread * 25),
        "reason": "Cross-modal score disagreement" if spread > 0.35 else None,
    }
