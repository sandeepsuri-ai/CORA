import pytest

from app.planning.calibration import (
    CalibrationArtifact,
    CalibrationMode,
    ConstrainedCalibrationLayer,
)
from app.planning.provenance import Estimate, EstimateProvenance


def estimate(value: float, confidence: float = 0.95) -> Estimate:
    return Estimate(
        value=value,
        lower_bound=max(0, value - 0.05),
        upper_bound=min(1, value + 0.05),
        confidence=confidence,
        provenance=EstimateProvenance.HISTORICAL_CALIBRATION,
        model_version="calibration-v1",
        sample_count=100,
        workload_key="summarization|low",
    )


def artifact() -> CalibrationArtifact:
    return CalibrationArtifact(
        model_version="calibration-v1",
        data_version="outcomes-v1",
        feature_schema_version="features-v1",
        train_workload_ids=frozenset({"train-a"}),
        validation_workload_ids=frozenset({"validation-a"}),
        holdout_workload_ids=frozenset({"holdout-a"}),
        excluded_benchmark_ids=frozenset({"frozen-a"}),
        estimates={"summarization|low": {"success_probability": estimate(0.9)}},
        expected_calibration_error=0.04,
        brier_score=0.08,
    )


def fallback() -> Estimate:
    return Estimate(
        value=0.7,
        lower_bound=0.7,
        upper_bound=0.7,
        confidence=1,
        provenance=EstimateProvenance.DETERMINISTIC_FORMULA,
        model_version="fallback-v1",
    )


def test_calibration_artifact_rejects_split_and_benchmark_leakage() -> None:
    with pytest.raises(ValueError, match="must be disjoint"):
        CalibrationArtifact(
            model_version="bad",
            data_version="bad",
            feature_schema_version="bad",
            train_workload_ids=frozenset({"same"}),
            validation_workload_ids=frozenset({"same"}),
            holdout_workload_ids=frozenset(),
            expected_calibration_error=0,
            brier_score=0,
        )
    with pytest.raises(ValueError, match="must not appear"):
        CalibrationArtifact(
            model_version="bad",
            data_version="bad",
            feature_schema_version="bad",
            train_workload_ids=frozenset({"frozen"}),
            validation_workload_ids=frozenset(),
            holdout_workload_ids=frozenset(),
            excluded_benchmark_ids=frozenset({"frozen"}),
            expected_calibration_error=0,
            brier_score=0,
        )


def test_shadow_mode_records_candidate_but_returns_deterministic_fallback() -> None:
    layer = ConstrainedCalibrationLayer(artifact(), mode=CalibrationMode.SHADOW)

    decision = layer.predict("summarization|low", "success_probability", fallback())

    assert decision.applied is False
    assert decision.reason == "shadow_mode"
    assert decision.estimate.provenance == "deterministic_formula"


def test_canary_is_deterministic_and_kill_switch_forces_fallback() -> None:
    enabled = ConstrainedCalibrationLayer(
        artifact(), mode=CalibrationMode.CANARY, canary_basis_points=10_000
    )
    killed = ConstrainedCalibrationLayer(
        artifact(),
        mode=CalibrationMode.CANARY,
        canary_basis_points=10_000,
        kill_switch_active=True,
    )

    first = enabled.predict(
        "summarization|low", "success_probability", fallback(), assignment_key="run-a"
    )
    second = enabled.predict(
        "summarization|low", "success_probability", fallback(), assignment_key="run-a"
    )
    blocked = killed.predict(
        "summarization|low", "success_probability", fallback(), assignment_key="run-a"
    )

    assert first.applied is True
    assert first.estimate.value == 0.9
    assert first.canary_bucket == second.canary_bucket
    assert blocked.applied is False
    assert blocked.reason == "kill_switch_active"
    assert blocked.estimate.value == 0.7


def test_drift_or_calibration_failure_forces_fallback() -> None:
    drifted = ConstrainedCalibrationLayer(
        artifact(), mode=CalibrationMode.CANARY, canary_basis_points=10_000, drift_detected=True
    )
    poor_artifact = artifact().model_copy(update={"expected_calibration_error": 0.2})
    poorly_calibrated = ConstrainedCalibrationLayer(
        poor_artifact, mode=CalibrationMode.CANARY, canary_basis_points=10_000
    )

    assert drifted.predict(
        "summarization|low", "success_probability", fallback()
    ).reason == "drift_detected"
    assert poorly_calibrated.predict(
        "summarization|low", "success_probability", fallback()
    ).reason == "calibration_gate_failed"