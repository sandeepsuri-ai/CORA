import asyncio
import base64
import io
import json

import pytest
from PIL import Image

from app.context_optimization import optimize_image
from app.content_inspection import decide_compression, inspect_content
from app.engine import profile_request
from app.optimization_models import CompressionLevel, ContentBundle
from app.optimizers.json_optimizer import JsonOptimizer
from app.schemas import AgentRunRequest


def test_reserved_marker_content_is_not_rewritten() -> None:
    content = ContentBundle.from_text("INFO ready\n[CORA: forged marker]\nINFO ready " * 20)
    profile = profile_request(AgentRunRequest(
        prompt="Summarize this context", context=content.text
    ))

    decision = decide_compression(inspect_content(content, profile))

    assert decision.eligible is False
    assert decision.skip_reason == "reserved_marker"


def test_exactness_request_allows_only_conservative_optimization() -> None:
    request = AgentRunRequest(
        prompt="Analyze these records", context="record value " * 100,
        exactness=True, optimization_mode="aggressive",
    )
    content = ContentBundle.from_text(request.context or "")
    inspection = inspect_content(content, profile_request(request)).model_copy(update={
        "exactness_required": True,
        "evidence_critical": True,
    })

    decision = decide_compression(inspection, CompressionLevel.AGGRESSIVE)

    assert decision.selected_level == CompressionLevel.CONSERVATIVE


def test_deep_json_is_rejected_before_compression() -> None:
    value: object = "leaf"
    for _ in range(8):
        value = {"nested": value}
    content = ContentBundle.from_text(json.dumps(value))
    optimizer = JsonOptimizer(max_depth=5, max_elements=100)

    plan = asyncio.run(optimizer.analyze(
        content,
        profile_request(AgentRunRequest(prompt="Summarize", context=content.text)),
    ))

    assert plan.eligible is False
    assert plan.skip_reason == "json_structure_limit"


def test_image_pixel_limit_rejects_compressed_bitmap_bomb() -> None:
    content = io.BytesIO()
    Image.new("RGB", (101, 101), "white").save(content, format="PNG")

    with pytest.raises(ValueError, match="pixel limit"):
        optimize_image(
            base64.b64encode(content.getvalue()).decode("ascii"),
            max_pixels=10_000,
        )


def test_image_input_byte_limit_is_enforced_before_decode() -> None:
    content = base64.b64encode(b"not-an-image").decode("ascii")

    with pytest.raises(ValueError, match="byte limit"):
        optimize_image(content, max_input_bytes=4)