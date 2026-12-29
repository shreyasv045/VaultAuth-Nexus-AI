"""Read explicitly configured, offline evaluation artifacts for the research view."""

import json
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict


class EvaluationReport(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    genuineCount: int = Field(gt=0)
    impostorCount: int = Field(gt=0)
    FAR: float = Field(ge=0, le=1)
    FRR: float = Field(ge=0, le=1)
    EERApproximate: float = Field(ge=0, le=1)
    modality: str


def load_report(path: str):
    if not path:
        return None
    source = Path(path)
    if source.stat().st_size > 100_000:
        raise ValueError("Evaluation report too large")
    return EvaluationReport.model_validate(json.loads(source.read_text()))
