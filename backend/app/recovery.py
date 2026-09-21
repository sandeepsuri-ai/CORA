from __future__ import annotations

from dataclasses import dataclass

from .optimization_models import RecoveryAction
from .schemas import VerificationResult


@dataclass(frozen=True)
class FailureAttribution:
    category: str
    confidence: str
    reason: str


def attribute_failure(
    verification: list[VerificationResult],
    *,
    context_variant: str,
    finish_reason: str | None = None,
    original_retry_passed: bool | None = None,
    provider_error: str | None = None,
) -> FailureAttribution:
    if provider_error:
        return FailureAttribution("provider", "high", provider_error)
    failed = {item.evaluator for item in verification if item.mandatory and not item.passed}
    if finish_reason == "length":
        return FailureAttribution("output_budget", "high", "Provider reported output truncation.")
    if context_variant == "optimized" and original_retry_passed is True:
        return FailureAttribution(
            "compression_loss", "high",
            "The same model and output policy passed after original context was restored.",
        )
    if context_variant == "optimized" and failed & {"grounding", "grounding_original", "required_fields"}:
        return FailureAttribution(
            "missing_context", "medium",
            "A completeness or grounding check failed for optimized context.",
        )
    if failed and failed <= {"json_schema", "required_fields", "length_compliance"}:
        return FailureAttribution("format", "medium", "Only output shape or format checks failed.")
    if failed & {"exact_match", "safe_unit_test", "rubric", "business_rules"}:
        return FailureAttribution(
            "model_capability", "medium",
            "Semantic or exact verification failed with the available evidence.",
        )
    if failed:
        return FailureAttribution("verification_uncertainty", "low", "Verification failed without a unique cause.")
    return FailureAttribution("unknown", "low", "No deterministic failure cause was established.")


def choose_recovery_action(
    attribution: FailureAttribution,
    *,
    context_variant: str,
    parent_attempt: int,
    can_retry: bool,
    high_risk: bool,
    fallback_sequence: list[str] | None = None,
    prefer_selective_restoration: bool = False,
) -> RecoveryAction:
    preferred_action = "next_model_tier"
    if can_retry and context_variant == "optimized" and attribution.category in {
        "missing_context", "compression_loss", "verification_uncertainty", "unknown"
    }:
        preferred_action = (
            "restore_protected_spans"
            if prefer_selective_restoration
            else "restore_original_context"
        )
    elif can_retry and attribution.category == "output_budget":
        preferred_action = "increase_output_budget"
    elif can_retry and attribution.category == "format":
        preferred_action = "retry_strict_format"
    elif not can_retry:
        preferred_action = "human_review" if high_risk else "next_model_tier"

    if fallback_sequence is not None and preferred_action not in fallback_sequence:
        preferred_action = next(
            (action for action in fallback_sequence if can_retry or action == "human_review"),
            "human_review" if high_risk else "next_model_tier",
        )

    return RecoveryAction(
        action=preferred_action,
        attribution=attribution.category,
        confidence=attribution.confidence,
        reason=attribution.reason,
        parent_attempt=parent_attempt,
        from_context_variant=context_variant,
        to_context_variant=(
            "original"
            if preferred_action == "restore_original_context"
            else "selective_restored"
            if preferred_action == "restore_protected_spans"
            else context_variant
        ),
    )
