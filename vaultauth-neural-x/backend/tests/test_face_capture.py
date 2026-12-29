"""Synthetic embeddings exercise protocol logic, not real face accuracy."""

import pytest
from app.schemas import FaceFrame
from app.services.face_service import FaceService, FaceVerificationError
from test_api import start, voice
from test_x2 import FaceDouble, face_proof


def sequence():
    return [FaceFrame(t=i * 400, image="fixture-only") for i in range(13)]


def service_with_motion(action="TURN_RIGHT"):
    service = FaceService()
    index = iter(range(13))

    def sample(_):
        baseline = next(index) < 4
        return {
            "embedding": [1, 0, 0] if baseline else [0.6, 0.8, 0],
            "pose": 0 if baseline else -0.15 if action == "TURN_LEFT" else 0.15,
            "size": 0.3 if baseline or action != "MOVE_CLOSER" else 0.4,
            "quality": {"sharpness": 100, "lighting": 120},
        }

    service.sample = sample
    return service


@pytest.mark.parametrize("action", ["TURN_LEFT", "TURN_RIGHT", "MOVE_CLOSER"])
def test_frontal_match_is_not_biased_by_random_movement(action):
    service = service_with_motion(action)
    # Older enrolled centroid may include a different random turn.
    result = service.verify_capture(sequence(), action, 0.45, [0.6, -0.8, 0])
    assert result["embedding"] == pytest.approx([1, 0, 0])
    assert result["score"] == pytest.approx(0.6)
    assert result["liveness"]


def test_wrong_face_still_rejected():
    with pytest.raises(FaceVerificationError) as error:
        service_with_motion().verify_capture(sequence(), "TURN_RIGHT", 0.45, [0, 0, 1])
    assert error.value.code == "FACE_IDENTITY"


def test_wrong_direction_still_rejected_with_actionable_error():
    with pytest.raises(FaceVerificationError) as error:
        service_with_motion("TURN_LEFT").verify_capture(sequence(), "TURN_RIGHT", 0.45)
    assert error.value.code == "FACE_MOVEMENT"
    assert "LEFT edge of the mirror preview" in str(error.value)


def test_face_switch_during_movement_is_rejected():
    service = service_with_motion()
    original = service.sample

    def switched(image):
        item = original(image)
        if item["pose"]:
            item["embedding"] = [0, 0, 1]
        return item

    service.sample = switched
    with pytest.raises(FaceVerificationError) as error:
        service.verify_capture(sequence(), "TURN_RIGHT", 0.45)
    assert error.value.code == "FACE_CONTINUITY"


def test_bad_capture_timing_is_explained():
    frames = sequence()
    frames[3].t = frames[2].t
    with pytest.raises(FaceVerificationError) as error:
        service_with_motion().verify_capture(frames, "TURN_RIGHT", 0.45)
    assert error.value.code == "CAPTURE_TIMING"


def test_api_preserves_safe_face_reason_and_only_records_code(enrolled, audio):
    ctx = enrolled.app.state.ctx
    ctx.face = FaceDouble()
    profile = ctx.db.biometric_profiles.find_one()
    template = ctx.cipher.decrypt(profile["encryptedTemplate"], profile["userId"])
    template["face"] = [1, 0, 0]
    ctx.db.biometric_profiles.update_one(
        {"_id": profile["_id"]},
        {
            "$set": {
                "faceRequired": True,
                "faceModelVersion": ctx.face.version,
                "encryptedTemplate": ctx.cipher.encrypt(template, profile["userId"]),
            }
        },
    )

    def fail(*args):
        raise FaceVerificationError(
            "FACE_QUALITY", "Face image too blurry or poorly lit."
        )

    ctx.face.verify_capture = fail
    ch = start(enrolled)
    fch = voice(enrolled, ch, audio).json()["faceChallenge"]
    response = enrolled.post(
        f"/api/v2/auth/{ch['attemptId']}/face", json=face_proof(fch)
    )
    assert response.status_code == 401
    assert {k: response.json()["detail"][k] for k in ("code", "message")} == {
        "code": "FACE_QUALITY",
        "message": "Face image too blurry or poorly lit.",
    }
    record = ctx.db.auth_attempts.find_one({"_id": ch["attemptId"]})
    assert record["faceFailureCode"] == "FACE_QUALITY"
    assert record["state"] == "retry_pending"
    assert "frames" not in record and "embedding" not in record
    assert (
        enrolled.post(
            f"/api/v2/auth/{ch['attemptId']}/face", json=face_proof(fch)
        ).status_code
        == 400
    )
