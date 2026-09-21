from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class EstimateProvenance(StrEnum):
    DETERMINISTIC_FORMULA = "deterministic_formula"
    HISTORICAL_CALIBRATION = "historical_calibration"
    LEARNED_PREDICTION = "learned_prediction"
    PROVIDER_MEASUREMENT = "provider_measurement"
    REPLAY_ESTIMATE = "replay_estimate"
    SIMULATION = "simulation"


class Estimate(BaseModel):
    value: float
    lower_bound: float
    upper_bound: float
    confidence: float = Field(ge=0, le=1)
    provenance: EstimateProvenance
    model_version: str
    sample_count: int = Field(default=0, ge=0)
    workload_key: str = "deterministic"

    @model_validator(mode="after")
    def validate_bounds(self) -> "Estimate":
        if not self.lower_bound <= self.value <= self.upper_bound:
            raise ValueError("Estimate value must lie within its bounds.")
        return self
