import asyncio
import json
from datetime import timedelta
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool
from pydantic import Field
from app.database import now
from app.schemas import StrictModel, FaceCapture, Gesture
from app.security.sessions import require_session
from app.services import behavior_service as behavior
from app.services import challenge_service as challenges
from app.services.session_intelligence import update
from app.services.audit_service import audit
from app.utils.similarity import normalize

router = APIRouter(tags=["X2 intelligence"])


class BehaviorWindow(StrictModel):
    keyHoldMs: float = Field(ge=0, le=10000)
    keyIntervalMs: float = Field(ge=0, le=10000)
    typingRate: float = Field(ge=0, le=50)
    correctionRatio: float = Field(ge=0, le=1)
    mouseSpeed: float = Field(ge=0, le=100000)
    mouseAcceleration: float = Field(ge=0, le=1000000)
    mouseCurvature: float = Field(ge=0, le=4)
    clickIntervalMs: float = Field(ge=0, le=60000)
    keyCount: int = Field(ge=0, le=3000)
    mouseCount: int = Field(ge=0, le=10000)
    durationSeconds: float = Field(ge=10, le=120)


class Consent(StrictModel):
    enabled: bool


class MonitoringConsent(Consent):
    # Scope navigation cleanup to the activation that page owns.
    activation: str | None = Field(default=None, min_length=16, max_length=80)


@router.get("/session/current")
def current(identity=Depends(require_session)):
    user, session = identity
    return {
        "username": user["username"],
        "session": {k: v for k, v in session.items() if k not in ("_id", "userId")},
        "confidenceKind": "uncalibrated risk-derived index",
    }


@router.get("/session/risk")
def timeline(request: Request, identity=Depends(require_session)):
    user, session = identity
    return list(
        request.app.state.ctx.db.continuous_auth_events.find(
            {"userId": user["_id"], "sessionId": session["_id"]},
            {"_id": 0, "userId": 0, "sessionId": 0},
        )
        .sort("timestamp", -1)
        .limit(200)
    )


@router.post("/session/monitoring")
def monitoring(
    body: MonitoringConsent, request: Request, identity=Depends(require_session)
):
    user, session = identity
    ctx = request.app.state.ctx
    query = {"_id": session["_id"], "revoked": False}
    if body.activation and not body.enabled:
        query["monitoringActivation"] = body.activation
    changes = {
        "monitoringEnabled": body.enabled,
        "monitoringConsentAt": now(),
        "monitoringActivation": body.activation if body.enabled else None,
    }
    if not ctx.db.sessions.update_one(query, {"$set": changes}).matched_count:
        raise HTTPException(409, "Monitoring activation changed.")
    audit(
        request.app.state.ctx.db,
        "MONITORING_ENABLED" if body.enabled else "MONITORING_DISABLED",
        user["_id"],
    )
    return {
        "enabled": body.enabled,
        "intervalSeconds": ctx.settings.continuous_interval_seconds,
    }


@router.post("/behavior/enrollment/start")
def behavior_start(body: Consent, request: Request, identity=Depends(require_session)):
    user, _ = identity
    ctx = request.app.state.ctx
    if not body.enabled:
        raise HTTPException(400, "Explicit behavior consent required")
    if ctx.db.behavior_profiles.find_one({"userId": user["_id"], "ready": True}):
        raise HTTPException(
            409,
            "Delete the existing behavioral baseline in Privacy before re-enrollment",
        )
    ctx.db.behavior_profiles.update_one(
        {"userId": user["_id"]},
        {
            "$setOnInsert": {
                "consentAt": now(),
                "ready": False,
                "version": 1,
                "encryptedWindows": ctx.cipher.encrypt([], user["_id"]),
            }
        },
        upsert=True,
    )
    return {"requiredWindows": 20, "minimumWindowSeconds": 10}


def valid_window(body):
    if body.keyCount < 5 or body.mouseCount < 20:
        raise HTTPException(
            400,
            "Use both keyboard and pointer during this sample; no typed content is collected",
        )


@router.post("/behavior/enrollment/sample")
def behavior_sample(
    body: BehaviorWindow, request: Request, identity=Depends(require_session)
):
    valid_window(body)
    user, _ = identity
    ctx = request.app.state.ctx
    record = ctx.db.behavior_profiles.find_one({"userId": user["_id"], "ready": False})
    if not record:
        raise HTTPException(409, "Start behavioral enrollment first")
    if (
        record.get("lastSampleAt")
        and (now() - record["lastSampleAt"]).total_seconds() < 10
    ):
        raise HTTPException(
            429, "Collect a fresh behavior window", headers={"Retry-After": "10"}
        )
    windows = ctx.cipher.decrypt(record["encryptedWindows"], user["_id"])
    windows.append(body.model_dump())
    ready = len(windows) >= 20
    result = ctx.db.behavior_profiles.update_one(
        {"_id": record["_id"], "version": record["version"]},
        {
            "$set": {
                "encryptedWindows": ctx.cipher.encrypt(windows, user["_id"]),
                "ready": ready,
                "lastSampleAt": now(),
            },
            "$inc": {"version": 1},
        },
    )
    if not result.modified_count:
        raise HTTPException(409, "Concurrent sample; retry")
    if ready:
        ctx.behavior_cache[user["_id"]] = behavior.fit(windows)
    return {"count": len(windows), "ready": ready}


@router.post("/session/signals")
def signals(body: BehaviorWindow, request: Request, identity=Depends(require_session)):
    user, session = identity
    ctx = request.app.state.ctx
    if not session.get("monitoringEnabled"):
        raise HTTPException(403, "Continuous monitoring requires explicit opt-in")
    if (
        session.get("lastBehaviorAt")
        and (now() - session["lastBehaviorAt"]).total_seconds()
        < ctx.settings.continuous_interval_seconds
    ):
        raise HTTPException(
            429,
            "Wait for the next monitoring interval",
            headers={"Retry-After": str(ctx.settings.continuous_interval_seconds)},
        )
    result = None
    record = ctx.db.behavior_profiles.find_one({"userId": user["_id"], "ready": True})
    if record and body.keyCount >= 5 and body.mouseCount >= 20:
        if user["_id"] not in ctx.behavior_cache:
            ctx.behavior_cache[user["_id"]] = behavior.fit(
                ctx.cipher.decrypt(record["encryptedWindows"], user["_id"])
            )
        result = behavior.evaluate(ctx.behavior_cache[user["_id"]], body.model_dump())
    return update(ctx, user, session, result, behavior_window=True)


@router.post("/session/step-up")
def step_up(request: Request, identity=Depends(require_session)):
    from app.api.auth import begin_attempt
    from app.schemas import Login

    user, session = identity
    ctx = request.app.state.ctx
    result = begin_attempt(
        Login(username=user["username"]), request, step_up_session=session
    )
    audit(ctx.db, "STEP_UP_STARTED", user["_id"], result["attemptId"])
    return result


@router.get("/privacy/status")
def privacy(request: Request, identity=Depends(require_session)):
    user, _ = identity
    ctx = request.app.state.ctx
    profile = ctx.db.biometric_profiles.find_one({"userId": user["_id"]}) or {}
    b = ctx.db.behavior_profiles.find_one({"userId": user["_id"]})
    return {
        "voice": bool(profile),
        "gesture": bool(profile),
        "face": profile.get("faceRequired", False),
        "behavior": bool(b),
        "behaviorReady": bool(b and b.get("ready")),
        "rawAudioRetention": False,
        "rawVideoRetention": False,
        "encryption": "AES-256-GCM",
        "templateVersion": profile.get("templateVersion"),
        "faceModelVersion": profile.get("faceModelVersion"),
        "behaviorSamples": len(ctx.cipher.decrypt(b["encryptedWindows"], user["_id"]))
        if b
        else 0,
    }


@router.delete("/privacy/behavior")
def delete_behavior(request: Request, identity=Depends(require_session)):
    user, _ = identity
    ctx = request.app.state.ctx
    if request.headers.get("X-Confirm-Delete") != "DELETE BEHAVIOR":
        raise HTTPException(400, "Explicit confirmation required")
    ctx.db.behavior_profiles.delete_many({"userId": user["_id"]})
    ctx.behavior_cache.pop(user["_id"], None)
    ctx.db.sessions.update_many(
        {"userId": user["_id"]},
        {
            "$set": {"monitoringEnabled": False, "behaviorStatus": "UNAVAILABLE"},
            "$unset": {"lastBehavior": "", "lastBehaviorAt": ""},
        },
    )
    return {"deleted": True}


@router.post("/profile/face/challenge")
def add_face_challenge(
    body: Consent, request: Request, identity=Depends(require_session)
):
    user, _ = identity
    ctx = request.app.state.ctx
    if not body.enabled or ctx.face.model is None:
        raise HTTPException(400, "Face consent and a ready face model are required")
    profile = ctx.db.biometric_profiles.find_one({"userId": user["_id"]})
    if profile.get("faceRequired"):
        raise HTTPException(409, "Face is already enrolled")
    return challenges.issue(
        ctx.db, "add-face:" + user["_id"], "face", ctx.settings.challenge_seconds
    )


@router.post("/profile/face")
def add_face(body: FaceCapture, request: Request, identity=Depends(require_session)):
    user, session = identity
    ctx = request.app.state.ctx
    owner = "add-face:" + user["_id"]
    ch = challenges.consume(ctx.db, owner, "face", body.challengeId, body.nonce)
    profile = ctx.db.biometric_profiles.find_one(
        {"userId": user["_id"], "faceRequired": {"$ne": True}}
    )
    if not profile:
        raise HTTPException(409, "Face is already enrolled")
    try:
        result = ctx.face.verify_capture(
            body.frames, ch["action"], ctx.settings.face_threshold
        )
        stored = ctx.cipher.decrypt(profile["encryptedTemplate"], user["_id"])
        samples = stored.get("faceEnrollment", [])
        from app.utils.similarity import cosine

        if any(
            cosine(result["embedding"], item) < ctx.settings.face_threshold
            for item in samples
        ):
            raise ValueError("Use the same face for all samples")
        samples.append(result["embedding"])
        stored["faceEnrollment"] = samples
        complete = len(samples) >= 3
        if complete:
            stored["face"] = normalize(np.mean(samples, axis=0)).tolist()
            del stored["faceEnrollment"]
        changed = ctx.db.biometric_profiles.update_one(
            {"_id": profile["_id"], "updatedAt": profile["updatedAt"]},
            {
                "$set": {
                    "encryptedTemplate": ctx.cipher.encrypt(stored, user["_id"]),
                    "faceRequired": complete,
                    "faceModelVersion": ctx.face.version,
                    "templateVersion": 2,
                    "updatedAt": now(),
                    "faceConsentAt": now(),
                }
            },
        )
        if not changed.modified_count:
            raise HTTPException(409, "Concurrent enrollment update; retry")
        if complete:
            ctx.db.sessions.update_many(
                {"userId": user["_id"], "_id": {"$ne": session["_id"]}},
                {"$set": {"revoked": True}},
            )
        return {
            "count": len(samples),
            "complete": complete,
            "quality": result["quality"],
        }
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/security-dashboard")
def dashboard(request: Request, identity=Depends(require_session)):
    user, _ = identity
    db = request.app.state.ctx.db
    uid = user["_id"]
    return {
        "scope": "Your account only",
        "activeSessions": db.sessions.count_documents(
            {"userId": uid, "revoked": False, "expiresAt": {"$gt": now()}}
        ),
        "successfulAuthentications": db.auth_attempts.count_documents(
            {"userId": uid, "result": "SUCCESS"}
        ),
        "failedAuthentications": db.auth_attempts.count_documents(
            {"userId": uid, "result": "FAILED"}
        ),
        "stepUpEvents": db.audit_events.count_documents(
            {"userId": uid, "eventType": "STEP_UP"}
        ),
        "highRiskSessions": db.sessions.count_documents(
            {
                "userId": uid,
                "revoked": False,
                "riskLevel": {"$in": ["HIGH", "CRITICAL"]},
                "expiresAt": {"$gt": now()},
            }
        ),
        "lockedAccounts": int(user.get("lockedUntil", now()) > now()),
        "antiSpoofAlerts": db.security_alerts.count_documents(
            {"userId": uid, "stage": "voiceLiveness"}
        ),
        "behavioralAnomalies": db.continuous_auth_events.count_documents(
            {"userId": uid, "behaviorStatus": "ANOMALOUS"}
        ),
        "alerts": list(
            db.security_alerts.find({"userId": uid}, {"_id": 0, "userId": 0})
            .sort("timestamp", -1)
            .limit(50)
        ),
    }


@router.get("/events")
async def events(request: Request, identity=Depends(require_session)):
    user, session = identity

    async def stream():
        seen = now() - timedelta(seconds=1)
        for _ in range(60):
            if await request.is_disconnected():
                break
            try:
                await run_in_threadpool(require_session, request)
            except HTTPException:
                yield "event: session-ended\ndata: {}\n\n"
                break
            rows = await run_in_threadpool(
                lambda: list(
                    request.app.state.ctx.db.audit_events.find(
                        {"userId": user["_id"], "timestamp": {"$gt": seen}},
                        {"_id": 0, "userId": 0},
                    )
                    .sort("timestamp", 1)
                    .limit(100)
                )
            )
            for row in rows:
                seen = max(seen, row["timestamp"])
                yield "data: " + json.dumps(jsonable_encoder(row)) + "\n\n"
            yield ": heartbeat\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


def require_research(ctx):
    if ctx.settings.app_env == "production" or not ctx.settings.research_enabled:
        raise HTTPException(404, "Research view disabled")


@router.get("/explanations")
def explanations(request: Request, identity=Depends(require_session)):
    ctx = request.app.state.ctx
    if ctx.settings.app_env == "production" or not ctx.settings.research_enabled:
        return []
    return [
        {
            "timestamp": row["createdAt"],
            "result": row["result"],
            "failedStage": row.get("failedStage"),
            "decisionDetails": row.get("decisionDetails"),
        }
        for row in ctx.db.auth_attempts.find({"userId": identity[0]["_id"]})
        .sort("createdAt", -1)
        .limit(30)
    ]


class EvaluationInput(StrictModel):
    labels: list[int] = Field(min_length=2, max_length=10000)
    scores: list[float] = Field(min_length=2, max_length=10000)
    threshold: float = Field(default=0.5, ge=0, le=1)


@router.post("/security-lab/evaluate")
def lab(body: EvaluationInput, request: Request, identity=Depends(require_session)):
    require_research(request.app.state.ctx)
    from app.services.evaluation_metrics import metrics

    try:
        return metrics(body.labels, body.scores, body.threshold)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


class Presence(StrictModel):
    image: str = Field(min_length=10, max_length=140000)
    consent: bool


@router.post("/session/presence")
def presence(body: Presence, request: Request, identity=Depends(require_session)):
    user, session = identity
    ctx = request.app.state.ctx
    if not body.consent or not session.get("monitoringEnabled"):
        raise HTTPException(
            403, "Face presence requires explicit consent and active monitoring"
        )
    if ctx.face.model is None:
        raise HTTPException(503, "Face presence model unavailable")
    if (
        session.get("lastPresenceAt")
        and (now() - session["lastPresenceAt"]).total_seconds() < 20
    ):
        raise HTTPException(429, "Wait before checking presence again")
    try:
        ctx.face.sample(body.image)
        absent = 0
    except ValueError:
        absent = session.get("faceAbsentCount", 0) + 1
    result = update(ctx, user, session, presence_count=absent)
    return {
        "presence": "ABSENT_OR_LOW_QUALITY" if absent else "PRESENT",
        "consecutiveAbsences": absent,
        **result,
    }


class FusionInput(StrictModel):
    features: list[float] = Field(min_length=7, max_length=7)


@router.post("/research/fusion")
def research_fusion(
    body: FusionInput, request: Request, identity=Depends(require_session)
):
    ctx = request.app.state.ctx
    require_research(ctx)
    if ctx.learned_fusion is None:
        raise HTTPException(503, "Trained fusion checkpoint unavailable")
    if any(x < 0 or x > 1 for x in body.features):
        raise HTTPException(400, "Features must be normalized to [0,1]")
    raw = float(ctx.learned_fusion.predict([body.features])[0])
    probability = float(1 / (1 + np.exp(-np.clip(raw, -80, 80))))
    return {
        "identityProbability": probability,
        "attackProbability": 1 - probability,
        "source": "trained checkpoint",
        "calibration": "Requires independent calibration",
        "affectsAuthentication": False,
    }


@router.post("/research/gesture-embedding")
def research_gesture(
    body: Gesture, request: Request, identity=Depends(require_session)
):
    ctx = request.app.state.ctx
    require_research(ctx)
    if ctx.learned_gesture is None:
        raise HTTPException(503, "Trained gesture checkpoint unavailable")
    from app.services.research_models import gesture_features

    try:
        features = gesture_features([f.model_dump() for f in body.frames])
    except ValueError as exc:
        raise HTTPException(400, "Invalid temporal landmarks") from exc
    embedding = ctx.learned_gesture.predict(features[None])[0]
    return {
        "embedding": embedding.tolist(),
        "dimension": len(embedding),
        "affectsAuthentication": False,
    }
