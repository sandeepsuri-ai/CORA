from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from typing import Any

import jsonschema

from .configuration import load_evaluator_config
from .schemas import (
    AgentRunRequest,
    ModelSpec,
    TaskProfile,
    TaskType,
    VerificationResult,
)


CLASSIFICATION_LABELS = {"account_access", "billing", "technical"}
GRAMMAR_LABELS = {"correct", "incorrect"}
POLICY_DECISIONS = {"approve", "reject", "review_required"}
RUBRIC_SCORE_BY_TIER = {"small": 0.78, "medium": 0.88, "large": 0.96}
RUBRIC_TASK_TYPES = {
    TaskType.SUMMARIZATION,
    TaskType.REWRITING,
    TaskType.AD_QUALITY,
}
EVALUATOR_CONFIG = load_evaluator_config()


def simulated_rubric_score(task_type: TaskType, tier: str) -> float | None:
    return RUBRIC_SCORE_BY_TIER[tier] if task_type in RUBRIC_TASK_TYPES else None


@dataclass(frozen=True)
class VerificationPluginRequest:
    answer: Any
    request: AgentRunRequest
    profile: TaskProfile
    model: ModelSpec
    simulation_mode: bool = True
    original_evidence: str | None = None


class BuiltinResponseVerifier:
    plugin_kind = "response_verifier"
    plugin_id = "builtin-response-verifier"
    plugin_version = "1.0.0"
    capabilities = (
        "deterministic_gates",
        "mandatory_verification",
        "original_evidence",
        "schema_validation",
    )

    def verify(self, request: VerificationPluginRequest) -> VerificationResult:
        results = verify(
            request.answer,
            request.request,
            request.profile,
            request.model,
            simulation_mode=request.simulation_mode,
            original_evidence=request.original_evidence,
        )
        passed = verification_passed(results)
        return VerificationResult(
            evaluator=self.plugin_id,
            evaluator_version=EVALUATOR_CONFIG["version"],
            score=verification_score(results),
            threshold=request.profile.quality_threshold,
            passed=passed,
            deterministic=all(result.deterministic for result in results),
            mandatory=True,
            reason=(
                "All configured mandatory verification gates passed."
                if passed
                else "One or more configured mandatory verification gates failed."
            ),
        )


def builtin_verifier_plugin_registration():
    from .plugins.manifest import PluginImplementation, PluginKind, PluginManifest
    from .plugins.registry import PluginRegistration

    plugin = BuiltinResponseVerifier()
    return PluginRegistration(
        manifest=PluginManifest(
            plugin_id=plugin.plugin_id,
            kind=PluginKind.RESPONSE_VERIFIER,
            version=plugin.plugin_version,
            implementation=PluginImplementation.BUILTIN,
            capabilities=plugin.capabilities,
            data_egress=False,
        ),
        plugin=plugin,
    )


def _result(
    evaluator: str,
    score: float,
    passed: bool,
    reason: str,
    *,
    threshold: float = 1.0,
    deterministic: bool = True,
    mandatory: bool = True,
) -> VerificationResult:
    return VerificationResult(
        evaluator=evaluator,
        evaluator_version=EVALUATOR_CONFIG["version"],
        score=round(score, 4),
        threshold=threshold,
        passed=passed,
        deterministic=deterministic,
        mandatory=mandatory,
        reason=reason,
    )


def _is_non_empty(answer: Any) -> bool:
    if answer is None:
        return False
    if isinstance(answer, str):
        return bool(answer.strip())
    if isinstance(answer, (list, dict, tuple, set)):
        return bool(answer)
    return True


def _word_limit(prompt: str) -> int | None:
    match = re.search(r"(?:at most|under)\s+(\d+)\s+words?", prompt, re.IGNORECASE)
    return int(match.group(1)) if match else None


def _grounding_score(answer: Any, context: str | None) -> float:
    if not context:
        return 1.0
    answer_words = set(re.findall(r"[a-z0-9]+", str(answer).lower()))
    context_words = set(re.findall(r"[a-z0-9]+", context.lower()))
    meaningful = {word for word in answer_words if len(word) > 3}
    if not meaningful:
        return 0.0
    return min(1.0, len(meaningful & context_words) / max(1, len(meaningful)))


def verify(
    answer: Any,
    request: AgentRunRequest,
    profile: TaskProfile,
    model: ModelSpec,
    simulation_mode: bool = True,
    original_evidence: str | None = None,
) -> list[VerificationResult]:
    results: list[VerificationResult] = []
    non_empty = _is_non_empty(answer)
    results.append(
        _result(
            "non_empty",
            1.0 if non_empty else 0.0,
            non_empty,
            "Output is present." if non_empty else "Output is empty.",
        )
    )

    if request.constraints.required_terms or request.constraints.prohibited_terms:
        candidate_text = json.dumps(answer, ensure_ascii=True).lower()
        missing = [
            term for term in request.constraints.required_terms
            if term.lower() not in candidate_text
        ]
        present = [
            term for term in request.constraints.prohibited_terms
            if term.lower() in candidate_text
        ]
        policy_passed = not missing and not present
        reasons = []
        if missing:
            reasons.append(f"missing required terms: {', '.join(missing)}")
        if present:
            reasons.append(f"contains prohibited terms: {', '.join(present)}")
        results.append(
            _result(
                "customer_policy",
                1.0 if policy_passed else 0.0,
                policy_passed,
                "Customer verification policy passed."
                if policy_passed
                else f"Customer verification policy failed ({'; '.join(reasons)}).",
            )
        )

    expects_object = (
        profile.expected_output_format == "json"
        or isinstance(request.expected_answer, dict)
        or profile.task_type in {
            TaskType.CLASSIFICATION,
            TaskType.EXTRACTION,
            TaskType.GRAMMAR_CLASSIFICATION,
            TaskType.POLICY_AD_REVIEW,
        }
    )
    if expects_object:
        is_object = isinstance(answer, dict)
        schema_valid = is_object
        schema_reason = "Output is a JSON object." if is_object else "Expected a JSON object."
        if is_object and request.constraints.response_schema:
            try:
                jsonschema.validate(answer, request.constraints.response_schema)
            except jsonschema.ValidationError as error:
                schema_valid = False
                schema_reason = f"JSON Schema validation failed: {error.message}"
            else:
                schema_reason = "Output satisfies the requested JSON Schema."
        results.append(
            _result(
                "json_schema",
                1.0 if schema_valid else 0.0,
                schema_valid,
                schema_reason,
            )
        )

    if profile.task_type == TaskType.CLASSIFICATION:
        valid = isinstance(answer, dict) and answer.get("label") in CLASSIFICATION_LABELS
        results.append(
            _result(
                "allowed_labels",
                1.0 if valid else 0.0,
                valid,
                "Classification label is allowed." if valid else "Classification label is invalid.",
            )
        )

    if profile.task_type == TaskType.GRAMMAR_CLASSIFICATION:
        valid = isinstance(answer, dict) and answer.get("label") in GRAMMAR_LABELS
        results.append(
            _result(
                "allowed_labels",
                1.0 if valid else 0.0,
                valid,
                "Grammar label is allowed." if valid else "Grammar label must be correct or incorrect.",
            )
        )

    if profile.task_type == TaskType.EXTRACTION:
        expected_fields = (
            set(request.expected_answer) if isinstance(request.expected_answer, dict) else {"customer", "issue", "due_date"}
        )
        complete = isinstance(answer, dict) and expected_fields.issubset(answer)
        results.append(
            _result(
                "required_fields",
                1.0 if complete else 0.0,
                complete,
                "All extraction fields are present." if complete else "Required extraction fields are missing.",
            )
        )

    if profile.task_type == TaskType.POLICY_AD_REVIEW:
        required = {"decision", "policy_reasons", "evidence"}
        complete = isinstance(answer, dict) and required.issubset(answer)
        valid_decision = complete and answer.get("decision") in POLICY_DECISIONS
        results.append(
            _result(
                "required_fields",
                1.0 if complete else 0.0,
                complete,
                "All policy evidence fields are present." if complete else "Policy evidence fields are missing.",
            )
        )
        results.append(
            _result(
                "business_rules",
                1.0 if valid_decision else 0.0,
                bool(valid_decision),
                "Policy decision and evidence satisfy the rule set." if valid_decision else "Policy decision is invalid or incomplete.",
            )
        )

    if profile.task_type == TaskType.AD_QUALITY:
        prohibited = ("guaranteed return", "cures every", "guaranteed results")
        text = str(answer).lower()
        safe = not any(claim in text and "unsupported" not in text for claim in prohibited)
        results.append(
            _result(
                "business_rules",
                1.0 if safe else 0.0,
                safe,
                "No unqualified prohibited claim is repeated." if safe else "Output repeats an unsupported claim without qualification.",
            )
        )

    limit = _word_limit(request.prompt)
    if limit is not None:
        word_count = len(str(answer).split())
        within_limit = word_count <= limit
        results.append(
            _result(
                "length_compliance",
                1.0 if within_limit else max(0.0, limit / max(1, word_count)),
                within_limit,
                f"Output uses {word_count} words with a limit of {limit}.",
            )
        )

    if profile.grounding_requirement:
        evidence = original_evidence if original_evidence is not None else request.context
        score = _grounding_score(answer, evidence)
        grounded = score >= 0.35
        results.append(
            _result(
                "grounding",
                score,
                grounded,
                (
                    "Output is supported by immutable original evidence."
                    if grounded and original_evidence is not None
                    else "Output is supported by supplied context."
                    if grounded
                    else "Output has insufficient overlap with supplied evidence."
                ),
                threshold=0.35,
            )
        )

    if request.required_evidence:
        evidence = original_evidence if original_evidence is not None else request.context or ""
        missing_evidence = [item for item in request.required_evidence if item not in evidence]
        cited = [item for item in request.required_evidence if item in str(answer)]
        citation_passed = not missing_evidence and bool(cited)
        results.append(_result(
            "citation_support",
            len(cited) / len(request.required_evidence),
            citation_passed,
            "Required evidence is present in the original source and cited by the answer."
            if citation_passed else "Required evidence is missing from the source or answer.",
        ))

    if request.expected_answer is not None:
        exact = answer == request.expected_answer
        results.append(
            _result(
                "exact_match",
                1.0 if exact else 0.0,
                exact,
                "Candidate matches the expected result." if exact else "Candidate does not match the expected result.",
            )
        )
        if profile.task_type == TaskType.COMPLEX_REASONING:
            numeric = isinstance(answer, (int, float)) and not isinstance(answer, bool)
            unit_pass = numeric and exact
            results.append(
                _result(
                    "safe_unit_test",
                    1.0 if unit_pass else 0.0,
                    unit_pass,
                    "Predefined numeric assertion passed." if unit_pass else "Predefined numeric assertion failed.",
                )
            )
    if profile.task_type == TaskType.COMPLEX_REASONING:
        numeric = (
            isinstance(answer, (int, float))
            and not isinstance(answer, bool)
            and math.isfinite(float(answer))
        )
        expected_numeric = request.expected_answer
        consistent = numeric and (
            expected_numeric is None
            or (
                isinstance(expected_numeric, (int, float))
                and not isinstance(expected_numeric, bool)
                and math.isfinite(float(expected_numeric))
                and float(answer) == float(expected_numeric)
            )
        )
        results.append(
            _result(
                "numeric_consistency",
                1.0 if consistent else 0.0,
                consistent,
                "Candidate is a finite numeric result consistent with the expected value."
                if consistent
                else "Candidate is not a finite numeric result consistent with the expected value.",
            )
        )
    elif profile.task_type in RUBRIC_TASK_TYPES:
        score = simulated_rubric_score(profile.task_type, model.tier) if simulation_mode else 0.0
        assert score is not None
        results.append(
            _result(
                "rubric",
                score,
                simulation_mode and score >= profile.quality_threshold,
                (
                    "Versioned deterministic mock rubric score for the selected tier."
                    if simulation_mode
                    else "No independent live quality evaluator is configured; quality verification failed closed."
                ),
                threshold=profile.quality_threshold,
                deterministic=False,
            )
        )

    configured = set(EVALUATOR_CONFIG["task_evaluators"][profile.task_type])
    if request.constraints.required_terms or request.constraints.prohibited_terms:
        configured.add("customer_policy")
    if request.required_evidence:
        configured.add("citation_support")
    return [result for result in results if result.evaluator in configured]


def verification_passed(results: list[VerificationResult]) -> bool:
    return bool(results) and all(result.passed for result in results if result.mandatory)


def verification_score(results: list[VerificationResult]) -> float:
    if not results:
        return 0.0
    return round(sum(result.score for result in results) / len(results), 4)
