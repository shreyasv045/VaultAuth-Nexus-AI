import hashlib
import time
from datetime import timedelta
from fastapi.responses import JSONResponse
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError
from app.database import now


class BodyLimitMiddleware:
    def __init__(self, app, max_bytes=2_500_000):
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        # Buffer with a strict bound, including chunked requests, before multipart parsing.
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > self.max_bytes:
                return await JSONResponse({"detail": "Request too large"}, 413)(
                    scope, receive, send
                )
            if not message.get("more_body", False):
                break
        delivered = False

        async def bounded_receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, bounded_receive, send)


def rate_limit(db, key, limit):
    window = int(time.time() // 60)
    identity = hashlib.sha256(key.encode()).hexdigest() + ":" + str(window)
    record = db.rate_limits.find_one_and_update(
        {"_id": identity},
        {
            "$inc": {"count": 1},
            "$setOnInsert": {"expiresAt": now() + timedelta(minutes=2)},
        },
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return record["count"] <= limit


async def security_middleware(request, call_next):
    ctx = request.app.state.ctx
    if not ctx.database_ready and request.url.path not in (
        "/api/v1/health",
        "/api/v2/health",
    ):
        return JSONResponse(
            {
                "detail": "Database initialization unavailable. Restart after restoring MongoDB."
            },
            503,
        )
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if request.headers.get("origin") not in ctx.settings.origins:
            return JSONResponse({"detail": "Origin not allowed"}, 403)
        try:
            from starlette.concurrency import run_in_threadpool

            allowed = await run_in_threadpool(
                rate_limit,
                ctx.db,
                request.client.host if request.client else "unknown",
                ctx.settings.rate_limit_per_minute,
            )
            if not allowed:
                return JSONResponse(
                    {"detail": "Too many requests. Retry shortly."},
                    429,
                    headers={"Retry-After": "60"},
                )
        except PyMongoError:
            return JSONResponse({"detail": "Database unavailable"}, 503)
    response = await call_next(request)
    response.headers.setdefault(
        "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
    )
    response.headers.update(
        {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Permissions-Policy": "camera=(self), microphone=(self)",
            "Cache-Control": "no-store",
        }
    )
    return response
