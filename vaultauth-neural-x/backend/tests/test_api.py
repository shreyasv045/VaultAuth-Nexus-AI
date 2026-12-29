from datetime import timedelta
import pytest
from app.database import now

P = "/api/v1"


def start(c):
    r = c.post(P + "/auth/challenge", json={"username": "alice"})
    assert r.status_code == 200, r.text
    return r.json()


def voice(c, ch, audio):
    return c.post(
        P + f"/auth/{ch['attemptId']}/voice",
        data={"challengeId": ch["challengeId"], "nonce": ch["nonce"]},
        files={"audio": ("test.wav", audio(), "audio/wav")},
    )


def gesture(c, ch, challenge, frames, wrong=False, direction=None):
    return c.post(
        P + f"/auth/{ch['attemptId']}/gesture",
        json={
            "challengeId": challenge["challengeId"],
            "nonce": challenge["nonce"],
            "frames": frames(True, direction or challenge["direction"], wrong),
            "hand": "Right",
        },
    )


def test_registration_encrypted_and_login_logout(enrolled, audio, frames):
    c = enrolled
    db = c.app.state.ctx.db
    p = db.biometric_profiles.find_one()
    assert "voice" not in p
    assert "ciphertext" in p["encryptedTemplate"]
    assert db.enrollments.count_documents({}) == 0
    assert c.get(P + "/sessions/me").status_code == 401
    ch = start(c)
    v = voice(c, ch, audio)
    assert v.status_code == 200, v.text
    r = gesture(c, ch, v.json()["gestureChallenge"], frames)
    assert r.status_code == 200, r.text
    assert r.json()["authenticationSuccess"]
    assert "HttpOnly" in r.headers["set-cookie"]
    assert "SameSite=strict" in r.headers["set-cookie"]
    assert c.get(P + "/sessions/me").status_code == 200
    a = c.get(P + "/analytics").json()
    assert a["successes"] == 1
    assert "ciphertext" not in str(a)
    token = c.cookies.get("vaultauth_session")
    assert c.post(P + "/sessions/logout").status_code == 200
    c.cookies.set("vaultauth_session", token)
    assert c.get(P + "/sessions/me").status_code == 401
    assert gesture(c, ch, v.json()["gestureChallenge"], frames).status_code != 200


@pytest.mark.parametrize("factor", ["speaker", "speech"])
def test_wrong_voice_factor_denied(enrolled, audio, factor):
    c = enrolled
    setattr(getattr(c.app.state.ctx, factor), "wrong", True)
    r = voice(c, start(c), audio)
    assert r.status_code == 401
    assert c.get(P + "/sessions/me").status_code == 401


@pytest.mark.parametrize("failure", ["wrong", "direction"])
def test_wrong_gesture_or_motion_denied(enrolled, audio, frames, failure):
    c = enrolled
    ch = start(c)
    v = voice(c, ch, audio).json()
    gc = v["gestureChallenge"]
    opposite = {"LEFT": "RIGHT", "RIGHT": "LEFT", "UP": "DOWN", "DOWN": "UP"}[
        gc["direction"]
    ]
    r = gesture(
        c,
        ch,
        gc,
        frames,
        wrong=failure == "wrong",
        direction=opposite if failure == "direction" else None,
    )
    assert r.status_code == 401
    assert c.get(P + "/sessions/me").status_code == 401


def test_expired_and_reused_challenge(enrolled, audio):
    c = enrolled
    ch = start(c)
    c.app.state.ctx.db.challenges.update_one(
        {"_id": ch["challengeId"]},
        {"$set": {"expiresAt": now() - timedelta(seconds=1)}},
    )
    assert voice(c, ch, audio).status_code == 400
    assert voice(c, ch, audio).status_code == 400
    ch = start(c)
    assert voice(c, ch, audio).status_code == 200
    assert voice(c, ch, audio).status_code == 400


@pytest.mark.parametrize("factor", ["voice", "gesture"])
def test_lockout(enrolled, audio, frames, factor):
    c = enrolled
    ctx = c.app.state.ctx
    ctx.speech.wrong = factor == "voice"
    for i in range(3):
        ch = start(c)
        response = voice(c, ch, audio)
        if factor == "gesture":
            assert response.status_code == 200
            response = gesture(
                c, ch, response.json()["gestureChallenge"], frames, wrong=True
            )
        assert response.status_code == (429 if i == 2 else 401)
    assert 178 <= response.json()["detail"]["retryAfterSeconds"] <= 180
    assert c.post(P + "/auth/challenge", json={"username": "alice"}).status_code == 429
    user = ctx.db.users.find_one({"username": "alice"})
    assert user["failedAttempts"] == 3
    assert user["voiceFailures"] == user["gestureFailures"] == 0
    ctx.db.users.update_one(
        {"_id": user["_id"]}, {"$set": {"lockedUntil": now() - timedelta(seconds=1)}}
    )
    ch = start(c)
    response = voice(c, ch, audio)
    if factor == "gesture":
        response = gesture(
            c, ch, response.json()["gestureChallenge"], frames, wrong=True
        )
    assert response.status_code == 401  # A fresh budget after the cooldown.


def test_mixed_failures_have_separate_budgets(enrolled, audio, frames):
    c = enrolled
    ctx = c.app.state.ctx
    for _ in range(2):
        ctx.speech.wrong = True
        assert voice(c, start(c), audio).status_code == 401
        ctx.speech.wrong = False
        ch = start(c)
        response = voice(c, ch, audio)
        assert (
            gesture(
                c, ch, response.json()["gestureChallenge"], frames, wrong=True
            ).status_code
            == 401
        )
    user = ctx.db.users.find_one({"username": "alice"})
    assert user["voiceFailures"] == user["gestureFailures"] == 2
    ch = start(c)
    response = voice(c, ch, audio)
    assert (
        gesture(c, ch, response.json()["gestureChallenge"], frames).status_code == 200
    )
    user = ctx.db.users.find_one({"username": "alice"})
    assert (
        user["voiceFailures"] == user["gestureFailures"] == user["failedAttempts"] == 0
    )


def test_delete_requires_session_confirmation(enrolled, audio, frames):
    c = enrolled
    assert (
        c.request(
            "DELETE", P + "/profile", json={"confirmation": "DELETE MY BIOMETRICS"}
        ).status_code
        == 401
    )
    ch = start(c)
    v = voice(c, ch, audio).json()
    gesture(c, ch, v["gestureChallenge"], frames)
    assert (
        c.request("DELETE", P + "/profile", json={"confirmation": "no"}).status_code
        == 422
    )
    assert (
        c.request(
            "DELETE", P + "/profile", json={"confirmation": "DELETE MY BIOMETRICS"}
        ).status_code
        == 200
    )
    for name in [
        "users",
        "biometric_profiles",
        "sessions",
        "auth_attempts",
        "audit_events",
    ]:
        assert c.app.state.ctx.db[name].count_documents({}) == 0
    assert c.get(P + "/sessions/me").status_code == 401


def test_untrusted_origin_and_oversized_request(client):
    assert (
        client.post(
            P + "/auth/challenge",
            json={"username": "alice"},
            headers={"Origin": "https://attacker.example"},
        ).status_code
        == 403
    )
    assert (
        client.post(P + "/auth/challenge", content=b"x" * 2_500_001).status_code == 413
    )


def test_degraded_models_fail_closed(client):
    client.app.state.ctx.speaker.model = None
    assert (
        client.post(P + "/auth/challenge", json={"username": "alice"}).status_code
        == 503
    )


def test_invalid_and_expired_session(enrolled, audio, frames):
    c = enrolled
    c.cookies.set("vaultauth_session", "not-a-jwt")
    assert c.get(P + "/sessions/me").status_code == 401
    c.cookies.clear()
    ch = start(c)
    v = voice(c, ch, audio).json()
    gesture(c, ch, v["gestureChallenge"], frames)
    c.app.state.ctx.db.sessions.update_many(
        {}, {"$set": {"expiresAt": now() - timedelta(seconds=1)}}
    )
    assert c.get(P + "/sessions/me").status_code == 401


def test_concurrent_challenge_consumption_has_one_winner(client):
    from concurrent.futures import ThreadPoolExecutor
    from fastapi import HTTPException
    from app.services.challenge_service import issue, consume

    db = client.app.state.ctx.db
    ch = issue(db, "concurrent-attempt", "voice", 60)

    def consume_once(_):
        try:
            consume(db, "concurrent-attempt", "voice", ch["challengeId"], ch["nonce"])
            return True
        except HTTPException:
            return False

    with ThreadPoolExecutor(max_workers=8) as executor:
        assert sum(executor.map(consume_once, range(16))) == 1


def test_analytics_are_account_scoped(enrolled, audio, frames):
    c = enrolled
    ch = start(c)
    gc = voice(c, ch, audio).json()["gestureChallenge"]
    assert gesture(c, ch, gc, frames).status_code == 200
    db = c.app.state.ctx.db
    db.auth_attempts.insert_one(
        {"userId": "another-account", "createdAt": now(), "result": "FAILED"}
    )
    db.audit_events.insert_one(
        {
            "userId": "another-account",
            "timestamp": now(),
            "eventType": "PRIVATE_OTHER_ACCOUNT",
        }
    )
    data = c.get(P + "/analytics").json()
    assert data["total"] == 1
    assert "PRIVATE_OTHER_ACCOUNT" not in str(data)


def test_missing_consent_and_invalid_landmarks(client, frames):
    assert (
        client.post(
            P + "/enrollment/start",
            json={"username": "alice", "displayName": "Alice", "consent": False},
        ).status_code
        == 422
    )
    malformed = frames()
    malformed[0]["points"] = [[0, 0, 0]]
    assert (
        client.post(
            P + "/auth/invalid/gesture",
            json={
                "challengeId": "x" * 24,
                "nonce": "y" * 24,
                "frames": malformed,
                "hand": "Right",
            },
        ).status_code
        == 422
    )


def test_database_initialization_is_required(client):
    client.app.state.ctx.database_ready = False
    assert client.get(P + "/sessions/me").status_code == 503
    assert client.get(P + "/health").json()["status"] == "DEGRADED"


def test_research_requires_opt_in_and_reads_offline_report(
    enrolled, audio, frames, tmp_path
):
    import json

    c = enrolled
    ch = start(c)
    gc = voice(c, ch, audio).json()["gestureChallenge"]
    assert gesture(c, ch, gc, frames).status_code == 200
    assert c.get(P + "/research").status_code == 404
    settings = c.app.state.ctx.settings
    settings.research_enabled = True
    assert c.get(P + "/research").json()["FAR"] is None
    report = tmp_path / "test-only-evaluation.json"
    report.write_text(
        json.dumps(
            {
                "modality": "test fixture",
                "genuineCount": 2,
                "impostorCount": 2,
                "FAR": 0.25,
                "FRR": 0.25,
                "EERApproximate": 0.25,
            }
        )
    )
    settings.evaluation_report_path = str(report)
    result = c.get(P + "/research").json()
    assert result["evaluationSamples"] == 4
    assert result["EER"] == 0.25
    assert result["processingTimes"]
    settings.app_env = "production"
    assert c.get(P + "/research").status_code == 404


@pytest.mark.parametrize(
    "origin",
    [
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
)
def test_local_browser_origins_reach_registration_validation(client, origin):
    # Empty input reaches schema validation without creating an account.
    response = client.post(P + "/enrollment/start", json={}, headers={"Origin": origin})
    assert response.status_code == 422


@pytest.mark.parametrize(
    "origin", ["http://127.0.0.1:9999", "https://attacker.example", "null"]
)
def test_unlisted_origins_still_denied(client, origin):
    response = client.post(P + "/enrollment/start", json={}, headers={"Origin": origin})
    assert response.status_code == 403


def test_cooldown_reports_remaining_time_without_extending_lock(enrolled):
    c = enrolled
    db = c.app.state.ctx.db
    until = now() + timedelta(seconds=90)
    db.users.update_one(
        {"username": "alice"}, {"$set": {"lockedUntil": until, "failedAttempts": 5}}
    )
    before = db.users.find_one({"username": "alice"})
    for _ in range(2):
        response = c.post(P + "/auth/challenge", json={"username": "alice"})
        assert response.status_code == 429
        detail = response.json()["detail"]
        assert detail["code"] == "ACCOUNT_COOLDOWN"
        assert 88 <= detail["retryAfterSeconds"] <= 90
        assert int(response.headers["Retry-After"]) == detail["retryAfterSeconds"]
    after = db.users.find_one({"username": "alice"})
    assert after["lockedUntil"] == before["lockedUntil"]
    assert after["failedAttempts"] == 5
    db.users.update_one(
        {"username": "alice"}, {"$set": {"lockedUntil": now() - timedelta(seconds=1)}}
    )
    assert c.post(P + "/auth/challenge", json={"username": "alice"}).status_code == 200
