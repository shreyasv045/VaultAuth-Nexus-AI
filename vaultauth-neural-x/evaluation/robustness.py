"""Benign perturbations for consented local research; no security bypass tools."""

import numpy as np


def audio_noise(wave, snr_db, seed=42):
    rng = np.random.default_rng(seed)
    signal = np.asarray(wave, dtype=np.float32)
    noise = rng.normal(size=signal.shape)
    noise *= np.sqrt(
        np.mean(signal**2) / (10 ** (snr_db / 10) * max(np.mean(noise**2), 1e-12))
    )
    return np.clip(signal + noise, -1, 1).astype(np.float32)


def lighting(image, factor):
    if not 0.25 <= factor <= 2:
        raise ValueError("Use a bounded benign lighting perturbation")
    return np.clip(np.asarray(image, dtype=float) * factor, 0, 255).astype(np.uint8)


def gesture_speed(frames, factor):
    if not 0.5 <= factor <= 2:
        raise ValueError("Use speed factors between 0.5 and 2")
    return [{**f, "t": f["t"] / factor} for f in frames]


def degradation(baseline, perturbed):
    required = ("FAR", "FRR", "accuracy", "F1")
    return {key: float(perturbed[key] - baseline[key]) for key in required}
