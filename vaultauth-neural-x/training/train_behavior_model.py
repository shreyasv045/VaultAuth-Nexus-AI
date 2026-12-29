"""Train a local research baseline; raw windows stay outside source control."""

import argparse, json, sys, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.behavior_service import fit, evaluate

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dataset")
    p.add_argument("--dataset-version", required=True)
    a = p.parse_args()
    data = json.loads(Path(a.dataset).read_text())
    if len(data["train"]) < 20:
        raise ValueError("At least 20 genuine baseline windows required")
    model = fit(data["train"])
    folder = ROOT / "experiments" / ("behavior-" + uuid.uuid4().hex)
    folder.mkdir(parents=True)
    # Reconstruct the forest deterministically from the local training windows;
    # no unsafe pickle serialization. This artifact is research data, not a DB template.
    (folder / "baseline.json").write_text(
        json.dumps({"windows": data["train"], "datasetVersion": a.dataset_version})
    )
    (folder / "report.json").write_text(
        json.dumps(
            {
                "datasetVersion": a.dataset_version,
                "validation": [evaluate(model, w) for w in data["validation"]],
                "test": [evaluate(model, w) for w in data["test"]],
            },
            indent=2,
        )
    )
    print(folder)
