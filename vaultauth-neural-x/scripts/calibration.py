"""Evaluate independently labeled similarity scores; no fabricated datasets."""

import argparse
import csv
import json
from pathlib import Path
import numpy as np


def metrics(genuine, impostor):
    thresholds = np.unique(np.r_[-1.000001, genuine, impostor, 1.000001])
    far = np.array([np.mean(impostor >= t) for t in thresholds])
    frr = np.array([np.mean(genuine < t) for t in thresholds])
    index = int(np.argmin(abs(far - frr)))
    return thresholds, far, frr, index


def main(modality):
    parser = argparse.ArgumentParser(
        description="CSV columns: label (genuine/impostor), score. Higher scores mean a closer match."
    )
    parser.add_argument("csv", type=Path)
    parser.add_argument("--output", type=Path, default=Path("evaluation-output"))
    args = parser.parse_args()
    groups = {"genuine": [], "impostor": []}
    with args.csv.open() as source:
        for row in csv.DictReader(source):
            score = float(row["score"])
            if (
                row["label"] not in groups
                or not np.isfinite(score)
                or not -1 <= score <= 1
            ):
                raise ValueError("Invalid labeled score")
            groups[row["label"]].append(score)
    if not all(groups.values()):
        raise ValueError("Both genuine and impostor observations are required")
    genuine, impostor = (np.array(groups[k]) for k in ("genuine", "impostor"))
    thresholds, far, frr, index = metrics(genuine, impostor)
    args.output.mkdir(parents=True, exist_ok=True)
    report = {
        "modality": modality,
        "genuineCount": len(genuine),
        "impostorCount": len(impostor),
        "EERApproximate": float((far[index] + frr[index]) / 2),
        "thresholdAtEER": float(thresholds[index]),
        "FAR": float(far[index]),
        "FRR": float(frr[index]),
        "GAR": float(1 - frr[index]),
        "note": "Empirical discrete operating point. Select production thresholds on independent representative validation data.",
    }
    (args.output / f"{modality}-report.json").write_text(json.dumps(report, indent=2))
    with (args.output / f"{modality}-thresholds.csv").open("w") as out:
        writer = csv.writer(out)
        writer.writerow(["threshold", "FAR", "FRR", "GAR"])
        writer.writerows(zip(thresholds, far, frr, 1 - frr))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(15, 4))
    axes[0].plot(far, 1 - frr)
    axes[0].set(
        xlabel="False acceptance rate", ylabel="Genuine acceptance rate", title="ROC"
    )
    axes[1].plot(thresholds, far, label="FAR")
    axes[1].plot(thresholds, frr, label="FRR")
    axes[1].legend()
    axes[1].set(xlabel="Threshold", title="Operating points")
    axes[2].hist(genuine, alpha=0.6, label="Genuine")
    axes[2].hist(impostor, alpha=0.6, label="Impostor")
    axes[2].legend()
    axes[2].set(title="Observed score distributions")
    fig.tight_layout()
    fig.savefig(args.output / f"{modality}-evaluation.png", dpi=180)
    print(json.dumps(report, indent=2))
