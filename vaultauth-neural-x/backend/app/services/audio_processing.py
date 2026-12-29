"""Conservative channel normalization and energy VAD, not a neural denoiser."""

import numpy as np
from scipy.signal import butter, sosfilt


def condition(wave):
    filtered = sosfilt(
        butter(2, 80, fs=16000, btype="highpass", output="sos"), wave
    ).astype(np.float32)
    frames = filtered[: len(filtered) // 320 * 320].reshape(-1, 320)
    energy = np.sqrt(np.mean(frames**2, axis=1))
    threshold = max(0.005, float(np.percentile(energy, 20)) * 1.5)
    active = np.flatnonzero(energy > threshold)
    # Trim only boundary silence; retain pauses and at least two seconds.
    if len(active):
        start = max(0, (int(active[0]) - 5) * 320)
        end = min(len(filtered), (int(active[-1]) + 6) * 320)
        if end - start >= 32000:
            filtered = filtered[start:end]
    rms = float(np.sqrt(np.mean(filtered**2)))
    filtered = np.clip(filtered * min(4, 0.1 / max(rms, 1e-6)), -0.98, 0.98)
    return filtered, {
        "vadSpeechFraction": float(np.mean(energy > threshold)),
        "conditioning": "80Hz high-pass, energy VAD, bounded RMS normalization",
    }
