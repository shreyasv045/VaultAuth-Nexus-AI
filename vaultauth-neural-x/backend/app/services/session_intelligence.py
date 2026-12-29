from datetime import timedelta
from app.database import now
from app.services.audit_service import audit


def update(ctx, user, session, behavior=None, face_absent=False):
    reasons = []
    risk = float(session.get("initialRisk", 0))
    behavior = behavior or session.get("lastBehavior")
    if behavior:
        risk += behavior["anomalyScore"] * 70
        if behavior["status"] == "ANOMALOUS":
            reasons.append("Behavioral deviation from enrolled baseline")
    if face_absent or session.get("faceAbsentCount", 0) >= 3:
        risk += 25
        reasons.append("Repeated face absence")
    if not session.get("knownDeviceFamily", False):
        risk += 5
        reasons.append("Unseen browser/OS family; weak supporting signal only")
    age = (
        now() - session.get("lastReauthentication", session["createdAt"])
    ).total_seconds()
    risk += min(15, age / 3600 * 5)
    risk = round(min(100, risk), 2)
    action = "MONITOR" if risk >= 25 else "ALLOW"
    if risk >= ctx.settings.termination_threshold:
        action = "TERMINATE_SESSION"
    elif risk >= ctx.settings.step_up_threshold or session.get("stepUpRequired"):
        action = "STEP_UP"
    changes = {
        "riskScore": risk,
        "riskLevel": "CRITICAL"
        if action == "TERMINATE_SESSION"
        else "HIGH"
        if action == "STEP_UP"
        else "MEDIUM"
        if risk >= 25
        else "LOW",
        "recommendedAction": action,
        "lastSignalAt": now(),
        "behaviorStatus": behavior["status"] if behavior else "UNAVAILABLE",
        "identityConfidence": round(max(0, 1 - risk / 100), 4),
        "activeAlerts": reasons,
        "monitoringEnabled": session.get("monitoringEnabled", False),
    }
    if behavior:
        changes["lastBehavior"] = behavior
    if action == "STEP_UP":
        changes["stepUpRequired"] = True
        changes["stepUpDeadline"] = session.get("stepUpDeadline") or now() + timedelta(
            seconds=ctx.settings.step_up_grace_seconds
        )
    if action == "TERMINATE_SESSION":
        changes["revoked"] = True
    ctx.db.sessions.update_one(
        {"_id": session["_id"], "revoked": False}, {"$set": changes}
    )
    event = {
        "userId": user["_id"],
        "sessionId": session["_id"],
        "timestamp": now(),
        **changes,
    }
    ctx.db.continuous_auth_events.insert_one(event)
    if action != session.get("recommendedAction") and action in (
        "STEP_UP",
        "TERMINATE_SESSION",
    ):
        ctx.db.security_alerts.insert_one(
            {
                "userId": user["_id"],
                "sessionId": session["_id"],
                "timestamp": now(),
                "type": action,
                "reasons": reasons,
            }
        )
        audit(ctx.db, action, user["_id"], result=action)
    return changes
