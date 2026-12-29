from fastapi import APIRouter, Request
from pymongo.errors import PyMongoError

router = APIRouter(tags=["health"])


@router.get("/health")
def health(request: Request):
    ctx = request.app.state.ctx
    try:
        ctx.db.command("ping")
        database = ctx.database_ready
    except PyMongoError:
        database = False
    speaker = ctx.speaker.model is not None
    asr = ctx.speech.model is not None
    return {
        "status": "READY" if database and speaker and asr else "DEGRADED",
        "database": database,
        "speakerModel": speaker,
        "asrModel": asr,
        "antiSpoofModelAvailable": ctx.antispoof.model is not None,
        "voiceLiveness": "deterministic checks only",
        "gestureAlgorithm": "DTW v1",
        "version": "2.0.0",
        "faceModel": ctx.face.model is not None,
        "antiSpoofStatus": "READY" if ctx.antispoof.model is not None else "DEGRADED",
    }


@router.get("/model-health")
def model_health(request: Request):
    ctx = request.app.state.ctx
    result = {
        "models": [
            {
                "name": "ECAPA-TDNN",
                "status": "READY" if ctx.speaker.model is not None else "UNAVAILABLE",
                "version": ctx.speaker.version,
                "device": "CPU",
            },
            {
                "name": "Whisper",
                "status": "READY" if ctx.speech.model is not None else "UNAVAILABLE",
                "version": ctx.speech.version,
                "device": "CPU",
            },
            {
                "name": "SFace + YuNet",
                "status": "READY" if ctx.face.model is not None else "UNAVAILABLE",
                "version": ctx.face.version,
                "device": "CPU",
                "averageInferenceMs": ctx.face.total_ms / ctx.face.calls
                if ctx.face.calls
                else None,
                "errors": ctx.face.errors,
            },
            {
                "name": "Voice anti-spoof ONNX",
                "status": "READY" if ctx.antispoof.model is not None else "DEGRADED",
                "version": ctx.antispoof.version,
                "device": "CPU",
            },
            {
                "name": "Gesture DTW",
                "status": "READY",
                "version": "landmark-dtw-v1",
                "device": "CPU",
            },
            {
                "name": "Gesture Transformer",
                "status": "READY" if ctx.learned_gesture else "NOT TRAINED",
                "version": "checkpoint" if ctx.learned_gesture else None,
            },
            {
                "name": "Learned multimodal fusion",
                "status": "READY" if ctx.learned_fusion else "NOT TRAINED",
                "version": None,
            },
            {"name": "Rule fusion", "status": "READY", "version": "x2-rule-v1"},
            {
                "name": "Behavior Isolation Forest",
                "status": "REQUIRES PERSONAL BASELINE",
                "version": "x2-behavior-v1",
            },
        ]
    }

    for model in result["models"]:
        stats = ctx.model_metrics.get(model["name"], {})
        if stats:
            model["averageInferenceMs"] = stats["totalMs"] / stats["calls"]
            model["errors"] = stats["errors"]
        model["monitoringWindow"] = "Since current process started"
    return result
