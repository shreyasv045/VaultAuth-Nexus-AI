import base64
from functools import lru_cache
from pydantic import model_validator, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    fusion_checkpoint: str = ""
    gesture_checkpoint: str = ""
    face_threshold: float = Field(0.45, gt=0, le=1)
    antispoof_manifest: str = ""
    antispoof_required: bool = False
    antispoof_threshold: float = Field(0.8, gt=0, le=1)
    continuous_interval_seconds: int = Field(30, ge=10)
    step_up_threshold: float = Field(50, ge=1, le=99)
    termination_threshold: float = Field(90, ge=2, le=100)
    step_up_grace_seconds: int = Field(180, ge=30)
    app_env: str = "development"
    debug: bool = False
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_database: str = "vaultauth"
    jwt_secret: str
    biometric_encryption_key: str
    allowed_origins: str = "http://localhost:5173,http://localhost:8080,http://127.0.0.1:5173,http://127.0.0.1:8080"
    cookie_secure: bool = False
    load_models: bool = True
    model_directory: str = "pretrained_models"
    asr_model: str = "base.en"
    voice_threshold: float = Field(0.65, gt=0, le=1)
    voice_consistency_threshold: float = Field(0.65, gt=0, le=1)
    gesture_threshold: float = Field(0.72, gt=0, le=1)
    gesture_consistency_threshold: float = Field(0.72, gt=0, le=1)
    liveness_threshold: float = Field(0.65, gt=0, le=1)
    risk_threshold: float = Field(40, ge=0, le=100)
    risk_weights: str = "0.25,0.15,0.20,0.20,0.10,0.10"
    challenge_seconds: int = Field(60, ge=15, le=120)
    session_minutes: int = Field(15, ge=1, le=60)
    lockout_failures: int = Field(3, ge=2)
    lockout_seconds: int = Field(180, ge=1)
    rate_limit_per_minute: int = Field(30, ge=1)
    research_enabled: bool = False
    evaluation_report_path: str = ""
    store_raw_samples: bool = False

    @property
    def origins(self):
        return [x.strip() for x in self.allowed_origins.split(",")]

    @model_validator(mode="after")
    def validate_security(self):
        if self.step_up_threshold >= self.termination_threshold:
            raise ValueError(
                "Step-up risk threshold must be below termination threshold"
            )
        if len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters")
        if len(base64.b64decode(self.biometric_encryption_key, validate=True)) != 32:
            raise ValueError("BIOMETRIC_ENCRYPTION_KEY must be base64 encoded 32 bytes")
        weights = [float(x) for x in self.risk_weights.split(",")]
        if len(weights) != 6 or min(weights) < 0 or sum(weights) <= 0:
            raise ValueError("RISK_WEIGHTS requires six nonnegative weights")
        if "*" in self.origins:
            raise ValueError("Explicit origins required")
        if self.app_env == "production" and (
            not self.cookie_secure
            or self.debug
            or self.research_enabled
            or any(not x.startswith("https://") for x in self.origins)
        ):
            raise ValueError(
                "Production requires secure cookies, HTTPS origins and disabled diagnostics"
            )
        if self.store_raw_samples:
            raise ValueError("Raw sample persistence is intentionally unsupported")
        return self


@lru_cache
def get_settings():
    return Settings()
