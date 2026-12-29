"""Benchmark actual services using user-supplied local samples."""

import argparse, json, sys, time, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.face_service import FaceService
from app.services.speaker_service import SpeakerService
from app.services.speech_service import SpeechService
from app.services.voice_quality_service import analyze_audio
from app.services.gesture_service import prepare, similarity
import base64

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--audio")
    p.add_argument("--face")
    p.add_argument("--gesture")
    p.add_argument("--models", default=str(ROOT / "backend/pretrained_models"))
    p.add_argument("--output", required=True)
    p.add_argument("--runs", type=int, default=5)
    a = p.parse_args()
    jobs = {}
    if a.audio:
        wave, _ = analyze_audio(Path(a.audio).read_bytes())
        speaker = SpeakerService()
        speaker.load(a.models)
        asr = SpeechService()
        asr.load(a.models, "base.en")
        jobs["speaker"] = lambda: speaker.embed(wave)
        jobs["ASR"] = lambda: asr.verify(wave, "")
    if a.face:
        face = FaceService()
        face.load(a.models)
        encoded = base64.b64encode(Path(a.face).read_bytes()).decode()
        jobs["face"] = lambda: face.sample(encoded)
    if a.gesture:
        frames = json.loads(Path(a.gesture).read_text())
        seq = prepare(frames)["sequence"]
        jobs["gesture"] = lambda: similarity(prepare(frames)["sequence"], seq)
    if not jobs:
        raise ValueError("Supply at least one local sample")
    report = {}
    for name, fn in jobs.items():
        fn()
        times = []
        for _ in range(a.runs):
            start = time.perf_counter()
            fn()
            times.append((time.perf_counter() - start) * 1000)
        report[name] = {"medianMs": statistics.median(times), "samplesMs": times}
    Path(a.output).write_text(json.dumps(report, indent=2))
    print(report)
