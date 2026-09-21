import asyncio

from app.engine import profile_request
from app.optimization_models import ContentBundle, RestoreRequest
from app.optimizers import NoOpOptimizer, OptimizerProvider
from app.schemas import AgentRunRequest


def test_content_bundle_hash_is_stable() -> None:
    first = ContentBundle.from_text("same context", tenant_id="tenant-a")
    second = ContentBundle.from_text("same context", tenant_id="tenant-b")

    assert first.segments[0].original_sha256 == second.segments[0].original_sha256
    assert first.text == "same context"


def test_noop_optimizer_satisfies_contract_and_preserves_bytes() -> None:
    optimizer: OptimizerProvider = NoOpOptimizer()
    content = ContentBundle.from_text("alpha\n\nbeta")
    profile = profile_request(AgentRunRequest(prompt="Summarize the context", context=content.text))

    plan = asyncio.run(optimizer.analyze(content, profile))
    result = asyncio.run(optimizer.compress(content, plan))

    assert plan.strategy == "none"
    assert plan.estimated_information_risk == 0
    assert result.optimized.text == content.text
    assert result.tokens_saved == 0
    assert result.compression_ratio == 0
    assert result.changed is False
    assert result.invariants_checked == ["byte_identity"]


def test_noop_restore_reports_missing_references() -> None:
    optimizer = NoOpOptimizer()

    restored = asyncio.run(
        optimizer.restore(RestoreRequest(reference_ids=["not-stored"]))
    )

    assert restored.found is False
    assert restored.missing_reference_ids == ["not-stored"]
