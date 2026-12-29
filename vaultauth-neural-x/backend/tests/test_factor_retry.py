from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from app.database import now
from test_api import gesture, start, voice
from test_x2 import FaceDouble, face_proof


def enable_face(c):
    ctx = c.app.state.ctx
    ctx.face = FaceDouble()
    p = ctx.db.biometric_profiles.find_one()
    template = ctx.cipher.decrypt(p["encryptedTemplate"], p["userId"])
    template["face"] = [1, 0, 0]
    ctx.db.biometric_profiles.update_one(
        {"_id": p["_id"]},
        {
            "$set": {
                "faceRequired": True,
                "faceModelVersion": ctx.face.version,
                "encryptedTemplate": ctx.cipher.encrypt(template, p["userId"]),
            }
        },
    )


def retry(c, ch, response):
    return c.post(
        f"/api/v2/auth/{ch['attemptId']}/retry",
        json={"retryToken": response.json()["detail"]["retry"]["token"]},
    )


def test_face_then_gesture_retries_preserve_passed_factors(enrolled, audio, frames):
    c = enrolled
    enable_face(c)
    ctx = c.app.state.ctx
    ch = start(c)
    fch = voice(c, ch, audio).json()["faceChallenge"]
    original = ctx.db.auth_attempts.find_one({"_id": ch["attemptId"]})
    ctx.face.wrong = True
    failed = c.post(f"/api/v2/auth/{ch['attemptId']}/face", json=face_proof(fch))
    assert failed.status_code == 401
    assert failed.json()["detail"]["retry"]["modality"] == "face"
    assert (
        c.post(
            f"/api/v2/auth/{ch['attemptId']}/gesture",
            json={
                "challengeId": fch["challengeId"],
                "nonce": fch["nonce"],
                "hand": "Right",
                "frames": frames(True, "LEFT"),
            },
        ).status_code
        == 400
    )
    fresh = retry(c, ch, failed)
    assert fresh.status_code == 200
    assert fresh.json()["gates"] == original["gates"]
    assert fresh.json()["challenge"]["nonce"] != fch["nonce"]
    assert retry(c, ch, failed).status_code == 400
    ctx.face.wrong = False
    passed = c.post(
        f"/api/v2/auth/{ch['attemptId']}/face",
        json=face_proof(fresh.json()["challenge"]),
    )
    assert passed.status_code == 200
    failed = gesture(c, ch, passed.json()["gestureChallenge"], frames, wrong=True)
    assert failed.status_code == 401
    fresh = retry(c, ch, failed)
    assert fresh.status_code == 200
    assert fresh.json()["gates"]["face"] and fresh.json()["gates"]["voice"]
    record = ctx.db.auth_attempts.find_one({"_id": ch["attemptId"]})
    assert record["expiresAt"] == original["expiresAt"]
    assert record["signals"] == original["signals"]
    result = gesture(c, ch, fresh.json()["challenge"], frames)
    assert result.status_code == 200, result.text
    assert result.json()["authenticationSuccess"]
    assert (
        ctx.db.audit_events.count_documents({"eventType": "VOICE_CHALLENGE_PASSED"})
        == 1
    )
    assert ctx.db.audit_events.count_documents({"eventType": "FACE_VERIFIED"}) == 1


@pytest.mark.parametrize("modality", ["face", "gesture"])
def test_third_same_attempt_failure_locks_account(enrolled, audio, frames, modality):
    c = enrolled
    if modality == "face":
        enable_face(c)
        c.app.state.ctx.face.wrong = True
    ch = start(c)
    challenge = voice(c, ch, audio).json()[modality + "Challenge"]
    for i in range(3):
        failed = (
            c.post(f"/api/v2/auth/{ch['attemptId']}/face", json=face_proof(challenge))
            if modality == "face"
            else gesture(c, ch, challenge, frames, wrong=True)
        )
        assert failed.status_code == (429 if i == 2 else 401)
        if i < 2:
            challenge = retry(c, ch, failed).json()["challenge"]
        else:
            assert 0 < failed.json()["detail"]["retryAfterSeconds"] <= 180
            assert "retry" not in failed.json()["detail"]


def test_retry_capability_scope_expiry_and_atomic_claim(enrolled, audio, frames):
    c = enrolled
    ctx = c.app.state.ctx
    ch = start(c)
    gch = voice(c, ch, audio).json()["gestureChallenge"]
    failed = gesture(c, ch, gch, frames, wrong=True)
    other = start(c)
    assert retry(c, other, failed).status_code == 400
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: retry(c, ch, failed), range(2)))
    assert sorted(r.status_code for r in responses) == [200, 400]
    fresh = next(r.json()["challenge"] for r in responses if r.status_code == 200)
    failed = gesture(c, ch, fresh, frames, wrong=True)
    ctx.db.auth_attempts.update_one(
        {"_id": ch["attemptId"]}, {"$set": {"expiresAt": now() - timedelta(seconds=1)}}
    )
    assert retry(c, ch, failed).status_code == 400
