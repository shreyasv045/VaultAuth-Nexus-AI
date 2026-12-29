from time import perf_counter
from fastapi import HTTPException
from app.services.voice_quality_service import analyze_audio
from app.services.audio_processing import condition


def observed(ctx, name, fn, *args):
    started = perf_counter()
    stats = ctx.model_metrics.setdefault(
        name, {"calls": 0, "errors": 0, "totalMs": 0.0}
    )
    try:
        return fn(*args)
    except Exception:
        stats["errors"] += 1
        raise
    finally:
        stats["calls"] += 1
        stats["totalMs"] += (perf_counter() - started) * 1000


def run_voice(ctx, data, phrase):
    timings = {}
    started = perf_counter()
    try:
        wave, quality = analyze_audio(data)
    except (ValueError, RuntimeError):
        raise HTTPException(
            400, "Audio quality insufficient. Record clear speech for 2–12 seconds."
        )
    timings["audioMs"] = round((perf_counter() - started) * 1000, 2)
    started = perf_counter()
    conditioned, conditioning = condition(wave)
    quality.update(conditioning)
    speech = observed(ctx, "Whisper", ctx.speech.verify, conditioned, phrase)
    timings["asrMs"] = round((perf_counter() - started) * 1000, 2)
    if not speech["passed"]:
        raise HTTPException(401, "Spoken challenge verification unsuccessful.")
    live = ctx.spoof.check(wave, quality, ctx.db)
    if not live["decision"] or live["livenessScore"] < ctx.settings.liveness_threshold:
        raise HTTPException(401, "Voice liveness verification unsuccessful.")
    neural = (
        ctx.antispoof.predict(wave)
        if ctx.antispoof
        else {"status": "DEGRADED", "bonafideProbability": None}
    )
    live["neuralAntiSpoof"] = neural
    if ctx.settings.antispoof_required and neural["status"] != "READY":
        raise HTTPException(503, "Required neural anti-spoof model unavailable")
    if (
        neural["status"] == "READY"
        and neural["bonafideProbability"] < ctx.settings.antispoof_threshold
    ):
        raise HTTPException(401, "Voice liveness verification unsuccessful.")
    started = perf_counter()
    embedding = observed(ctx, "ECAPA-TDNN", ctx.speaker.embed, conditioned)
    timings["speakerMs"] = round((perf_counter() - started) * 1000, 2)
    return embedding, quality, speech, live, timings
