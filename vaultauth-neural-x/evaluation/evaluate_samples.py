"""Offline verification of explicitly supplied, consented local samples.
JSON cases: {modality, enrollment, query, label, expectedPhrase?, direction?}.
Voice: WAV paths. Face: JPEG paths (<=640x480). Gesture: frame JSON paths.
This never authenticates to another system or writes runtime profiles.
"""

import argparse, base64, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.face_service import FaceService
from app.services.speaker_service import SpeakerService
from app.services.speech_service import SpeechService
from app.services.voice_quality_service import analyze_audio
from app.services.gesture_service import (
    prepare,
    similarity,
    verify_motion,
    identity_segment,
)
from app.utils.similarity import cosine


def run(manifest, models):
    services = {}
    rows = []
    for case in manifest:
        kind = case["modality"]
        start = time.perf_counter()
        gates = {}
        try:
            if kind == "voice":
                if kind not in services:
                    speaker = SpeakerService()
                    speaker.load(models)
                    asr = SpeechService()
                    asr.load(models, "base.en")
                    services[kind] = (speaker, asr)
                speaker, asr = services[kind]
                reference, _ = analyze_audio(Path(case["enrollment"]).read_bytes())
                query, _ = analyze_audio(Path(case["query"]).read_bytes())
                score = cosine(speaker.embed(reference), speaker.embed(query))
                if case.get("expectedPhrase"):
                    gates["phrase"] = asr.verify(query, case["expectedPhrase"])[
                        "passed"
                    ]
            elif kind == "face":
                if kind not in services:
                    services[kind] = FaceService()
                    services[kind].load(models)
                source = services[kind]
                reference = source.sample(
                    base64.b64encode(Path(case["enrollment"]).read_bytes()).decode()
                )
                query = source.sample(
                    base64.b64encode(Path(case["query"]).read_bytes()).decode()
                )
                score = cosine(reference["embedding"], query["embedding"])
            elif kind == "gesture":
                reference = json.loads(Path(case["enrollment"]).read_text())
                query = json.loads(Path(case["query"]).read_text())
                if case.get("direction"):
                    gates["motion"] = verify_motion(query, case["direction"])
                    query = identity_segment(query)
                score = similarity(
                    prepare(reference)["sequence"], prepare(query)["sequence"]
                )
            else:
                raise ValueError("Unknown modality")
            rows.append(
                {
                    "modality": kind,
                    "label": int(case["label"]),
                    "score": float(score),
                    "gates": gates,
                    "elapsedMs": (time.perf_counter() - start) * 1000,
                }
            )
        except (ValueError, RuntimeError) as exc:
            rows.append(
                {
                    "modality": kind,
                    "label": int(case["label"]),
                    "error": str(exc),
                    "score": None,
                }
            )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("manifest")
    p.add_argument("--models", default=str(ROOT / "backend/pretrained_models"))
    p.add_argument("--output", required=True)
    a = p.parse_args()
    rows = run(json.loads(Path(a.manifest).read_text()), a.models)
    Path(a.output).write_text(
        json.dumps(
            {
                "observations": rows,
                "note": "Quality failures are explicit; do not silently omit them from end-to-end error rates. Timings include first-use model loading. Use benchmark.py for warm latency.",
            },
            indent=2,
            allow_nan=False,
        )
    )
