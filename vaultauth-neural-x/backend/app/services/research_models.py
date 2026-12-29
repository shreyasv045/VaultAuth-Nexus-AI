"""Checkpoint-gated research architectures. Random weights never serve decisions."""

import math
import numpy as np
import torch
from torch import nn

FUSION_FEATURES = [
    "voice_score",
    "voice_liveness",
    "face_score",
    "face_liveness",
    "gesture_score",
    "gesture_liveness",
    "behavior_score",
]


def device():
    return (
        "cuda"
        if torch.cuda.is_available()
        else "mps"
        if torch.backends.mps.is_available()
        else "cpu"
    )


def gesture_features(frames):
    p = np.asarray([f["points"] for f in frames], np.float32)
    t = np.asarray([f["t"] for f in frames], np.float32) / 1000
    if (
        len(t) < 2
        or np.any(np.diff(t) <= 0)
        or p.shape[1:] != (21, 3)
        or not np.isfinite(p).all()
    ):
        raise ValueError("Invalid temporal landmarks")
    scale = np.linalg.norm(p[:, 9] - p[:, 0], axis=1).clip(0.015)
    q = (p - p[:, :1]) / scale[:, None, None]
    palm = np.cross(q[:, 5], q[:, 17])
    palm /= np.linalg.norm(palm, axis=1, keepdims=True).clip(1e-6)
    joints = [(a, a + 1, a + 2) for a in (1, 2, 5, 6, 9, 10, 13, 14, 17, 18)]
    angles = []
    for a, b, c in joints:
        u, v = q[:, a] - q[:, b], q[:, c] - q[:, b]
        angles.append(
            np.sum(u * v, axis=1)
            / (np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1)).clip(1e-6)
        )
    tips = q[:, [4, 8, 12, 16, 20]]
    distances = np.stack(
        [
            np.linalg.norm(tips[:, i] - tips[:, j], axis=1)
            for i in range(5)
            for j in range(i + 1, 5)
        ],
        axis=1,
    )
    velocity = np.gradient(q, t, axis=0).reshape(len(t), -1)
    trajectory = (p[:, 0] - p[0, 0]) / np.median(scale)
    wrist_velocity = np.gradient(trajectory, t, axis=0)
    return np.concatenate(
        [
            q.reshape(len(t), -1),
            np.stack(angles, axis=1),
            distances,
            palm,
            velocity,
            trajectory,
            wrist_velocity,
        ],
        axis=1,
    ).astype(np.float32)


class GestureEncoder(nn.Module):
    def __init__(self, input_dim, hidden=64, output=64):
        super().__init__()
        self.project = nn.Linear(input_dim, hidden)
        self.encoder = nn.TransformerEncoder(
            nn.TransformerEncoderLayer(hidden, 4, 128, 0.1, batch_first=True), 2
        )
        self.out = nn.Linear(hidden, output)

    def forward(self, x):
        x = self.project(x)
        pos = torch.arange(x.shape[1], device=x.device)[:, None]
        freq = torch.exp(
            torch.arange(0, x.shape[2], 2, device=x.device)
            * (-math.log(10000) / x.shape[2])
        )
        pe = torch.zeros_like(x[0])
        pe[:, 0::2] = torch.sin(pos * freq)
        pe[:, 1::2] = torch.cos(pos * freq)
        return nn.functional.normalize(
            self.out(self.encoder(x + pe).mean(dim=1)), dim=1
        )


class FusionMLP(nn.Module):
    def __init__(self, input_dim=7):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 32),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, 1),
        )

    def forward(self, x):
        return self.net(x).squeeze(-1)


class MultimodalTransformer(nn.Module):
    def __init__(self, dimensions, hidden=64):
        super().__init__()
        self.projections = nn.ModuleList([nn.Linear(d, hidden) for d in dimensions])
        self.modality = nn.Parameter(torch.zeros(4, hidden))
        self.encoder = nn.TransformerEncoder(
            nn.TransformerEncoderLayer(hidden, 4, 128, batch_first=True), 2
        )
        self.out = nn.Linear(hidden, 1)

    def forward(self, embeddings):
        tokens = (
            torch.stack([p(x) for p, x in zip(self.projections, embeddings)], dim=1)
            + self.modality
        )
        return self.out(self.encoder(tokens).mean(dim=1)).squeeze(-1)


class CheckpointModel:
    def __init__(self, path, kind):
        checkpoint = torch.load(path, map_location="cpu", weights_only=True)
        if (
            checkpoint.get("kind") != kind
            or not checkpoint.get("validated")
            or not checkpoint.get("datasetVersion")
        ):
            raise ValueError(
                "Checkpoint must include validation and dataset provenance"
            )
        self.model = (
            FusionMLP(checkpoint["inputDim"])
            if kind == "fusion"
            else GestureEncoder(checkpoint["inputDim"])
        )
        self.model.load_state_dict(checkpoint["stateDict"])
        self.model.eval()
        self.metadata = {k: v for k, v in checkpoint.items() if k != "stateDict"}

    def predict(self, x):
        with torch.inference_mode():
            return self.model(torch.as_tensor(x, dtype=torch.float32)).numpy()
