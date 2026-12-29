"""Subject-disjoint splits, early stopping, immutable experiment directories."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from datetime import datetime, timezone
import uuid
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.services.research_models import FusionMLP, GestureEncoder, device
from evaluation.metrics import metrics


def load_data(path):
    data = np.load(path, allow_pickle=False)
    for split in ("train", "validation", "test"):
        for field in ("x", "y", "subjects"):
            if f"{split}_{field}" not in data:
                raise ValueError("NPZ requires train/validation/test x, y and subjects")
        if set(np.unique(data[f"{split}_y"])) != {0, 1}:
            raise ValueError("Every split requires genuine and impostor examples")
        if len(data[f"{split}_x"]) != len(data[f"{split}_y"]) or len(
            data[f"{split}_subjects"]
        ) != len(data[f"{split}_y"]):
            raise ValueError("Split lengths do not match")
        if not np.isfinite(data[f"{split}_x"]).all():
            raise ValueError("Non-finite features")
    groups = [
        set(data[f"{s}_subjects"].astype(str).ravel())
        for s in ("train", "validation", "test")
    ]
    if groups[0] & groups[1] or groups[0] & groups[2] or groups[1] & groups[2]:
        raise ValueError(
            "Subjects must be disjoint across splits; pair datasets list both identities"
        )
    return data


def train(kind):
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset")
    parser.add_argument("--config", default=str(ROOT / "training/config.json"))
    parser.add_argument("--dataset-version", required=True)
    args = parser.parse_args()
    cfg = json.loads(Path(args.config).read_text())
    data = load_data(args.dataset)
    torch.manual_seed(cfg["seed"])
    dev = device()
    dim = data["train_x"].shape[-1]
    model = FusionMLP(dim) if kind == "fusion" else GestureEncoder(dim)
    model.to(dev)
    if kind == "fusion" and (dim != 7 or data["train_x"].ndim != 2):
        raise ValueError("Fusion requires N by 7 ordered features")
    if kind == "gesture" and (
        data["train_x"].ndim != 4 or data["train_x"].shape[1] != 2
    ):
        raise ValueError("Gesture requires N by 2 by T by F positive/negative pairs")
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["learning_rate"])
    criterion = (
        nn.BCEWithLogitsLoss()
        if kind == "fusion"
        else nn.CosineEmbeddingLoss(margin=0.3)
    )
    folder = (
        ROOT
        / "experiments"
        / (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            + "-"
            + kind
            + "-"
            + uuid.uuid4().hex[:8]
        )
    )
    folder.mkdir(parents=True)
    loader = DataLoader(
        TensorDataset(
            torch.tensor(data["train_x"], dtype=torch.float32),
            torch.tensor(data["train_y"], dtype=torch.float32),
        ),
        batch_size=cfg["batch_size"],
        shuffle=True,
    )

    def loss(x, y):
        return (
            criterion(model(x), y)
            if kind == "fusion"
            else criterion(model(x[:, 0]), model(x[:, 1]), y * 2 - 1)
        )

    def score(x):
        return (
            torch.sigmoid(model(x))
            if kind == "fusion"
            else (nn.functional.cosine_similarity(model(x[:, 0]), model(x[:, 1])) + 1)
            / 2
        )

    best = float("inf")
    stale = 0
    history = []
    for epoch in range(cfg["epochs"]):
        model.train()
        total = 0
        for x, y in loader:
            opt.zero_grad()
            value = loss(x.to(dev), y.to(dev))
            value.backward()
            opt.step()
            total += float(value.detach()) * len(y)
        model.eval()
        with torch.inference_mode():
            val = float(
                loss(
                    torch.tensor(data["validation_x"], dtype=torch.float32, device=dev),
                    torch.tensor(data["validation_y"], dtype=torch.float32, device=dev),
                )
            )
        history.append(
            {
                "epoch": epoch + 1,
                "trainingLoss": total / len(data["train_y"]),
                "validationLoss": val,
            }
        )
        if val < best:
            best = val
            stale = 0
            torch.save(
                {
                    "stateDict": model.cpu().state_dict(),
                    "inputDim": dim,
                    "kind": kind,
                    "validated": False,
                    "datasetVersion": args.dataset_version,
                },
                folder / "best_model.pt",
            )
            model.to(dev)
        else:
            stale += 1
        if stale >= cfg["patience"]:
            break
    checkpoint = torch.load(
        folder / "best_model.pt", weights_only=True, map_location=dev
    )
    model.load_state_dict(checkpoint["stateDict"])
    model.eval()
    report = {
        "kind": kind,
        "datasetVersion": args.dataset_version,
        "datasetSha256": hashlib.sha256(Path(args.dataset).read_bytes()).hexdigest(),
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "config": cfg,
        "device": dev,
        "history": history,
    }
    with torch.inference_mode():
        val_scores = (
            score(torch.tensor(data["validation_x"], dtype=torch.float32, device=dev))
            .cpu()
            .numpy()
        )
        candidates = np.linspace(0, 1, 101)
        threshold = float(
            min(
                candidates,
                key=lambda t: np.mean((val_scores >= t) != data["validation_y"]),
            )
        )
        for split in ("validation", "test"):
            scores = (
                score(torch.tensor(data[f"{split}_x"], dtype=torch.float32, device=dev))
                .cpu()
                .numpy()
            )
            report[split] = metrics(data[f"{split}_y"], scores, threshold)
    checkpoint["threshold"] = threshold
    checkpoint["validated"] = True
    torch.save(checkpoint, folder / "best_model.pt")
    (folder / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print(folder)
