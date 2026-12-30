from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Account(StrictModel):
    username: str = Field(pattern=r"^[a-z0-9_]{3,32}$")
    displayName: str = Field(min_length=1, max_length=80)
    consent: Literal[True]
    faceConsent: bool = False


class Login(StrictModel):
    username: str = Field(pattern=r"^[a-z0-9_]{3,32}$")


class RetryFactor(StrictModel):
    retryToken: str = Field(min_length=32, max_length=100)


class Proof(StrictModel):
    challengeId: str = Field(min_length=20, max_length=100)
    nonce: str = Field(min_length=20, max_length=100)


class Frame(StrictModel):
    t: float = Field(ge=0, le=15000)
    points: list[tuple[float, float, float]] = Field(min_length=21, max_length=21)


class Gesture(Proof):
    frames: list[Frame] = Field(min_length=25, max_length=240)
    hand: Literal["Left", "Right"]


class DeleteAccount(StrictModel):
    confirmation: Literal["DELETE MY BIOMETRICS"]


class FaceFrame(StrictModel):
    t: float = Field(ge=0, le=8000)
    image: str = Field(min_length=10, max_length=140000)


class FaceCapture(Proof):
    frames: list[FaceFrame] = Field(min_length=8, max_length=18)
    consent: Literal[True]
