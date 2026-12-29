import argparse, json
from pathlib import Path
from common import load_data
from app.services.research_models import CheckpointModel
from evaluation.metrics import metrics
import numpy as np

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("checkpoint")
    p.add_argument("dataset")
    p.add_argument("--kind", choices=["fusion", "gesture"], required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    data = load_data(a.dataset)
    model = CheckpointModel(a.checkpoint, a.kind)
    x = data["test_x"]
    if a.kind == "fusion":
        scores = 1 / (1 + np.exp(-model.predict(x)))
    else:
        left, right = model.predict(x[:, 0]), model.predict(x[:, 1])
        scores = (np.sum(left * right, axis=1) + 1) / 2
    Path(a.output).write_text(
        json.dumps(
            metrics(data["test_y"], scores, model.metadata.get("threshold", 0.5)),
            indent=2,
        )
    )
