import io
import math
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

MAX_AUDIO_BYTES = 2_000_000


def analyze_audio(data: bytes):
    if (
        not 44 <= len(data) <= MAX_AUDIO_BYTES
        or data[:4] != b"RIFF"
        or data[8:12] != b"WAVE"
    ):
        raise ValueError("Use a WAV recording under 2 MB")
    with sf.SoundFile(io.BytesIO(data)) as source:
        if (
            source.channels not in (1, 2)
            or not 8000 <= source.samplerate <= 96000
            or not 2 <= len(source) / source.samplerate <= 12
        ):
            raise ValueError("Record 2–12 seconds of speech")
        sr = source.samplerate
        wave = source.read(dtype="float32", always_2d=True).mean(axis=1)
    if not np.isfinite(wave).all():
        raise ValueError("Invalid recording")
    divisor = math.gcd(sr, 16000)
    wave = resample_poly(wave, 16000 // divisor, sr // divisor).astype(np.float32)
    rms = float(np.sqrt(np.mean(wave**2)))
    frames = wave[: len(wave) // 320 * 320].reshape(-1, 320)
    energy = np.sqrt(np.mean(frames**2, axis=1))
    silence = float(np.mean(energy < max(0.008, float(energy.max()) * 0.08)))
    clipping = float(np.mean(np.abs(wave) >= 0.99))
    snr = float(
        20
        * np.log10(
            (np.percentile(energy, 90) + 1e-6) / (np.percentile(energy, 10) + 1e-6)
        )
    )
    score = float(np.clip((1 - silence) * (1 - min(clipping * 20, 1)), 0, 1))
    quality = {
        "duration": len(wave) / 16000,
        "rms": rms,
        "silenceRatio": silence,
        "clipping": clipping,
        "snrEstimateDb": snr,
        "score": score,
    }
    if rms < 0.01 or silence > 0.65 or clipping > 0.02:
        raise ValueError(
            "Recording too quiet, silent, or clipped. Adjust the microphone and retry."
        )
    return wave, quality
