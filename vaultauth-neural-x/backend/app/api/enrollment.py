import hashlib
import secrets
from datetime import timedelta
from itertools import combinations
import numpy as np
from fastapi import APIRouter, Request, HTTPException, Header, UploadFile, File, Form
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError
from app.database import now
from app.schemas import Account, Gesture, FaceCapture
from app.services import challenge_service as challenges
from app.services import gesture_service as gestures
from app.services.audit_service import audit
from app.services.voice_pipeline import run_voice
from app.utils.similarity import cosine, normalize

router = APIRouter(prefix="/enrollment", tags=["enrollment"])


def enrollment(ctx, token, claim=False):
    if not token:
        raise HTTPException(401, "Enrollment token required")
    query = {
        "_id": hashlib.sha256(token.encode()).hexdigest(),
        "expiresAt": {"$gt": now()},
        "state": "open",
    }
    record = (
        ctx.db.enrollments.find_one_and_update(
            query,
            {"$set": {"state": "processing"}},
            return_document=ReturnDocument.BEFORE,
        )
        if claim
        else ctx.db.enrollments.find_one(query)
    )
    if not record:
        raise HTTPException(409, "Enrollment expired, busy, or completed. Start again.")
    return record


def unlock(ctx, record):
    ctx.db.enrollments.update_one(
        {"_id": record["_id"], "state": "processing"}, {"$set": {"state": "open"}}
    )


def samples(ctx, record):
    return ctx.cipher.decrypt(record["samples"], record["_id"])


@router.post("/start")
def start(body: Account, request: Request):
    ctx = request.app.state.ctx
    ctx.require_models()
    if ctx.db.users.find_one({"username": body.username}):
        raise HTTPException(409, "Username unavailable")
    if body.faceConsent and ctx.face.model is None:
        raise HTTPException(503, "Face model unavailable")
    token = secrets.token_urlsafe(32)
    eid = hashlib.sha256(token.encode()).hexdigest()
    record = {
        "_id": eid,
        "username": body.username,
        "displayName": body.displayName,
        "consentAt": now(),
        "faceConsent": body.faceConsent,
        "expiresAt": now() + timedelta(minutes=30),
        "state": "open",
        "samples": ctx.cipher.encrypt(
            {"voices": [], "gestures": [], "qualities": [], "faces": []}, eid
        ),
    }
    ctx.db.enrollments.insert_one(record)
    audit(ctx.db, "ENROLLMENT_STARTED", attempt_id=eid)
    return {"enrollmentToken": token}


@router.post("/challenge/{kind}")
def challenge(kind: str, request: Request, x_enrollment_token: str = Header()):
    ctx = request.app.state.ctx
    record = enrollment(ctx, x_enrollment_token)
    if kind not in ("voice", "gesture", "face"):
        raise HTTPException(404, "Unknown challenge")
    if kind == "face" and not record.get("faceConsent"):
        raise HTTPException(400, "Face consent required")
    return challenges.issue(
        ctx.db,
        record["_id"],
        kind,
        ctx.settings.challenge_seconds,
        deadline=record["expiresAt"],
    )


@router.post("/voice")
def voice(
    request: Request,
    audio: UploadFile = File(),
    challengeId: str = Form(max_length=100),
    nonce: str = Form(max_length=100),
    x_enrollment_token: str = Header(),
):
    ctx = request.app.state.ctx
    ctx.require_models()
    record = enrollment(ctx, x_enrollment_token, True)
    try:
        challenge = challenges.consume(
            ctx.db, record["_id"], "voice", challengeId, nonce
        )
        data = samples(ctx, record)
        if len(data["voices"]) >= 5:
            raise HTTPException(409, "All voice samples already accepted")
        embedding, quality, speech, live, timings = run_voice(
            ctx, audio.file.read(2_000_001), challenge["phrase"]
        )
        if any(
            cosine(embedding, other) < ctx.settings.voice_consistency_threshold
            for other in data["voices"]
        ):
            raise HTTPException(
                400, "Voice samples inconsistent. Use the same speaker and environment."
            )
        data["voices"].append(embedding.tolist())
        data["qualities"].append(quality)
        ctx.db.enrollments.update_one(
            {"_id": record["_id"]},
            {"$set": {"samples": ctx.cipher.encrypt(data, record["_id"])}},
        )
        audit(ctx.db, "VOICE_SAMPLE_ACCEPTED", attempt_id=record["_id"])
        if len(data["voices"]) == 5:
            audit(ctx.db, "VOICE_ENROLLMENT_COMPLETED", attempt_id=record["_id"])
        return {
            "accepted": True,
            "count": len(data["voices"]),
            "quality": quality,
            **speech,
            "expectedPhrase": challenge["phrase"],
            "timings": timings,
        }
    finally:
        unlock(ctx, record)


@router.post("/gesture")
def gesture(body: Gesture, request: Request, x_enrollment_token: str = Header()):
    ctx = request.app.state.ctx
    record = enrollment(ctx, x_enrollment_token, True)
    try:
        challenges.consume(
            ctx.db, record["_id"], "gesture", body.challengeId, body.nonce
        )
        data = samples(ctx, record)
        if len(data["voices"]) != 5 or len(data["gestures"]) >= 3:
            raise HTTPException(
                409, "Complete voice setup first or review completed samples"
            )
        sample = gestures.prepare([f.model_dump() for f in body.frames])
        scores = [
            gestures.similarity(sample["sequence"], g["sequence"])
            for g in data["gestures"]
        ]
        if ("hand" in data and data["hand"] != body.hand) or any(
            s < ctx.settings.gesture_consistency_threshold for s in scores
        ):
            raise HTTPException(
                400, "Gesture samples inconsistent. Repeat the same gesture and hand."
            )
        data["hand"] = body.hand
        data["gestures"].append(sample)
        ctx.db.enrollments.update_one(
            {"_id": record["_id"]},
            {"$set": {"samples": ctx.cipher.encrypt(data, record["_id"])}},
        )
        if len(data["gestures"]) == 3:
            audit(ctx.db, "GESTURE_ENROLLMENT_COMPLETED", attempt_id=record["_id"])
        return {
            "accepted": True,
            "count": len(data["gestures"]),
            "frames": sample["frames"],
            "duration": sample["duration"],
            "consistency": min(scores) if scores else None,
        }
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    finally:
        unlock(ctx, record)


@router.get("/review")
def review(request: Request, x_enrollment_token: str = Header()):
    ctx = request.app.state.ctx
    record = enrollment(ctx, x_enrollment_token)
    data = samples(ctx, record)
    scores = [
        gestures.similarity(a["sequence"], b["sequence"])
        for a, b in combinations(data["gestures"], 2)
    ]
    return {
        "faceSamples": len(data.get("faces", [])),
        "faceRequired": record.get("faceConsent", False),
        "voiceSamples": len(data["voices"]),
        "gestureSamples": len(data["gestures"]),
        "speakerModel": ctx.speaker.model_id,
        "voiceQuality": float(np.mean([q["score"] for q in data["qualities"]]))
        if data["qualities"]
        else None,
        "gestureConsistency": min(scores) if scores else None,
        "encryption": "AES-256-GCM",
    }


@router.post("/complete")
def complete(request: Request, x_enrollment_token: str = Header()):
    ctx = request.app.state.ctx
    record = enrollment(ctx, x_enrollment_token, True)
    try:
        data = samples(ctx, record)
        if len(data["voices"]) != 5 or len(data["gestures"]) != 3:
            raise HTTPException(400, "Five voice and three gesture samples required")
        if record.get("faceConsent") and len(data.get("faces", [])) != 3:
            raise HTTPException(400, "Three face captures required")
        uid = secrets.token_urlsafe(24)
        # Pending users cannot authenticate. Activate only after profile persistence.
        try:
            ctx.db.users.insert_one(
                {
                    "_id": uid,
                    "username": record["username"],
                    "displayName": record["displayName"],
                    "createdAt": now(),
                    "consentAt": record["consentAt"],
                    "status": "pending",
                    "failedAttempts": 0,
                    "voiceFailures": 0,
                    "gestureFailures": 0,
                    "lockedUntil": now(),
                }
            )
        except DuplicateKeyError:
            raise HTTPException(409, "Username unavailable")
        try:
            profile = {
                "voice": normalize(np.mean(data["voices"], axis=0)).tolist(),
                "gestures": data["gestures"],
                "hand": data["hand"],
                "quality": data["qualities"],
                "face": normalize(
                    np.mean([f["embedding"] for f in data["faces"]], axis=0)
                ).tolist()
                if data.get("faces")
                else None,
            }
            ctx.db.biometric_profiles.insert_one(
                {
                    "userId": uid,
                    "encryptedTemplate": ctx.cipher.encrypt(profile, uid),
                    "speakerModelVersion": ctx.speaker.version,
                    "asrModelVersion": ctx.speech.version,
                    "gesturePipelineVersion": gestures.VERSION,
                    "templateVersion": 2,
                    "faceRequired": record.get("faceConsent", False),
                    "faceModelVersion": ctx.face.version
                    if record.get("faceConsent")
                    else None,
                    "createdAt": now(),
                    "updatedAt": now(),
                }
            )
            ctx.db.users.update_one({"_id": uid}, {"$set": {"status": "active"}})
        except Exception:
            ctx.db.biometric_profiles.delete_many({"userId": uid})
            ctx.db.users.delete_one({"_id": uid})
            raise
        ctx.db.audit_events.update_many(
            {"attemptId": record["_id"]}, {"$set": {"userId": uid}}
        )
        ctx.db.enrollments.delete_one({"_id": record["_id"]})
        ctx.db.challenges.delete_many({"owner": record["_id"]})
        audit(ctx.db, "ENROLLMENT_COMPLETED", uid)
        return {"completed": True, "username": record["username"]}
    finally:
        unlock(ctx, record)


@router.post("/face")
def face(body: FaceCapture, request: Request, x_enrollment_token: str = Header()):
    ctx = request.app.state.ctx
    record = enrollment(ctx, x_enrollment_token, True)
    try:
        if not record.get("faceConsent"):
            raise HTTPException(400, "Face consent required")
        challenge = challenges.consume(
            ctx.db, record["_id"], "face", body.challengeId, body.nonce
        )
        data = samples(ctx, record)
        if len(data.get("faces", [])) >= 3:
            raise HTTPException(409, "Face samples already complete")
        result = ctx.face.verify_capture(
            body.frames, challenge["action"], ctx.settings.face_threshold
        )
        if any(
            cosine(result["embedding"], f["embedding"]) < ctx.settings.face_threshold
            for f in data.get("faces", [])
        ):
            raise ValueError("Face samples inconsistent. Use the same person.")
        data.setdefault("faces", []).append(result)
        ctx.db.enrollments.update_one(
            {"_id": record["_id"]},
            {"$set": {"samples": ctx.cipher.encrypt(data, record["_id"])}},
        )
        return {
            "accepted": True,
            "count": len(data["faces"]),
            "quality": result["quality"],
        }
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    finally:
        unlock(ctx, record)
