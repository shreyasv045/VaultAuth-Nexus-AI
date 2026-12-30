"""Synthetic regression cases. No sensor inputs or production data."""

from datetime import timedelta, datetime
from types import SimpleNamespace

from app.database import now
from app.services.evaluation_metrics import metrics
from test_api import start, voice
from test_x2 import login, window, P


def test_camera_does_not_throttle_behavior(enrolled, audio, frames):
    c = enrolled
    assert login(c, audio, frames).status_code == 200
    c.app.state.ctx.face = SimpleNamespace(model=True, sample=lambda image: {})
    c.post(P + "/session/monitoring", json={"enabled": True})
    assert (
        c.post(
            P + "/session/presence", json={"image": "test-frame", "consent": True}
        ).status_code
        == 200
    )
    assert c.post(P + "/session/signals", json=window()).status_code == 200
    assert c.post(P + "/session/signals", json=window()).status_code == 429


def test_delete_clears_cached_session_behavior(enrolled, audio, frames):
    c = enrolled
    login(c, audio, frames)
    db = c.app.state.ctx.db
    db.sessions.update_many(
        {},
        {
            "$set": {
                "lastBehavior": {"status": "ANOMALOUS", "anomalyScore": 1},
                "behaviorStatus": "ANOMALOUS",
            }
        },
    )
    assert (
        c.delete(
            P + "/privacy/behavior", headers={"X-Confirm-Delete": "DELETE BEHAVIOR"}
        ).status_code
        == 200
    )
    session = db.sessions.find_one()
    assert "lastBehavior" not in session
    assert session["behaviorStatus"] == "UNAVAILABLE"
    c.post(P + "/session/monitoring", json={"enabled": True})
    assert (
        c.post(P + "/session/signals", json=window()).json()["behaviorStatus"]
        == "UNAVAILABLE"
    )


def test_health_reports_required_model(client):
    ctx = client.app.state.ctx
    ctx.settings.antispoof_required = True
    assert client.get(P + "/health").json()["status"] == "DEGRADED"
    ctx.antispoof.model = True
    health = client.get(P + "/health").json()
    assert health["status"] == "READY"
    assert "ONNX" in health["voiceLiveness"]


def test_research_reports_active_cutoff(enrolled, audio, frames):
    login(enrolled, audio, frames)
    enrolled.app.state.ctx.settings.research_enabled = True
    assert enrolled.get(P + "/research").json()["thresholds"]["risk"] == 50


def test_next_challenge_respects_attempt_expiry(enrolled, audio):
    ch = start(enrolled)
    deadline = now() + timedelta(seconds=20)
    enrolled.app.state.ctx.db.auth_attempts.update_one(
        {"_id": ch["attemptId"]}, {"$set": {"expiresAt": deadline}}
    )
    issued = voice(enrolled, ch, audio).json()["gestureChallenge"]
    assert datetime.fromisoformat(issued["expiresAt"]) <= deadline


def test_eer_keeps_intermediate_operating_points():
    result = metrics([1, 0, 0, 0, 0, 1], [0.9, 0.8, 0.7, 0.6, 0.5, 0.4])
    assert result["EERApproximate"] == 0.5
    assert len(result["roc"]) == 6


def test_navigation_cleanup_cannot_disable_new_activation(enrolled, audio, frames):
    c = enrolled
    login(c, audio, frames)
    ctx = c.app.state.ctx
    ctx.settings.continuous_interval_seconds = 45

    def toggle(enabled, key):
        return c.post(
            P + "/session/monitoring", json={"enabled": enabled, "activation": key * 16}
        )

    assert toggle(True, "a").json()["intervalSeconds"] == 45
    assert toggle(True, "b").status_code == 200
    assert toggle(False, "a").status_code == 409
    assert ctx.db.sessions.find_one()["monitoringEnabled"]
    assert toggle(False, "b").status_code == 200
    assert c.post(P + "/session/signals", json=window()).status_code == 403


def test_late_observation_cannot_restore_monitoring(enrolled, audio, frames):
    from app.services.session_intelligence import update
    import pytest
    from fastapi import HTTPException

    c = enrolled
    login(c, audio, frames)
    ctx = c.app.state.ctx
    c.post(P + "/session/monitoring", json={"enabled": True})
    old = ctx.db.sessions.find_one()
    c.post(P + "/session/monitoring", json={"enabled": False})
    with pytest.raises(HTTPException) as error:
        update(
            ctx,
            ctx.db.users.find_one(),
            old,
            {"anomalyScore": 0.01, "status": "NORMAL"},
        )
    assert error.value.status_code == 409
    assert not ctx.db.sessions.find_one()["monitoringEnabled"]


def test_model_health_before_first_inference(client):
    client.app.state.ctx.model_metrics["Whisper"] = {
        "calls": 0,
        "errors": 0,
        "totalMs": 0,
    }
    assert client.get(P + "/model-health").status_code == 200


def test_required_antispoof_blocks_enrollment_before_capture(client):
    client.app.state.ctx.settings.antispoof_required = True
    r = client.post(
        P + "/enrollment/start",
        json={"username": "alice", "displayName": "Alice", "consent": True},
    )
    assert r.status_code == 503
    assert client.app.state.ctx.db.enrollments.count_documents({}) == 0


def test_stepup_deadline_limits_all_challenges(enrolled, audio, frames):
    c = enrolled
    login(c, audio, frames)
    deadline = now() + timedelta(seconds=25)
    db = c.app.state.ctx.db
    db.sessions.update_many(
        {}, {"$set": {"stepUpRequired": True, "stepUpDeadline": deadline}}
    )
    ch = c.post(P + "/session/step-up").json()
    assert datetime.fromisoformat(ch["expiresAt"]) <= deadline
    assert (
        db.auth_attempts.find_one({"_id": ch["attemptId"]})["stepUpSession"]
        == db.sessions.find_one()["_id"]
    )
    gesture = voice(c, ch, audio).json()["gestureChallenge"]
    assert datetime.fromisoformat(gesture["expiresAt"]) <= deadline


def test_development_docs_allow_only_their_script_nonce(client):
    import re

    docs = client.get("/docs")
    assert docs.status_code == 200
    nonces = re.findall('<script nonce="([^"]+)"', docs.text)
    assert len(nonces) == 2 and len(set(nonces)) == 1
    assert (
        "script-src 'nonce-" + nonces[0] + "'"
        in docs.headers["content-security-policy"]
    )
    assert nonces[0] not in client.get("/docs").text
    assert (
        client.get(P + "/health").headers["content-security-policy"]
        == "default-src 'none'; frame-ancestors 'none'"
    )
