import math
import secrets
from datetime import timedelta
from time import perf_counter

from fastapi import APIRouter, File, Form, HTTPException, Request, Response, UploadFile
from pymongo import ReturnDocument

from app.database import now
from app.schemas import FaceCapture, Gesture, Login, RetryFactor
from app.security.sessions import create_session
from app.services import challenge_service as challenges
from app.services import gesture_service as gestures
from app.services.audit_service import audit
from app.services.face_service import FaceVerificationError
from app.services.multimodal_fusion_service import evaluate as fusion
from app.services.risk_engine import gates_pass
from app.services.voice_pipeline import run_voice
from app.utils.similarity import cosine

router = APIRouter(prefix="/auth", tags=["authentication"])


def raise_if_locked(ctx, user_id):
    user = ctx.db.users.find_one({"_id": user_id, "status": "active"})
    if user and user.get("lockedUntil", now()) > now():
        seconds = max(1, math.ceil((user["lockedUntil"] - now()).total_seconds()))
        raise HTTPException(
            429,
            {
                "code": "ACCOUNT_COOLDOWN",
                "message": "Too many unsuccessful attempts. Please wait before trying again.",
                "retryAfterSeconds": seconds,
            },
            headers={"Retry-After": str(seconds)},
        )


def claim(ctx, aid, state):
    attempt = ctx.db.auth_attempts.find_one_and_update(
        {"_id": aid, "state": state, "expiresAt": {"$gt": now()}},
        {"$set": {"state": "processing"}},
        return_document=ReturnDocument.BEFORE,
    )
    if not attempt:
        raise HTTPException(400, "Attempt invalid or expired. Start again.")
    user = ctx.db.users.find_one({"_id": attempt["userId"], "status": "active"})
    if not user:
        fail(ctx, attempt, "account")
        raise HTTPException(401, "Authentication unavailable. Retry later.")
    if user.get("lockedUntil", now()) > now():
        # Requests already in flight must not extend an existing cooldown.
        ctx.db.auth_attempts.update_one(
            {"_id": aid},
            {
                "$set": {
                    "state": "failed",
                    "result": "FAILED",
                    "failedStage": "account",
                    "finishedAt": now(),
                }
            },
        )
        raise_if_locked(ctx, user["_id"])
    return attempt, user


def fail(ctx, attempt, stage):
    changed = ctx.db.auth_attempts.update_one(
        {"_id": attempt["_id"], "state": {"$nin": ["failed", "complete"]}},
        {
            "$set": {
                "state": "failed",
                "result": "FAILED",
                "failedStage": stage,
                "finishedAt": now(),
            }
        },
    )
    if not changed.modified_count:
        return
    if attempt.get("stepUpSession"):
        ctx.db.sessions.update_one(
            {"_id": attempt["stepUpSession"], "userId": attempt["userId"]},
            {"$set": {"revoked": True}},
        )
        audit(
            ctx.db,
            "STEP_UP_FAILED_SESSION_TERMINATED",
            attempt["userId"],
            attempt["_id"],
            "FAILED",
        )
    counter = {"gesture": "gestureFailures", "face": "faceFailures"}.get(
        attempt["state"], "voiceFailures"
    )
    user = ctx.db.users.find_one_and_update(
        {"_id": attempt["userId"]},
        {"$inc": {"failedAttempts": 1, counter: 1}},
        return_document=ReturnDocument.AFTER,
    )
    if user and user[counter] >= ctx.settings.lockout_failures:
        # Start one cooldown per failure window; both factors get fresh budgets
        # afterwards. Keep the total failure count for risk scoring and auditing.
        locked = ctx.db.users.update_one(
            {"_id": user["_id"], "lockedUntil": {"$lte": now()}},
            {
                "$set": {
                    "lockedUntil": now()
                    + timedelta(seconds=ctx.settings.lockout_seconds),
                    "voiceFailures": 0,
                    "gestureFailures": 0,
                    "faceFailures": 0,
                }
            },
        )
        if locked.modified_count:
            audit(ctx.db, "ACCOUNT_LOCKED", user["_id"], attempt["_id"])
    audit(
        ctx.db,
        "AUTH_FAILURE",
        attempt["userId"],
        attempt["_id"],
        "FAILED",
        {"stage": stage},
    )


def retry_detail(ctx, attempt, detail, eligible=True):
    """Offer a one-use retry capability without extending passed-factor validity."""
    if not eligible or attempt.get("stepUpSession") or attempt["expiresAt"] <= now():
        return detail
    token = secrets.token_urlsafe(32)
    updated = ctx.db.auth_attempts.update_one(
        {"_id": attempt["_id"], "state": "failed", "expiresAt": {"$gt": now()}},
        {
            "$set": {
                "state": "retry_pending",
                "retryToken": token,
                "retryModality": attempt["state"],
            }
        },
    )
    if updated.modified_count:
        detail["retry"] = {
            "modality": attempt["state"],
            "token": token,
            "expiresAt": attempt["expiresAt"].isoformat(),
        }
    return detail


@router.post("/{attempt_id}/retry")
def retry_factor(attempt_id: str, body: RetryFactor, request: Request):
    ctx = request.app.state.ctx
    attempt = ctx.db.auth_attempts.find_one_and_update(
        {
            "_id": attempt_id,
            "state": "retry_pending",
            "retryToken": body.retryToken,
            "expiresAt": {"$gt": now()},
        },
        {"$set": {"state": "issuing"}, "$unset": {"retryToken": ""}},
        return_document=ReturnDocument.BEFORE,
    )
    if not attempt:
        raise HTTPException(
            400, "Retry invalid or expired. Start a fresh login attempt."
        )
    try:
        user = ctx.db.users.find_one({"_id": attempt["userId"], "status": "active"})
        if not user:
            raise HTTPException(401, "Authentication unavailable.")
        raise_if_locked(ctx, user["_id"])
        modality = attempt["retryModality"]
        required = ["voice", "phrase", "voiceLiveness"]
        profile = ctx.db.biometric_profiles.find_one({"userId": user["_id"]})
        if not profile or modality not in ("face", "gesture"):
            raise HTTPException(400, "Start a fresh login attempt.")
        if modality == "gesture" and profile.get("faceRequired"):
            required += ["face", "faceLiveness"]
        if not all(attempt.get("gates", {}).get(gate) for gate in required):
            raise HTTPException(400, "Required verification missing. Start again.")
        ctx.db.challenges.update_many(
            {"owner": attempt_id, "kind": modality, "used": False},
            {"$set": {"used": True}},
        )
        challenge = challenges.issue(
            ctx.db,
            attempt_id,
            modality,
            ctx.settings.challenge_seconds,
            deadline=attempt["expiresAt"],
        )
        ctx.db.auth_attempts.update_one(
            {"_id": attempt_id, "state": "issuing"},
            {
                "$set": {"state": modality, "result": "PENDING"},
                "$unset": {"finishedAt": "", "failedStage": "", "retryModality": ""},
            },
        )
        audit(
            ctx.db,
            "AUTH_FACTOR_RETRY",
            user["_id"],
            attempt_id,
            metadata={"modality": modality},
        )
        return {"modality": modality, "challenge": challenge, "gates": attempt["gates"]}
    except Exception:
        ctx.db.auth_attempts.update_one(
            {"_id": attempt_id, "state": "issuing"},
            {"$set": {"state": "failed", "result": "FAILED", "finishedAt": now()}},
        )
        raise


@router.post("/challenge")
def start(body: Login, request: Request):
    return begin_attempt(body, request)


def begin_attempt(body: Login, request: Request, *, step_up_session=None):
    ctx = request.app.state.ctx
    ctx.require_models()
    user = ctx.db.users.find_one({"username": body.username, "status": "active"})
    if not user:
        raise HTTPException(
            401, "Authentication unavailable. Check your details or retry later."
        )
    raise_if_locked(ctx, user["_id"])
    profile = ctx.db.biometric_profiles.find_one({"userId": user["_id"]})
    if not profile:
        raise HTTPException(503, "Biometric profile unavailable.")
    if profile.get("faceRequired") and (
        ctx.face.model is None or profile.get("faceModelVersion") != ctx.face.version
    ):
        raise HTTPException(
            503, "Required face model unavailable or template migration required"
        )
    deadline = now() + timedelta(minutes=3)
    if step_up_session:
        deadline = min(
            deadline,
            step_up_session["expiresAt"],
            step_up_session.get("stepUpDeadline", deadline),
        )
    aid = secrets.token_urlsafe(32)
    ctx.db.auth_attempts.insert_one(
        {
            "_id": aid,
            "userId": user["_id"],
            "createdAt": now(),
            "expiresAt": deadline,
            **({"stepUpSession": step_up_session["_id"]} if step_up_session else {}),
            "state": "voice",
            "result": "PENDING",
            "gates": {},
        }
    )
    audit(ctx.db, "AUTH_STARTED", user["_id"], aid)
    return {
        "attemptId": aid,
        **challenges.issue(
            ctx.db, aid, "voice", ctx.settings.challenge_seconds, deadline=deadline
        ),
    }


@router.post("/{attempt_id}/voice")
def voice(
    attempt_id: str,
    request: Request,
    audio: UploadFile = File(),
    challengeId: str = Form(max_length=100),
    nonce: str = Form(max_length=100),
):
    ctx = request.app.state.ctx
    ctx.require_models()
    attempt, user = claim(ctx, attempt_id, "voice")
    stage = "challenge"
    try:
        challenge = challenges.consume(ctx.db, attempt_id, "voice", challengeId, nonce)
        stage = "voice"
        embedding, quality, speech, live, timings = run_voice(
            ctx, audio.file.read(2_000_001), challenge["phrase"]
        )
        profile = ctx.db.biometric_profiles.find_one({"userId": user["_id"]})
        stored = ctx.cipher.decrypt(profile["encryptedTemplate"], user["_id"])
        score = cosine(embedding, stored["voice"])
        if score < ctx.settings.voice_threshold:
            raise HTTPException(401, "Voice verification unsuccessful")
        face_required = profile.get("faceRequired", False)
        if face_required and (
            ctx.face.model is None
            or profile.get("faceModelVersion") != ctx.face.version
        ):
            raise HTTPException(
                503, "Face model unavailable or template migration required"
            )
        next_kind = "face" if face_required else "gesture"
        gates = {"voice": True, "phrase": True, "voiceLiveness": True}
        ctx.db.auth_attempts.update_one(
            {"_id": attempt_id, "state": "processing"},
            {
                "$set": {
                    "state": next_kind,
                    "gates": gates,
                    "signals": [
                        score,
                        speech["phraseMatchConfidence"],
                        live["livenessScore"],
                    ],
                    "audioQuality": quality["score"],
                    "timings": timings,
                }
            },
        )
        audit(ctx.db, "VOICE_CHALLENGE_PASSED", user["_id"], attempt_id, "PASS")
        return {
            "gates": gates,
            "antiSpoofModelAvailable": ctx.antispoof.model is not None,
            "nextModality": next_kind,
            (
                "faceChallenge" if face_required else "gestureChallenge"
            ): challenges.issue(
                ctx.db,
                attempt_id,
                next_kind,
                ctx.settings.challenge_seconds,
                deadline=attempt["expiresAt"],
            ),
        }
    except HTTPException as exc:
        if "Spoken" in str(exc.detail):
            stage = "phrase"
        elif "liveness" in str(exc.detail):
            stage = "voiceLiveness"
        elif "quality" in str(exc.detail):
            stage = "audio"
        fail(ctx, attempt, stage)
        raise_if_locked(ctx, attempt["userId"])
        raise HTTPException(
            exc.status_code,
            "Challenge invalid or expired. Start again."
            if stage == "challenge"
            else "Voice verification unsuccessful. Please retry.",
        )
    except Exception:
        fail(ctx, attempt, stage)
        raise


@router.post("/{attempt_id}/gesture")
def gesture(attempt_id: str, body: Gesture, request: Request, response: Response):
    ctx = request.app.state.ctx
    attempt, user = claim(ctx, attempt_id, "gesture")
    stage = "challenge"
    started = perf_counter()
    try:
        challenge = challenges.consume(
            ctx.db, attempt_id, "gesture", body.challengeId, body.nonce
        )
        stage = "gesture"
        frames = [f.model_dump() for f in body.frames]
        sample = gestures.prepare(gestures.identity_segment(frames))
        profile = ctx.db.biometric_profiles.find_one({"userId": user["_id"]})
        stored = ctx.cipher.decrypt(profile["encryptedTemplate"], user["_id"])
        if profile.get("faceRequired") and not attempt.get("gates", {}).get(
            "faceLiveness"
        ):
            raise ValueError("Required face verification missing")
        score = min(
            gestures.similarity(sample["sequence"], g["sequence"])
            for g in stored["gestures"]
        )
        if body.hand != stored["hand"] or score < ctx.settings.gesture_threshold:
            raise ValueError("Gesture identity failed")
        stage = "gestureLiveness"
        motion_error = gestures.motion_error(frames, challenge["direction"])
        if motion_error:
            raise ValueError(motion_error)
        gates = {**attempt["gates"], "gesture": True, "gestureLiveness": True}
        stage = "risk"
        signals = dict(zip(("voice", "phrase", "voiceLiveness"), attempt["signals"]))
        signals.update(
            {
                "gesture": score,
                "gestureLiveness": 1,
                "audioQuality": attempt["audioQuality"],
                "face": attempt.get("faceScore"),
                "faceLiveness": 1 if gates.get("faceLiveness") else None,
            }
        )
        required = ["voice", "phrase", "voiceLiveness", "gesture", "gestureLiveness"]
        if profile.get("faceRequired"):
            required.extend(["face", "faceLiveness"])
        risk = fusion(signals, gates, required, user["failedAttempts"])
        if not gates_pass(gates) or not risk["decision"]:
            raise ValueError("Mandatory gates or risk failed")
        if attempt["expiresAt"] <= now():
            raise ValueError("Attempt expired during verification")
        # Re-read account status before granting a session.
        if not ctx.db.users.find_one(
            {"_id": user["_id"], "status": "active", "lockedUntil": {"$lte": now()}}
        ):
            raise ValueError("Account unavailable")
        if attempt.get("stepUpSession"):
            old = ctx.db.sessions.find_one(
                {
                    "_id": attempt["stepUpSession"],
                    "userId": user["_id"],
                    "revoked": False,
                    "expiresAt": {"$gt": now()},
                }
            )
            if not old or (
                old.get("stepUpDeadline") and old["stepUpDeadline"] <= now()
            ):
                raise ValueError("Step-up session expired")
            rotated = ctx.db.sessions.update_one(
                {
                    "_id": old["_id"],
                    "revoked": False,
                    "expiresAt": {"$gt": now()},
                    "$or": [
                        {"stepUpDeadline": {"$exists": False}},
                        {"stepUpDeadline": {"$gt": now()}},
                    ],
                },
                {"$set": {"revoked": True}},
            )
            if not rotated.modified_count:
                raise ValueError("Step-up session already ended")
            audit(ctx.db, "STEP_UP_COMPLETED", user["_id"], attempt_id, "PASS")
        risk["gates"] = gates
        sid = create_session(ctx, user["_id"], risk, response, request)
        ctx.db.auth_attempts.update_one(
            {"_id": attempt_id, "state": "processing"},
            {
                "$set": {
                    "state": "complete",
                    "result": "SUCCESS",
                    "gates": gates,
                    "riskLevel": risk["riskLevel"],
                    "decisionDetails": risk,
                    "modalityScores": signals,
                    "finishedAt": now(),
                    "timings.gestureMs": round((perf_counter() - started) * 1000, 2),
                }
            },
        )
        ctx.db.users.update_one(
            {"_id": user["_id"]},
            {
                "$set": {
                    "failedAttempts": 0,
                    "voiceFailures": 0,
                    "gestureFailures": 0,
                    "faceFailures": 0,
                }
            },
        )
        audit(ctx.db, "GESTURE_VERIFIED", user["_id"], attempt_id, "PASS")
        audit(ctx.db, "AUTH_SUCCESS", user["_id"], attempt_id, "SUCCESS")
        return {
            "authenticationSuccess": True,
            "gates": gates,
            "riskLevel": risk["riskLevel"],
            "sessionId": sid,
        }
    except (ValueError, HTTPException) as exc:
        fail(ctx, attempt, stage)
        raise_if_locked(ctx, attempt["userId"])
        message = "Gesture verification unsuccessful. Repeat your enrolled gesture with the same hand."
        if stage == "gestureLiveness" and isinstance(exc, ValueError):
            message = str(exc)
        elif stage == "challenge":
            message = "Gesture challenge expired or invalid. Please retry."
        raise HTTPException(
            401,
            retry_detail(
                ctx,
                attempt,
                {"message": message},
                eligible=stage in ("challenge", "gesture", "gestureLiveness"),
            ),
        )
    except Exception:
        fail(ctx, attempt, stage)
        raise


@router.post("/{attempt_id}/face")
def face(attempt_id: str, body: FaceCapture, request: Request):
    ctx = request.app.state.ctx
    attempt, user = claim(ctx, attempt_id, "face")
    try:
        challenge = challenges.consume(
            ctx.db, attempt_id, "face", body.challengeId, body.nonce
        )
        profile = ctx.db.biometric_profiles.find_one({"userId": user["_id"]})
        if profile.get("faceModelVersion") != ctx.face.version:
            raise HTTPException(409, "Face template migration required")
        stored = ctx.cipher.decrypt(profile["encryptedTemplate"], user["_id"])
        result = ctx.face.verify_capture(
            body.frames,
            challenge["action"],
            ctx.settings.face_threshold,
            stored["face"],
        )
        gates = {**attempt["gates"], "face": True, "faceLiveness": True}
        ctx.db.auth_attempts.update_one(
            {"_id": attempt_id, "state": "processing"},
            {
                "$set": {
                    "state": "gesture",
                    "gates": gates,
                    "faceScore": result["score"],
                }
            },
        )
        audit(ctx.db, "FACE_VERIFIED", user["_id"], attempt_id, "PASS")
        return {
            "gates": gates,
            "gestureChallenge": challenges.issue(
                ctx.db,
                attempt_id,
                "gesture",
                ctx.settings.challenge_seconds,
                deadline=attempt["expiresAt"],
            ),
        }
    except (ValueError, HTTPException) as exc:
        code = (
            exc.code
            if isinstance(exc, FaceVerificationError)
            else "FACE_CHALLENGE"
            if isinstance(exc, HTTPException)
            else "FACE_VERIFICATION"
        )
        ctx.db.auth_attempts.update_one(
            {"_id": attempt_id}, {"$set": {"faceFailureCode": code}}
        )
        fail(ctx, attempt, "face")
        raise_if_locked(ctx, user["_id"])
        status = exc.status_code if isinstance(exc, HTTPException) else 401
        message = (
            str(exc)
            if isinstance(exc, FaceVerificationError)
            else str(exc.detail)
            if isinstance(exc, HTTPException)
            else "Face verification unsuccessful. Use your enrolled face and start facing straight ahead."
        )
        raise HTTPException(
            status,
            retry_detail(
                ctx,
                attempt,
                {"code": code, "message": message},
                eligible=status not in (409, 503),
            ),
        )
    except Exception:
        fail(ctx, attempt, "face")
        raise
