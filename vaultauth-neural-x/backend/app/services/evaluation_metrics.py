import numpy as np
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    roc_curve,
    confusion_matrix,
)


def metrics(labels, scores, threshold=0.5):
    y = np.asarray(labels)
    s = np.asarray(scores, dtype=float)
    if (
        y.ndim != 1
        or s.shape != y.shape
        or set(np.unique(y)) != {0, 1}
        or not np.isfinite(s).all()
    ):
        raise ValueError(
            "Both genuine and impostor labels and finite scores are required"
        )
    predicted = s >= threshold
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    fpr, tpr, thresholds = roc_curve(y, s, drop_intermediate=False)
    i = int(np.argmin(np.abs(fpr - (1 - tpr))))
    return {
        "accuracy": float(accuracy_score(y, predicted)),
        "precision": float(precision_score(y, predicted, zero_division=0)),
        "recall": float(recall_score(y, predicted, zero_division=0)),
        "F1": float(f1_score(y, predicted, zero_division=0)),
        "ROC_AUC": float(roc_auc_score(y, s)),
        "FAR": float(fp / (fp + tn)),
        "FRR": float(fn / (fn + tp)),
        "EERApproximate": float((fpr[i] + 1 - tpr[i]) / 2),
        "threshold": threshold,
        "confusionMatrix": {"TP": int(tp), "TN": int(tn), "FP": int(fp), "FN": int(fn)},
        "samples": len(y),
        "roc": [
            {"FAR": float(a), "FRR": float(1 - b), "threshold": float(c)}
            for a, b, c in zip(fpr, tpr, thresholds)
            if np.isfinite(c)
        ],
    }
