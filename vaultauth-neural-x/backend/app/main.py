import logging
import secrets
from fastapi.openapi.docs import get_swagger_ui_html
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError
from starlette.concurrency import run_in_threadpool
from app.config import get_settings
from app.database import connect, initialize
from app.services.context import Context
from app.services.crypto_service import TemplateCipher
from app.services.speaker_service import SpeakerService
from app.services.speech_service import SpeechService
from app.services.spoof_service import SpoofService
from app.security.middleware import security_middleware, BodyLimitMiddleware
from app.api import enrollment, auth, dashboard, health, intelligence
from app.services.face_service import FaceService
from app.services.voice_antispoof_service import VoiceAntiSpoofService

logger = logging.getLogger("vaultauth")


def create_app(settings=None, db=None, speaker=None, speech=None):
    settings = settings or get_settings()
    client = None
    if db is None:
        client, db = connect(settings)
    ctx = Context(
        settings,
        db,
        TemplateCipher(settings.biometric_encryption_key),
        speaker or SpeakerService(),
        speech or SpeechService(),
        SpoofService(),
    )

    ctx.face = FaceService()
    ctx.antispoof = VoiceAntiSpoofService()

    @asynccontextmanager
    async def lifespan(app):
        try:
            await run_in_threadpool(initialize, db)
            ctx.database_ready = True
            logger.info("Database READY")
        except PyMongoError:
            logger.error("Database unavailable; restart after restoring MongoDB")
        if settings.load_models:
            for label, loader, args in [
                ("Speaker", ctx.speaker.load, (settings.model_directory,)),
                ("Face", ctx.face.load, (settings.model_directory,)),
                ("Anti-spoof", ctx.antispoof.load, (settings.antispoof_manifest,)),
                (
                    "ASR",
                    ctx.speech.load,
                    (settings.model_directory, settings.asr_model),
                ),
            ]:
                try:
                    logger.info("Loading %s model", label)
                    await run_in_threadpool(loader, *args)
                    logger.info("%s model READY", label)
                except Exception:
                    logger.exception("%s model unavailable", label)
        for kind, path in (
            ("fusion", settings.fusion_checkpoint),
            ("gesture", settings.gesture_checkpoint),
        ):
            if path:
                try:
                    from app.services.research_models import CheckpointModel

                    setattr(
                        ctx,
                        "learned_" + kind,
                        await run_in_threadpool(CheckpointModel, path, kind),
                    )
                except Exception:
                    logger.exception("Research checkpoint unavailable: %s", kind)
        if ctx.database_ready:
            for name, model in (
                ("speaker", ctx.speaker),
                ("ASR", ctx.speech),
                ("face", ctx.face),
                ("anti-spoof", ctx.antispoof),
            ):
                from app.database import now

                await run_in_threadpool(
                    db.model_metadata.update_one,
                    {"name": name},
                    {
                        "$set": {
                            "version": model.version,
                            "state": "READY"
                            if model.model is not None
                            else "UNAVAILABLE",
                            "loadedAt": now(),
                        }
                    },
                    upsert=True,
                )
        yield
        if client:
            client.close()

    app = FastAPI(
        title="VaultAuth Nexus AI",
        version="2.0.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.app_env != "production" else None,
    )
    if settings.app_env != "production":

        @app.get("/docs", include_in_schema=False)
        def development_docs():
            nonce = secrets.token_urlsafe(24)
            page = get_swagger_ui_html(
                openapi_url="/openapi.json",
                title="VaultAuth Nexus AI API",
                swagger_favicon_url="data:,",
                swagger_ui_parameters={"validatorUrl": None},
            )
            # Authorize only the two script tags in FastAPI's generated HTML.
            body = page.body.decode().replace("<script", f'<script nonce="{nonce}"')
            from fastapi.responses import HTMLResponse

            return HTMLResponse(
                body,
                headers={
                    "Content-Security-Policy": f"default-src 'none'; frame-ancestors 'none'; connect-src 'self'; script-src 'nonce-{nonce}'; "
                    "style-src https://cdn.jsdelivr.net 'unsafe-inline'; img-src data:;"
                },
            )

    app.state.ctx = ctx
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-Enrollment-Token", "X-Confirm-Delete"],
    )
    app.middleware("http")(security_middleware)
    app.add_middleware(BodyLimitMiddleware)

    @app.exception_handler(PyMongoError)
    async def database_error(request, exc):
        return JSONResponse({"detail": "Database unavailable. Retry later."}, 503)

    @app.exception_handler(Exception)
    async def unexpected_error(request, exc):
        logger.exception("Request failed")
        return JSONResponse({"detail": "Unable to process request. Please retry."}, 500)

    for router in (enrollment.router, auth.router, dashboard.router, health.router):
        app.include_router(router, prefix="/api/v1")
        app.include_router(router, prefix="/api/v2")
    app.include_router(intelligence.router, prefix="/api/v2")
    return app
