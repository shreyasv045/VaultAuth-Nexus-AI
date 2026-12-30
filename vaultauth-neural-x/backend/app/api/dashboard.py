from app.services.evaluation_service import load_report
from collections import Counter
from fastapi import APIRouter, Request, Response, Depends, HTTPException
from app.security.sessions import require_session, COOKIE
from app.services.audit_service import audit
from app.schemas import DeleteAccount
from app.services.multimodal_fusion_service import LOGIN_RISK_LIMIT

router = APIRouter(tags=["account"])


@router.get("/sessions/me")
def me(identity=Depends(require_session)):
    user, session = identity
    return {
        "username": user["username"],
        "displayName": user["displayName"],
        "session": {
            k: v
            for k, v in session.items()
            if k in ("createdAt", "expiresAt", "riskLevel")
        },
        "sessionId": session["_id"],
    }


@router.post("/sessions/logout")
def logout(request: Request, response: Response, identity=Depends(require_session)):
    user, session = identity
    ctx = request.app.state.ctx
    ctx.db.sessions.update_one({"_id": session["_id"]}, {"$set": {"revoked": True}})
    response.delete_cookie(COOKIE, path="/")
    audit(ctx.db, "SESSION_TERMINATED", user["_id"])
    return {"loggedOut": True}


@router.get("/analytics")
def analytics(request: Request, identity=Depends(require_session)):
    user, _ = identity
    db = request.app.state.ctx.db
    attempts = list(
        db.auth_attempts.find({"userId": user["_id"]}).sort("createdAt", -1).limit(500)
    )
    rows = [
        {
            "attemptId": a["_id"],
            "timestamp": a["createdAt"],
            "result": a["result"],
            "gates": a.get("gates", {}),
            "riskLevel": a.get("riskLevel", "UNASSESSED"),
            "failedStage": a.get("failedStage"),
        }
        for a in attempts
    ]
    events = list(
        db.audit_events.find({"userId": user["_id"]}, {"_id": 0, "userId": 0})
        .sort("timestamp", -1)
        .limit(50)
    )
    completed = [a for a in rows if a["result"] in ("SUCCESS", "FAILED")]
    outcomes = Counter(a["result"] for a in completed)
    daily = {}
    for a in completed:
        key = a["timestamp"].strftime("%Y-%m-%d")
        daily.setdefault(key, {"day": key, "SUCCESS": 0, "FAILED": 0})
        daily[key][a["result"]] += 1
    return {
        "total": len(completed),
        "successes": outcomes["SUCCESS"],
        "failures": outcomes["FAILED"],
        "successRate": outcomes["SUCCESS"] / len(completed) if completed else None,
        "history": rows,
        "events": events,
        "daily": [daily[k] for k in sorted(daily)],
        "failureCategories": dict(
            Counter(a["failedStage"] for a in completed if a["failedStage"])
        ),
        "riskDistribution": dict(Counter(a["riskLevel"] for a in completed)),
        "scope": "Most recent 500 attempts",
    }


@router.delete("/profile")
def delete_profile(
    body: DeleteAccount,
    request: Request,
    response: Response,
    identity=Depends(require_session),
):
    user, _ = identity
    db = request.app.state.ctx.db
    uid = user["_id"]
    # Disable first: interruptions cannot leave a usable account with partial deletion.
    db.users.update_one({"_id": uid}, {"$set": {"status": "deleting"}})
    db.sessions.delete_many({"userId": uid})
    attempts = list(db.auth_attempts.find({"userId": uid}, {"_id": 1}))
    db.challenges.delete_many({"owner": {"$in": [a["_id"] for a in attempts]}})
    for name in (
        "biometric_profiles",
        "auth_attempts",
        "audit_events",
        "behavior_profiles",
        "continuous_auth_events",
        "security_alerts",
    ):
        db[name].delete_many({"userId": uid})
    pending = list(db.enrollments.find({"username": user["username"]}, {"_id": 1}))
    db.challenges.delete_many({"owner": {"$in": [e["_id"] for e in pending]}})
    db.enrollments.delete_many({"username": user["username"]})
    request.app.state.ctx.behavior_cache.pop(uid, None)
    db.challenges.delete_many({"owner": "add-face:" + uid})
    db.users.delete_one({"_id": uid})
    response.delete_cookie(COOKIE, path="/")
    return {"deleted": True}


@router.get("/research")
def research(request: Request, identity=Depends(require_session)):
    ctx = request.app.state.ctx
    if ctx.settings.app_env == "production" or not ctx.settings.research_enabled:
        raise HTTPException(404, "Research view disabled")
    report = None
    note = "Run calibration scripts with labeled validation scores. Metrics are unavailable until independently evaluated."
    try:
        report = load_report(ctx.settings.evaluation_report_path)
        if report:
            note = f"Offline {report.modality} evaluation at the empirical EER operating point. Not live authentication accuracy."
    except (OSError, ValueError):
        note = "Configured evaluation report is unavailable or invalid."
    return {
        "speakerModel": ctx.speaker.model_id,
        "embeddingDimension": 192,
        "gestureAlgorithm": "scale-normalized temporal DTW",
        "thresholds": {
            "voice": ctx.settings.voice_threshold,
            "gesture": ctx.settings.gesture_threshold,
            "liveness": ctx.settings.liveness_threshold,
            "risk": LOGIN_RISK_LIMIT,
            "face": ctx.settings.face_threshold,
        },
        "processingTimes": [
            {"timestamp": a["createdAt"], "timings": a["timings"]}
            for a in ctx.db.auth_attempts.find(
                {"userId": identity[0]["_id"], "timings": {"$exists": True}}
            )
            .sort("createdAt", -1)
            .limit(10)
        ],
        "evaluationSamples": report.genuineCount + report.impostorCount
        if report
        else None,
        "FAR": report.FAR if report else None,
        "FRR": report.FRR if report else None,
        "EER": report.EERApproximate if report else None,
        "note": note,
    }
