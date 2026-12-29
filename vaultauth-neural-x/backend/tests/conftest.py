import os
import secrets
from pymongo import MongoClient
import base64
import io
import numpy as np
import pytest
import soundfile as sf
import mongomock
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app


class TestSpeaker:
    """Deterministic inference double. Never measures model accuracy."""

    model = True
    model_id = "TEST-ONLY"
    version = "TEST-ONLY"
    wrong = False

    def embed(self, wave):
        return np.array([0.0, 1.0, 0.0]) if self.wrong else np.array([1.0, 0.0, 0.0])


class TestSpeech:
    model = True
    version = "TEST-ONLY"
    wrong = False

    def verify(self, wave, expected):
        return {
            "passed": not self.wrong,
            "normalizedTranscript": expected if not self.wrong else "wrong phrase",
            "phraseMatchConfidence": 0.0 if self.wrong else 1.0,
        }


@pytest.fixture
def settings(monkeypatch):
    # Host/Docker application settings must not leak into isolated test policy.
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    return Settings(
        _env_file=None,
        jwt_secret="test-secret-" * 5,
        biometric_encryption_key=base64.b64encode(b"k" * 32).decode(),
        load_models=False,
        rate_limit_per_minute=1000,
    )


@pytest.fixture
def client(settings):
    mongo = (
        MongoClient(
            os.environ["TEST_MONGODB_URI"], tz_aware=True, serverSelectionTimeoutMS=2500
        )
        if os.getenv("TEST_MONGODB_URI")
        else mongomock.MongoClient(tz_aware=True)
    )
    db = mongo["vaultauth_test_" + secrets.token_hex(8)]
    db.users.create_index("username", unique=True)
    db.biometric_profiles.create_index("userId", unique=True)
    app = create_app(settings, db, TestSpeaker(), TestSpeech())
    try:
        with TestClient(app, headers={"Origin": "http://localhost:5173"}) as c:
            yield c
    finally:
        mongo.drop_database(db.name)
        mongo.close()


@pytest.fixture
def audio():
    counter = [0]

    def make():
        counter[0] += 1
        t = np.arange(48000) / 16000
        # Signal fixture only; speaker/ASR inference is explicitly mocked.
        x = (
            0.12
            * np.sin(2 * np.pi * (220 + counter[0]) * t)
            * (0.6 + 0.4 * np.sin(2 * np.pi * 3.1 * t) ** 2)
        )
        output = io.BytesIO()
        sf.write(output, x, 16000, format="WAV", subtype="PCM_16")
        return output.getvalue()

    return make


@pytest.fixture
def frames():
    def make(login=False, direction="RIGHT", wrong=False):
        result = []
        for i in range(145 if login else 61):
            t = i * 50
            phase = min(t, 3000) / 3000
            p = np.array(
                [
                    [0.4 + (j % 4) * 0.03, 0.6 - (j // 4) * 0.035, 0.005 * j]
                    for j in range(21)
                ]
            )
            p[0] = [0.4, 0.6, 0]
            p[9] = [0.4, 0.4, 0]
            for j in range(1, 21):
                p[j, 0] += 0.025 * np.sin(phase * np.pi * 3 + j * 0.4)
            if wrong:
                p[1:, 2] += 1.2
            if login and t > 5000:
                axis, sign = {
                    "RIGHT": (0, 1),
                    "LEFT": (0, -1),
                    "UP": (1, -1),
                    "DOWN": (1, 1),
                }[direction]
                p[:, axis] += sign * 0.22 * min((t - 5000) / 1200, 1)
            result.append({"t": t, "points": p.tolist()})
        return result

    return make


@pytest.fixture
def enrolled(client, audio, frames):
    response = client.post(
        "/api/v1/enrollment/start",
        json={"username": "alice", "displayName": "Alice", "consent": True},
    )
    assert response.status_code == 200, response.text
    token = response.json()["enrollmentToken"]
    headers = {"X-Enrollment-Token": token}
    for _ in range(5):
        ch = client.post("/api/v1/enrollment/challenge/voice", headers=headers).json()
        result = client.post(
            "/api/v1/enrollment/voice",
            headers=headers,
            data={"challengeId": ch["challengeId"], "nonce": ch["nonce"]},
            files={"audio": ("test.wav", audio(), "audio/wav")},
        )
        assert result.status_code == 200, result.text
    for _ in range(3):
        ch = client.post("/api/v1/enrollment/challenge/gesture", headers=headers).json()
        result = client.post(
            "/api/v1/enrollment/gesture",
            headers=headers,
            json={
                "challengeId": ch["challengeId"],
                "nonce": ch["nonce"],
                "frames": frames(),
                "hand": "Right",
            },
        )
        assert result.status_code == 200, result.text
    result = client.post("/api/v1/enrollment/complete", headers=headers)
    assert result.status_code == 200, result.text
    return client
