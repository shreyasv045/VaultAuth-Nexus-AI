"""Run actual ECAPA and Whisper on an official public example, not an accuracy test.

Run from backend: .venv/bin/python ../scripts/smoke_models.py
No microphone data is recorded, enrolled, or persisted by this utility.
"""

import json
import sys
import urllib.request
from pathlib import Path
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.speaker_service import SpeakerService
from app.services.speech_service import SpeechService
from app.services.voice_quality_service import analyze_audio


def main():
    speaker, speech = SpeakerService(), SpeechService()
    cache = ROOT / "backend" / "pretrained_models"
    started = perf_counter()
    speaker.load(cache)
    print("ECAPA loaded", flush=True)
    speech.load(cache, "base.en")
    print("Whisper loaded", flush=True)
    url = "https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb/resolve/0f99f2d0ebe89ac095bcc5903c4dd8f72b367286/example1.wav"
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read(2_000_001)
    wave, quality = analyze_audio(data)
    embedding = speaker.embed(wave)
    transcript = speech.verify(wave, "The birch canoe slid on the smooth planks")
    assert embedding.shape == (192,)
    assert np.isclose(np.linalg.norm(embedding), 1, atol=1e-5)
    assert transcript["passed"]
    print(
        json.dumps(
            {
                "speakerModel": speaker.model_id,
                "embeddingDimension": len(embedding),
                "embeddingNorm": float(np.linalg.norm(embedding)),
                "transcript": transcript["normalizedTranscript"],
                "audioQuality": quality,
                "elapsedSeconds": round(perf_counter() - started, 2),
                "scope": "Real model loading and inference smoke test; no biometric accuracy claim.",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
