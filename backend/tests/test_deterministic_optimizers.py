import asyncio
import json

from app.content_inspection import decide_compression, inspect_content
from app.engine import profile_request
from app.optimization_models import CompressionLevel, ContentBundle, ContentSegment
from app.optimizers.conversation_optimizer import ConversationOptimizer
from app.optimizers.json_optimizer import JsonOptimizer
from app.optimizers.log_optimizer import LogOptimizer
from app.optimizers.rag_optimizer import RagOptimizer
from app.optimizers.tool_output_optimizer import ToolOutputOptimizer
from app.schemas import AgentRunRequest


def profile(context: str = "context"):
    return profile_request(AgentRunRequest(prompt="Summarize this context", context=context))


def test_json_table_is_lossless_and_reduces_tokens() -> None:
    records = [{"id": index, "status": "healthy", "region": "centralindia"} for index in range(100)]
    content = ContentBundle.from_text(json.dumps(records, indent=2))
    optimizer = JsonOptimizer()

    plan = asyncio.run(optimizer.analyze(content, profile(content.text)))
    result = asyncio.run(optimizer.compress(content, plan))

    assert plan.strategy == "reversible_json_table"
    assert JsonOptimizer.unpack(result.optimized.text) == records
    assert result.tokens_saved > 0
    assert result.estimated_information_risk == 0


def test_log_dedup_preserves_fatal_and_distinct_lines() -> None:
    text = "\n".join(["INFO ready"] * 20 + ["FATAL database unavailable", "INFO recovered"])
    content = ContentBundle.from_text(text)
    optimizer = LogOptimizer()

    plan = asyncio.run(optimizer.analyze(content, profile(text)))
    result = asyncio.run(optimizer.compress(content, plan))

    assert "FATAL database unavailable" in result.optimized.text
    assert "INFO recovered" in result.optimized.text
    assert "repeated 19 more times" in result.optimized.text
    assert result.tokens_saved > 0


def test_rag_dedup_preserves_distinct_citations_and_contradictions() -> None:
    segments = [
        ContentSegment.from_text("Service is healthy", segment_id="a", content_type="rag"),
        ContentSegment.from_text("Service is healthy", segment_id="b", content_type="rag"),
        ContentSegment.from_text("Service is not healthy", segment_id="c", content_type="rag"),
    ]
    optimizer = RagOptimizer()
    content = ContentBundle(segments=segments)

    plan = asyncio.run(optimizer.analyze(content, profile()))
    result = asyncio.run(optimizer.compress(content, plan))

    assert [segment.segment_id for segment in result.optimized.segments] == ["a", "c"]


def test_conversation_preserves_frozen_and_latest_user_turn() -> None:
    segments = [
        ContentSegment.from_text("rules", segment_id="system", role="system"),
        ContentSegment.from_text("duplicate", segment_id="a", role="tool", content_type="tool"),
        ContentSegment.from_text("duplicate", segment_id="b", role="tool", content_type="tool"),
        ContentSegment.from_text("current", segment_id="user", role="user"),
    ]
    optimizer = ConversationOptimizer()
    content = ContentBundle(segments=segments)

    plan = asyncio.run(optimizer.analyze(content, profile()))
    result = asyncio.run(optimizer.compress(content, plan))

    assert [segment.segment_id for segment in result.optimized.segments] == ["system", "a", "user"]


def test_edit_tool_output_is_bypassed() -> None:
    segment = ContentSegment.from_text("exact source", tool_name="read_file")
    content = ContentBundle(segments=[segment])

    plan = asyncio.run(ToolOutputOptimizer().analyze(content, profile()))

    assert plan.eligible is False
    assert plan.skip_reason == "protected_tool_output"


def test_safety_inspector_bypasses_small_and_code_inputs() -> None:
    small = ContentBundle.from_text("short text")
    small_decision = decide_compression(inspect_content(small, profile(small.text)))
    code = ContentBundle.from_text("def exact():\n    return 1\n")
    code_decision = decide_compression(inspect_content(code, profile(code.text)), minimum_tokens=1)

    assert small_decision.skip_reason == "input_too_small"
    assert code_decision.skip_reason == "code_preservation"


def test_high_risk_input_is_downgraded_to_conservative() -> None:
    text = "Policy evidence " * 100
    task_profile = profile_request(AgentRunRequest(
        prompt="Review this ad policy claim", context=text, task_type="policy_ad_review"
    ))

    decision = decide_compression(
        inspect_content(ContentBundle.from_text(text), task_profile),
        CompressionLevel.AGGRESSIVE,
    )

    assert decision.eligible is True
    assert decision.selected_level == CompressionLevel.CONSERVATIVE
    assert decision.estimated_information_risk <= 0.02