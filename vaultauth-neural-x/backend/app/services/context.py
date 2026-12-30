from dataclasses import dataclass, field
from typing import Any
from fastapi import HTTPException
from app.services.crypto_service import TemplateCipher
from app.services.speaker_service import SpeakerService
from app.services.speech_service import SpeechService
from app.services.spoof_service import SpoofService


@dataclass
class Context:
    settings: Any
    db: Any
    cipher: TemplateCipher
    speaker: SpeakerService
    speech: SpeechService
    spoof: SpoofService
    database_ready: bool = False
    face: Any = None
    antispoof: Any = None
    learned_fusion: Any = None
    learned_gesture: Any = None
    behavior_cache: dict = field(default_factory=dict)
    model_metrics: dict = field(default_factory=dict)

    def require_models(self):
        if self.settings.antispoof_required and (
            not self.antispoof or self.antispoof.model is None
        ):
            raise HTTPException(503, "Required voice anti-spoof model unavailable")
        if self.speaker.model is None or self.speech.model is None:
            raise HTTPException(
                503,
                "Speaker verification or speech recognition unavailable. Check system health.",
            )
