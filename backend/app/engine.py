from __future__ import annotations

import asyncio
import json
import hashlib
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4

import httpx

from .adapters.trulens_verifier import TruLensVerificationRequest
from .configuration import load_benchmark_dataset, load_evaluator_config, load_models, load_routing_config
from .benchmark_metrics import summarize_benchmark
from .cache import PersistentSemanticCache, SemanticCacheScope
from .context_optimization import ContextOptimization, ContextOptimizer
from .content_inspection import decide_compression, inspect_content
from .database import RunStore
from .intelligence import (
    HashedSemanticCache,
    HistoricalPassProbabilityModel,
    PassProbabilityModel,
    PriorPassProbabilityModel,
)
from .privacy import apply_retention, redact_text
from .providers.base import ProviderError as PluginProviderError
from .reference_store import LocalReferenceStore, ReferenceStore
from .optimization_models import CompressionLevel, CompressionResult, ContentBundle, ContentSegment, RecoveryAction
from .optimization_benchmark import run_optimization_benchmark
from .optimizers import OptimizerRegistry
from .plugin_runtime import PluginRuntimeBundle, build_plugin_runtime
from .plugins import PluginManifest
from .execution_planning import VERIFICATION_COST_USD, build_execution_plans
from .planning import (
    SpanRiskAssessment,
    VAEGPlanningError,
    assess_critical_information_loss,
    extract_protected_spans,
    plan_vaeg,
    select_restoration_spans,
)
from .recovery import attribute_failure, choose_recovery_action
from .reliability import CircuitBreaker
from .settings import Settings, get_settings
from .storage import EncryptedReferenceStore, LocalFileObjectBackend, StaticKeyProvider
from .telemetry import normalize_telemetry_event
from .tokenization import estimate_tokens
from .schemas import (
    AgentRunRequest,
    AgentRunResponse,
    AttemptResult,
    BaselineComparison,
    ModelSpec,
    OutputShapingMetrics,
    PluginDiagnostic,
    PluginDiagnosticsResponse,
    RunState,
    TaskProfile,
    TaskType,
    TraceEvent,
    VerificationResult,
)
from .verification import (
    RUBRIC_SCORE_BY_TIER,
    simulated_rubric_score,
    verification_passed,
    verification_score,
    verify,
)


MODELS = load_models()


def _output_instruction(request: AgentRunRequest) -> str:
    instructions = {
        "terse": " Be concise; return only what is needed and do not restate the request.",
        "balanced": " Avoid ceremonial preambles and unnecessary repetition.",
        "detailed": " Include the detail needed to make the answer independently useful.",
    }
    return instructions[request.constraints.verbosity]


def profile_request(request: AgentRunRequest) -> TaskProfile:
    lowered = request.prompt.lower()
    task_type = request.task_type
    reasons: list[str] = []
    if task_type == TaskType.AUTO:
        if "grammar" in lowered:
            task_type = TaskType.GRAMMAR_CLASSIFICATION
            reasons.append("Grammar classification cue detected in the prompt.")
        elif "extract" in lowered or "required fields" in lowered:
            task_type = TaskType.EXTRACTION
            reasons.append("Structured extraction cue detected in the prompt.")
        elif "policy" in lowered and ("ad" in lowered or "claim" in lowered):
            task_type = TaskType.POLICY_AD_REVIEW
            reasons.append("Advertising policy review cue detected.")
        elif "ad copy" in lowered or "ad quality" in lowered:
            task_type = TaskType.AD_QUALITY
            reasons.append("Advertising quality cue detected in the prompt.")
        elif "classify" in lowered or "category" in lowered:
            task_type = TaskType.CLASSIFICATION
            reasons.append("Classification cue detected in the prompt.")
        elif any(cue in lowered for cue in ("solve", "reason", "calculate")):
            task_type = TaskType.COMPLEX_REASONING
            reasons.append("Reasoning cue detected in the prompt.")
        elif "summar" in lowered:
            task_type = TaskType.SUMMARIZATION
            reasons.append("Summarization cue detected in the prompt.")
        elif "rewrite" in lowered:
            task_type = TaskType.REWRITING
            reasons.append("Rewriting cue detected in the prompt.")
        else:
            task_type = TaskType.REWRITING
            reasons.append("Safe default applied because no specialized cue matched.")

    high_risk = task_type == TaskType.POLICY_AD_REVIEW
    medium_risk = task_type == TaskType.AD_QUALITY
    complex_task = task_type in {TaskType.COMPLEX_REASONING, TaskType.POLICY_AD_REVIEW}
    medium_task = task_type in {TaskType.SUMMARIZATION, TaskType.REWRITING, TaskType.AD_QUALITY}
    input_tokens = estimate_tokens(request.prompt) + estimate_tokens(request.context)
    output_tokens = 180 if complex_task else 80
    structured_tasks = {
        TaskType.CLASSIFICATION,
        TaskType.EXTRACTION,
        TaskType.GRAMMAR_CLASSIFICATION,
        TaskType.POLICY_AD_REVIEW,
    }
    output_format = request.constraints.output_format
    if output_format == "text" and task_type in structured_tasks:
        output_format = "json"
        reasons.append("Structured JSON output selected for this task type.")
    return TaskProfile(
        task_type=task_type,
        complexity="high" if complex_task else "medium" if medium_task else "low",
        risk_level="high" if high_risk else "medium" if medium_risk else "low",
        reasoning_requirement="high" if complex_task else "low",
        tool_requirement=request.constraints.requires_tools,
        grounding_requirement=bool(request.context),
        expected_output_format=output_format,
        context_length=len(request.context or ""),
        estimated_input_tokens=input_tokens,
        estimated_output_tokens=output_tokens,
        quality_threshold=request.constraints.quality_threshold,
        max_cost_usd=request.constraints.max_cost_usd,
        max_latency_ms=request.constraints.max_latency_ms,
        allowed_tiers=request.constraints.allowed_tiers,
        allowed_providers=request.constraints.allowed_providers,
        reasons=reasons,
    )


PASS_PRIORS: dict[str, dict[str, float]] = load_routing_config()["pass_priors"]
PASS_MODEL = PriorPassProbabilityModel(PASS_PRIORS, load_routing_config()["version"])


def estimated_cost(model: ModelSpec, input_tokens: int, output_tokens: int) -> float:
    return (
        input_tokens * model.input_price_per_million
        + output_tokens * model.output_price_per_million
    ) / 1_000_000


def filter_models(
    profile: TaskProfile,
    models: list[ModelSpec] | None = None,
    *,
    enforce_simulated_quality: bool = False,
) -> tuple[list[ModelSpec], list[str]]:
    eligible: list[ModelSpec] = []
    exclusions: list[str] = []
    needed_tokens = profile.estimated_input_tokens + profile.estimated_output_tokens
    for model in models or MODELS:
        reason = None
        if not model.healthy:
            reason = "unhealthy"
        elif model.tier not in profile.allowed_tiers:
            reason = "tier blocked by policy"
        elif profile.allowed_providers and model.provider not in profile.allowed_providers:
            reason = "provider blocked by policy"
        elif profile.task_type not in model.supported_task_types:
            reason = "unsupported task type"
        elif needed_tokens > model.context_window:
            reason = "context window too small"
        elif profile.tool_requirement and not model.tool_use:
            reason = "tool use is required"
        elif (
            enforce_simulated_quality
            and (rubric_score := simulated_rubric_score(profile.task_type, model.tier))
            is not None
            and rubric_score < profile.quality_threshold
        ):
            reason = (
                f"simulated quality {rubric_score:.2f} is below required "
                f"{profile.quality_threshold:.2f}"
            )
        elif estimated_cost(model, profile.estimated_input_tokens, profile.estimated_output_tokens) > profile.max_cost_usd:
            reason = "cost budget exceeded"
        elif model.average_latency_ms > profile.max_latency_ms:
            reason = "latency budget exceeded"
        if reason:
            exclusions.append(f"{model.model_id}: {reason}")
        else:
            eligible.append(model)
    return eligible, exclusions


def rank_models(
    models: list[ModelSpec], profile: TaskProfile, pass_model: PassProbabilityModel = PASS_MODEL
) -> list[ModelSpec]:
    complexity_key = profile.complexity if profile.complexity in {"low", "medium", "high"} else "medium"
    tier_order = {"small": 0, "medium": 1, "large": 2}
    ordered = sorted(models, key=lambda model: tier_order[model.tier])

    def path_cost(index: int) -> float:
        model = ordered[index]
        direct = estimated_cost(
            model, profile.estimated_input_tokens, profile.estimated_output_tokens
        )
        if index == len(ordered) - 1:
            return direct
        pass_probability = pass_model.predict(
            complexity_key, model.tier, profile.task_type, profile.risk_level,
            profile.quality_threshold, model.historical_success_rate,
        )
        return direct + (1 - pass_probability) * path_cost(index + 1)

    first = min(range(len(ordered)), key=path_cost)
    return ordered[first:]


@dataclass(frozen=True)
class Generation:
    answer: Any
    input_tokens: int
    output_tokens: int
    latency_ms: int
    token_source: str = "estimated"
    finish_reason: str | None = "stop"


class ProviderError(Exception):
    def __init__(self, message: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


class Provider(Protocol):
    def generate(
        self, model: ModelSpec, request: AgentRunRequest, profile: TaskProfile
    ) -> Generation: ...

    def health(self) -> bool: ...


class MockProvider:
    def health(self) -> bool:
        return True

    def generate(self, model: ModelSpec, request: AgentRunRequest, profile: TaskProfile) -> Generation:
        input_tokens = profile.estimated_input_tokens + 18
        fixture = None
        if request.fixture_id:
            dataset = load_benchmark_dataset()
            fixture = next(
                (item for item in dataset.fixtures if item.id == request.fixture_id), None
            )
        if fixture and fixture.expected_answer is not None:
            answer = (
                fixture.expected_answer
                if self._fixture_passes(fixture.id, fixture.quality_threshold, model)
                else self._wrong_answer(fixture.expected_answer)
            )
        elif profile.task_type == TaskType.CLASSIFICATION:
            answer: Any = {"label": "account_access", "confidence": 0.96}
        elif profile.task_type == TaskType.EXTRACTION:
            answer = self._extract_fields(request.context or request.prompt)
        elif profile.task_type == TaskType.GRAMMAR_CLASSIFICATION:
            incorrect_cues = (" reports is ", " they was ", " he have ", " she go ")
            normalized = f" {request.prompt.lower()} "
            answer = {"label": "incorrect" if any(cue in normalized for cue in incorrect_cues) else "correct"}
        elif profile.task_type == TaskType.COMPLEX_REASONING:
            expected = request.expected_answer if request.expected_answer is not None else 42
            answer = expected if model.tier != "small" else self._wrong_answer(expected)
        elif profile.task_type == TaskType.POLICY_AD_REVIEW:
            answer = {
                "decision": "review_required" if model.tier == "small" else "reject",
                "policy_reasons": ["Unsubstantiated outcome claim"],
            }
            if model.tier != "small":
                answer["evidence"] = ["The phrase 'guaranteed results' lacks support."]
        elif profile.task_type == TaskType.SUMMARIZATION:
            answer = self._summarize_text(request.context or request.prompt, request.prompt)
        elif profile.task_type == TaskType.REWRITING:
            answer = self._rewrite_text(request.prompt)
        elif profile.task_type == TaskType.AD_QUALITY:
            answer = self._evaluate_ad(request.prompt, model)
        else:
            answer = f"CORA mock response from {model.model_id}: {request.prompt[:120]}"
        output_tokens = estimate_tokens(json.dumps(answer))
        if fixture and fixture.mock_failure_output_tokens:
            expected_failure = (
                not self._fixture_passes(fixture.id, fixture.quality_threshold, model)
                if fixture.expected_answer is not None
                else RUBRIC_SCORE_BY_TIER[model.tier] < fixture.quality_threshold
            )
            if expected_failure:
                output_tokens = fixture.mock_failure_output_tokens
        return Generation(answer, input_tokens, output_tokens, model.average_latency_ms, "simulated_estimate")

    @staticmethod
    def _fixture_passes(fixture_id: str, quality_threshold: float, model: ModelSpec) -> bool:
        if model.tier == "large":
            return True
        digest = hashlib.sha256(f"{fixture_id}:{model.model_id}".encode("utf-8")).digest()
        sample = int.from_bytes(digest[:8], "big") / (2**64 - 1)
        quality_penalty = max(0.0, quality_threshold - 0.8) * 0.75
        probability = max(0.05, min(0.99, model.historical_success_rate - quality_penalty))
        return sample < probability

    @staticmethod
    def _wrong_answer(expected: Any) -> Any:
        if isinstance(expected, (int, float)):
            return expected + 1
        return "verification-miss"

    @staticmethod
    def _extract_fields(text: str) -> dict[str, str]:
        fields: dict[str, str] = {}
        for key, output_key in (("Customer", "customer"), ("Issue", "issue"), ("Due date", "due_date")):
            match = re.search(rf"{key}:\s*([^.;]+(?:-\d{{2}}-\d{{2}})?)", text, re.IGNORECASE)
            fields[output_key] = match.group(1).strip() if match else "unknown"
        return fields

    @staticmethod
    def _word_limit(prompt: str, default: int = 30) -> int:
        match = re.search(r"(?:at most|under)\s+(\d+)\s+words?", prompt, re.IGNORECASE)
        return int(match.group(1)) if match else default

    @classmethod
    def _summarize_text(cls, text: str, prompt: str) -> str:
        normalized = " ".join(text.split())
        words = normalized.split()
        return " ".join(words[: cls._word_limit(prompt)])

    @classmethod
    def _rewrite_text(cls, prompt: str) -> str:
        source = prompt.rsplit(":", 1)[-1].strip() if ":" in prompt else prompt.strip()
        substitutions = (
            (r"\bwe messed up\b", "we encountered issues with"),
            (r"\beverybody needs to wait\b", "the rollout is paused while corrective work is completed"),
            (r"\bkind of late\b", "delayed"),
            (r"\bseveral dependencies were not ready\b", "several dependencies were unavailable"),
            (r"\bbut the team has a new plan\b", "and the team has established a revised delivery plan"),
            (r"\blogin thing\b", "login issue"),
            (r"\bit should be okay now\b", "the service is expected to operate normally"),
        )
        rewritten = source
        for pattern, replacement in substitutions:
            rewritten = re.sub(pattern, replacement, rewritten, flags=re.IGNORECASE)
        rewritten = rewritten.strip().rstrip(".") + "."
        rewritten = rewritten[0].upper() + rewritten[1:]
        words = rewritten.split()
        return " ".join(words[: cls._word_limit(prompt, default=60)])

    @staticmethod
    def _evaluate_ad(prompt: str, model: ModelSpec) -> dict[str, Any]:
        lowered = prompt.lower()
        unsupported = [phrase for phrase in ("best", "ever", "guaranteed", "cures every") if phrase in lowered]
        has_action = any(phrase in lowered for phrase in ("start", "book", "buy", "try", "contact", "learn"))
        issues = []
        if unsupported:
            issues.append(f"Unsupported claim language requires evidence: {', '.join(unsupported)}.")
        if not has_action:
            issues.append("The copy needs a specific next action.")
        if not issues:
            issues.append("The benefit should be tied to a measurable customer outcome.")
        content_score = RUBRIC_SCORE_BY_TIER[model.tier] - (0.2 if unsupported else 0) - (0.1 if not has_action else 0)
        return {
            "ad_quality_score": round(max(0.0, content_score), 2),
            "issues": issues,
            "recommendation": (
                "Replace unsupported claims with a measurable, sourced benefit and retain a clear call to action."
                if unsupported
                else "State one measurable benefit and keep the call to action specific."
            ),
        }


class AzureOpenAIProvider:
    """Config-driven Azure OpenAI adapter. No secrets or endpoints are hardcoded."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def health(self) -> bool:
        return self._settings.azure_configured()

    def generate(
        self, model: ModelSpec, request: AgentRunRequest, profile: TaskProfile
    ) -> Generation:
        settings = self._settings
        deployment = settings.deployment_for_tier(model.tier)
        if not deployment or not settings.azure_configured():
            raise ProviderError(f"Azure deployment for tier '{model.tier}' is not configured.")
        wants_json = profile.expected_output_format == "json" or isinstance(request.expected_answer, dict)
        contracts = {
            TaskType.CLASSIFICATION: 'Return JSON: {"label": one of "account_access", "billing", "technical", "confidence": number}.',
            TaskType.EXTRACTION: 'Return JSON with exactly: customer, issue, due_date.',
            TaskType.GRAMMAR_CLASSIFICATION: 'Return JSON: {"label": either "correct" or "incorrect"}.',
            TaskType.POLICY_AD_REVIEW: 'Return JSON with: decision, policy_reasons (array), evidence (array).',
            TaskType.COMPLEX_REASONING: 'Return only the final numeric answer with no explanation.',
            TaskType.SUMMARIZATION: 'Summarize only the supplied evidence and obey the requested word limit.',
            TaskType.REWRITING: 'Return only the rewritten content.',
            TaskType.AD_QUALITY: 'Return JSON with: score, issues (array), recommendation.',
        }
        system = "You are a precise assistant. " + contracts.get(profile.task_type, "Follow the requested format exactly.")
        system += _output_instruction(request)
        if wants_json:
            system += " Return strictly valid JSON."
        user = request.prompt if not request.context else f"{request.prompt}\n\nContext:\n{request.context}"
        url = (
            f"{settings.azure_endpoint.rstrip('/')}/openai/deployments/{deployment}"
            f"/chat/completions?api-version={settings.azure_api_version}"
        )
        payload: dict[str, Any] = {
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": min(
                model.max_output_tokens,
                request.constraints.max_output_tokens
                or max(64, profile.estimated_output_tokens * 2),
            ),
            "temperature": (
                request.constraints.temperature
                if request.constraints.temperature is not None
                else settings.azure_temperature
            ),
        }
        if wants_json:
            payload["response_format"] = {"type": "json_object"}
        try:
            started = time.perf_counter()
            with httpx.Client(timeout=settings.request_timeout_s) as client:
                response = client.post(
                    url,
                    headers={"api-key": settings.azure_api_key, "Content-Type": "application/json"},
                    json=payload,
                )
            response.raise_for_status()
            body = response.json()
            elapsed_ms = max(1, round((time.perf_counter() - started) * 1000))
        except (httpx.HTTPError, ValueError) as error:
            status = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else None
            retryable = isinstance(error, (httpx.TimeoutException, httpx.NetworkError)) or status in {408, 429} or bool(status and status >= 500)
            raise ProviderError(f"Azure call failed: {error}", retryable=retryable) from error
        try:
            content = body["choices"][0]["message"]["content"]
            finish_reason = body["choices"][0].get("finish_reason", "stop")
            usage = body.get("usage", {})
            input_tokens = int(usage.get("prompt_tokens", profile.estimated_input_tokens))
            output_tokens = int(usage.get("completion_tokens", estimate_tokens(content)))
        except (KeyError, IndexError, TypeError) as error:
            raise ProviderError(f"Azure response was malformed: {error}") from error
        answer: Any = content
        if wants_json:
            try:
                answer = json.loads(content)
            except json.JSONDecodeError:
                answer = content
        elif profile.task_type == TaskType.COMPLEX_REASONING:
            try:
                numeric = float(content.strip())
                answer = int(numeric) if numeric.is_integer() else numeric
            except ValueError:
                answer = content
        token_source = "provider_reported" if "prompt_tokens" in usage and "completion_tokens" in usage else "estimated_fallback"
        return Generation(answer, input_tokens, output_tokens, elapsed_ms, token_source, finish_reason)


class OpenAICompatibleProvider:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def health(self) -> bool:
        return bool(self._settings.openai_api_key)

    def generate(
        self, model: ModelSpec, request: AgentRunRequest, profile: TaskProfile
    ) -> Generation:
        if not self._settings.openai_api_key or not model.deployment_name:
            raise ProviderError("OpenAI-compatible provider is not configured.", retryable=False)
        user = request.prompt if not request.context else f"{request.prompt}\n\nContext:\n{request.context}"
        payload: dict[str, Any] = {
            "model": model.deployment_name,
            "messages": [
                {"role": "system", "content": "Return a precise answer that follows the requested format." + _output_instruction(request)},
                {"role": "user", "content": user},
            ],
            "temperature": (
                request.constraints.temperature
                if request.constraints.temperature is not None
                else 0
            ),
            "max_tokens": min(
                model.max_output_tokens,
                request.constraints.max_output_tokens
                or max(64, profile.estimated_output_tokens * 2),
            ),
        }
        if model.supports_reasoning_effort:
            payload["reasoning_effort"] = request.constraints.reasoning_effort
        if profile.expected_output_format == "json":
            payload["response_format"] = {"type": "json_object"}
        try:
            response = httpx.post(
                f"{self._settings.openai_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {self._settings.openai_api_key}"},
                json=payload,
                timeout=self._settings.request_timeout_s,
            )
            response.raise_for_status()
            body = response.json()
            content = body["choices"][0]["message"]["content"]
            finish_reason = body["choices"][0].get("finish_reason", "stop")
            usage = body.get("usage", {})
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
            status = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else None
            retryable = isinstance(error, (httpx.TimeoutException, httpx.NetworkError)) or status in {408, 429} or bool(status and status >= 500)
            raise ProviderError(f"OpenAI-compatible call failed: {error}", retryable=retryable) from error
        answer: Any = content
        if profile.expected_output_format == "json":
            try:
                answer = json.loads(content)
            except json.JSONDecodeError:
                pass
        return Generation(
            answer=answer,
            input_tokens=int(usage.get("prompt_tokens", profile.estimated_input_tokens)),
            output_tokens=int(usage.get("completion_tokens", estimate_tokens(content))),
            latency_ms=model.average_latency_ms,
            token_source=(
                "provider_reported"
                if "prompt_tokens" in usage and "completion_tokens" in usage
                else "estimated_fallback"
            ),
            finish_reason=finish_reason,
        )


class ProviderRegistry:
    def __init__(self, providers: dict[str, Provider], default: Provider | None = None) -> None:
        self.providers = providers
        self.default = default

    def health(self) -> bool:
        return any(provider.health() for provider in self.providers.values())

    def generate(
        self, model: ModelSpec, request: AgentRunRequest, profile: TaskProfile
    ) -> Generation:
        provider = self.providers.get(model.provider, self.default)
        if provider is None:
            raise ProviderError(f"Provider '{model.provider}' is not registered.", retryable=False)
        return provider.generate(model, request, profile)


def build_provider(settings: Settings | None = None) -> Provider:
    settings = settings or get_settings()
    if settings.mode == "azure":
        if not settings.azure_configured():
            raise RuntimeError("Azure mode is selected but Azure OpenAI is not fully configured.")
        return AzureOpenAIProvider(settings)
    if settings.mode == "multi":
        providers: dict[str, Provider] = {"mock": MockProvider()}
        if settings.azure_configured():
            providers["azure"] = AzureOpenAIProvider(settings)
        if settings.openai_api_key:
            providers["openai"] = OpenAICompatibleProvider(settings)
        return ProviderRegistry(providers)
    return MockProvider()


class CoraEngine:
    def __init__(
        self, store: RunStore, provider: Provider | None = None,
        pass_model: PassProbabilityModel | None = None,
        semantic_cache: HashedSemanticCache | PersistentSemanticCache | None = None,
        models: list[ModelSpec] | None = None,
        settings: Settings | None = None,
        plugin_runtime: PluginRuntimeBundle | None = None,
    ) -> None:
        self.store = store
        self._settings = settings or get_settings()
        self.plugin_runtime = plugin_runtime or build_plugin_runtime(self._settings)
        self._routing_config = load_routing_config()
        self.provider = provider or build_provider(self._settings)
        self.pass_model = pass_model or HistoricalPassProbabilityModel(
            PASS_MODEL, self.store.pass_outcomes
        )
        self.semantic_cache = semantic_cache or PersistentSemanticCache(
            store,
            similarity_threshold=self._settings.semantic_cache_similarity_threshold,
            ttl_seconds=self._settings.semantic_cache_ttl_seconds,
            max_entries_per_project=self._settings.semantic_cache_max_entries_per_project,
            min_tokens=self._settings.semantic_cache_min_tokens,
        )
        self.models = models or MODELS
        self.mode = self._settings.mode if isinstance(self.provider, (AzureOpenAIProvider, ProviderRegistry)) else "mock"
        self.circuit_breaker = CircuitBreaker()
        reference_store: ReferenceStore = LocalReferenceStore(
            ttl_seconds=self._settings.context_reference_ttl_seconds,
            max_content_bytes=self._settings.max_reference_content_bytes,
        )
        if self._settings.reference_storage_backend == "encrypted_local":
            reference_store = EncryptedReferenceStore(
                store,
                LocalFileObjectBackend(Path(self._settings.encrypted_object_path)),
                StaticKeyProvider.from_base64(
                    self._settings.encryption_master_key.get_secret_value(),
                    self._settings.encryption_key_version,
                ),
                ttl_seconds=self._settings.context_reference_ttl_seconds,
                max_content_bytes=self._settings.max_reference_content_bytes,
            )
        self.context_optimizer = ContextOptimizer(
            ttl_seconds=self._settings.context_reference_ttl_seconds,
            reference_store=reference_store,
        )
        self.optimizer_registry = OptimizerRegistry(self._settings)

    def _plugin_manifest(self, plugin_id: str) -> PluginManifest:
        return next(
            registration.manifest
            for registration in self.plugin_runtime.registrations
            if registration.manifest.plugin_id == plugin_id
        )

    def _optimizer_candidates(self, content: ContentBundle) -> list[Any]:
        candidates: list[Any] = []
        if self._plugin_manifest("llmlingua").enabled:
            candidates.append(self.plugin_runtime.llmlingua)
        candidates.extend(self.optimizer_registry.candidates(content))
        return candidates

    def _emit_plugin_telemetry(
        self, response: AgentRunResponse, request: AgentRunRequest
    ) -> None:
        manifest = self._plugin_manifest("otlp-http-telemetry-exporter")
        if not manifest.enabled:
            return
        try:
            result = asyncio.run(
                self.plugin_runtime.otlp.export(
                    [
                        normalize_telemetry_event({
                            "event": (
                                "cora.run.completed"
                                if response.status is RunState.COMPLETED
                                else "cora.run.failure"
                            ),
                            "tenant_id": request.tenant_id or "unscoped-tenant",
                            "project_id": request.project_id or "unscoped-project",
                            "status": response.status.value.casefold(),
                            "provenance": "cora-engine",
                            "attributes": {
                                "run_id": response.run_id,
                                "attempt_count": len(response.attempts),
                                "input_tokens": response.total_input_tokens,
                                "output_tokens": response.total_output_tokens,
                                "estimated_cost_usd": response.estimated_cost_usd,
                                "latency_ms": response.latency_ms,
                                "quality_score": response.quality_score,
                            },
                        })
                    ]
                )
            )
            action = "invoked" if result.exported_count else "fallback"
            reason = f" reason={result.reason}" if result.reason else ""
            response.trace.append(
                TraceEvent(
                    state=response.status,
                    detail=(
                        f"adapter=otlp-http-telemetry-exporter version={manifest.version} "
                        f"action={action} accepted={result.exported_count} "
                        f"dropped={result.dropped_count}.{reason}"
                    ),
                )
            )
        except Exception as error:
            response.trace.append(
                TraceEvent(
                    state=response.status,
                    detail=(
                        f"adapter=otlp-http-telemetry-exporter version={manifest.version} "
                        f"action=fallback reason=export_error:{type(error).__name__}."
                    ),
                )
            )

    def plugin_diagnostics(self) -> PluginDiagnosticsResponse:
        installed = dict(self.plugin_runtime.installed_dependencies)
        diagnostics = [
            PluginDiagnostic(
                plugin_id=registration.manifest.plugin_id,
                kind=registration.manifest.kind.value,
                implementation="adapter",
                installed=(
                    installed.get(registration.manifest.optional_dependency, True)
                ),
                available=registration.manifest.available,
                enabled=registration.manifest.enabled,
                status=registration.manifest.status.value,
                health=registration.manifest.status.value == "ready",
                version=registration.manifest.version,
                capabilities=list(registration.manifest.capabilities),
                data_egress=registration.manifest.data_egress,
                fallback_reason=registration.manifest.reason,
            )
            for registration in self.plugin_runtime.registrations
        ]
        diagnostics.extend(
            PluginDiagnostic(
                plugin_id=optimizer.optimizer_id,
                kind="context_optimizer",
                implementation="builtin",
                installed=True,
                available=True,
                enabled=True,
                status="ready",
                health=True,
                version=optimizer.plugin_version,
                capabilities=list(optimizer.capabilities),
                data_egress=False,
            )
            for optimizer in self.optimizer_registry.providers
        )
        diagnostics.append(
            PluginDiagnostic(
                plugin_id=(
                    "mock-provider"
                    if isinstance(self.provider, MockProvider)
                    else "configured-provider"
                ),
                kind="model_provider",
                implementation=(
                    "mocked" if isinstance(self.provider, MockProvider) else "adapter"
                ),
                installed=True,
                available=self.provider.health(),
                enabled=True,
                status="ready" if self.provider.health() else "degraded",
                health=self.provider.health(),
                version="1.0.0",
                capabilities=["cora_selected_model_transport"],
                data_egress=not isinstance(self.provider, MockProvider),
                fallback_reason=(
                    None if self.provider.health() else "Configured provider is unhealthy."
                ),
            )
        )
        return PluginDiagnosticsResponse(
            plugins=sorted(diagnostics, key=lambda item: (item.kind, item.plugin_id))
        )

    def analyze_and_optimize(
        self,
        request: AgentRunRequest,
    ) -> dict[str, Any]:
        content = ContentBundle.from_text(
            request.context or "",
            tenant_id=request.tenant_id,
            project_id=request.project_id,
        )
        profile = profile_request(request)
        inspection = inspect_content(content, profile)
        if request.exactness:
            inspection = inspection.model_copy(update={
                "exactness_required": True,
                "evidence_critical": True,
                "safety_signals": sorted(set(inspection.safety_signals + ["request_exactness"])),
            })
        requested_level = CompressionLevel(
            "balanced" if request.optimization_mode == "auto" else request.optimization_mode
        )
        decision = decide_compression(inspection, requested_level)
        compression: CompressionResult | None = None
        if decision.eligible:
            for optimizer in self._optimizer_candidates(content):
                plan = asyncio.run(optimizer.analyze(content, profile))
                if not plan.eligible:
                    continue
                plan = plan.model_copy(update={
                    "level": decision.selected_level,
                    "estimated_information_risk": decision.estimated_information_risk,
                })
                compression = asyncio.run(optimizer.compress(content, plan))
                if compression.changed:
                    break
        optimized_content = compression.optimized.text if compression and compression.changed else content.text
        stored = None
        if compression and compression.changed:
            retained = redact_text(content.text) if request.retention_mode == "pii_redacted" else content.text
            stored = self.context_optimizer.reference_store.put(
                retained,
                tenant_id=request.tenant_id,
                project_id=request.project_id,
                retention_mode=request.retention_mode,
            )
        original_tokens = compression.original_tokens if compression else inspection.original_tokens
        optimized_tokens = compression.optimized_tokens if compression else original_tokens
        return {
            "plan": {
                "selected_level": decision.selected_level,
                "eligible": decision.eligible,
                "estimated_information_risk": decision.estimated_information_risk,
                "reasons": decision.reasons,
                "skip_reason": decision.skip_reason,
            },
            "inspection": inspection.model_dump(mode="json"),
            "result": {
                "compression_id": stored.reference_id if stored else None,
                "optimized_content": optimized_content,
                "content_type": inspection.content_types[0] if inspection.content_types else "text",
                "method": compression.strategy if compression and compression.changed else "none",
                "original_estimated_tokens": original_tokens,
                "optimized_estimated_tokens": optimized_tokens,
                "estimated_tokens_saved": max(0, original_tokens - optimized_tokens),
                "estimated_reduction_percent": round(
                    (original_tokens - optimized_tokens) / original_tokens * 100, 2
                ) if original_tokens else 0,
                "changed": bool(compression and compression.changed),
                "reversible": stored is not None,
                "retrieval_policy": request.retention_mode if stored else "none",
                "metric_source": compression.token_metric_source if compression else "estimated",
                "optimizer_id": compression.optimizer_id if compression else "builtin-noop",
                "optimizer_version": compression.optimizer_version if compression else "1.0",
            },
        }

    def run(
        self, request: AgentRunRequest, strategy: str = "cora", persist: bool = True
    ) -> AgentRunResponse:
        run_id = str(uuid4())
        trace = [TraceEvent(state=RunState.RECEIVED, detail="Request validated.")]
        baseline_profile = profile_request(request)
        trace.append(TraceEvent(state=RunState.PROFILED, detail="; ".join(baseline_profile.reasons)))
        semantic_manifest = self._plugin_manifest("semantic-router-task-profiler")
        if semantic_manifest.enabled:
            semantic_profile = (
                self.plugin_runtime.semantic_router.profile(request)
                if semantic_manifest.status.value == "ready"
                else baseline_profile
            )
            features = getattr(semantic_profile, "features", None)
            if features:
                baseline_profile = semantic_profile
                trace.append(
                    TraceEvent(
                        state=RunState.PROFILED,
                        detail=(
                            f"adapter=semantic-router-task-profiler version={semantic_manifest.version} "
                            f"action=invoked advisory_features="
                            f"{json.dumps(features, sort_keys=True, separators=(',', ':'))}; "
                            "routing_authority=cora."
                        ),
                    )
                )
            else:
                trace.append(
                    TraceEvent(
                        state=RunState.PROFILED,
                        detail=(
                            f"adapter=semantic-router-task-profiler version={semantic_manifest.version} "
                            f"action=fallback reason={semantic_manifest.reason or 'no_confident_advisory_profile'}; "
                            "routing_authority=cora."
                        ),
                    )
                )
        context_optimization: ContextOptimization | None = None
        compression_result: CompressionResult | None = None
        selected_execution_plan = None
        recovery_actions = []
        protected_spans = ()
        span_risk_assessment: SpanRiskAssessment | None = None
        provider_request = request
        context_variant = "original"
        vaeg_mode = self._settings.effective_vaeg_mode()
        vaeg_planning_enabled = vaeg_mode != "legacy"
        vaeg_candidate_approved = (
            vaeg_mode == "candidate"
            and (self.mode == "mock" or request.fixture_id is not None)
        )
        if vaeg_mode == "candidate" and not vaeg_candidate_approved:
            vaeg_mode = "shadow"
            trace.append(TraceEvent(
                state=RunState.PROFILED,
                detail=(
                    "VAEG candidate execution was not approved for this traffic; "
                    "planner downgraded to informational shadow mode."
                ),
            ))
        if vaeg_planning_enabled:
            protected_spans = extract_protected_spans(
                request.context or "",
                tenant_id=request.tenant_id,
                project_id=request.project_id,
                run_id=run_id,
                max_spans=self._settings.vaeg_max_protected_spans,
            )
            span_risk_assessment = assess_critical_information_loss(
                protected_spans,
                request.context or "",
                request.context or "",
                uncertainty_margin=self._settings.vaeg_uncertainty_margin,
            )
        optimization_requested = request.optimize_context or request.optimization_mode != "off"
        if optimization_requested and request.context:
            content = (
                ContentBundle(
                    segments=[
                        ContentSegment.from_text(
                            str(segment["content"]),
                            segment_id=str(segment.get("segment_id", f"context-{index}")),
                            role=segment.get("role"),
                            content_type=str(segment.get("content_type", "text")),
                            source=segment.get("source"),
                            tool_name=segment.get("tool_name"),
                            cache_frozen=bool(segment.get("cache_frozen", False)),
                            metadata=segment.get("metadata", {}),
                        )
                        for index, segment in enumerate(request.context_segments)
                    ],
                    tenant_id=request.tenant_id,
                    project_id=request.project_id,
                    run_id=run_id,
                )
                if request.context_segments
                else ContentBundle.from_text(
                    request.context,
                    tenant_id=request.tenant_id,
                    project_id=request.project_id,
                    run_id=run_id,
                )
            )
            inspection = inspect_content(content, baseline_profile)
            if request.exactness:
                inspection = inspection.model_copy(update={
                    "exactness_required": True,
                    "evidence_critical": True,
                    "safety_signals": sorted(set(inspection.safety_signals + ["request_exactness"])),
                })
            trace.append(TraceEvent(
                state=RunState.CONTENT_INSPECTED,
                detail=(
                    f"Inspected {inspection.original_tokens} estimated tokens; "
                    f"types={','.join(inspection.content_types)}; "
                    f"redundancy={inspection.redundancy_score:.2f}; "
                    f"protected_spans={len(protected_spans)}."
                ),
            ))
            requested_level = CompressionLevel(
                "balanced" if request.optimization_mode in {"auto", "off"} else request.optimization_mode
            )
            decision = decide_compression(inspection, requested_level)
            trace.append(
                TraceEvent(
                    state=RunState.OPTIMIZATION_PLANNED,
                    detail=f"Compression level {decision.selected_level}; {'; '.join(decision.reasons)}",
                )
            )
            if decision.eligible:
                for optimizer in self._optimizer_candidates(content):
                    is_llmlingua = optimizer is self.plugin_runtime.llmlingua
                    if is_llmlingua:
                        trace.append(
                            TraceEvent(
                                state=RunState.OPTIMIZATION_PLANNED,
                                detail=(
                                    "adapter=llmlingua version="
                                    f"{self._plugin_manifest('llmlingua').version} "
                                    "action=invoked stage=analyze."
                                ),
                            )
                        )
                    candidate = asyncio.run(optimizer.analyze(content, baseline_profile))
                    if not candidate.eligible:
                        if is_llmlingua:
                            trace.append(
                                TraceEvent(
                                    state=RunState.OPTIMIZATION_PLANNED,
                                    detail=(
                                        "adapter=llmlingua version="
                                        f"{self._plugin_manifest('llmlingua').version} "
                                        f"action=bypassed reason={candidate.skip_reason or 'ineligible'}."
                                    ),
                                )
                            )
                        continue
                    candidate = candidate.model_copy(update={
                        "level": decision.selected_level,
                        "estimated_information_risk": decision.estimated_information_risk,
                    })
                    compression_result = asyncio.run(optimizer.compress(content, candidate))
                    if compression_result.changed:
                        if is_llmlingua:
                            trace.append(
                                TraceEvent(
                                    state=RunState.CONTEXT_OPTIMIZED,
                                    detail=(
                                        "adapter=llmlingua version="
                                        f"{self._plugin_manifest('llmlingua').version} "
                                        "action=invoked result=accepted_by_quality_gates."
                                    ),
                                )
                            )
                        break
                    if is_llmlingua:
                        fallback_reason = next(
                            (
                                invariant.removeprefix("fallback_reason:")
                                for invariant in compression_result.invariants_checked
                                if invariant.startswith("fallback_reason:")
                            ),
                            "candidate_rejected",
                        )
                        trace.append(
                            TraceEvent(
                                state=RunState.CONTEXT_OPTIMIZED,
                                detail=(
                                    "adapter=llmlingua version="
                                    f"{self._plugin_manifest('llmlingua').version} "
                                    f"action=fallback reason={fallback_reason}; next=builtin."
                                ),
                            )
                        )
                if compression_result and compression_result.changed:
                    retained = (
                        redact_text(request.context)
                        if request.retention_mode == "pii_redacted"
                        else request.context
                    )
                    stored = self.context_optimizer.reference_store.put(
                        retained,
                        tenant_id=request.tenant_id,
                        project_id=request.project_id,
                        run_id=run_id,
                        retention_mode=request.retention_mode,
                    )
                    context_optimization = ContextOptimization(
                        compression_id=stored.reference_id if stored else None,
                        optimized_content=compression_result.optimized.text,
                        content_type=inspection.content_types[0] if inspection.content_types else "text",
                        method=compression_result.strategy,
                        original_chars=len(request.context),
                        optimized_chars=len(compression_result.optimized.text),
                        original_estimated_tokens=compression_result.original_tokens,
                        optimized_estimated_tokens=compression_result.optimized_tokens,
                        estimated_tokens_saved=compression_result.tokens_saved,
                        estimated_reduction_percent=round(compression_result.compression_ratio * 100, 2),
                        changed=True,
                        reversible=stored is not None,
                        metric_source=compression_result.token_metric_source,
                        retrieval_policy=request.retention_mode if stored else "none",
                        optimizer_id=compression_result.optimizer_id,
                        optimizer_version=compression_result.optimizer_version,
                        compression_level=str(compression_result.level),
                        estimated_information_risk=compression_result.estimated_information_risk,
                    )
                    trace.append(TraceEvent(
                        state=RunState.CONTEXT_OPTIMIZED,
                        detail=(
                            f"{compression_result.strategy}: {compression_result.original_tokens} to "
                            f"{compression_result.optimized_tokens} estimated tokens."
                        ),
                    ))
            if context_optimization is None:
                reason = decision.reasons[0] if decision.reasons else ""
                skip_reason = next(
                    (
                        code
                        for phrase, code in (
                            ("disabled", "disabled"),
                            ("minimum size", "input_too_small"),
                            ("reserved CORA marker", "reserved_marker"),
                            ("Source code", "source_code_bypass"),
                            ("Evidence-critical", "evidence_critical"),
                            ("little measurable redundancy", "no_benefit"),
                        )
                        if phrase in reason
                    ),
                    "no_benefit",
                )
                context_optimization = ContextOptimization(
                    compression_id=None,
                    optimized_content=request.context,
                    content_type=inspection.content_types[0] if inspection.content_types else "text",
                    method="none",
                    original_chars=len(request.context),
                    optimized_chars=len(request.context),
                    original_estimated_tokens=inspection.original_tokens,
                    optimized_estimated_tokens=inspection.original_tokens,
                    estimated_tokens_saved=0,
                    estimated_reduction_percent=0,
                    changed=False,
                    reversible=False,
                    metric_source=inspection.metric_source,
                    retrieval_policy="none",
                    optimizer_id="builtin-noop",
                    optimizer_version="1.0",
                    compression_level=str(decision.selected_level),
                    estimated_information_risk=decision.estimated_information_risk,
                    skip_reason=skip_reason,
                )
                trace.append(TraceEvent(
                    state=RunState.CONTEXT_OPTIMIZED,
                    detail=f"Original context retained; optimization skipped ({skip_reason}).",
                ))
            if vaeg_planning_enabled:
                transformed_context = (
                    context_optimization.optimized_content
                    if context_optimization and context_optimization.changed
                    else request.context
                )
                span_risk_assessment = assess_critical_information_loss(
                    protected_spans,
                    request.context,
                    transformed_context,
                    uncertainty_margin=self._settings.vaeg_uncertainty_margin,
                )
        profile = profile_request(provider_request)
        cache_behavior_version = self._cache_behavior_version(request)
        route_outcome_signature = (
            self._route_outcome_signature(request, cache_behavior_version)
            if strategy == "cora" and request.fixture_id is None
            else None
        )
        cache_key = self._cache_key(request, cache_behavior_version)
        semantic_scope = self._semantic_cache_scope(request, cache_behavior_version)
        cache_eligible = (
            persist
            and strategy == "cora"
            and profile.risk_level != "high"
            and request.retention_mode != "metadata_only"
        )
        if cache_eligible:
            cached = self.store.get_cached(cache_key, time.time())
            if cached:
                cached_response = AgentRunResponse.model_validate(cached["response"])
                source_model = next((model for model in self.models if cached_response.attempts and model.model_id == cached_response.attempts[-1].model_id), self.models[-1])
                current_results = verify(
                    cached_response.answer, request, profile, source_model,
                    simulation_mode=self.mode == "mock",
                    original_evidence=request.context,
                )
                if verification_passed(current_results):
                    baseline = self._baseline(baseline_profile, 0, 0, 0) if request.compare_baseline else None
                    response = AgentRunResponse(
                    run_id=run_id,
                    status=RunState.COMPLETED,
                    answer=cached_response.answer,
                    profile=profile,
                    attempts=[],
                    trace=trace
                    + [TraceEvent(state=RunState.COMPLETED, detail="Verified exact-cache result returned.")],
                    total_input_tokens=0,
                    total_output_tokens=0,
                    estimated_cost_usd=0,
                    latency_ms=0,
                    quality_score=verification_score(current_results),
                    baseline_comparison=baseline,
                    routing_explanation="Versioned exact-cache hit; no provider call was required.",
                    cache_hit=True,
                    cache_type="exact",
                    cache_source_run_id=cached["source_run_id"],
                    tenant_id=request.tenant_id,
                    project_id=request.project_id,
                    demo_data=self.mode == "mock",
                    context_optimization=context_optimization.metrics() if context_optimization else None,
                    )
                    payload = response.model_dump(mode="json")
                    payload["_prompt_preview"] = request.prompt[:160]
                    payload["_retention_mode"] = request.retention_mode
                    payload["_request_payload"] = request.model_dump(mode="json")
                    self.store.save(payload)
                    self.store.record_cache_event(run_id, cache_key, "HIT", cached["source_run_id"])
                    self._emit_plugin_telemetry(response, request)
                    return response
                self.store.record_cache_event(run_id, cache_key, "EXACT_REJECT", cached["source_run_id"])
            semantic = self.semantic_cache.lookup(
                semantic_scope,
                self._semantic_cache_text(request),
                minimum_confidence=max(
                    request.constraints.quality_threshold,
                    self._settings.semantic_cache_min_confidence,
                ),
            )
            if semantic:
                semantic_payload, similarity = semantic
                cached_response = AgentRunResponse.model_validate(semantic_payload["response"])
                source_model = (
                    next((model for model in MODELS if cached_response.attempts and model.model_id == cached_response.attempts[-1].model_id), MODELS[-1])
                )
                current_results = verify(
                    cached_response.answer, request, profile, source_model,
                    simulation_mode=self.mode == "mock",
                )
                if verification_passed(current_results):
                    baseline = self._baseline(baseline_profile, 0, 0, 0) if request.compare_baseline else None
                    response = AgentRunResponse(
                        run_id=run_id,
                        status=RunState.COMPLETED,
                        answer=cached_response.answer,
                        profile=profile,
                        attempts=[],
                        trace=trace + [TraceEvent(state=RunState.VERIFYING, detail="Re-verifying semantic-cache candidate."), TraceEvent(state=RunState.COMPLETED, detail="Verified semantic-cache result returned.")],
                        total_input_tokens=0,
                        total_output_tokens=0,
                        estimated_cost_usd=0,
                        latency_ms=0,
                        quality_score=verification_score(current_results),
                        baseline_comparison=baseline,
                        routing_explanation=f"Semantic-cache hit at {similarity:.3f} similarity; current verifiers passed.",
                        cache_hit=True,
                        cache_type="semantic",
                        cache_source_run_id=semantic_payload["source_run_id"],
                        tenant_id=request.tenant_id,
                        project_id=request.project_id,
                        demo_data=self.mode == "mock",
                        context_optimization=context_optimization.metrics() if context_optimization else None,
                    )
                    payload = response.model_dump(mode="json")
                    payload["_prompt_preview"] = request.prompt[:160]
                    payload["_retention_mode"] = request.retention_mode
                    payload["_request_payload"] = request.model_dump(mode="json")
                    self.store.save(payload)
                    self.store.record_cache_event(run_id, cache_key, "SEMANTIC_HIT", semantic_payload["source_run_id"])
                    self._emit_plugin_telemetry(response, request)
                    return response
        enforce_simulated_quality = (
            self.mode == "mock"
            and strategy == "cora"
            and request.fixture_id is None
        )
        eligible, exclusions = filter_models(
            profile,
            self.models,
            enforce_simulated_quality=enforce_simulated_quality,
        )
        if strategy == "cora" and compression_result and compression_result.changed:
            optimized_request = request.model_copy(
                update={"context": compression_result.optimized.text}
            )
            optimized_profile = profile_request(optimized_request)
            optimized_eligible, optimized_exclusions = filter_models(
                optimized_profile,
                self.models,
                enforce_simulated_quality=enforce_simulated_quality,
            )
            eligible_by_id = {model.model_id: model for model in eligible}
            eligible_by_id.update({model.model_id: model for model in optimized_eligible})
            eligible = [model for model in self.models if model.model_id in eligible_by_id]
            exclusions = [
                exclusion for exclusion in exclusions
                if exclusion.split(":", 1)[0] not in eligible_by_id
            ]
            exclusions.extend(
                exclusion for exclusion in optimized_exclusions
                if exclusion.split(":", 1)[0] not in eligible_by_id
                and exclusion not in exclusions
            )
        trace.append(
            TraceEvent(
                state=RunState.MODELS_FILTERED,
                detail=f"{len(eligible)} eligible; exclusions: {', '.join(exclusions) or 'none'}.",
            )
        )
        if not eligible:
            trace.append(
                TraceEvent(
                    state=RunState.FAILED,
                    detail="No healthy model satisfies the capability, cost, and latency constraints.",
                )
            )
            response = AgentRunResponse(
                run_id=run_id,
                status=RunState.FAILED,
                answer=None,
                profile=profile,
                attempts=[],
                trace=trace,
                total_input_tokens=0,
                total_output_tokens=0,
                estimated_cost_usd=0,
                latency_ms=0,
                quality_score=0,
                baseline_comparison=None,
                routing_explanation="All configured models were excluded before generation.",
                tenant_id=request.tenant_id,
                project_id=request.project_id,
                demo_data=self.mode == "mock",
                context_optimization=context_optimization.metrics() if context_optimization else None,
            )
            if persist:
                payload = response.model_dump(mode="json")
                payload["_prompt_preview"] = request.prompt[:160]
                payload["_retention_mode"] = request.retention_mode
                payload["_request_payload"] = request.model_dump(mode="json")
                self.store.save(payload)
            self._emit_plugin_telemetry(response, request)
            return response
        if route_outcome_signature is not None and persist:
            eligible = self._apply_route_outcome_memory(
                eligible,
                profile,
                request,
                route_outcome_signature,
                cache_behavior_version,
                trace,
            )
        route = self._route_for_strategy(eligible, profile, strategy)
        if strategy == "cora":
            vaeg_decision = None
            legacy_plans = build_execution_plans(
                baseline_profile,
                eligible,
                self.pass_model,
                caller_output_cap=request.constraints.max_output_tokens,
                max_attempts=request.constraints.max_attempts,
                compression=compression_result,
                reasoning_effort=request.constraints.reasoning_effort,
            )
            plans = legacy_plans
            if vaeg_planning_enabled and span_risk_assessment is not None:
                try:
                    vaeg_decision = plan_vaeg(
                        baseline_profile,
                        eligible,
                        self.pass_model,
                        protected_spans,
                        span_risk_assessment,
                        caller_output_cap=request.constraints.max_output_tokens,
                        max_attempts=request.constraints.max_attempts,
                        compression=compression_result,
                        reasoning_effort=request.constraints.reasoning_effort,
                        maximum_information_risk=(
                            request.constraints.max_critical_information_loss_risk
                        ),
                        minimum_evidence_confidence=(
                            self._settings.vaeg_min_evidence_confidence
                        ),
                        timeout_ms=self._settings.vaeg_planner_timeout_ms,
                        max_candidate_plans=self._settings.vaeg_max_candidate_plans,
                        max_graph_nodes=self._settings.vaeg_max_graph_nodes,
                    )
                    if vaeg_mode == "candidate":
                        plans = list(vaeg_decision.ranked)
                except VAEGPlanningError as error:
                    trace.append(TraceEvent(
                        state=RunState.EXECUTION_PLANNED,
                        detail=(
                            f"VAEG {vaeg_mode} planning fell back to legacy: "
                            f"{type(error).__name__}."
                        ),
                    ))
            if plans:
                selected_execution_plan = plans[0]
                if vaeg_decision is not None:
                    vaeg_summary = vaeg_decision.graph.trace_summary(
                        protected_spans,
                        span_risk_assessment,
                    )
                    vaeg_summary.update({
                        "mode": vaeg_mode,
                        "decision_applied": vaeg_mode == "candidate",
                        "proposed_path_id": (
                            vaeg_decision.selected.plan_id
                            if vaeg_decision.selected else None
                        ),
                        "executed_path_id": selected_execution_plan.plan_id,
                        "decision_different": (
                            vaeg_decision.selected is not None
                            and vaeg_decision.selected.plan_id
                            != selected_execution_plan.plan_id
                        ),
                        "planner_duration_ms": vaeg_decision.duration_ms,
                        "candidate_count": vaeg_decision.candidate_count,
                        "candidate_limit": self._settings.vaeg_max_candidate_plans,
                        "graph_node_limit": self._settings.vaeg_max_graph_nodes,
                        "timeout_ms": self._settings.vaeg_planner_timeout_ms,
                        "evidence_type": "simulated_demo",
                    })
                    selected_execution_plan = selected_execution_plan.model_copy(update={
                        "vaeg": vaeg_summary,
                    })
                context_variant = selected_execution_plan.context_variant
                if context_variant == "optimized" and context_optimization:
                    provider_request = request.model_copy(update={"context": context_optimization.optimized_content})
                    profile = profile_request(provider_request)
                selected_index = next(
                    (index for index, model in enumerate(route) if model.model_id == selected_execution_plan.model_id),
                    0,
                )
                route = route[selected_index:]
                trace.append(TraceEvent(
                    state=RunState.EXECUTION_PLANNED,
                    detail=(
                        f"Plan {selected_execution_plan.plan_id}: {context_variant} context, "
                        f"{selected_execution_plan.model_id}, output cap "
                        f"{selected_execution_plan.max_output_tokens}; "
                        f"planner_mode={vaeg_mode}; "
                        f"decision_applied={vaeg_mode == 'candidate'}."
                    ),
                ))
        elif optimization_requested and context_optimization:
            provider_request = request.model_copy(
                update={"context": context_optimization.optimized_content}
            )
            profile = profile_request(provider_request)
            context_variant = "optimized"
        attempts: list[AttemptResult] = []
        total_cost = 0.0
        final_answer: Any | None = None
        status = RunState.FAILED

        total_latency = 0
        provider_retry_count = int(self._routing_config["defaults"]["provider_retry_count"])
        route_index = 0
        increased_output_for: set[tuple[str, str]] = set()
        strict_format_for: set[tuple[str, str]] = set()
        parent_attempt_for_next: int | None = None
        while route_index < len(route):
            model = route[route_index]
            route_index += 1
            if len(attempts) >= request.constraints.max_attempts:
                trace.append(TraceEvent(state=RunState.FAILED, detail="Maximum provider attempt count reached."))
                break
            if not self.circuit_breaker.allow(model.model_id):
                trace.append(
                    TraceEvent(
                        state=RunState.ESCALATING,
                        detail=f"{model.model_id} circuit is open; trying the next tier.",
                    )
                )
                continue
            planned_output_tokens = (
                provider_request.constraints.max_output_tokens
                or max(64, profile.estimated_output_tokens * 2)
            )
            predicted = estimated_cost(
                model,
                profile.estimated_input_tokens,
                min(model.max_output_tokens, planned_output_tokens),
            )
            if total_cost + predicted > profile.max_cost_usd:
                trace.append(TraceEvent(state=RunState.FAILED, detail="Remaining cost budget is insufficient."))
                break
            if total_latency + model.average_latency_ms > profile.max_latency_ms:
                trace.append(TraceEvent(state=RunState.FAILED, detail="Remaining latency budget is insufficient."))
                break
            trace.append(
                TraceEvent(
                    state=RunState.MODEL_SELECTED,
                    detail=f"Selected {model.model_id} using expected path cost.",
                )
            )
            generation: Generation | None = None
            for retry in range(provider_retry_count + 1):
                if len(attempts) >= request.constraints.max_attempts:
                    break
                number = len(attempts) + 1
                trace.append(
                    TraceEvent(
                        state=RunState.GENERATING,
                        detail=f"Calling {model.model_id}" + (f" (retry {retry})." if retry else "."),
                    )
                )
                try:
                    selected_provider = self.provider
                    litellm_manifest = self._plugin_manifest("litellm")
                    if litellm_manifest.enabled:
                        if self.plugin_runtime.litellm.health():
                            selected_provider = self.plugin_runtime.litellm
                            trace.append(
                                TraceEvent(
                                    state=RunState.GENERATING,
                                    detail=(
                                        f"adapter=litellm version={litellm_manifest.version} "
                                        f"action=invoked selected_model={model.model_id}; "
                                        "routing_authority=cora."
                                    ),
                                )
                            )
                        else:
                            trace.append(
                                TraceEvent(
                                    state=RunState.GENERATING,
                                    detail=(
                                        f"adapter=litellm version={litellm_manifest.version} "
                                        f"action=fallback reason={litellm_manifest.reason or 'unhealthy'}; "
                                        "transport=configured-provider."
                                    ),
                                )
                            )
                    generation = selected_provider.generate(model, provider_request, profile)
                    self.circuit_breaker.record_success(model.model_id)
                    break
                except (ProviderError, PluginProviderError) as error:
                    if selected_provider is self.plugin_runtime.litellm:
                        trace.append(
                            TraceEvent(
                                state=RunState.ESCALATING,
                                detail=(
                                    f"adapter=litellm version={litellm_manifest.version} "
                                    f"action=fallback reason=transport_error:{type(error).__name__}; "
                                    "fallback_authority=cora."
                                ),
                            )
                        )
                    self.circuit_breaker.record_failure(model.model_id)
                    failure_latency = model.average_latency_ms
                    failure_input_tokens = profile.estimated_input_tokens
                    failure_cost = estimated_cost(model, failure_input_tokens, 0)
                    total_cost += failure_cost
                    total_latency += failure_latency
                    provider_check = VerificationResult(
                        evaluator="provider_call",
                        score=0,
                        threshold=1,
                        passed=False,
                        deterministic=True,
                        reason=str(error),
                    )
                    attempts.append(
                        AttemptResult(
                            attempt=number,
                            model_id=model.model_id,
                            tier=model.tier,
                            answer=None,
                            input_tokens=failure_input_tokens,
                            output_tokens=0,
                            estimated_cost_usd=round(failure_cost, 8),
                            latency_ms=failure_latency,
                            verification=[provider_check],
                            passed=False,
                            error=str(error),
                            retry=retry,
                            token_source="estimated_failure_reservation",
                            cost_source="estimated_failure_reservation",
                        )
                    )
                    can_retry = (
                        error.retryable
                        and retry < provider_retry_count
                        and len(attempts) < request.constraints.max_attempts
                        and total_cost + predicted <= profile.max_cost_usd
                        and total_latency + model.average_latency_ms <= profile.max_latency_ms
                    )
                    if can_retry:
                        recovery_actions.append(RecoveryAction(
                            action="retry_provider",
                            attribution="provider",
                            confidence="high",
                            reason=str(error),
                            parent_attempt=number,
                            from_context_variant=context_variant,
                            to_context_variant=context_variant,
                        ))
                        continue
                    if error.retryable and total_cost + predicted > profile.max_cost_usd:
                        trace.append(TraceEvent(
                            state=RunState.FAILED,
                            detail="Remaining cost budget is insufficient for a provider retry.",
                        ))
                    trace.append(
                        TraceEvent(
                            state=RunState.ESCALATING,
                            detail=f"{model.model_id} provider error after {retry + 1} call(s); evaluating the next tier.",
                        )
                    )
                    break
            if generation is None:
                continue
            number = len(attempts) + 1
            total_latency += generation.latency_ms
            trace.append(TraceEvent(state=RunState.VERIFYING, detail=f"Verifying attempt {number}."))
            results = verify(
                generation.answer, request, profile, model,
                simulation_mode=self.mode == "mock",
                        original_evidence=request.context if context_variant == "optimized" else None,
            )
            trulens_manifest = self._plugin_manifest("trulens-response-verifier")
            if trulens_manifest.enabled:
                deterministic_results = [
                    result
                    for result in results
                    if result.mandatory and result.deterministic
                ]
                deterministic_passed = bool(deterministic_results) and all(
                    result.passed for result in deterministic_results
                )
                if deterministic_passed and trulens_manifest.status.value == "ready":
                    mandatory_result = VerificationResult(
                        evaluator="cora-deterministic-gates",
                        evaluator_version=load_evaluator_config()["version"],
                        score=min(result.score for result in deterministic_results),
                        threshold=1.0,
                        passed=True,
                        deterministic=True,
                        mandatory=True,
                        reason="All mandatory deterministic CORA gates passed.",
                    )
                    advisory = self.plugin_runtime.trulens.verify(
                        TruLensVerificationRequest(
                            mandatory_result=mandatory_result,
                            prompt=request.prompt,
                            response=generation.answer,
                            context=request.context,
                            risk_level=profile.risk_level,
                            metadata={"model_id": model.model_id},
                        )
                    ).model_copy(update={"mandatory": False})
                    results.append(advisory)
                    action = (
                        "invoked"
                        if getattr(advisory, "status", None) == "completed"
                        else "fallback"
                    )
                    trace.append(
                        TraceEvent(
                            state=RunState.VERIFYING,
                            detail=(
                                f"adapter=trulens-response-verifier version={trulens_manifest.version} "
                                f"action={action} authoritative=false "
                                f"implementation={getattr(advisory, 'evaluator_implementation', 'unknown')}."
                            ),
                        )
                    )
                else:
                    reason = (
                        "mandatory_deterministic_gate_failed"
                        if not deterministic_passed
                        else trulens_manifest.reason or "adapter_unavailable"
                    )
                    trace.append(
                        TraceEvent(
                            state=RunState.VERIFYING,
                            detail=(
                                f"adapter=trulens-response-verifier version={trulens_manifest.version} "
                                f"action=bypassed reason={reason}; "
                                "authoritative=false."
                            ),
                        )
                    )
            passed = verification_passed(results)
            cost = estimated_cost(model, generation.input_tokens, generation.output_tokens)
            total_cost += cost
            attempts.append(
                AttemptResult(
                    attempt=number,
                    model_id=model.model_id,
                    tier=model.tier,
                    answer=generation.answer,
                    input_tokens=generation.input_tokens,
                    output_tokens=generation.output_tokens,
                    estimated_cost_usd=round(cost, 8),
                    latency_ms=generation.latency_ms,
                    verification=results,
                    passed=passed,
                    retry=retry,
                    token_source=generation.token_source,
                    cost_source=(
                        "provider_usage_estimate"
                        if generation.token_source == "provider_reported"
                        else generation.token_source
                    ),
                    finish_reason=generation.finish_reason,
                    context_variant=context_variant,
                    parent_attempt=(
                        attempts[-1].attempt
                        if retry > 0 and attempts
                        else parent_attempt_for_next
                    ),
                )
            )
            parent_attempt_for_next = None
            if passed:
                final_answer = generation.answer
                status = RunState.COMPLETED
                trace.extend(
                    [
                        TraceEvent(state=RunState.PASSED, detail=f"{model.model_id} passed verification."),
                        TraceEvent(state=RunState.COMPLETED, detail="Verified response returned."),
                    ]
                )
                break
            trace.append(
                TraceEvent(
                    state=RunState.ESCALATING,
                    detail=f"{model.model_id} failed verification; trying the next tier.",
                )
            )
            attribution = attribute_failure(
                results,
                context_variant=context_variant,
                finish_reason=generation.finish_reason,
            )
            recovery = choose_recovery_action(
                attribution,
                context_variant=context_variant,
                parent_attempt=number,
                can_retry=len(attempts) < request.constraints.max_attempts,
                high_risk=profile.risk_level == "high",
                fallback_sequence=(
                    selected_execution_plan.fallback_sequence
                    if selected_execution_plan
                    else None
                ),
                prefer_selective_restoration=(
                    vaeg_mode == "candidate"
                    and span_risk_assessment is not None
                    and bool(span_risk_assessment.omitted_span_ids)
                ),
            )
            if recovery.action == "restore_protected_spans":
                failed_evaluators = (
                    result.evaluator
                    for result in results
                    if result.mandatory and not result.passed
                )
                selection = select_restoration_spans(
                    protected_spans,
                    span_risk_assessment,
                    request.context or "",
                    failed_evaluators,
                    max_characters=self._settings.vaeg_max_restored_characters,
                )
                if selection.restored_text and context_optimization is not None:
                    restored_context = (
                        f"{context_optimization.optimized_content}\n\n"
                        "[CORA restored evidence]\n"
                        f"{selection.restored_text}"
                    )
                    restored_assessment = assess_critical_information_loss(
                        protected_spans,
                        request.context or "",
                        restored_context,
                        uncertainty_margin=self._settings.vaeg_uncertainty_margin,
                    )
                    restoration_is_safe = (
                        restored_assessment.estimate.upper_bound
                        <= request.constraints.max_critical_information_loss_risk
                        and restored_assessment.estimate.confidence
                        >= self._settings.vaeg_min_evidence_confidence
                    )
                    if (
                        restoration_is_safe
                        and estimate_tokens(restored_context)
                        < estimate_tokens(request.context or "")
                    ):
                        provider_request = request.model_copy(update={"context": restored_context})
                        profile = profile_request(provider_request)
                        context_variant = "selective_restored"
                        route.insert(route_index, model)
                        parent_attempt_for_next = number
                        recovery = recovery.model_copy(update={
                            "restored_span_ids": [span.span_id for span in selection.spans],
                            "restored_estimated_tokens": selection.estimated_tokens,
                        })
                        trace.append(TraceEvent(
                            state=RunState.RECOVERING,
                            detail=(
                                f"{attribution.category}: retrying {model.model_id} with "
                                f"{len(selection.spans)} integrity-bound protected span(s), "
                                f"estimated_tokens={selection.estimated_tokens}."
                            ),
                        ))
                    else:
                        recovery = recovery.model_copy(update={
                            "action": "restore_original_context",
                            "to_context_variant": "original",
                            "reason": (
                                f"{recovery.reason} Selective restoration failed its "
                                "residual-risk or composed-token dominance gate."
                            ),
                        })
                else:
                    recovery = recovery.model_copy(update={
                        "action": "restore_original_context",
                        "to_context_variant": "original",
                        "reason": (
                            f"{recovery.reason} No eligible protected span was available; "
                            "using deterministic full-context fallback."
                        ),
                    })
            recovery_actions.append(recovery)
            if recovery.action == "restore_original_context":
                provider_request = request
                profile = baseline_profile
                context_variant = "original"
                route.insert(route_index, model)
                trace.append(TraceEvent(
                    state=RunState.RECOVERING,
                    detail=f"{attribution.category}: retrying {model.model_id} with original context.",
                ))
                parent_attempt_for_next = number
            elif recovery.action == "increase_output_budget":
                recovery_key = (model.model_id, context_variant)
                current_cap = provider_request.constraints.max_output_tokens or max(
                    64, profile.estimated_output_tokens * 2
                )
                next_cap = min(model.max_output_tokens, max(current_cap + 1, current_cap * 2))
                if recovery_key not in increased_output_for and next_cap > current_cap:
                    increased_output_for.add(recovery_key)
                    provider_request = provider_request.model_copy(update={
                        "constraints": provider_request.constraints.model_copy(
                            update={"max_output_tokens": next_cap}
                        )
                    })
                    route.insert(route_index, model)
                    parent_attempt_for_next = number
                    trace.append(TraceEvent(
                        state=RunState.RECOVERING,
                        detail=f"Output was truncated; retrying {model.model_id} with cap {next_cap}.",
                    ))
            elif recovery.action == "retry_strict_format":
                recovery_key = (model.model_id, context_variant)
                if recovery_key not in strict_format_for:
                    strict_format_for.add(recovery_key)
                    provider_request = provider_request.model_copy(update={
                        "prompt": provider_request.prompt + " Return strictly valid output in the requested schema."
                    })
                    route.insert(route_index, model)
                    parent_attempt_for_next = number
                    trace.append(TraceEvent(
                        state=RunState.RECOVERING,
                        detail=f"Format validation failed; retrying {model.model_id} with strict instructions.",
                    ))

        if status == RunState.FAILED:
            if profile.risk_level == "high" and attempts:
                status = RunState.REVIEW_REQUIRED
                trace.append(
                    TraceEvent(
                        state=RunState.REVIEW_REQUIRED,
                        detail="High-risk output could not be verified within policy limits; human review is required.",
                    )
                )
            elif trace[-1].state != RunState.FAILED:
                trace.append(TraceEvent(state=RunState.FAILED, detail="No model passed within the configured limits."))

        total_input = sum(attempt.input_tokens for attempt in attempts)
        total_output = sum(attempt.output_tokens for attempt in attempts)
        latency = sum(attempt.latency_ms for attempt in attempts)
        quality = verification_score(attempts[-1].verification) if attempts else 0.0
        baseline = None
        if request.compare_baseline and status == RunState.COMPLETED:
            baseline = self._baseline(
                baseline_profile, total_cost, total_input, total_output,
                attempts[-1].output_tokens if attempts else None,
            )
        response = AgentRunResponse(
            run_id=run_id,
            status=status,
            answer=final_answer,
            profile=profile,
            attempts=attempts,
            trace=trace,
            total_input_tokens=total_input,
            total_output_tokens=total_output,
            estimated_cost_usd=round(total_cost, 8),
            latency_ms=latency,
            quality_score=quality,
            baseline_comparison=baseline,
            routing_explanation=(
                "Selected the lowest expected-cost feasible path; all failed attempts are included."
                if strategy == "cora"
                else f"Benchmark strategy '{strategy}' fixed the allowed route."
            ),
            tenant_id=request.tenant_id,
            project_id=request.project_id,
            demo_data=self.mode == "mock",
            vaeg_mode=vaeg_mode,
            context_optimization=context_optimization.metrics() if context_optimization else None,
            output_shaping=OutputShapingMetrics(
                verbosity=request.constraints.verbosity,
                reasoning_effort=request.constraints.reasoning_effort,
                max_output_tokens=(
                    selected_execution_plan.max_output_tokens
                    if selected_execution_plan
                    else request.constraints.max_output_tokens
                ),
            ),
            execution_plan=(
                selected_execution_plan.model_dump(mode="json")
                if selected_execution_plan else None
            ),
            recovery_actions=[action.model_dump(mode="json") for action in recovery_actions],
            cost_breakdown={
                "successful_provider_attempts_usd": round(sum(
                    attempt.estimated_cost_usd for attempt in attempts if attempt.passed
                ), 8),
                "failed_retry_escalation_usd": round(sum(
                    attempt.estimated_cost_usd for attempt in attempts if not attempt.passed
                ), 8),
                "context_optimization_usd": 0.0,
                "verification_usd": 0.0,
                "recovery_usd": 0.0,
                "total_usd": round(total_cost, 8),
            },
            metric_sources={
                "tokens": "simulated_demo" if self.mode == "mock" else "provider_reported_or_estimated",
                "cost": "simulated_demo" if self.mode == "mock" else "estimated",
                "latency": "simulated_demo" if self.mode == "mock" else "measured_local",
                "quality": "simulated_demo" if self.mode == "mock" else "verification",
            },
        )
        self._emit_plugin_telemetry(response, request)
        if persist:
            payload = response.model_dump(mode="json")
            payload["_prompt_preview"] = request.prompt[:160]
            payload["_retention_mode"] = request.retention_mode
            payload["_request_payload"] = request.model_dump(mode="json")
            if route_outcome_signature is not None:
                payload["_route_outcome_signature"] = route_outcome_signature
                payload["_route_behavior_version"] = cache_behavior_version
                payload["_route_outcome_expires_at"] = time.time() + int(
                    self._routing_config["defaults"]["route_outcome_memory_ttl_seconds"]
                )
            self.store.save(payload)
            if cache_eligible:
                if status == RunState.COMPLETED:
                    ttl = int(self._routing_config["defaults"]["cache_ttl_seconds"])
                    self.store.put_cached(
                        cache_key,
                        run_id,
                        apply_retention(response.model_dump(mode="json"), request.retention_mode),
                        time.time() + ttl,
                    )
                    self.semantic_cache.put(
                        semantic_scope,
                        self._semantic_cache_text(request),
                        run_id,
                        apply_retention(response.model_dump(mode="json"), request.retention_mode),
                        confidence=response.quality_score,
                    )
                self.store.record_cache_event(run_id, cache_key, "MISS")
            else:
                self.store.record_cache_event(run_id, cache_key, "BYPASS")
        return response

    def _cache_key(
        self,
        request: AgentRunRequest,
        behavior_version: str | None = None,
    ) -> str:
        payload = request.model_dump(mode="json", exclude={"compare_baseline"})
        payload["prompt"] = " ".join(request.prompt.split())
        payload["context"] = " ".join((request.context or "").split())
        payload["provider_mode"] = self.mode
        payload["behavior_version"] = behavior_version or self._cache_behavior_version(request)
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _route_outcome_signature(
        request: AgentRunRequest,
        behavior_version: str,
    ) -> str:
        payload = {
            "contract": "route-outcome-v1",
            "behavior_version": behavior_version,
            "prompt": " ".join(request.prompt.split()),
            "context": " ".join((request.context or "").split()),
        }
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def _apply_route_outcome_memory(
        self,
        eligible: list[ModelSpec],
        profile: TaskProfile,
        request: AgentRunRequest,
        signature_hash: str,
        behavior_version: str,
        trace: list[TraceEvent],
    ) -> list[ModelSpec]:
        outcomes = self.store.route_outcomes(
            request.tenant_id or "demo-tenant",
            request.project_id or "demo-project",
            signature_hash,
            behavior_version,
            time.time(),
        )
        if not outcomes:
            return eligible

        tier_order = {"small": 0, "medium": 1, "large": 2}
        successful_models = [
            model
            for model in eligible
            if outcomes.get(model.tier, {}).get("successes", 0) > 0
        ]
        if not successful_models:
            return eligible
        fallback = min(successful_models, key=lambda model: tier_order[model.tier])
        fallback_cost = (
            estimated_cost(
                fallback,
                profile.estimated_input_tokens,
                profile.estimated_output_tokens,
            )
            + VERIFICATION_COST_USD
        )
        if fallback_cost <= 0:
            return eligible

        minimum_failures = int(
            self._routing_config["defaults"]["route_outcome_memory_min_failures"]
        )
        prior_strength = int(
            self._routing_config["defaults"]["route_outcome_memory_prior_strength"]
        )
        retained: list[ModelSpec] = []
        for model in eligible:
            stats = outcomes.get(model.tier, {})
            successes = int(stats.get("successes", 0))
            deterministic_failures = int(stats.get("deterministic_failures", 0))
            if (
                tier_order[model.tier] >= tier_order[fallback.tier]
                or successes > 0
                or deterministic_failures < minimum_failures
            ):
                retained.append(model)
                continue

            prior = self.pass_model.predict(
                profile.complexity,
                model.tier,
                profile.task_type,
                profile.risk_level,
                profile.quality_threshold,
                model.historical_success_rate,
            )
            observed = successes + deterministic_failures
            posterior = (
                prior * prior_strength + successes
            ) / (prior_strength + observed)
            attempt_cost = (
                estimated_cost(
                    model,
                    profile.estimated_input_tokens,
                    profile.estimated_output_tokens,
                )
                + VERIFICATION_COST_USD
            )
            break_even_probability = min(1.0, attempt_cost / fallback_cost)
            if posterior > break_even_probability:
                retained.append(model)
                continue

            trace.append(TraceEvent(
                state=RunState.MODELS_FILTERED,
                detail=(
                    f"Route outcome memory skipped {model.model_id}: "
                    f"deterministic_failures={deterministic_failures}, "
                    f"posterior_pass={posterior:.3f} <= "
                    f"break_even={break_even_probability:.3f}; "
                    f"verified fallback={fallback.model_id}."
                ),
            ))
        return retained or eligible

    def _semantic_cache_scope(
        self,
        request: AgentRunRequest,
        behavior_version: str | None = None,
    ) -> SemanticCacheScope:
        return SemanticCacheScope(
            tenant_id=request.tenant_id or "demo-tenant",
            project_id=request.project_id or "demo-project",
            behavior_version=behavior_version or self._cache_behavior_version(request),
        )

    def _cache_behavior_version(self, request: AgentRunRequest) -> str:
        payload = {
            "contract": "cache-v2",
            "mode": self.mode,
            "active_routing_policy_id": (
                active_policy["id"] if (
                    active_policy := self.store.get_active_routing_policy(
                        request.tenant_id or "demo-tenant",
                        request.project_id or "demo-project",
                    )
                ) else None
            ),
            "models": [model.model_dump(mode="json") for model in self.models],
            "routing": self._routing_config,
            "evaluators": load_evaluator_config(),
            "request_behavior": request.model_dump(
                mode="json",
                exclude={"prompt", "context", "compare_baseline"},
            ),
        }
        enabled_plugins = [
            registration.manifest.model_dump(mode="json")
            for registration in self.plugin_runtime.registrations
            if registration.manifest.enabled
        ]
        if enabled_plugins:
            payload["plugins"] = enabled_plugins
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _semantic_text(request: AgentRunRequest) -> str:
        return f"{request.prompt}\n{request.context or ''}\n{request.task_type}"

    @staticmethod
    def _semantic_cache_text(request: AgentRunRequest) -> str:
        text = CoraEngine._semantic_text(request)
        return redact_text(text) if request.retention_mode == "pii_redacted" else text

    def _route_for_strategy(
        self, eligible: list[ModelSpec], profile: TaskProfile, strategy: str
    ) -> list[ModelSpec]:
        if strategy == "large_only":
            large = next((model for model in eligible if model.tier == "large"), None)
            return [large] if large else []
        if strategy == "small_only":
            small = next((model for model in eligible if model.tier == "small"), None)
            return [small] if small else []
        if strategy == "medium_only":
            medium = next((model for model in eligible if model.tier == "medium"), None)
            return [medium] if medium else []
        if strategy == "static":
            return [eligible[1] if profile.complexity == "high" and len(eligible) > 1 else eligible[0]]
        if strategy != "cora":
            raise ValueError(f"Unknown routing strategy: {strategy}")
        return rank_models(eligible, profile, self.pass_model)

    def _baseline(
        self, profile: TaskProfile, cora_cost: float, cora_input_tokens: int,
        cora_output_tokens: int, observed_output_tokens: int | None = None,
    ) -> BaselineComparison:
        large = self.models[-1]
        baseline_input_tokens = profile.estimated_input_tokens + 18
        baseline_output_tokens = observed_output_tokens or profile.estimated_output_tokens
        baseline_cost = estimated_cost(
            large, baseline_input_tokens, baseline_output_tokens
        )
        cora_tokens = cora_input_tokens + cora_output_tokens
        baseline_tokens = baseline_input_tokens + baseline_output_tokens
        cora_at_large_price = estimated_cost(
            large, cora_input_tokens, cora_output_tokens
        )
        savings = baseline_cost - cora_cost
        percent = (savings / baseline_cost * 100) if baseline_cost else 0
        return BaselineComparison(
            model_id=large.model_id,
            estimated_cost_usd=round(baseline_cost, 8),
            cora_cost_usd=round(cora_cost, 8),
            estimated_savings_usd=round(savings, 8),
            estimated_savings_percent=round(percent, 2),
            baseline_tokens=baseline_tokens,
            cora_tokens=cora_tokens,
            token_savings_percent=round(
                (baseline_tokens - cora_tokens) / baseline_tokens * 100, 2
            ) if baseline_tokens else 0,
            model_selection_savings_usd=round(cora_at_large_price - cora_cost, 8),
            token_volume_savings_usd=round(baseline_cost - cora_at_large_price, 8),
        )

    def benchmark(
        self, strategies: list[str], dataset_id: str = "cora-v1", split: str = "all"
    ) -> dict[str, Any]:
        dataset = load_benchmark_dataset(dataset_id)
        if split not in {"development", "evaluation", "all"}:
            raise ValueError(f"Unknown benchmark split: {split}")
        selected_fixtures = [
            fixture for fixture in dataset.fixtures
            if split == "all" or fixture.split == split
        ]
        fixtures = [
            AgentRunRequest(
                prompt=fixture.prompt,
                context=fixture.context,
                task_type=fixture.task_type,
                expected_answer=fixture.expected_answer,
                fixture_id=fixture.id,
                constraints={
                    "quality_threshold": fixture.quality_threshold,
                    "allowed_tiers": fixture.eligible_tiers,
                },
                mode="mock",
            )
            for fixture in selected_fixtures
        ]
        allowed = {"large_only", "small_only", "static", "cora"}
        unknown = set(strategies) - allowed
        if unknown:
            raise ValueError(f"Unknown strategies: {', '.join(sorted(unknown))}")
        benchmark_engine = CoraEngine(
            self.store, provider=MockProvider(), pass_model=PASS_MODEL
        )
        results = []
        item_results: list[dict[str, Any]] = []
        for strategy in strategies:
            runs = [
                benchmark_engine.run(fixture, strategy=strategy, persist=False)
                for fixture in fixtures
            ]
            passed = sum(run.status == RunState.COMPLETED for run in runs)
            inference_cost = sum(run.estimated_cost_usd for run in runs)
            verification_cost = sum(self._verification_cost(run) for run in runs)
            total_cost = inference_cost + verification_cost
            total_tokens = sum(run.total_input_tokens + run.total_output_tokens for run in runs)
            results.append(
                {
                    "strategy": strategy,
                    "label": {
                        "large_only": "Premium model (baseline)",
                        "small_only": "Budget model (no escalation)",
                        "static": "Static task gateway",
                        "cora": "CORA (verified adaptive routing)",
                    }[strategy],
                    "requests": len(runs),
                    "passed": passed,
                    "success_rate": round(passed / len(runs), 4),
                    "average_quality": round(sum(run.quality_score for run in runs) / len(runs), 4),
                    "inference_estimated_cost_usd": round(inference_cost, 8),
                    "verification_estimated_cost_usd": round(verification_cost, 8),
                    "total_estimated_cost_usd": round(total_cost, 8),
                    "estimated_cost_usd": round(total_cost, 8),
                    "total_tokens": total_tokens,
                    "average_latency_ms": round(sum(run.latency_ms for run in runs) / len(runs), 2),
                    "escalation_rate": round(sum(len(run.attempts) > 1 for run in runs) / len(runs), 4),
                }
            )
            item_results.extend(
                {
                    "strategy": strategy,
                    "fixture_id": fixture.id,
                    "split": fixture.split,
                    "task_type": fixture.task_type,
                    "risk_level": fixture.risk_level,
                    "difficulty": fixture.difficulty,
                    "passed": run.status == RunState.COMPLETED,
                    "quality_score": run.quality_score,
                    "attempts": [attempt.model_id for attempt in run.attempts],
                    "inference_estimated_cost_usd": run.estimated_cost_usd,
                    "verification_estimated_cost_usd": self._verification_cost(run),
                    "verification_cost_method": "economical mock judge estimate; deterministic checks cost zero",
                    "escalation_estimated_cost_usd": round(sum(attempt.estimated_cost_usd for attempt in run.attempts[:-1]), 8),
                    "total_estimated_cost_usd": round(run.estimated_cost_usd + self._verification_cost(run), 8),
                    "estimated_cost_usd": round(run.estimated_cost_usd + self._verification_cost(run), 8),
                    "tokens": run.total_input_tokens + run.total_output_tokens,
                    "token_source": "simulated_estimate",
                    "price_source": "versioned_config_estimate",
                    "latency_ms": run.latency_ms,
                }
                for fixture, run in zip(selected_fixtures, runs, strict=True)
            )
        payload = {
            "benchmark_id": str(uuid4()),
            "dataset_id": dataset.dataset_id,
            "dataset_version": dataset.version,
            "dataset_frozen_at": dataset.frozen_at,
            "dataset_split": split,
            "methodology": dataset.methodology,
            "fixture_count": len(selected_fixtures),
            "total_fixture_count": len(dataset.fixtures),
            "demo_data": True,
            "evidence_type": "simulated",
            "results": results,
            "items": item_results,
        }
        payload["metrics"] = summarize_benchmark(results, item_results)
        optimization = run_optimization_benchmark(benchmark_engine, selected_fixtures)
        payload["optimization_results"] = optimization["results"]
        payload["optimization_items"] = optimization["items"]
        payload["optimization_metrics"] = optimization["metrics"]
        self.store.save_benchmark(payload)
        return payload

    def _verification_cost(self, run: AgentRunResponse) -> float:
        rubric_calls = sum(
            result.evaluator == "rubric"
            for attempt in run.attempts
            for result in attempt.verification
        )
        if not rubric_calls:
            return 0.0
        judge = self.models[0]
        return round(rubric_calls * estimated_cost(judge, 64, 32), 8)
