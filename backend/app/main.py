import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Event, Thread

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from .configuration import REPOSITORY_ROOT, load_benchmark_dataset, load_evaluator_config, load_routing_config
from .capabilities import capability_manifest
from .database import RunStore, sqlite_url
from .context_optimization import optimize_image
from .engine import CoraEngine, MODELS
from .experiments import ExperimentAssignment, assign_experiment_arm
from .governance import (
    ALLOWED_ROLES,
    ApiKeyCreate,
    ComplianceUpdate,
    PolicyUpdate,
    ProviderInvoiceImport,
    RoutingPolicyProposal,
    RoutingPolicyTransition,
    ProjectCreate,
    QuotaUpdate,
    ReplayRequest,
    ReviewClaim,
    ReviewResolution,
    RequestContext,
    RetentionUpdate,
    WebhookCreate,
    resolve_context,
)
from .live_benchmark import LiveBenchmarkRunner
from .learning import learn_from_failures
from .memory import SharedMemory
from .settings import get_settings
from .simulated_study import build_simulated_panel_study
from .openai_compat import (
    ChatCompletionRequest,
    ChatMessage,
    ResponsesRequest,
    chat_response,
    responses_api_response,
    stream_chat_response,
    stream_responses_api,
    strategy_for_model,
    to_agent_request,
)
from .privacy import apply_retention, redact_text
from .schemas import (
    AgentRunRequest,
    AgentRunResponse,
    BenchmarkRequest,
    CacheInvalidationRequest,
    ContextOptimizeRequest,
    ContextOptimizeResponse,
    ContextRestoreRequest,
    ExperimentCreateRequest,
    ExperimentRunRequest,
    ExperimentTransitionRequest,
    ImageOptimizeRequest,
    LiveBenchmarkRequest,
    DashboardSummary,
    EvaluateRequest,
    MemoryPutRequest,
    PluginDiagnosticsResponse,
    TaskProfile,
)
from .verification import verification_passed, verification_score, verify
from .webhooks import HttpxWebhookTransport, WebhookDeliveryWorker, run_delivery_loop


def _expected_database_revisions() -> frozenset[str]:
    config = Config(str(REPOSITORY_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPOSITORY_ROOT / "migrations"))
    return frozenset(ScriptDirectory.from_config(config).get_heads())


def _database_migrations_current(engine, expected_revisions: frozenset[str]) -> bool:
    try:
        with engine.connect() as connection:
            rows = connection.execute(text("SELECT version_num FROM alembic_version"))
            return frozenset(str(row[0]) for row in rows) == expected_revisions
    except Exception:
        return False


class SinglePageApplication(StaticFiles):
    async def get_response(self, path: str, scope: dict):
        is_api_path = str(scope.get("path", "")).startswith("/api/")
        try:
            response = await super().get_response(path, scope)
        except StarletteHTTPException as error:
            if error.status_code == 404 and not is_api_path:
                return await super().get_response("index.html", scope)
            raise
        if response.status_code == 404 and not is_api_path:
            return await super().get_response("index.html", scope)
        return response


def create_app(database_url: str | None = None) -> FastAPI:
    settings = get_settings()
    settings.validate_operating_posture()
    expected_database_revisions = _expected_database_revisions()
    configured_url = os.getenv("CORA_DATABASE_URL")
    store = RunStore(
        database_url or configured_url or sqlite_url(Path("cora.db").resolve()),
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_timeout_seconds=settings.database_pool_timeout_seconds,
        pool_recycle_seconds=settings.database_pool_recycle_seconds,
        pool_pre_ping=settings.database_pool_pre_ping,
    )
    if settings.bootstrap_api_key:
        store.ensure_bootstrap_api_key(settings.bootstrap_api_key.get_secret_value())
    store.sync_models([model.model_dump(mode="json") for model in MODELS])
    engine = CoraEngine(store)
    shared_memory = SharedMemory(engine.context_optimizer)
    webhook_stop_event = Event()
    webhook_thread: Thread | None = None
    if settings.webhook_delivery_enabled:
        assert settings.webhook_signing_key is not None
        webhook_worker = WebhookDeliveryWorker(
            store,
            HttpxWebhookTransport(timeout_seconds=settings.webhook_timeout_seconds),
            settings.webhook_signing_key.get_secret_value().encode("utf-8"),
            max_attempts=settings.webhook_max_attempts,
        )
        webhook_thread = Thread(
            target=run_delivery_loop,
            kwargs={
                "worker": webhook_worker,
                "poll_interval_seconds": settings.webhook_poll_interval_seconds,
                "stop_event": webhook_stop_event,
            },
            daemon=True,
            name="cora-webhook-delivery",
        )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if webhook_thread is not None:
            webhook_thread.start()
        try:
            yield
        finally:
            webhook_stop_event.set()
            if webhook_thread is not None:
                webhook_thread.join(
                    timeout=settings.webhook_timeout_seconds
                    + settings.webhook_poll_interval_seconds
                    + 1
                )
            store.engine.dispose()

    app = FastAPI(
        title="CORA API",
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.state.store = store
    app.state.engine = engine
    app.state.shared_memory = shared_memory
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_host_list())
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_list(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Authorization", "Content-Type", "X-API-Key"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
        details = [
            {key: value for key, value in item.items() if key not in {"input", "ctx"}}
            for item in error.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed.",
                "retryable": False,
                "details": details,
            },
        )

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, error: HTTPException) -> JSONResponse:
        detail = error.detail
        if isinstance(detail, dict):
            content = {
                "code": str(detail.get("code", f"HTTP_{error.status_code}")),
                "message": str(detail.get("message", "CORA API request failed.")),
                "retryable": bool(detail.get("retryable", error.status_code == 429 or error.status_code >= 500)),
                "detail": detail,
            }
        else:
            content = {
                "code": f"HTTP_{error.status_code}",
                "message": str(detail),
                "retryable": error.status_code == 429 or error.status_code >= 500,
            }
        return JSONResponse(status_code=error.status_code, content=content, headers=error.headers)

    def context_for(request: Request) -> RequestContext:
        return resolve_context(request, store, settings)

    def execute_scoped(
        payload: AgentRunRequest, context: RequestContext, strategy: str | None = None
    ) -> AgentRunResponse:
        rate = store.reserve_rate_limit(
            context.project_id,
            time.time(),
            settings.rate_limit_window_seconds,
            settings.rate_limit_requests,
        )
        if not rate["allowed"]:
            store.audit(context.tenant_id, context.project_id, context.key_id, "rate_limit.exceeded", "denied", {"reset_epoch": rate["reset_epoch"]})
            raise HTTPException(status_code=429, detail={"code": "RATE_LIMIT_EXCEEDED", "message": "Project request rate limit has been reached.", "retryable": True})
        governance = store.execution_governance(context.tenant_id, context.project_id)
        compliance = governance["compliance"]
        if compliance and compliance["residency_region"] not in {"global", settings.deployment_region}:
            store.audit(context.tenant_id, context.project_id, context.key_id, "residency.denied", "denied", {"required_region": compliance["residency_region"]})
            raise HTTPException(status_code=409, detail={"code": "RESIDENCY_MISMATCH", "message": "Project residency policy does not permit this deployment region.", "retryable": False})
        if payload.mode and payload.mode != engine.mode:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "MODE_MISMATCH",
                    "message": f"Request requires {payload.mode} mode, but the service is running in {engine.mode} mode.",
                    "retryable": False,
                },
            )
        quota = governance["quota"]
        if quota["exceeded"]:
            store.audit(context.tenant_id, context.project_id, context.key_id, "quota.exceeded", "denied", {"period": quota["period"]})
            raise HTTPException(
                status_code=429,
                detail={"code": "QUOTA_EXCEEDED", "message": "Project quota has been reached.", "retryable": False},
            )
        policy = governance["policy"]
        requested_tiers = payload.constraints.allowed_tiers
        allowed_tiers = [tier for tier in requested_tiers if tier in policy["allowed_tiers"]]
        requested_providers = payload.constraints.allowed_providers
        policy_providers = policy["allowed_providers"]
        allowed_providers = (
            [provider for provider in requested_providers if provider in policy_providers]
            if requested_providers and policy_providers
            else requested_providers or policy_providers
        )
        governed_constraints = payload.constraints.model_copy(
            update={
                "quality_threshold": max(payload.constraints.quality_threshold, policy["min_quality"]),
                "max_cost_usd": min(payload.constraints.max_cost_usd, policy["max_cost_usd"]),
                "max_latency_ms": min(payload.constraints.max_latency_ms, policy["max_latency_ms"]),
                "allowed_tiers": allowed_tiers,
                "allowed_providers": allowed_providers,
            }
        )
        trusted = payload.model_copy(
            update={
                "tenant_id": context.tenant_id,
                "project_id": context.project_id,
                "retention_mode": context.retention_mode,
                "constraints": governed_constraints,
            }
        )
        selected_strategy = strategy or trusted.route_strategy
        if strategy is None and trusted.route_strategy == "cora":
            learned_policy = store.get_active_routing_policy(context.tenant_id, context.project_id)
            if learned_policy is not None:
                summary = store.summary(context.project_id)
                baseline_quality = learned_policy["evidence"]["candidate_metrics"]["average_quality_score"]
                observed_quality = summary["average_quality"]
                regression = baseline_quality - observed_quality if summary["total_requests"] else 0
                if regression > learned_policy["max_quality_regression"]:
                    store.pause_routing_policy(learned_policy["id"], context.tenant_id, context.project_id, "automatic_quality_drift")
                    store.audit(context.tenant_id, context.project_id, "system", "routing_policy.paused", "failure", {"policy_id": learned_policy["id"], "quality_regression": round(regression, 4)})
                else:
                    selected_strategy = learned_policy["strategy"]
        result = engine.run(trusted, strategy=selected_strategy)
        result_payload = result.model_dump(mode="json")
        store.record_usage(context.tenant_id, context.project_id, result_payload)
        store.audit(
            context.tenant_id,
            context.project_id,
            context.key_id,
            "run.completed" if result.status == "COMPLETED" else "run.failed",
            "success" if result.status == "COMPLETED" else "failure",
            {"run_id": result.run_id, "estimated_cost_usd": result.estimated_cost_usd, "tokens": result.total_input_tokens + result.total_output_tokens},
        )
        store.enqueue_event(
            context.tenant_id,
            context.project_id,
            "run.completed" if result.status == "COMPLETED" else "run.failed",
            {"run_id": result.run_id, "status": result.status, "quality_score": result.quality_score, "estimated_cost_usd": result.estimated_cost_usd},
        )
        if result.status == "REVIEW_REQUIRED":
            store.enqueue_review(
                context.tenant_id,
                context.project_id,
                result.run_id,
                "mandatory_verification_exhausted",
                apply_retention(result_payload, context.retention_mode),
            )
        return result

    @app.get("/api/v1/health")
    def health() -> dict:
        dataset = load_benchmark_dataset()
        return {
            "status": "ok",
            "mode": engine.mode,
            "demo_data": engine.mode == "mock",
            "provider_healthy": engine.provider.health(),
            "database_healthy": True,
            "configured_models": len(MODELS),
            "benchmark_fixtures": len(dataset.fixtures),
            "routing_policy_version": load_routing_config()["version"],
            "evaluator_version": load_evaluator_config()["version"],
            "api_key_required": settings.require_api_key,
            "governance_enabled": True,
            "provider_circuits": engine.circuit_breaker.snapshot(),
            "live_benchmark_configured": settings.live_benchmark_configured(),
            "optimizer_providers": [
                {"optimizer_id": provider.optimizer_id, "version": provider.version}
                for provider in engine.optimizer_registry.providers
            ],
            "reference_store": {
                "mode": (
                    "process_local"
                    if settings.reference_storage_backend == "memory"
                    else settings.reference_storage_backend
                ),
                "encrypted_at_rest": engine.context_optimizer.reference_store.encrypted_at_rest,
                "default_ttl_seconds": engine.context_optimizer.ttl_seconds,
            },
        }

    @app.get("/api/v1/live")
    def liveness() -> dict:
        return {"status": "alive"}

    @app.get("/api/v1/ready")
    def readiness() -> JSONResponse:
        database_ready = True
        try:
            with store.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception:
            database_ready = False
        provider_ready = engine.provider.health()
        reference_store_ready = True
        reference_store = engine.context_optimizer.reference_store
        backend = getattr(reference_store, "backend", None)
        root = getattr(backend, "root", None)
        if settings.reference_storage_backend == "encrypted_local":
            reference_store_ready = bool(root and root.exists() and root.is_dir())
        webhook_worker_ready = (
            not settings.webhook_delivery_enabled
            or (webhook_thread is not None and webhook_thread.is_alive())
        )
        migration_ready = not settings.production_posture or _database_migrations_current(
            store.engine,
            expected_database_revisions,
        )
        ready = (
            database_ready
            and provider_ready
            and reference_store_ready
            and migration_ready
            and webhook_worker_ready
        )
        return JSONResponse(
            status_code=200 if ready else 503,
            content={
                "status": "ready" if ready else "not_ready",
                "database_ready": database_ready,
                "provider_ready": provider_ready,
                "reference_store_ready": reference_store_ready,
                "migration_ready": migration_ready,
                "webhook_worker_ready": webhook_worker_ready,
            },
        )

    @app.get("/api/v1/models")
    def models() -> list[dict]:
        return [model.model_dump(mode="json") for model in MODELS]

    @app.get("/api/v1/capabilities")
    def capabilities(request: Request) -> dict:
        context_for(request)
        return capability_manifest()

    @app.get("/api/v1/plugins", response_model=PluginDiagnosticsResponse)
    def plugins(request: Request) -> PluginDiagnosticsResponse:
        context_for(request)
        return engine.plugin_diagnostics()

    @app.get("/api/v1/evidence/superset")
    def superset_evidence(request: Request) -> dict:
        context_for(request)
        path = REPOSITORY_ROOT / "data" / "evidence" / "cora-superset-evaluation-v1.json"
        return json.loads(path.read_text(encoding="utf-8"))

    @app.get("/api/v1/evidence/routing")
    def routing_evidence(request: Request) -> dict:
        context_for(request)
        path = REPOSITORY_ROOT / "data" / "evidence" / "experimental-routing-calibration-v1.json"
        return json.loads(path.read_text(encoding="utf-8"))

    @app.get("/api/v1/trust/audit-integrity")
    def audit_integrity(request: Request) -> dict:
        context = context_for(request)
        return store.verify_audit_chain(context.tenant_id, context.project_id)

    @app.get("/api/v1/evaluators")
    def evaluators() -> dict:
        return load_evaluator_config()

    @app.post("/api/v1/agent/run", response_model=AgentRunResponse)
    def run_agent(payload: AgentRunRequest, request: Request) -> AgentRunResponse:
        return execute_scoped(payload, context_for(request))

    @app.post("/api/v1/optimize")
    def optimize(payload: ContextOptimizeRequest, request: Request) -> dict:
        context = context_for(request)
        agent_request = AgentRunRequest(
            prompt=payload.prompt,
            context=payload.content,
            task_type=payload.task_type,
            optimization_mode=payload.optimization_mode,
            exactness=payload.exactness,
            tenant_id=context.tenant_id,
            project_id=context.project_id,
            retention_mode=context.retention_mode,
        )
        return engine.analyze_and_optimize(agent_request)

    @app.post("/api/v1/context/optimize", response_model=ContextOptimizeResponse)
    def optimize_context(payload: ContextOptimizeRequest, request: Request) -> dict:
        context = context_for(request)
        result = engine.context_optimizer.optimize(
            payload.content,
            reversible=context.retention_mode != "metadata_only",
            retrieval_content=(
                redact_text(payload.content)
                if context.retention_mode == "pii_redacted"
                else payload.content
            ),
            retrieval_policy=context.retention_mode,
            tenant_id=context.tenant_id,
            project_id=context.project_id,
        )
        return {**result.metrics(), "optimized_content": result.optimized_content}

    @app.get("/api/v1/context/retrieve/{compression_id}")
    def retrieve_context(compression_id: str, request: Request) -> dict:
        context = context_for(request)
        content = engine.context_optimizer.retrieve(
            compression_id,
            tenant_id=context.tenant_id,
            project_id=context.project_id,
        )
        if content is None:
            store.audit(context.tenant_id, context.project_id, context.key_id, "context.restore", "denied", {"reference_count": 1})
            raise HTTPException(status_code=404, detail="Compression record was not found or expired.")
        store.audit(context.tenant_id, context.project_id, context.key_id, "context.restore", "success", {"reference_count": 1})
        return {"compression_id": compression_id, "content": content}

    @app.post("/api/v1/context/restore")
    def restore_context(payload: ContextRestoreRequest, request: Request) -> dict:
        context = context_for(request)
        if len(payload.reference_ids) > settings.max_restore_references:
            raise HTTPException(status_code=413, detail="Too many context references requested.")
        restored = []
        missing = []
        restored_bytes = 0
        for reference_id in payload.reference_ids:
            content = engine.context_optimizer.retrieve(
                reference_id,
                tenant_id=context.tenant_id,
                project_id=context.project_id,
            )
            if content is None:
                missing.append(reference_id)
            else:
                restored_bytes += len(content.encode("utf-8"))
                if restored_bytes > settings.max_restored_bytes:
                    raise HTTPException(status_code=413, detail="Restored context exceeds the byte limit.")
                restored.append({"reference_id": reference_id, "content": content})
            store.audit(context.tenant_id, context.project_id, context.key_id, "context.restore", "partial" if missing else "success", {"reference_count": len(payload.reference_ids), "restored_count": len(restored), "missing_count": len(missing), "restored_bytes": restored_bytes})
        return {"restored": restored, "missing_reference_ids": missing}

    @app.get("/api/v1/context/stats")
    def context_stats(request: Request) -> dict:
        context_for(request)
        return {**engine.context_optimizer.stats(), "metric_source": "character_estimate"}

    @app.get("/api/v1/cache/stats")
    def cache_stats(request: Request) -> dict:
        context = context_for(request)
        return {**engine.semantic_cache.stats(context.tenant_id, context.project_id), "scope": "tenant_project", "cache_type": "semantic"}

    @app.post("/api/v1/cache/invalidate")
    def invalidate_cache(payload: CacheInvalidationRequest, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        invalidated = engine.semantic_cache.invalidate(context.tenant_id, context.project_id, payload.reason)
        store.audit(context.tenant_id, context.project_id, context.key_id, "cache.invalidated", "success", {"count": invalidated, "reason": payload.reason})
        return {"cache_type": "semantic", "invalidated": invalidated, "reason": payload.reason}

    @app.post("/api/v1/context/optimize-image")
    def optimize_context_image(payload: ImageOptimizeRequest, request: Request) -> dict:
        context_for(request)
        try:
            return optimize_image(payload.content_base64, payload.quality).__dict__
        except Exception as error:
            raise HTTPException(status_code=422, detail=f"Invalid image payload: {error}") from error

    @app.post("/api/v1/memory")
    def put_memory(payload: MemoryPutRequest, request: Request) -> dict:
        context = context_for(request)
        retained = redact_text(payload.content) if context.retention_mode == "pii_redacted" else payload.content
        if context.retention_mode == "metadata_only":
            raise HTTPException(status_code=409, detail="Shared memory is disabled by metadata-only retention.")
        return shared_memory.put(context.project_id, retained, payload.agent, payload.tags)

    @app.get("/api/v1/memory/search")
    def search_memory(request: Request, query: str = "", limit: int = Query(default=10, ge=1, le=100)) -> dict:
        context = context_for(request)
        return {"items": shared_memory.search(context.project_id, query, limit), "stats": shared_memory.stats(context.project_id)}

    @app.get("/api/v1/learn")
    def learn(request: Request, limit: int = Query(default=100, ge=1, le=500)) -> dict:
        context = context_for(request)
        return learn_from_failures(store, context.project_id, limit)

    @app.post("/v1/chat/completions")
    def openai_chat(payload: ChatCompletionRequest, request: Request):
        try:
            agent_request = to_agent_request(payload)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        context = context_for(request)
        primary = execute_scoped(agent_request, context)
        shadow = None
        if payload.cora_shadow_mode and agent_request.route_strategy != "cora":
            if engine.mode != "mock" and not settings.enable_live_shadow:
                raise HTTPException(
                    status_code=409,
                    detail="Live shadow calls are disabled. Set CORA_ENABLE_LIVE_SHADOW=true to opt in.",
                )
            try:
                shadow_run = execute_scoped(
                    agent_request.model_copy(update={"route_strategy": "cora"}),
                    context,
                    strategy="cora",
                )
            except HTTPException as error:
                detail = error.detail if isinstance(error.detail, dict) else {}
                shadow = {"status": "not_run", "reason_code": detail.get("code", f"HTTP_{error.status_code}"), "informational_only": True}
            else:
                shadow = {"status": "completed", "selected_models": [attempt.model_id for attempt in shadow_run.attempts], "quality_score": shadow_run.quality_score, "estimated_cost_usd": shadow_run.estimated_cost_usd, "estimated_savings_vs_primary_usd": round(primary.estimated_cost_usd - shadow_run.estimated_cost_usd, 8), "informational_only": True}
                shadow["replay_id"] = store.save_replay(
                    context.project_id,
                    primary.run_id,
                    shadow_run.run_id,
                    "openai-shadow",
                    round(shadow_run.estimated_cost_usd - primary.estimated_cost_usd, 8),
                    round(shadow_run.quality_score - primary.quality_score, 4),
                    tenant_id=context.tenant_id,
                    details={"primary_models": [attempt.model_id for attempt in primary.attempts], "shadow_models": [attempt.model_id for attempt in shadow_run.attempts], "provider_calls": len(shadow_run.attempts), "informational_only": True, "demo_data": shadow_run.demo_data},
                )
        response = chat_response(primary, payload.model, payload.tools, payload.tool_choice, shadow)
        if payload.stream:
            return StreamingResponse(
                stream_chat_response(
                    response,
                    include_usage=bool(
                        payload.stream_options and payload.stream_options.include_usage
                    ),
                ),
                media_type="text/event-stream",
            )
        return response

    @app.post("/v1/responses")
    def openai_responses(payload: ResponsesRequest, request: Request):
        messages = (
            [ChatMessage(role="user", content=payload.input)]
            if isinstance(payload.input, str)
            else payload.input
        )
        if payload.instructions:
            messages = [ChatMessage(role="developer", content=payload.instructions), *messages]
        chat_request = ChatCompletionRequest(
            model=payload.model,
            messages=messages,
            stream=False,
            max_tokens=payload.max_output_tokens,
            temperature=payload.temperature,
            response_format=payload.text,
            tools=payload.tools,
            tool_choice=payload.tool_choice,
            cora_optimize_context=bool(payload.metadata.get("cora_optimize_context", True)),
            cora_verbosity=payload.metadata.get("cora_verbosity", "balanced"),
            cora_reasoning_effort=payload.metadata.get("cora_reasoning_effort", "auto"),
        )
        try:
            agent_request = to_agent_request(chat_request)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        run = execute_scoped(agent_request, context_for(request))
        response = responses_api_response(run, payload.tools, payload.tool_choice)
        if payload.stream:
            return StreamingResponse(
                stream_responses_api(response),
                media_type="text/event-stream",
            )
        return response

    @app.get("/v1/responses/{run_id}")
    def get_openai_response(run_id: str, request: Request) -> dict:
        context = context_for(request)
        payload = store.get_run(run_id, context.project_id)
        if payload is None:
            raise HTTPException(status_code=404, detail="Response not found")
        return responses_api_response(AgentRunResponse.model_validate(payload))

    @app.get("/v1/models")
    def openai_models() -> dict:
        return {
            "object": "list",
            "data": [
                {
                    "id": model.model_id,
                    "object": "model",
                    "created": 0,
                    "owned_by": model.provider,
                    "cora": {
                        "tier": model.tier,
                        "context_window": model.context_window,
                        "supports_tools": model.tool_use,
                        "supports_structured_output": model.structured_output,
                        "healthy": model.healthy,
                    },
                }
                for model in MODELS
            ],
        }

    @app.post("/api/v1/evaluate")
    def evaluate(payload: EvaluateRequest, request: Request) -> dict:
        context_for(request)
        model = MODELS[-1]
        profile = TaskProfile(
            task_type=payload.task_type,
            complexity="low",
            risk_level="low",
            reasoning_requirement="low",
            tool_requirement=False,
            grounding_requirement=False,
            expected_output_format="text",
            context_length=0,
            estimated_input_tokens=1,
            estimated_output_tokens=1,
            quality_threshold=payload.threshold,
            max_cost_usd=1,
            max_latency_ms=10_000,
            reasons=["Evaluation-only request."],
        )
        run_request = AgentRunRequest(
            prompt="Evaluation-only request",
            task_type=payload.task_type,
            expected_answer=payload.expected_answer,
            context=payload.original_evidence,
            required_evidence=payload.required_evidence,
            constraints={"response_schema": payload.response_schema} if payload.response_schema else {},
        )
        results = verify(
            payload.candidate, run_request, profile, model,
            simulation_mode=engine.mode == "mock",
            original_evidence=payload.original_evidence,
        )
        return {
            "passed": verification_passed(results),
            "overall_score": verification_score(results),
            "threshold": payload.threshold,
            "evaluator_scores": {result.evaluator: result.score for result in results},
            "failure_reasons": [result.reason for result in results if not result.passed],
            "results": [result.model_dump(mode="json") for result in results],
        }

    @app.post("/api/v1/benchmark/run")
    def run_benchmark(payload: BenchmarkRequest, request: Request) -> dict:
        context_for(request)
        try:
            return engine.benchmark(payload.strategies, payload.dataset_id, payload.split)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    @app.get("/api/v1/benchmark/simulated-panel")
    def simulated_panel(request: Request) -> dict:
        context_for(request)
        return build_simulated_panel_study(engine)

    @app.get("/api/v1/benchmark/live/readiness")
    def live_benchmark_readiness(request: Request) -> dict:
        context_for(request)
        return {
            "configured": settings.live_benchmark_configured(),
            "enabled": settings.live_benchmark_enabled,
            "economical_deployment_configured": bool(settings.live_azure_deployment_economical),
            "frontier_deployment_configured": bool(settings.live_azure_deployment_frontier),
            "credentials_present": bool(settings.live_azure_endpoint and settings.live_azure_api_key),
            "prices_configured": all(price > 0 for price in (settings.live_economical_input_price_per_million, settings.live_economical_output_price_per_million, settings.live_frontier_input_price_per_million, settings.live_frontier_output_price_per_million)),
        }

    @app.post("/api/v1/benchmark/run-live")
    def run_live_benchmark(payload: LiveBenchmarkRequest, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        try:
            result = LiveBenchmarkRunner(store, settings).run(
                payload.dataset_id, payload.repeats, payload.split
            )
        except ValueError as error:
            raise HTTPException(status_code=409, detail={"code": "LIVE_BENCHMARK_NOT_CONFIGURED", "message": str(error), "retryable": False}) from error
        store.audit(context.tenant_id, context.project_id, context.key_id, "benchmark.live.completed", "success", {"benchmark_id": result["benchmark_id"], "observations": result["observation_count"]})
        return result

    @app.get("/api/v1/runs")
    def list_runs(
        request: Request,
        limit: int = Query(default=50, ge=1, le=100),
        task_type: str | None = None,
        status: str | None = None,
    ) -> list[dict]:
        context = context_for(request)
        return store.list_runs(limit, task_type, status, context.project_id)

    @app.get("/api/v1/runs/{run_id}")
    def get_run(run_id: str, request: Request) -> dict:
        context = context_for(request)
        run = store.get_run(run_id, context.project_id)
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found")
        return run

    @app.get("/api/v1/dashboard/summary", response_model=DashboardSummary)
    def dashboard_summary(request: Request) -> dict:
        return store.summary(context_for(request).project_id)

    @app.post("/api/v1/projects")
    def create_project(payload: ProjectCreate, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        project = store.create_project(context.tenant_id, payload.name)
        store.audit(context.tenant_id, project["id"], context.key_id, "project.created", "success", {"name": payload.name})
        return project

    @app.get("/api/v1/projects/{project_id}")
    def get_project(project_id: str, request: Request) -> dict:
        context = context_for(request)
        project = store.get_project(context.tenant_id, project_id)
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")
        return project | {"quota": store.quota_status(project_id)}

    @app.post("/api/v1/projects/{project_id}/api-keys")
    def create_api_key(project_id: str, payload: ApiKeyCreate, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        if not set(payload.roles).issubset(ALLOWED_ROLES):
            raise HTTPException(status_code=422, detail="Unsupported API-key role.")
        key = store.create_api_key(context.tenant_id, project_id, payload.name, payload.roles)
        store.audit(context.tenant_id, project_id, context.key_id, "api_key.created", "success", {"key_id": key["id"], "roles": key["roles"]})
        return key

    @app.get("/api/v1/projects/{project_id}/api-keys")
    def list_api_keys(project_id: str, request: Request) -> list[dict]:
        context = context_for(request)
        context.require("admin")
        return store.list_api_keys(context.tenant_id, project_id)

    @app.post("/api/v1/projects/{project_id}/api-keys/{key_id}/revoke")
    def revoke_api_key(project_id: str, key_id: str, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        if not store.revoke_api_key(context.tenant_id, project_id, key_id):
            raise HTTPException(status_code=404, detail="API key not found")
        store.audit(context.tenant_id, project_id, context.key_id, "api_key.revoked", "success", {"key_id": key_id})
        return {"revoked": True}

    @app.get("/api/v1/projects/{project_id}/quota")
    def get_quota(project_id: str, request: Request) -> dict:
        context = context_for(request)
        if project_id != context.project_id and "admin" not in context.roles:
            context.require("admin")
        if store.get_project(context.tenant_id, project_id) is None:
            raise HTTPException(status_code=404, detail="Project not found")
        return store.quota_status(project_id, context.tenant_id)

    @app.put("/api/v1/projects/{project_id}/quota")
    def update_quota(project_id: str, payload: QuotaUpdate, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        if store.get_project(context.tenant_id, project_id) is None:
            raise HTTPException(status_code=404, detail="Project not found")
        result = store.update_quota(
            project_id, payload.monthly_requests, payload.monthly_tokens,
            payload.monthly_cost_usd, context.tenant_id,
        )
        store.audit(context.tenant_id, project_id, context.key_id, "quota.updated", "success", payload.model_dump())
        return result

    @app.get("/api/v1/projects/{project_id}/policy")
    def get_policy(project_id: str, request: Request) -> dict:
        context = context_for(request)
        if project_id != context.project_id and "admin" not in context.roles:
            context.require("admin")
        if store.get_project(context.tenant_id, project_id) is None:
            raise HTTPException(status_code=404, detail="Project not found")
        return store.get_policy(project_id, context.tenant_id)

    @app.put("/api/v1/projects/{project_id}/policy")
    def update_policy(project_id: str, payload: PolicyUpdate, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        if store.get_project(context.tenant_id, project_id) is None:
            raise HTTPException(status_code=404, detail="Project not found")
        result = store.update_policy(project_id, payload.model_dump(), context.tenant_id)
        invalidated = engine.semantic_cache.invalidate(context.tenant_id, project_id, f"policy-version-{result['version']}")
        store.audit(context.tenant_id, project_id, context.key_id, "policy.updated", "success", {"version": result["version"], "semantic_cache_invalidated": invalidated})
        return result

    @app.get("/api/v1/projects/{project_id}/compliance")
    def get_compliance(project_id: str, request: Request) -> dict:
        context = context_for(request)
        result = store.get_compliance(project_id, context.tenant_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Project not found")
        return result

    @app.put("/api/v1/projects/{project_id}/compliance")
    def update_compliance(project_id: str, payload: ComplianceUpdate, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        try:
            result = store.update_compliance(project_id, context.tenant_id, payload.model_dump())
        except ValueError as error:
            raise HTTPException(status_code=404, detail="Project not found") from error
        store.audit(context.tenant_id, project_id, context.key_id, "compliance.updated", "success", {"version": result["version"], "legal_hold": result["legal_hold"]})
        return result

    @app.put("/api/v1/retention")
    def update_retention(payload: RetentionUpdate, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        compliance = store.get_compliance(context.project_id, context.tenant_id)
        if compliance and compliance["legal_hold"] and payload.mode != context.retention_mode:
            raise HTTPException(status_code=409, detail={"code": "LEGAL_HOLD_ACTIVE", "message": "Retention changes are blocked by legal hold.", "retryable": False})
        result = store.update_retention(context.tenant_id, payload.mode)
        store.audit(context.tenant_id, context.project_id, context.key_id, "retention.updated", "success", result)
        return result

    @app.get("/api/v1/audit-logs")
    def audit_logs(request: Request, project_id: str | None = None, limit: int = Query(default=100, ge=1, le=500)) -> list[dict]:
        context = context_for(request)
        context.require("admin", "billing_reader")
        return store.list_audit_events(context.tenant_id, project_id or context.project_id, limit)

    @app.get("/api/v1/billing/export")
    def billing_export(request: Request, project_id: str | None = None) -> dict:
        context = context_for(request)
        context.require("admin", "billing_reader")
        result = store.billing_export(context.tenant_id, project_id or context.project_id)
        store.audit(context.tenant_id, project_id or context.project_id, context.key_id, "billing.exported", "success", {"requests": result["requests"]})
        return result

    @app.post("/api/v1/billing/invoices")
    def import_invoice(payload: ProviderInvoiceImport, request: Request) -> dict:
        context = context_for(request)
        context.require("admin", "billing_reader")
        try:
            result = store.import_provider_invoice(context.tenant_id, context.project_id, payload.model_dump(mode="json"))
        except ValueError as error:
            raise HTTPException(status_code=422, detail={"code": "INVALID_INVOICE_SCOPE", "message": str(error), "retryable": False}) from error
        store.audit(context.tenant_id, context.project_id, context.key_id, "billing.invoice_imported", "success", {"invoice_id": payload.invoice_id, "provider": payload.provider, "imported": result["imported"]})
        return result

    @app.get("/api/v1/billing/reconciliation")
    def billing_reconciliation(request: Request) -> dict:
        context = context_for(request)
        context.require("admin", "billing_reader")
        return store.billing_reconciliation(context.tenant_id, context.project_id)

    @app.post("/api/v1/routing-policies/propose")
    def propose_routing_policy(payload: RoutingPolicyProposal, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        experiment = store.experiment_summary(payload.experiment_id, context.tenant_id, context.project_id)
        if experiment is None:
            raise HTTPException(status_code=404, detail="Experiment not found")
        candidate = next((arm for arm in experiment["arms"] if arm["name"] == payload.candidate_arm), None)
        control = next((arm for arm in experiment["arms"] if arm["control"]), None)
        if candidate is None or control is None or candidate["name"] == control["name"]:
            raise HTTPException(status_code=422, detail="Candidate and control arms must be distinct and valid.")
        candidate_metrics = experiment["arms_summary"][candidate["name"]]
        control_metrics = experiment["arms_summary"][control["name"]]
        if min(candidate_metrics["completed"], control_metrics["completed"]) < payload.minimum_samples_per_arm:
            raise HTTPException(status_code=409, detail={"code": "INSUFFICIENT_EXPERIMENT_EVIDENCE", "message": "Both arms require more completed samples.", "retryable": False})
        quality_regression = control_metrics["average_quality_score"] - candidate_metrics["average_quality_score"]
        control_cost = control_metrics["average_estimated_cost_usd"]
        cost_increase_percent = ((candidate_metrics["average_estimated_cost_usd"] - control_cost) / control_cost * 100) if control_cost else 0
        if quality_regression > payload.max_quality_regression or cost_increase_percent > payload.max_cost_increase_percent:
            raise HTTPException(status_code=409, detail={"code": "POLICY_GUARDRAIL_FAILED", "message": "Candidate arm violates quality or cost guardrails.", "retryable": False})
        evidence = {"candidate_arm": candidate["name"], "control_arm": control["name"], "candidate_metrics": candidate_metrics, "control_metrics": control_metrics, "quality_regression": quality_regression, "cost_increase_percent": round(cost_increase_percent, 4), "simulated_demo_data": engine.mode == "mock"}
        return store.create_routing_policy_proposal(context.tenant_id, context.project_id, payload.experiment_id, candidate["route_strategy"], evidence, payload.max_quality_regression)

    @app.post("/api/v1/routing-policies/{policy_id}/promote")
    def promote_routing_policy(policy_id: str, payload: RoutingPolicyTransition, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        result = store.promote_routing_policy(policy_id, context.tenant_id, context.project_id)
        if result is None:
            raise HTTPException(status_code=409, detail="Routing policy cannot be promoted.")
        invalidated = engine.semantic_cache.invalidate(context.tenant_id, context.project_id, f"routing-policy-{policy_id}-promoted")
        store.audit(context.tenant_id, context.project_id, context.key_id, "routing_policy.promoted", "success", {"policy_id": policy_id, "reason": payload.reason, "semantic_cache_invalidated": invalidated})
        return result

    @app.post("/api/v1/routing-policies/{policy_id}/rollback")
    def rollback_routing_policy(policy_id: str, payload: RoutingPolicyTransition, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        result = store.rollback_routing_policy(policy_id, context.tenant_id, context.project_id, payload.reason)
        if result is None:
            raise HTTPException(status_code=409, detail="Routing policy cannot be rolled back.")
        invalidated = engine.semantic_cache.invalidate(context.tenant_id, context.project_id, f"routing-policy-{policy_id}-rolled-back")
        store.audit(context.tenant_id, context.project_id, context.key_id, "routing_policy.rolled_back", "success", {"policy_id": policy_id, "reason": payload.reason, "semantic_cache_invalidated": invalidated})
        return result

    @app.post("/api/v1/routing-policies/{policy_id}/evaluate-drift")
    def evaluate_policy_drift(policy_id: str, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        policy = store.get_routing_policy(policy_id, context.tenant_id, context.project_id)
        if policy is None:
            raise HTTPException(status_code=404, detail="Routing policy not found")
        current_quality = store.summary(context.project_id)["average_quality"]
        baseline_quality = policy["evidence"]["candidate_metrics"]["average_quality_score"]
        regression = baseline_quality - current_quality if current_quality else 0
        paused = regression > policy["max_quality_regression"]
        if paused:
            store.pause_routing_policy(policy_id, context.tenant_id, context.project_id, "quality_drift")
        return {"policy_id": policy_id, "quality_regression": round(regression, 4), "threshold": policy["max_quality_regression"], "paused": paused}

    @app.get("/api/v1/routing-policies/active")
    def active_routing_policy(request: Request) -> dict | None:
        context = context_for(request)
        return store.get_active_routing_policy(context.tenant_id, context.project_id)

    @app.post("/api/v1/experiments")
    def create_experiment(payload: ExperimentCreateRequest, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        return store.create_experiment(context.tenant_id, context.project_id, payload.name, [arm.model_dump(mode="json") for arm in payload.arms])

    @app.get("/api/v1/experiments/{experiment_id}")
    def get_experiment(experiment_id: str, request: Request) -> dict:
        context = context_for(request)
        result = store.experiment_summary(experiment_id, context.tenant_id, context.project_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Experiment not found")
        return result

    def transition_experiment(experiment_id: str, payload: ExperimentTransitionRequest, request: Request, target: str) -> dict:
        context = context_for(request)
        context.require("admin")
        try:
            result = store.transition_experiment(experiment_id, context.tenant_id, context.project_id, target, payload.reason)
        except ValueError as error:
            raise HTTPException(status_code=409, detail={"code": "INVALID_EXPERIMENT_TRANSITION", "message": str(error), "retryable": False}) from error
        if result is None:
            raise HTTPException(status_code=404, detail="Experiment not found")
        return result

    @app.post("/api/v1/experiments/{experiment_id}/start")
    def start_experiment(experiment_id: str, payload: ExperimentTransitionRequest, request: Request) -> dict:
        return transition_experiment(experiment_id, payload, request, "RUNNING")

    @app.post("/api/v1/experiments/{experiment_id}/stop")
    def stop_experiment(experiment_id: str, payload: ExperimentTransitionRequest, request: Request) -> dict:
        return transition_experiment(experiment_id, payload, request, "STOPPED")

    @app.post("/api/v1/experiments/{experiment_id}/rollback")
    def rollback_experiment(experiment_id: str, payload: ExperimentTransitionRequest, request: Request) -> dict:
        return transition_experiment(experiment_id, payload, request, "ROLLED_BACK")

    @app.post("/api/v1/experiments/{experiment_id}/run")
    def run_experiment(experiment_id: str, payload: ExperimentRunRequest, request: Request) -> dict:
        context = context_for(request)
        experiment = store.get_experiment(experiment_id, context.tenant_id, context.project_id, include_secret=True)
        if experiment is None:
            raise HTTPException(status_code=404, detail="Experiment not found")
        if experiment["status"] not in {"RUNNING", "ROLLED_BACK"}:
            raise HTTPException(status_code=409, detail={"code": "EXPERIMENT_NOT_RUNNING", "message": "Experiment must be running or rolled back before assignment.", "retryable": False})
        assignment = assign_experiment_arm(experiment_id, experiment["allocation_salt"], payload.assignment_key, experiment["arms"])
        if experiment["status"] == "ROLLED_BACK":
            assignment = ExperimentAssignment(assignment.assignment_key_hash, experiment["fallback_arm"], assignment.bucket, assignment.hash_algorithm)
        reserved, created = store.reserve_experiment_assignment(experiment_id=experiment_id, tenant_id=context.tenant_id, project_id=context.project_id, assignment_key_hash=assignment.assignment_key_hash, arm_name=assignment.arm_name, bucket=assignment.bucket, hash_algorithm=assignment.hash_algorithm)
        if not created:
            if reserved["execution_status"] == "COMPLETED":
                return {"experiment_id": experiment_id, "assignment": reserved, "outcome": reserved["outcome"], "reused_assignment": True}
            raise HTTPException(status_code=409, detail={"code": "EXPERIMENT_ASSIGNMENT_UNAVAILABLE", "message": "Assignment cannot execute again.", "retryable": reserved["execution_status"] == "PENDING"})
        arm = next((arm for arm in experiment["arms"] if arm["name"] == assignment.arm_name), None)
        if arm is None:
            raise HTTPException(status_code=409, detail={"code": "INVALID_EXPERIMENT_ARM", "message": "The persisted experiment arm is invalid.", "retryable": False})
        result = execute_scoped(payload.request, context, strategy=arm["route_strategy"])
        outcome = {"execution_status": "COMPLETED", "run_id": result.run_id, "status": result.status, "estimated_cost_usd": result.estimated_cost_usd, "quality_score": result.quality_score, "latency_ms": result.latency_ms, "total_tokens": result.total_input_tokens + result.total_output_tokens, "attempt_count": len(result.attempts), "attempt_costs_usd": [attempt.estimated_cost_usd for attempt in result.attempts], "cost_breakdown": result.cost_breakdown, "all_attempts_included": True, "cache_hit": result.cache_hit, "demo_data": result.demo_data}
        store.complete_experiment_assignment(reserved["id"], context.tenant_id, context.project_id, result.run_id, outcome)
        completed = {**reserved, "run_id": result.run_id, "execution_status": "COMPLETED", "outcome": outcome}
        return {"experiment_id": experiment_id, "assignment": completed, "outcome": outcome, "reused_assignment": False}

    @app.get("/api/v1/replays")
    def list_replays(request: Request, limit: int = Query(default=100, ge=1, le=500)) -> list[dict]:
        context = context_for(request)
        return store.list_replays(context.tenant_id, context.project_id, limit)

    @app.post("/api/v1/replay")
    @app.post("/v1/batch/offline-replay")
    def replay(payload: ReplayRequest, request: Request) -> dict:
        context = context_for(request)
        original = store.get_run(payload.original_run_id, context.project_id)
        if original is None:
            raise HTTPException(status_code=404, detail="Original run not found")
        request_snapshot = store.get_replay_input(payload.original_run_id, context.project_id)
        if request_snapshot is None:
            raise HTTPException(
                status_code=409,
                detail={"code": "CONTENT_NOT_RETAINED", "message": "This run cannot be replayed under its retention policy.", "retryable": False},
            )
        if payload.mode == "trace-only":
            replay_id = store.save_replay(context.project_id, payload.original_run_id, None, payload.mode, 0, 0)
            result = {
                "replay_id": replay_id,
                "mode": payload.mode,
                "original_run_id": payload.original_run_id,
                "replay_run_id": None,
                "cost_delta_usd": 0,
                "quality_delta": 0,
                "provider_calls": 0,
                "trace": original["trace"],
            }
        else:
            replay_request = AgentRunRequest.model_validate(request_snapshot)
            replay_run = engine.run(replay_request, strategy="cora", persist=False)
            cost_delta = round(replay_run.estimated_cost_usd - original["estimated_cost_usd"], 8)
            quality_delta = round(replay_run.quality_score - original["quality_score"], 4)
            replay_id = store.save_replay(context.project_id, payload.original_run_id, replay_run.run_id, payload.mode, cost_delta, quality_delta)
            result = {
                "replay_id": replay_id,
                "mode": payload.mode,
                "original_run_id": payload.original_run_id,
                "replay_run_id": replay_run.run_id,
                "cost_delta_usd": cost_delta,
                "quality_delta": quality_delta,
                "provider_calls": len(replay_run.attempts),
                "selected_models": [attempt.model_id for attempt in replay_run.attempts],
                "trace": [event.model_dump(mode="json") for event in replay_run.trace],
            }
        store.audit(context.tenant_id, context.project_id, context.key_id, "run.replayed", "success", {"replay_id": replay_id, "mode": payload.mode})
        return result

    @app.post("/api/v1/projects/{project_id}/webhooks")
    def create_webhook(project_id: str, payload: WebhookCreate, request: Request) -> dict:
        context = context_for(request)
        context.require("admin")
        if store.get_project(context.tenant_id, project_id) is None:
            raise HTTPException(status_code=404, detail="Project not found")
        result = store.create_webhook(context.tenant_id, project_id, payload.url, payload.event_types)
        store.audit(context.tenant_id, project_id, context.key_id, "webhook.created", "success", {"webhook_id": result["id"], "event_types": result["event_types"]})
        return result

    @app.get("/api/v1/projects/{project_id}/webhooks")
    def list_webhooks(project_id: str, request: Request) -> list[dict]:
        context = context_for(request)
        context.require("admin")
        return store.list_webhooks(context.tenant_id, project_id)

    @app.get("/api/v1/events")
    def list_events(request: Request, limit: int = Query(default=100, ge=1, le=500)) -> list[dict]:
        context = context_for(request)
        return store.list_events(context.tenant_id, context.project_id, limit)

    @app.get("/api/v1/reviews")
    def list_reviews(request: Request, status: str | None = None) -> list[dict]:
        context = context_for(request)
        context.require("admin", "reviewer")
        return store.list_reviews(context.tenant_id, context.project_id, status)

    @app.post("/api/v1/reviews/{review_id}/claim")
    def claim_review(review_id: str, payload: ReviewClaim, request: Request) -> dict:
        context = context_for(request)
        context.require("admin", "reviewer")
        claimed = store.claim_review(review_id, context.tenant_id, context.project_id, payload.reviewer, time.time())
        if claimed is None:
            raise HTTPException(status_code=409, detail={"code": "REVIEW_UNAVAILABLE", "message": "Review is not available for claim.", "retryable": False})
        store.audit(context.tenant_id, context.project_id, context.key_id, "review.claimed", "success", {"review_id": review_id})
        return claimed

    @app.post("/api/v1/reviews/{review_id}/resolve")
    def resolve_review(review_id: str, payload: ReviewResolution, request: Request) -> dict:
        context = context_for(request)
        context.require("admin", "reviewer")
        if not store.resolve_review(review_id, context.tenant_id, context.project_id, payload.reviewer, payload.resolution, payload.notes):
            raise HTTPException(status_code=409, detail={"code": "REVIEW_RESOLUTION_DENIED", "message": "Review must be claimed by this reviewer.", "retryable": False})
        store.audit(context.tenant_id, context.project_id, context.key_id, "review.resolved", "success", {"review_id": review_id, "resolution": payload.resolution})
        return {"id": review_id, "status": "resolved", "resolution": payload.resolution}

    if settings.static_dir:
        app.mount(
            "/",
            SinglePageApplication(directory=settings.static_dir, html=True),
            name="frontend",
        )

    return app


app = create_app()
