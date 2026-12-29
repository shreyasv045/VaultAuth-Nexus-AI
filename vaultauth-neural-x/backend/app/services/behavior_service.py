"""Isolation Forest trained only on the consenting user's baseline windows."""

import numpy as np
from sklearn.ensemble import IsolationForest

FEATURES = [
    "keyHoldMs",
    "keyIntervalMs",
    "typingRate",
    "correctionRatio",
    "mouseSpeed",
    "mouseAcceleration",
    "mouseCurvature",
    "clickIntervalMs",
]


def vector(window):
    values = np.asarray([window[k] for k in FEATURES], dtype=float)
    if not np.isfinite(values).all() or np.any(values < 0):
        raise ValueError("Invalid behavior statistics")
    return np.log1p(values)


def fit(windows):
    x = np.stack([vector(w) for w in windows])
    model = IsolationForest(
        n_estimators=100, contamination=0.05, random_state=42, n_jobs=1
    ).fit(x)
    center = np.median(x, axis=0)
    scale = np.maximum(np.median(np.abs(x - center), axis=0) * 1.4826, 0.15)
    return model, center, scale


def evaluate(trained, window):
    model, center, scale = trained
    x = vector(window)
    decision = float(model.decision_function(x[None, :])[0])
    deviation = float(np.mean(np.minimum(np.abs(x - center) / scale, 10)))
    # Combine the fitted forest decision with robust feature deviation. This is
    # a risk index, not a calibrated probability of impersonation.
    anomaly = float(np.clip(max(0, -decision) * 2 + deviation / 10, 0, 1))
    return {
        "anomalyScore": anomaly,
        "forestDecision": decision,
        "robustDeviation": deviation,
        "status": "ANOMALOUS" if anomaly >= 0.5 else "NORMAL",
        "model": "IsolationForest + robust deviation",
    }
