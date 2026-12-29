from datetime import timedelta
import io
import numpy as np
import pytest
import soundfile as sf
import mongomock
from fastapi import HTTPException
from app.database import now
from app.services import challenge_service as challenges
from app.services import gesture_service as gestures
from app.services.crypto_service import TemplateCipher
from app.services.voice_quality_service import analyze_audio
from app.services.speech_service import normalize_text
from app.services.risk_engine import evaluate, gates_pass
from app.security.middleware import rate_limit
from app.utils.similarity import cosine, normalize


def test_challenges_are_single_use_and_owner_bound():
    db = mongomock.MongoClient(tz_aware=True).db
    ch = challenges.issue(db, "attempt-a", "voice", 60)
    with pytest.raises(HTTPException):
        challenges.consume(db, "attempt-b", "voice", ch["challengeId"], ch["nonce"])
    assert (
        challenges.consume(db, "attempt-a", "voice", ch["challengeId"], ch["nonce"])[
            "phrase"
        ]
        == ch["phrase"]
    )
    with pytest.raises(HTTPException):
        challenges.consume(db, "attempt-a", "voice", ch["challengeId"], ch["nonce"])


def test_expired_and_wrong_nonce_burn_challenge():
    db = mongomock.MongoClient(tz_aware=True).db
    for expired in (True, False):
        ch = challenges.issue(db, "a", "voice", 60)
        if expired:
            db.challenges.update_one(
                {"_id": ch["challengeId"]},
                {"$set": {"expiresAt": now() - timedelta(seconds=1)}},
            )
        with pytest.raises(HTTPException):
            challenges.consume(db, "a", "voice", ch["challengeId"], "wrong")
        assert db.challenges.find_one({"_id": ch["challengeId"]})["used"]


def test_audio_quality(audio):
    wave, q = analyze_audio(audio())
    assert len(wave) == 48000
    assert q["duration"] == 3
    assert q["rms"] > 0.01
    for data in (b"bad", b"x" * 2_000_001):
        with pytest.raises(ValueError):
            analyze_audio(data)
    out = io.BytesIO()
    sf.write(out, np.zeros(48000), 16000, format="WAV")
    with pytest.raises(ValueError):
        analyze_audio(out.getvalue())


def test_embedding_math():
    assert np.linalg.norm(normalize([3, 4])) == pytest.approx(1)
    assert cosine([1, 0], [0, 1]) == 0
    assert cosine([2, 3], [2, 3]) == pytest.approx(1)
    with pytest.raises(ValueError):
        normalize([0, 0])


@pytest.mark.parametrize(
    "text",
    [
        "Silver Falcon 482",
        "silver falcon four eight two",
        "Silver falcon four eighty two",
    ],
)
def test_phrase_normalization(text):
    assert normalize_text(text) == "silver falcon 482"


def test_gesture_temporal_alignment_and_normalization(frames):
    original = frames()
    a = gestures.prepare(original)["sequence"]
    shifted = [
        {"t": f["t"], "points": (np.array(f["points"]) * 1.3 + [0.1, 0.1, 0]).tolist()}
        for f in original
    ]
    b = gestures.prepare(shifted)["sequence"]
    assert gestures.similarity(a, b) == pytest.approx(1)
    assert gestures.similarity(a, a[::2]) > 0.95
    assert (
        gestures.similarity(a, gestures.prepare(frames(wrong=True))["sequence"]) < 0.72
    )
    assert gestures.dtw_distance([[0], [1], [2]], [[2], [1], [0]]) > 0


@pytest.mark.parametrize("direction", ["LEFT", "RIGHT", "UP", "DOWN"])
def test_direction_and_hold(frames, direction):
    assert gestures.verify_motion(frames(True, direction), direction)
    opposite = {"LEFT": "RIGHT", "RIGHT": "LEFT", "UP": "DOWN", "DOWN": "UP"}[direction]
    assert not gestures.verify_motion(frames(True, direction), opposite)


def test_encryption_is_randomized_and_bound_to_owner(settings):
    cipher = TemplateCipher(settings.biometric_encryption_key)
    a = cipher.encrypt({"voice": [1, 2]}, "alice")
    b = cipher.encrypt({"voice": [1, 2]}, "alice")
    assert a != b
    assert cipher.decrypt(a, "alice") == {"voice": [1, 2]}
    with pytest.raises(Exception):
        cipher.decrypt(a, "bob")
    a["ciphertext"] = b["ciphertext"]
    with pytest.raises(Exception):
        cipher.decrypt(a, "alice")


def test_mandatory_gates_and_risk(settings):
    gates = dict.fromkeys(
        ["phrase", "voice", "voiceLiveness", "gesture", "gestureLiveness"], True
    )
    assert gates_pass(gates)
    for name in gates:
        assert not gates_pass({**gates, name: False})
    assert evaluate([1] * 6, 0, settings)["decision"]
    assert not evaluate([0] * 6, 5, settings)["decision"]


def test_rate_limit():
    db = mongomock.MongoClient(tz_aware=True).db
    assert rate_limit(db, "ip", 2)
    assert rate_limit(db, "ip", 2)
    assert not rate_limit(db, "ip", 2)
    assert rate_limit(db, "other", 2)


def test_gesture_prompts_use_capture_clock_with_delayed_first_detection(frames):
    capture = frames(True, "RIGHT")
    for frame in capture:
        if frame["t"] > 5000:
            previous_motion = 0.22 * min((frame["t"] - 5000) / 1200, 1)
            for point in frame["points"]:
                point[0] += 0.22 - previous_motion
    capture = [frame for frame in capture if frame["t"] >= 350]
    assert gestures.verify_motion(capture, "RIGHT")
    assert all(frame["t"] < 3000 for frame in gestures.identity_segment(capture))
    assert "visible" in gestures.motion_error(capture[3:], "RIGHT")


def test_gesture_motion_feedback(frames):
    assert "Move RIGHT in the mirror preview" in gestures.motion_error(
        frames(True, "RIGHT"), "LEFT"
    )
    assert "Move LEFT in the mirror preview" in gestures.motion_error(
        frames(True, "LEFT"), "RIGHT"
    )
    assert "Move UP in the mirror preview" in gestures.motion_error(
        frames(True, "DOWN"), "UP"
    )
    assert "Move DOWN in the mirror preview" in gestures.motion_error(
        frames(True, "UP"), "DOWN"
    )
    capture = frames(True, "RIGHT")
    for frame in capture:
        if 3500 <= frame["t"] <= 4000:
            for point in frame["points"]:
                point[0] += 0.2
    assert "Hold your hand still" in gestures.motion_error(capture, "RIGHT")
