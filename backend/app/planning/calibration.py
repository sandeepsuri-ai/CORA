from __future__ import annotations

import hashlib
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator

from .provenance import Estimate


class CalibrationMode(StrEnum):
    DISABLED = "disabled"
    SHADOW = "shadow"
    CANARY = "canary"


class CalibrationArtifact(BaseModel):
    model_version: str
    data_version: str
    feature_schema_version: str
    status: str = "experimental"
    train_workload_ids: frozenset[str]
    validation_workload_ids: frozenset[str]
    holdout_workload_ids: frozenset[str]
    excluded_benchmark_ids: frozenset[str] = frozenset()
    estimates: dict[str, dict[str, Estimate]] = Field(default_factory=dict)
    expected_calibration_error: float = Field(ge=0, le=1)
    brier_score: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def validate_splits(self) -> "CalibrationArtifact":
        splits = (
            self.train_workload_ids,
            self.validation_workload_ids,
            self.holdout_workload_ids,
        )
        if any(left & right for index, left in enumerate(splits) for right in splits[index + 1:]):
            raise ValueError("Calibration train, validation, and holdout splits must be disjoint.")
        if self.train_workload_ids & self.excluded_benchmark_ids:
            raise ValueError("Frozen benchmark workloads must not appear in calibration training data.")
        return self


class CalibrationDecision(BaseModel):
    estimate: Estimate
    applied: bool
    reason: str
    mode: CalibrationMode
    canary_bucket: int | None = None


class ConstrainedCalibrationLayer:
    def __init__(
        self,
        artifact: CalibrationArtifact | None,
        *,
        mode: CalibrationMode = CalibrationMode.DISABLED,
        minimum_confidence: float = 0.8,
        maximum_ece: float = 0.1,
        canary_basis_points: int = 0,
        kill_switch_active: bool = False,
        drift_detected: bool = False,
    ) -> None:
        if not 0 <= minimum_confidence <= 1:
            raise ValueError("minimum_confidence must be between 0 and 1")
        if not 0 <= maximum_ece <= 1:
            raise ValueError("maximum_ece must be between 0 and 1")
        if not 0 <= canary_basis_points <= 10_000:
            raise ValueError("canary_basis_points must be between 0 and 10000")
        self.artifact = artifact
        self.mode = mode
        self.minimum_confidence = minimum_confidence
        self.maximum_ece = maximum_ece
        self.canary_basis_points = canary_basis_points
        self.kill_switch_active = kill_switch_active
        self.drift_detected = drift_detected

    def predict(
        self,
        workload_key: str,
        metric: str,
        deterministic_fallback: Estimate,
        *,
        assignment_key: str = "",
    ) -> CalibrationDecision:
        reason = self._unavailable_reason(workload_key, metric)
        candidate = (
            self.artifact.estimates[workload_key][metric]
            if reason is None and self.artifact is not None
            else deterministic_fallback
        )
        bucket: int | None = None
        apply_candidate = False
        if reason is None and self.mode is CalibrationMode.SHADOW:
            reason = "shadow_mode"
        elif reason is None and self.mode is CalibrationMode.CANARY:
            bucket = _canary_bucket(
                assignment_key,
                self.artifact.model_version if self.artifact else "unversioned",
            )
            apply_candidate = bucket < self.canary_basis_points
            reason = "canary_applied" if apply_candidate else "outside_canary"
        return CalibrationDecision(
            estimate=candidate if apply_candidate else deterministic_fallback,
            applied=apply_candidate,
            reason=reason or "disabled",
            mode=self.mode,
            canary_bucket=bucket,
        )

    def _unavailable_reason(self, workload_key: str, metric: str) -> str | None:
        if self.kill_switch_active:
            return "kill_switch_active"
        if self.mode is CalibrationMode.DISABLED:
            return "disabled"
        if self.artifact is None:
            return "missing_artifact"
        if self.artifact.status != "experimental":
            return "unsupported_artifact_status"
        if self.drift_detected:
            return "drift_detected"
        if self.artifact.expected_calibration_error > self.maximum_ece:
            return "calibration_gate_failed"
        estimate = self.artifact.estimates.get(workload_key, {}).get(metric)
        if estimate is None:
            return "missing_estimate"
        if estimate.confidence < self.minimum_confidence:
            return "low_confidence"
        return None


def _canary_bucket(assignment_key: str, model_version: str) -> int:
    digest = hashlib.sha256(f"{model_version}\0{assignment_key}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % 10_000