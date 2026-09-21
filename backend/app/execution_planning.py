from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Sequence

from .configuration import load_evaluator_config
from .intelligence import PassProbabilityModel
from .optimization_models import CompressionLevel, CompressionResult, ExecutionPlan
from .schemas import ModelSpec, TaskProfile


VERIFICATION_COST_USD = 0.000002
RESTORE_COST_USD = 0.000001


@dataclass(frozen=True)
class ContextCandidate:
    variant: str
    compression_strategy: str
    compression_level: CompressionLevel
    input_tokens: int
    information_risk: float = 0.0
    information_risk_upper_bound: float = 0.0
    evidence_confidence: float = 1.0
    estimate_provenance: str = "deterministic_formula"
    analysis_cost_usd: float = 0.0
    compression_cost_usd: float = 0.0
    cache_cost_usd: float = 0.0
    analysis_latency_ms: int = 0
    compression_latency_ms: int = 0
    cache_latency_ms: int = 0


@dataclass(frozen=True)
class VerificationCandidate:
    strategy: tuple[str, ...]
    cost_usd: float = VERIFICATION_COST_USD
    latency_ms: int = 0


@dataclass(frozen=True)
class AttemptCandidate:
    context: ContextCandidate
    model: ModelSpec
    max_output_tokens: int
    reasoning_effort: str
    verification: VerificationCandidate
    success_probability: float

    @property
    def generation_cost_usd(self) -> float:
        return attempt_cost(self.model, self.context.input_tokens, self.max_output_tokens)

    @property
    def latency_ms(self) -> int:
        return self.model.average_latency_ms + self.verification.latency_ms

    @property
    def identity(self) -> str:
        return (
            f"{self.context.variant}:{self.context.compression_strategy}:"
            f"{self.model.provider}:{self.model.model_id}:{self.max_output_tokens}:"
            f"{self.reasoning_effort}:{','.join(self.verification.strategy)}"
        )


@dataclass(frozen=True)
class PlanningConstraints:
    max_cost_usd: float
    max_latency_ms: int
    max_attempts: int = 2
    minimum_success_probability: float = 0.0
    maximum_information_risk: float = 1.0
    minimum_evidence_confidence: float = 0.0


@dataclass(frozen=True)
class PathCosts:
    escalation_cost_usd: float = RESTORE_COST_USD
    escalation_latency_ms: int = 0
    review_probability: float = 0.0
    review_success_probability: float = 0.0
    review_cost_usd: float = 0.0
    review_latency_ms: int = 0
    failure_cost_usd: float = 0.0


@dataclass(frozen=True)
class ExpectedAttemptCost:
    attempt: int
    model_id: str
    provider: str
    reach_probability: float
    success_probability: float
    generation_cost_usd: float
    verification_cost_usd: float
    expected_generation_cost_usd: float
    expected_verification_cost_usd: float
    expected_escalation_cost_usd: float


@dataclass(frozen=True)
class CostDecomposition:
    analysis_cost_usd: float
    compression_cost_usd: float
    cache_cost_usd: float
    attempts: tuple[ExpectedAttemptCost, ...]
    review_cost_usd: float
    failure_cost_usd: float

    @property
    def generation_cost_usd(self) -> float:
        return sum(attempt.expected_generation_cost_usd for attempt in self.attempts)

    @property
    def verification_cost_usd(self) -> float:
        return sum(attempt.expected_verification_cost_usd for attempt in self.attempts)

    @property
    def retry_cost_usd(self) -> float:
        return sum(
            attempt.expected_generation_cost_usd + attempt.expected_verification_cost_usd
            for attempt in self.attempts[1:]
        )

    @property
    def escalation_cost_usd(self) -> float:
        return sum(attempt.expected_escalation_cost_usd for attempt in self.attempts)

    @property
    def total_cost_usd(self) -> float:
        return (
            self.analysis_cost_usd
            + self.compression_cost_usd
            + self.cache_cost_usd
            + self.generation_cost_usd
            + self.verification_cost_usd
            + self.escalation_cost_usd
            + self.review_cost_usd
            + self.failure_cost_usd
        )


@dataclass(frozen=True)
class CandidatePlan:
    plan_id: str
    attempts: tuple[AttemptCandidate, ...]
    costs: CostDecomposition
    expected_success_probability: float
    expected_total_cost_usd: float
    expected_cost_per_verified_success_usd: float
    expected_latency_ms: float
    worst_case_cost_usd: float
    worst_case_latency_ms: int
    information_risk_upper_bound: float
    evidence_confidence: float
    estimate_provenance: str
    explanations: tuple[str, ...]

    @property
    def primary(self) -> AttemptCandidate:
        return self.attempts[0]


@dataclass(frozen=True)
class RejectedCandidate:
    candidate_id: str
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class CandidateGraph:
    feasible: tuple[CandidatePlan, ...]
    rejected: tuple[RejectedCandidate, ...]


@dataclass(frozen=True)
class PlanSelection:
    selected: CandidatePlan | None
    ranked: tuple[CandidatePlan, ...]
    rejected: tuple[RejectedCandidate, ...]
    explanation: str


def attempt_cost(model: ModelSpec, input_tokens: int, output_tokens: int) -> float:
    return (
        input_tokens * model.input_price_per_million
        + output_tokens * model.output_price_per_million
    ) / 1_000_000


def output_budget(profile: TaskProfile, model: ModelSpec, caller_cap: int | None) -> int:
    inferred = max(64, profile.estimated_output_tokens * 2)
    return min(model.max_output_tokens, caller_cap or inferred)


def verifier_strategy(profile: TaskProfile, compressed: bool) -> list[str]:
    configured = list(load_evaluator_config()["task_evaluators"][profile.task_type])
    return [
        "grounding_original" if compressed and evaluator == "grounding" else evaluator
        for evaluator in configured
    ]


def context_candidates(
    profile: TaskProfile,
    compression: CompressionResult | None = None,
    *,
    information_risk_upper_bound: float | None = None,
    evidence_confidence: float = 1.0,
    estimate_provenance: str = "deterministic_formula",
) -> tuple[ContextCandidate, ...]:
    candidates = [ContextCandidate(
        variant="original",
        compression_strategy="none",
        compression_level=CompressionLevel.NONE,
        input_tokens=profile.estimated_input_tokens,
    )]
    if compression and compression.changed:
        prompt_tokens = max(0, profile.estimated_input_tokens - compression.original_tokens)
        candidates.append(ContextCandidate(
            variant="optimized",
            compression_strategy=compression.strategy,
            compression_level=compression.level,
            input_tokens=prompt_tokens + compression.optimized_tokens,
            information_risk=compression.estimated_information_risk,
            information_risk_upper_bound=(
                compression.estimated_information_risk
                if information_risk_upper_bound is None
                else information_risk_upper_bound
            ),
            evidence_confidence=evidence_confidence,
            estimate_provenance=estimate_provenance,
        ))
    return tuple(candidates)


def model_attempt_candidates(
    profile: TaskProfile,
    contexts: Sequence[ContextCandidate],
    models: Sequence[ModelSpec],
    pass_model: PassProbabilityModel,
    verifiers: Sequence[VerificationCandidate],
    *,
    caller_output_cap: int | None = None,
    output_budgets: Sequence[int] | None = None,
    reasoning_efforts: Sequence[str] = ("medium",),
) -> tuple[AttemptCandidate, ...]:
    candidates: list[AttemptCandidate] = []
    for context in contexts:
        for model in models:
            if not _model_supports_profile(model, profile):
                continue
            budgets = output_budgets or (output_budget(profile, model, caller_output_cap),)
            for budget in budgets:
                if budget < 1 or budget > model.max_output_tokens:
                    continue
                if context.input_tokens + budget > model.context_window:
                    continue
                probability = pass_model.predict(
                    profile.complexity,
                    model.tier,
                    profile.task_type,
                    profile.risk_level,
                    profile.quality_threshold,
                    model.historical_success_rate,
                )
                adjusted_probability = max(
                    0.01,
                    min(0.99, probability * (1 - context.information_risk)),
                )
                for effort in reasoning_efforts:
                    supported_effort = effort if model.supports_reasoning_effort else "unsupported"
                    for verifier in verifiers:
                        candidates.append(AttemptCandidate(
                            context=context,
                            model=model,
                            max_output_tokens=budget,
                            reasoning_effort=supported_effort,
                            verification=verifier,
                            success_probability=adjusted_probability,
                        ))
    return tuple(candidates)


def evaluate_candidate_path(
    attempts: Sequence[AttemptCandidate],
    path_costs: PathCosts = PathCosts(),
) -> CandidatePlan:
    if not attempts:
        raise ValueError("A candidate path must contain at least one attempt.")
    primary_context = attempts[0].context
    reach_probability = 1.0
    expected_latency_ms = (
        primary_context.analysis_latency_ms
        + primary_context.compression_latency_ms
        + primary_context.cache_latency_ms
    )
    attempt_costs: list[ExpectedAttemptCost] = []
    for index, attempt in enumerate(attempts):
        generation_cost = attempt.generation_cost_usd
        verification_cost = attempt.verification.cost_usd
        escalation_cost = path_costs.escalation_cost_usd if index else 0.0
        escalation_latency = path_costs.escalation_latency_ms if index else 0
        expected_latency_ms += reach_probability * (attempt.latency_ms + escalation_latency)
        attempt_costs.append(ExpectedAttemptCost(
            attempt=index + 1,
            model_id=attempt.model.model_id,
            provider=attempt.model.provider,
            reach_probability=reach_probability,
            success_probability=attempt.success_probability,
            generation_cost_usd=generation_cost,
            verification_cost_usd=verification_cost,
            expected_generation_cost_usd=reach_probability * generation_cost,
            expected_verification_cost_usd=reach_probability * verification_cost,
            expected_escalation_cost_usd=reach_probability * escalation_cost,
        ))
        reach_probability *= 1 - attempt.success_probability

    review_probability = reach_probability * path_costs.review_probability
    verified_success_probability = (
        1 - reach_probability
        + review_probability * path_costs.review_success_probability
    )
    failure_probability = 1 - verified_success_probability
    expected_latency_ms += review_probability * path_costs.review_latency_ms
    decomposition = CostDecomposition(
        analysis_cost_usd=primary_context.analysis_cost_usd,
        compression_cost_usd=primary_context.compression_cost_usd,
        cache_cost_usd=primary_context.cache_cost_usd,
        attempts=tuple(attempt_costs),
        review_cost_usd=review_probability * path_costs.review_cost_usd,
        failure_cost_usd=failure_probability * path_costs.failure_cost_usd,
    )
    expected_total = decomposition.total_cost_usd
    cost_per_success = (
        expected_total / verified_success_probability
        if verified_success_probability > 0
        else float("inf")
    )
    fixed_cost = (
        primary_context.analysis_cost_usd
        + primary_context.compression_cost_usd
        + primary_context.cache_cost_usd
    )
    worst_case_cost = fixed_cost + sum(
        attempt.generation_cost_usd + attempt.verification.cost_usd
        for attempt in attempts
    ) + max(0, len(attempts) - 1) * path_costs.escalation_cost_usd
    if path_costs.review_probability > 0:
        worst_case_cost += path_costs.review_cost_usd
    worst_case_cost += path_costs.failure_cost_usd
    worst_case_latency = (
        primary_context.analysis_latency_ms
        + primary_context.compression_latency_ms
        + primary_context.cache_latency_ms
        + sum(attempt.latency_ms for attempt in attempts)
        + max(0, len(attempts) - 1) * path_costs.escalation_latency_ms
        + (path_costs.review_latency_ms if path_costs.review_probability > 0 else 0)
    )
    identity = "->".join(attempt.identity for attempt in attempts)
    plan_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
    return CandidatePlan(
        plan_id=plan_id,
        attempts=tuple(attempts),
        costs=decomposition,
        expected_success_probability=verified_success_probability,
        expected_total_cost_usd=expected_total,
        expected_cost_per_verified_success_usd=cost_per_success,
        expected_latency_ms=expected_latency_ms,
        worst_case_cost_usd=worst_case_cost,
        worst_case_latency_ms=worst_case_latency,
        information_risk_upper_bound=primary_context.information_risk_upper_bound,
        evidence_confidence=primary_context.evidence_confidence,
        estimate_provenance=primary_context.estimate_provenance,
        explanations=(
            f"Expected verified-success probability is {verified_success_probability:.3f}.",
            (
                "Expected cost includes context overhead, every reached generation and "
                "verification attempt, escalation, review, and terminal failure costs."
            ),
            (
                f"Cost decomposition: generation={decomposition.generation_cost_usd:.8f}, "
                f"verification={decomposition.verification_cost_usd:.8f}, "
                f"retry={decomposition.retry_cost_usd:.8f}, "
                f"escalation={decomposition.escalation_cost_usd:.8f}, "
                f"review={decomposition.review_cost_usd:.8f}, "
                f"failure={decomposition.failure_cost_usd:.8f}."
            ),
        ),
    )


def build_candidate_graph(
    attempts: Sequence[AttemptCandidate],
    constraints: PlanningConstraints,
    *,
    path_costs: PathCosts = PathCosts(),
) -> CandidateGraph:
    ordered_attempts = sorted(attempts, key=_attempt_tie_breaker)
    feasible: list[CandidatePlan] = []
    rejected: list[RejectedCandidate] = []
    for primary in ordered_attempts:
        fallbacks = sorted(
            (
                attempt
                for attempt in ordered_attempts
                if attempt.identity != primary.identity
                and attempt.success_probability > primary.success_probability
            ),
            key=lambda attempt: (
                0 if attempt.context.variant == "original" else 1,
                _attempt_tie_breaker(attempt),
            ),
        )[:max(0, constraints.max_attempts - 1)]
        plan = evaluate_candidate_path((primary, *fallbacks), path_costs)
        reasons = _infeasibility_reasons(plan, constraints)
        if reasons:
            rejected.append(RejectedCandidate(plan.plan_id, reasons))
        else:
            feasible.append(plan)
    return CandidateGraph(
        feasible=tuple(sorted(feasible, key=_plan_tie_breaker)),
        rejected=tuple(sorted(rejected, key=lambda item: item.candidate_id)),
    )


def select_candidate_plan(graph: CandidateGraph) -> PlanSelection:
    if not graph.feasible:
        return PlanSelection(
            selected=None,
            ranked=(),
            rejected=graph.rejected,
            explanation="No eligible candidate satisfies all hard planning constraints.",
        )
    selected = graph.feasible[0]
    if len(graph.feasible) == 1:
        explanation = (
            f"Selected {selected.plan_id}, the only feasible candidate, at "
            f"{selected.expected_cost_per_verified_success_usd:.8f} USD per verified success."
        )
    else:
        runner_up = graph.feasible[1]
        explanation = (
            f"Selected {selected.plan_id} over {runner_up.plan_id}: "
            f"{selected.expected_cost_per_verified_success_usd:.8f} versus "
            f"{runner_up.expected_cost_per_verified_success_usd:.8f} USD per verified success."
        )
    return PlanSelection(
        selected=selected,
        ranked=graph.feasible,
        rejected=graph.rejected,
        explanation=explanation,
    )


def build_execution_plans(
    profile: TaskProfile,
    models: list[ModelSpec],
    pass_model: PassProbabilityModel,
    *,
    caller_output_cap: int | None = None,
    max_attempts: int = 2,
    compression: CompressionResult | None = None,
    reasoning_effort: str = "medium",
    information_risk_upper_bound: float | None = None,
    evidence_confidence: float = 1.0,
    maximum_information_risk: float = 1.0,
    minimum_evidence_confidence: float = 0.0,
    selective_restoration: bool = False,
) -> list[ExecutionPlan]:
    contexts = context_candidates(
        profile,
        compression,
        information_risk_upper_bound=information_risk_upper_bound,
        evidence_confidence=evidence_confidence,
    )
    attempts: list[AttemptCandidate] = []
    for context in contexts:
        verifier = VerificationCandidate(tuple(verifier_strategy(
            profile, context.variant == "optimized"
        )))
        attempts.extend(model_attempt_candidates(
            profile,
            (context,),
            models,
            pass_model,
            (verifier,),
            caller_output_cap=caller_output_cap,
            reasoning_efforts=(reasoning_effort,),
        ))
    selection = select_candidate_plan(build_candidate_graph(
        attempts,
        PlanningConstraints(
            max_cost_usd=profile.max_cost_usd,
            max_latency_ms=profile.max_latency_ms,
            max_attempts=max_attempts,
            maximum_information_risk=maximum_information_risk,
            minimum_evidence_confidence=minimum_evidence_confidence,
        ),
    ))
    plans = [
        _to_execution_plan(candidate, selective_restoration=selective_restoration)
        for candidate in selection.ranked
    ]
    if plans:
        plans[0] = plans[0].model_copy(update={
            "explanations": [*plans[0].explanations, selection.explanation]
        })
    return plans


def _model_supports_profile(model: ModelSpec, profile: TaskProfile) -> bool:
    return (
        model.healthy
        and profile.task_type in model.supported_task_types
        and model.tier in profile.allowed_tiers
        and (not profile.allowed_providers or model.provider in profile.allowed_providers)
        and (not profile.tool_requirement or model.tool_use)
        and (profile.expected_output_format != "json" or model.structured_output)
    )


def _attempt_tie_breaker(attempt: AttemptCandidate) -> tuple[object, ...]:
    return (
        attempt.generation_cost_usd / attempt.success_probability,
        attempt.generation_cost_usd,
        0 if attempt.context.variant == "original" else 1,
        attempt.context.information_risk,
        attempt.model.provider,
        attempt.model.model_id,
        attempt.max_output_tokens,
        attempt.reasoning_effort,
        attempt.verification.strategy,
    )


def _plan_tie_breaker(plan: CandidatePlan) -> tuple[object, ...]:
    return (
        plan.expected_cost_per_verified_success_usd,
        plan.expected_total_cost_usd,
        plan.expected_latency_ms,
        plan.primary.context.information_risk,
        0 if plan.primary.context.variant == "original" else 1,
        plan.primary.model.provider,
        plan.primary.model.model_id,
        plan.primary.max_output_tokens,
        plan.primary.reasoning_effort,
        plan.plan_id,
    )


def _infeasibility_reasons(
    plan: CandidatePlan,
    constraints: PlanningConstraints,
) -> tuple[str, ...]:
    reasons = []
    if len(plan.attempts) > constraints.max_attempts:
        reasons.append("attempt limit exceeded")
    if plan.worst_case_cost_usd > constraints.max_cost_usd:
        reasons.append("cost budget exceeded")
    if plan.worst_case_latency_ms > constraints.max_latency_ms:
        reasons.append("latency budget exceeded")
    if plan.expected_success_probability < constraints.minimum_success_probability:
        reasons.append("minimum success probability not met")
    if plan.information_risk_upper_bound > constraints.maximum_information_risk:
        reasons.append("critical-information risk limit exceeded")
    if plan.evidence_confidence < constraints.minimum_evidence_confidence:
        reasons.append("minimum evidence confidence not met")
    return tuple(reasons)


def _to_execution_plan(
    candidate: CandidatePlan,
    *,
    selective_restoration: bool = False,
) -> ExecutionPlan:
    primary = candidate.primary
    fallback_sequence = []
    if primary.context.variant == "optimized":
        if selective_restoration:
            fallback_sequence.append("restore_protected_spans")
        fallback_sequence.append("restore_original_context")
    fallback_sequence.extend([
        "increase_output_budget",
        "retry_strict_format",
        "next_model_tier",
    ])
    if any(
        attempt.model.provider != primary.model.provider
        for attempt in candidate.attempts[1:]
    ):
        fallback_sequence.append("change_provider")
    return ExecutionPlan(
        plan_id=candidate.plan_id,
        context_variant=primary.context.variant,
        compression_strategy=primary.context.compression_strategy,
        compression_level=primary.context.compression_level,
        model_id=primary.model.model_id,
        provider=primary.model.provider,
        max_output_tokens=primary.max_output_tokens,
        reasoning_effort=primary.reasoning_effort,
        verification_strategy=list(primary.verification.strategy),
        fallback_sequence=fallback_sequence,
        expected_input_tokens=primary.context.input_tokens,
        expected_output_tokens=primary.max_output_tokens,
        expected_total_cost_usd=round(candidate.expected_total_cost_usd, 8),
        expected_success_probability=round(candidate.expected_success_probability, 4),
        expected_cost_per_verified_success_usd=round(
            candidate.expected_cost_per_verified_success_usd, 8
        ),
        estimated_information_risk=primary.context.information_risk,
        critical_information_loss_risk_upper_bound=(
            candidate.information_risk_upper_bound
        ),
        evidence_confidence=candidate.evidence_confidence,
        estimate_provenance=candidate.estimate_provenance,
        planned_attempts=[
            {
                "ordinal": index,
                "context_variant": attempt.context.variant,
                "model_id": attempt.model.model_id,
                "provider": attempt.model.provider,
                "success_probability": round(attempt.success_probability, 4),
            }
            for index, attempt in enumerate(candidate.attempts, start=1)
        ],
        explanations=list(candidate.explanations),
    )


@dataclass
class BudgetLedger:
    max_cost_usd: float
    max_latency_ms: int
    max_attempts: int
    cost_usd: float = 0
    latency_ms: int = 0
    attempts: int = 0

    def can_reserve(self, cost_usd: float, latency_ms: int, attempts: int = 0) -> bool:
        return (
            self.cost_usd + cost_usd <= self.max_cost_usd
            and self.latency_ms + latency_ms <= self.max_latency_ms
            and self.attempts + attempts <= self.max_attempts
        )

    def commit(self, cost_usd: float, latency_ms: int, attempts: int = 0) -> None:
        if not self.can_reserve(cost_usd, latency_ms, attempts):
            raise ValueError("Budget ledger limit exceeded.")
        self.cost_usd += cost_usd
        self.latency_ms += latency_ms
        self.attempts += attempts
