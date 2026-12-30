import secrets
from datetime import timedelta
import jwt
from fastapi import HTTPException, Request
from app.database import now
from app.services.audit_service import audit

COOKIE = "vaultauth_session"


def create_session(ctx, user_id, risk, response, request=None):
    sid = secrets.token_urlsafe(32)
    created = now()
    expires = created + timedelta(minutes=ctx.settings.session_minutes)
    from app.services.device_service import metadata

    device = metadata(request.headers.get("user-agent", "")) if request else {}
    known = (
        bool(ctx.db.sessions.find_one({"userId": user_id, "device": device}))
        if device
        else False
    )
    ctx.db.sessions.insert_one(
        {
            "_id": sid,
            "userId": user_id,
            "createdAt": created,
            "expiresAt": expires,
            "riskLevel": risk["riskLevel"],
            "revoked": False,
            "initialRisk": risk.get("riskScore", 0),
            "riskScore": risk.get("riskScore", 0),
            "identityConfidence": risk.get("identityConfidence"),
            "gates": risk.get("gates", {}),
            "recommendedAction": risk.get("recommendedAction", "ALLOW"),
            "monitoringEnabled": False,
            "lastReauthentication": created,
            "behaviorStatus": "UNAVAILABLE",
            "device": device,
            "knownDeviceFamily": known,
            "activeAlerts": [],
        }
    )
    token = jwt.encode(
        {
            "sub": user_id,
            "jti": sid,
            "iat": created,
            "exp": expires,
            "iss": "vaultauth",
            "aud": "vaultauth-web",
        },
        ctx.settings.jwt_secret,
        algorithm="HS256",
    )
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        secure=ctx.settings.cookie_secure,
        samesite="strict",
        max_age=ctx.settings.session_minutes * 60,
        path="/",
    )
    ctx.db.continuous_auth_events.insert_one(
        {
            "userId": user_id,
            "sessionId": sid,
            "timestamp": created,
            "event": "INITIAL_LOGIN",
            "riskScore": risk.get("riskScore"),
            "riskLevel": risk["riskLevel"],
            "identityConfidence": risk.get("identityConfidence"),
            "recommendedAction": risk.get("recommendedAction", "ALLOW"),
        }
    )
    audit(ctx.db, "SESSION_CREATED", user_id)
    return sid


def require_session(request: Request):
    ctx = request.app.state.ctx
    try:
        payload = jwt.decode(
            request.cookies.get(COOKIE, ""),
            ctx.settings.jwt_secret,
            algorithms=["HS256"],
            audience="vaultauth-web",
            issuer="vaultauth",
            options={"require": ["sub", "jti", "iat", "exp"]},
        )
    except jwt.PyJWTError:
        raise HTTPException(401, "A valid session is required")
    session = ctx.db.sessions.find_one(
        {
            "_id": payload["jti"],
            "userId": payload["sub"],
            "revoked": False,
            "expiresAt": {"$gt": now()},
        }
    )
    user = ctx.db.users.find_one({"_id": payload["sub"], "status": "active"})
    if not session or not user:
        raise HTTPException(401, "Session expired or ended")
    if session.get("stepUpDeadline") and session["stepUpDeadline"] <= now():
        ctx.db.sessions.update_one({"_id": session["_id"]}, {"$set": {"revoked": True}})
        raise HTTPException(401, "Step-up deadline expired; session ended")
    allowed = (
        "/session/current",
        "/session/risk",
        "/session/step-up",
        "/events",
        "/sessions/logout",
        "/sessions/me",
    )
    if session.get("stepUpRequired") and not any(
        request.url.path.endswith(path) for path in allowed
    ):
        raise HTTPException(
            403,
            {"code": "STEP_UP_REQUIRED", "message": "Additional verification required"},
        )
    return user, session
