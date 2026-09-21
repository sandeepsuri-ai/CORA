from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import (
    BenchmarkExecutionRecord,
    BenchmarkItemRecord,
    ModelAttemptRecord,
    CompressionResultRecord,
    ExecutionPlanRecord,
    OptimizationPlanRecord,
    RecoveryActionRecord,
    RequestProfileRecord,
    RunEventRecord,
    RunStore,
    TokenUsageRecord,
    VerificationRecord,
)
from app.engine import CoraEngine, MODELS
from app.schemas import AgentRunRequest


def count(session: Session, model: type) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_run_persists_normalized_telemetry(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'telemetry.db').as_posix()}")
    store.sync_models([model.model_dump(mode="json") for model in MODELS])
    cora = CoraEngine(store)

    response = cora.run(
        AgentRunRequest(
            prompt="Calculate the final answer",
            expected_answer=42,
            constraints={"quality_threshold": 1.0},
        )
    )

    with Session(store.engine) as session:
        assert count(session, RequestProfileRecord) == 1
        assert count(session, ModelAttemptRecord) == len(response.attempts)
        assert count(session, TokenUsageRecord) == len(response.attempts)
        assert count(session, VerificationRecord) == sum(len(item.verification) for item in response.attempts)
        assert count(session, RunEventRecord) == len(response.trace)


def test_benchmark_persists_execution_and_all_items(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'benchmark.db').as_posix()}")
    result = CoraEngine(store).benchmark(["large_only", "small_only", "static", "cora"])

    with Session(store.engine) as session:
        assert count(session, BenchmarkExecutionRecord) == 1
        assert count(session, BenchmarkItemRecord) == 96
    assert result["fixture_count"] == 24


def test_optimized_run_persists_control_loop_metadata(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'optimization.db').as_posix()}")
    context = "\n".join(["INFO ready"] * 100 + ["FATAL database unavailable"])

    response = CoraEngine(store).run(AgentRunRequest(
        prompt="Summarize this context in under 20 words",
        context=context,
        task_type="summarization",
        optimize_context=True,
    ))

    assert response.context_optimization is not None
    assert response.execution_plan is not None
    with Session(store.engine) as session:
        assert count(session, OptimizationPlanRecord) == 1
        assert count(session, CompressionResultRecord) == 1
        assert count(session, ExecutionPlanRecord) == 1
        assert count(session, RecoveryActionRecord) == len(response.recovery_actions)
