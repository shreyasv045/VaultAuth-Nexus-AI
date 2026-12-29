"""X2 security integration tests. Face inference double tests orchestration only."""

from datetime import timedelta
import numpy as np
import pytest
from app.database import now
from app.services.behavior_service import fit, evaluate
from app.services.multimodal_fusion_service import evaluate as fuse
from app.services.voice_antispoof_service import VoiceAntiSpoofService
from app.services.face_service import FaceService
from app.schemas import FaceFrame
from test_api import start, voice, gesture

P = "/api/v2"


class FaceDouble:
    model = True
    version = "TEST-ONLY"
    calls = 0
    errors = 0
    total_ms = 0
    wrong = False

    def verify_capture(self, frames, action, threshold, template=None):
        if self.wrong:
            raise ValueError("wrong face")
        return {
            "embedding": [1, 0, 0],
            "score": 0.99 if template else None,
            "quality": {"sharpness": 100},
            "liveness": True,
        }


def login(c, audio, frames):
    ch = start(c)
    v = voice(c, ch, audio)
    return gesture(c, ch, v.json()["gestureChallenge"], frames)


def face_proof(ch):
    return {
        "challengeId": ch["challengeId"],
        "nonce": ch["nonce"],
        "consent": True,
        "frames": [{"t": i * 500, "image": "test-only-double"} for i in range(10)],
    }


def window(mult=1):
    return {
        "keyHoldMs": 100 * mult,
        "keyIntervalMs": 200 * mult,
        "typingRate": 3 * mult,
        "correctionRatio": 0.05,
        "mouseSpeed": 250 * mult,
        "mouseAcceleration": 800 * mult,
        "mouseCurvature": 0.4,
        "clickIntervalMs": 1000 * mult,
        "keyCount": 15,
        "mouseCount": 40,
        "durationSeconds": 10,
    }


def test_v2_enforces_face_state_and_replay(enrolled, audio, frames):
    c = enrolled
    ctx = c.app.state.ctx
    ctx.face = FaceDouble()
    assert login(c, audio, frames).status_code == 200
    for i in range(3):
        ch = c.post(P + "/profile/face/challenge", json={"enabled": True}).json()
        response = c.post(P + "/profile/face", json=face_proof(ch))
        assert response.status_code == 200, response.text
        assert response.json()["count"] == i + 1
    profile = ctx.db.biometric_profiles.find_one()
    assert profile["faceRequired"]
    assert "face" not in profile
    ch = start(c)
    v = voice(c, ch, audio)
    assert v.json()["nextModality"] == "face"
    fch = v.json()["faceChallenge"]
    # Cannot submit a gesture while face is pending.
    assert (
        gesture(
            c,
            ch,
            {
                "challengeId": fch["challengeId"],
                "nonce": fch["nonce"],
                "direction": "RIGHT",
            },
            frames,
        ).status_code
        == 400
    )
    r = c.post(P + f"/auth/{ch['attemptId']}/face", json=face_proof(fch))
    assert r.status_code == 200, r.text
    assert (
        c.post(P + f"/auth/{ch['attemptId']}/face", json=face_proof(fch)).status_code
        == 400
    )
    assert gesture(c, ch, r.json()["gestureChallenge"], frames).status_code == 200
    ch = start(c)
    v = voice(c, ch, audio)
    ctx.face.wrong = True
    assert (
        c.post(
            P + f"/auth/{ch['attemptId']}/face",
            json=face_proof(v.json()["faceChallenge"]),
        ).status_code
        == 401
    )


def test_monitoring_requires_consent_and_encrypts_baseline(enrolled, audio, frames):
    c = enrolled
    ctx = c.app.state.ctx
    assert c.post(P + "/session/signals", json=window()).status_code == 401
    assert login(c, audio, frames).status_code == 200
    assert c.post(P + "/session/signals", json=window()).status_code == 403
    assert c.post(P + "/behavior/enrollment/sample", json=window()).status_code == 409
    assert (
        c.post(P + "/behavior/enrollment/start", json={"enabled": True}).status_code
        == 200
    )
    for i in range(20):
        ctx.db.behavior_profiles.update_many(
            {}, {"$set": {"lastSampleAt": now() - timedelta(seconds=11)}}
        )
        r = c.post(P + "/behavior/enrollment/sample", json=window(1 + i / 100))
        assert r.status_code == 200, r.text
    assert r.json()["ready"]
    profile = ctx.db.behavior_profiles.find_one()
    assert "keyHoldMs" not in str(profile)
    assert c.post(P + "/session/monitoring", json={"enabled": True}).status_code == 200
    assert c.post(P + "/session/signals", json=window()).status_code == 200
    assert c.delete(P + "/privacy/behavior").status_code == 400
    assert (
        c.delete(
            P + "/privacy/behavior", headers={"X-Confirm-Delete": "DELETE BEHAVIOR"}
        ).status_code
        == 200
    )
    assert ctx.db.behavior_profiles.count_documents({}) == 0


def test_stepup_blocks_protected_routes_and_failure_terminates(enrolled, audio, frames):
    c = enrolled
    ctx = c.app.state.ctx
    assert login(c, audio, frames).status_code == 200
    ctx.db.sessions.update_many(
        {},
        {
            "$set": {
                "stepUpRequired": True,
                "stepUpDeadline": now() + timedelta(minutes=3),
            }
        },
    )
    assert c.get(P + "/analytics").status_code == 403
    assert c.get("/api/v1/analytics").status_code == 403
    assert c.get(P + "/session/current").status_code == 200
    ch = c.post(P + "/session/step-up").json()
    ctx.speech.wrong = True
    assert voice(c, ch, audio).status_code == 401
    assert c.get(P + "/session/current").status_code == 401


def test_successful_stepup_rotates_session(enrolled, audio, frames):
    c = enrolled
    ctx = c.app.state.ctx
    login(c, audio, frames)
    old = c.cookies.get("vaultauth_session")
    ctx.db.sessions.update_many(
        {},
        {
            "$set": {
                "stepUpRequired": True,
                "stepUpDeadline": now() + timedelta(minutes=3),
            }
        },
    )
    ch = c.post(P + "/session/step-up").json()
    v = voice(c, ch, audio)
    assert gesture(c, ch, v.json()["gestureChallenge"], frames).status_code == 200
    assert c.get(P + "/analytics").status_code == 200
    c.cookies.set("vaultauth_session", old)
    assert c.get(P + "/sessions/me").status_code == 401


def test_behavior_anomaly_and_fusion_gates():
    model = fit([window(1 + i / 100) for i in range(20)])
    assert (
        evaluate(model, window(10))["anomalyScore"]
        > evaluate(model, window())["anomalyScore"]
    )
    result = fuse(
        {"voice": 0.99, "face": 0.1}, {"voice": True, "face": False}, ["voice", "face"]
    )
    assert not result["decision"] and result["recommendedAction"] == "BLOCK"
    assert (
        VoiceAntiSpoofService().predict(np.zeros(16000))["bonafideProbability"] is None
    )


def test_real_face_liveness_logic_rejects_static_and_accepts_motion():
    service = FaceService()
    frames = [FaceFrame(t=i * 400, image="a" * 10) for i in range(13)]
    service.sample = lambda _: {
        "embedding": [1, 0, 0],
        "pose": 0,
        "size": 0.3,
        "quality": {"sharpness": 100},
    }
    with pytest.raises(ValueError, match="movement"):
        service.verify_capture(frames, "TURN_RIGHT", 0.45)
    counter = iter(range(13))
    service.sample = lambda _: {
        "embedding": [1, 0, 0],
        "pose": 0 if next(counter) < 4 else 0.15,
        "size": 0.3,
        "quality": {"sharpness": 100},
    }
    assert service.verify_capture(frames, "TURN_RIGHT", 0.45, [1, 0, 0])["liveness"]


def test_research_permissions_and_metrics(enrolled, audio, frames):
    c = enrolled
    login(c, audio, frames)
    body = {"labels": [0, 1, 0, 1], "scores": [0.1, 0.9, 0.2, 0.8], "threshold": 0.5}
    assert c.post(P + "/security-lab/evaluate", json=body).status_code == 404
    c.app.state.ctx.settings.research_enabled = True
    r = c.post(P + "/security-lab/evaluate", json=body)
    assert r.status_code == 200 and r.json()["confusionMatrix"] == {
        "TP": 2,
        "TN": 2,
        "FP": 0,
        "FN": 0,
    }
    body["scores"] = body["scores"][:2]
    assert c.post(P + "/security-lab/evaluate", json=body).status_code == 400


def test_risk_escalation_and_expired_stepup(enrolled, audio, frames):
    from app.services.session_intelligence import update

    c = enrolled
    ctx = c.app.state.ctx
    login(c, audio, frames)
    user = ctx.db.users.find_one()
    session = ctx.db.sessions.find_one()
    result = update(ctx, user, session, {"anomalyScore": 0.85, "status": "ANOMALOUS"})
    assert result["recommendedAction"] == "STEP_UP"
    assert c.get(P + "/analytics").status_code == 403
    ctx.db.sessions.update_many(
        {}, {"$set": {"stepUpDeadline": now() - timedelta(seconds=1)}}
    )
    assert c.get(P + "/session/current").status_code == 401


def test_critical_risk_revokes_session(enrolled, audio, frames):
    from app.services.session_intelligence import update

    c = enrolled
    ctx = c.app.state.ctx
    login(c, audio, frames)
    result = update(
        ctx,
        ctx.db.users.find_one(),
        ctx.db.sessions.find_one(),
        {"anomalyScore": 1, "status": "ANOMALOUS"},
        True,
    )
    assert result["recommendedAction"] == "TERMINATE_SESSION"
    assert c.get(P + "/session/current").status_code == 401


def test_deletion_removes_x2_private_data(enrolled, audio, frames):
    c = enrolled
    ctx = c.app.state.ctx
    login(c, audio, frames)
    uid = ctx.db.users.find_one()["_id"]
    for name in ("behavior_profiles", "security_alerts"):
        ctx.db[name].insert_one({"userId": uid})
    assert (
        c.request(
            "DELETE", P + "/profile", json={"confirmation": "DELETE MY BIOMETRICS"}
        ).status_code
        == 200
    )
    for name in ("behavior_profiles", "security_alerts", "continuous_auth_events"):
        assert ctx.db[name].count_documents({"userId": uid}) == 0


def test_research_architectures_and_checkpoint_gating(tmp_path):
    import torch
    from app.services.research_models import (
        GestureEncoder,
        FusionMLP,
        MultimodalTransformer,
        CheckpointModel,
    )

    g = GestureEncoder(10).eval()
    x = torch.randn(2, 12, 10)
    with torch.inference_mode():
        out = g(x)
        assert out.shape == (2, 64)
        assert torch.allclose(out.norm(dim=1), torch.ones(2), atol=1e-5)
        assert MultimodalTransformer([3, 4, 5, 6]).eval()(
            [torch.randn(2, d) for d in [3, 4, 5, 6]]
        ).shape == (2,)
    model = FusionMLP()
    path = tmp_path / "model.pt"
    torch.save(
        {
            "stateDict": model.state_dict(),
            "inputDim": 7,
            "kind": "fusion",
            "validated": False,
            "datasetVersion": "test-only",
        },
        path,
    )
    with pytest.raises(ValueError):
        CheckpointModel(path, "fusion")
    torch.save(
        {
            "stateDict": model.state_dict(),
            "inputDim": 7,
            "kind": "fusion",
            "validated": True,
            "datasetVersion": "test-only",
        },
        path,
    )
    assert CheckpointModel(path, "fusion").predict(np.zeros((1, 7))).shape == (1,)
