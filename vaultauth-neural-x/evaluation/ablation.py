"""Compare transparent modality averages on a labeled held-out CSV."""

import argparse, csv, json
from pathlib import Path
from metrics import metrics

GROUPS = {
    "voice": ["voice"],
    "face": ["face"],
    "gesture": ["gesture"],
    "voice_face": ["voice", "face"],
    "voice_gesture": ["voice", "gesture"],
    "face_gesture": ["face", "gesture"],
    "voice_face_gesture": ["voice", "face", "gesture"],
    "all_behavior": ["voice", "face", "gesture", "behavior"],
}
if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--output", required=True)
    p.add_argument("--threshold", type=float, default=0.5)
    a = p.parse_args()
    rows = list(csv.DictReader(open(a.csv)))
    y = [int(r["label"]) for r in rows]
    report = {
        "note": "Held-out score-level baseline; thresholds must be chosen on separate validation data.",
        "configurations": {
            name: metrics(
                y,
                [sum(float(r[k]) for k in keys) / len(keys) for r in rows],
                a.threshold,
            )
            for name, keys in GROUPS.items()
        },
    }
    Path(a.output).write_text(json.dumps(report, indent=2, allow_nan=False))
