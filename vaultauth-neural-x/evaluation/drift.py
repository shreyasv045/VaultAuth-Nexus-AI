import numpy as np
from scipy.stats import ks_2samp


def compare(historical_genuine, recent_genuine):
    a, b = np.asarray(historical_genuine), np.asarray(recent_genuine)
    if (
        len(a) < 30
        or len(b) < 30
        or not np.isfinite(a).all()
        or not np.isfinite(b).all()
    ):
        return {"status": "INSUFFICIENT_DATA"}
    result = ks_2samp(a, b)
    drop = float(a.mean() - b.mean())
    return {
        "statistic": float(result.statistic),
        "pValue": float(result.pvalue),
        "meanDrop": drop,
        "recommendation": "RE_ENROLLMENT_REVIEW"
        if result.pvalue < 0.01 and drop > 0.05
        else "MONITOR",
        "automaticTemplateUpdate": False,
    }
