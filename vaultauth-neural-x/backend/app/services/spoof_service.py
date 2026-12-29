import hashlib
from datetime import timedelta
import numpy as np
from pymongo.errors import DuplicateKeyError
from app.database import now


class SpoofService:
    """Deterministic replay indicators; not a trained synthetic-speech detector."""

    def check(self, wave, quality, db):
        fingerprint = hashlib.sha256(
            np.round(wave * 32767).astype("<i2").tobytes()
        ).hexdigest()
        fresh = True
        try:
            db.audio_fingerprints.insert_one(
                {"_id": fingerprint, "expiresAt": now() + timedelta(days=1)}
            )
        except DuplicateKeyError:
            fresh = False
        chunks = wave[: len(wave) // 1600 * 1600].reshape(-1, 1600)
        hashes = [
            hashlib.sha256(c.tobytes()).digest()
            for c in chunks
            if np.sqrt(np.mean(c * c)) > 0.008
        ]
        repeated = 1 - len(set(hashes)) / max(len(hashes), 1)
        score = (
            float(
                np.clip(
                    (1 - quality["silenceRatio"] * 0.4)
                    * (1 - quality["clipping"] * 10)
                    * (1 - repeated),
                    0,
                    1,
                )
            )
            if fresh
            else 0.0
        )
        return {
            "livenessScore": score,
            "spoofRisk": 1 - score,
            "decision": fresh and repeated < 0.3,
            "antiSpoofModelAvailable": False,
        }
