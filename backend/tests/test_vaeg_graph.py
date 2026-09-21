import pytest

import app.planning.planner as planner_module
from app.optimization_models import CompressionLevel, ExecutionPlan
from app.database import RunStore
from app.engine import CoraEngine, MODELS, PASS_MODEL, profile_request
from app.planning.graph import build_execution_graph
from app.planning.nodes import EdgeType, NodeType
from app.planning.protected_spans import (
    assess_critical_information_loss,
    extract_protected_spans,
)
from app.schemas import AgentRunRequest
from app.settings import Settings
from app.planning.planner import (
    VAEGPlanningCancelled,
    VAEGPlanningLimitExceeded,
    VAEGPlanningTimeout,
    plan_vaeg,
)


def execution_plan() -> ExecutionPlan:
    return ExecutionPlan(
        plan_id="plan-a",
        context_variant="optimized",
        compression_strategy="test",
        compression_level=CompressionLevel.BALANCED,
        model_id="small",
        provider="provider",
        max_output_tokens=64,
        reasoning_effort="medium",
        verification_strategy=["grounding_original"],
        fallback_sequence=["restore_protected_spans", "restore_original_context"],
        expected_input_tokens=20,
        expected_output_tokens=64,
        expected_total_cost_usd=0.001,
        expected_success_probability=0.9,
        expected_cost_per_verified_success_usd=0.00111111,
        estimated_information_risk=0.1,
        critical_information_loss_risk_upper_bound=0.2,
        evidence_confidence=0.9,
    )


def test_graph_contains_explicit_redacted_selective_restoration_action() -> None:
    original = "Never omit invoice_total 9001."
    transformed = "Invoice summary."
    spans = extract_protected_spans(original)
    assessment = assess_critical_information_loss(spans, original, transformed)

    graph = build_execution_graph((execution_plan(),), spans, assessment)

    node_types = {node.node_type for node in graph.nodes}
    edge_types = {edge.edge_type for edge in graph.edges}
    assert NodeType.CONTEXT_RESTORATION in node_types
    assert EdgeType.MISSING_EVIDENCE in edge_types
    assert EdgeType.RETRY in edge_types
    assert original not in graph.model_dump_json()
    assert graph.selected_path_id == "plan-a"


def test_graph_identity_is_deterministic() -> None:
    original = "Required total is 42."
    spans = extract_protected_spans(original)
    assessment = assess_critical_information_loss(spans, original, "Required total.")

    first = build_execution_graph((execution_plan(),), spans, assessment)
    second = build_execution_graph((execution_plan(),), spans, assessment)

    assert first.graph_id == second.graph_id
    assert first.trace_summary(spans, assessment) == second.trace_summary(spans, assessment)


def test_feature_flag_adds_vaeg_graph_without_requiring_compression(tmp_path) -> None:
    engine = CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'vaeg-uncompressed.db').as_posix()}"),
        settings=Settings(vaeg_enabled=True),
    )

    response = engine.run(AgentRunRequest(
        prompt="Classify this support ticket: reset password",
        context="Account ACCT-42 cannot sign in.",
    ), persist=False)

    assert response.status == "COMPLETED"
    assert response.execution_plan is not None
    assert response.execution_plan["context_variant"] == "original"
    assert response.execution_plan["vaeg"]["planner_version"] == "vaeg-0.1"
    assert response.execution_plan["vaeg"]["fallback_used"] is False


def test_shadow_mode_cannot_change_legacy_execution(tmp_path) -> None:
    request = AgentRunRequest(
        prompt="Classify this support ticket: reset password",
        context="Account ACCT-42 cannot sign in.",
    )
    legacy = CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}"),
        settings=Settings(vaeg_mode="legacy"),
    ).run(request, persist=False)
    shadow = CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'shadow.db').as_posix()}"),
        settings=Settings(vaeg_mode="shadow"),
    ).run(request, persist=False)

    assert shadow.status == legacy.status
    assert shadow.answer == legacy.answer
    assert [attempt.model_id for attempt in shadow.attempts] == [
        attempt.model_id for attempt in legacy.attempts
    ]
    assert shadow.execution_plan is not None
    assert legacy.execution_plan is not None
    assert shadow.execution_plan["plan_id"] == legacy.execution_plan["plan_id"]
    assert shadow.execution_plan["vaeg"]["mode"] == "shadow"
    assert shadow.execution_plan["vaeg"]["decision_applied"] is False
    assert shadow.execution_plan["vaeg"]["executed_path_id"] == legacy.execution_plan["plan_id"]


def test_planner_cancellation_and_timeout_fail_closed(monkeypatch) -> None:
    request = AgentRunRequest(
        prompt="Summarize the account status",
        context="Account ACCT-42 is healthy.",
        task_type="summarization",
    )
    profile = profile_request(request)
    spans = extract_protected_spans(request.context or "")
    assessment = assess_critical_information_loss(spans, request.context or "", request.context or "")

    with pytest.raises(VAEGPlanningCancelled):
        plan_vaeg(profile, MODELS, PASS_MODEL, spans, assessment, cancelled=lambda: True)

    tick = iter((0.0, 1.0))
    monkeypatch.setattr(planner_module.time, "perf_counter", lambda: next(tick))
    with pytest.raises(VAEGPlanningTimeout):
        plan_vaeg(profile, MODELS, PASS_MODEL, spans, assessment, timeout_ms=1)


def test_planner_bounds_candidates_and_graph_nodes() -> None:
    request = AgentRunRequest(
        prompt="Summarize the account status",
        context="Account ACCT-42 is healthy.",
        task_type="summarization",
    )
    profile = profile_request(request)
    spans = extract_protected_spans(request.context or "")
    assessment = assess_critical_information_loss(spans, request.context or "", request.context or "")

    bounded = plan_vaeg(
        profile,
        MODELS,
        PASS_MODEL,
        spans,
        assessment,
        max_candidate_plans=1,
    )
    assert bounded.candidate_count > 1
    assert bounded.truncated is True
    assert len(bounded.ranked) == 1
    assert bounded.graph.truncated is True

    with pytest.raises(VAEGPlanningLimitExceeded, match="node limit"):
        plan_vaeg(
            profile,
            MODELS,
            PASS_MODEL,
            spans,
            assessment,
            max_graph_nodes=8,
        )


def test_engine_planner_timeout_falls_back_to_legacy(
    tmp_path, monkeypatch,
) -> None:
    def timeout(*args, **kwargs):
        raise VAEGPlanningTimeout("deadline")

    monkeypatch.setattr("app.engine.plan_vaeg", timeout)
    engine = CoraEngine(
        RunStore(f"sqlite:///{(tmp_path / 'timeout.db').as_posix()}"),
        settings=Settings(vaeg_mode="candidate"),
    )

    response = engine.run(AgentRunRequest(
        prompt="Classify this support ticket: reset password",
        context="Account ACCT-42 cannot sign in.",
    ), persist=False)

    assert response.status == "COMPLETED"
    assert response.execution_plan is not None
    assert response.execution_plan["vaeg"] is None
    assert any("VAEGPlanningTimeout" in event.detail for event in response.trace)