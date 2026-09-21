from __future__ import annotations

import json
import re

from .configuration import load_routing_config
from .optimization_models import (
    CompressionLevel,
    ContentBundle,
    ContentInspection,
    OptimizationDecision,
)
from .schemas import TaskProfile
from .tokenization import measure_tokens


_EXACTNESS_SIGNALS = re.compile(
    r"\b(exact quote|verbatim|every record|all records|legal|medical|security|cryptographic)\b",
    re.IGNORECASE,
)
_CODE_SIGNALS = ("def ", "class ", "function ", "#include", "public class ")
_RESERVED_MARKER = re.compile(r"\[CORA:[^\]]*\]", re.IGNORECASE)


def inspect_content(content: ContentBundle, profile: TaskProfile) -> ContentInspection:
    text = content.text
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    normalized = [re.sub(r"\s+", " ", line).casefold() for line in lines]
    redundancy = 0.0 if not normalized else 1 - len(set(normalized)) / len(normalized)
    measurement = measure_tokens(text)
    tokens = measurement.tokens
    unique_terms = set(re.findall(r"\w+", text.casefold()))
    density = min(1.0, len(unique_terms) / max(1, tokens))
    content_types = {segment.content_type for segment in content.segments}
    stripped = text.strip()
    if stripped:
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, (dict, list)):
            content_types.add("json")
        elif any(marker in stripped[:500] for marker in _CODE_SIGNALS):
            content_types.add("code")
        elif len(lines) >= 3 and any(
            line.startswith(("TRACE", "DEBUG", "INFO", "WARN", "ERROR", "FATAL"))
            for line in lines
        ):
            content_types.add("log")
    exactness_required = bool(_EXACTNESS_SIGNALS.search(text))
    evidence_critical = profile.risk_level == "high" or exactness_required
    signals: list[str] = []
    if exactness_required:
        signals.append("exactness_signal")
    if profile.risk_level == "high":
        signals.append("high_risk_task")
    if "code" in content_types:
        signals.append("source_code")
    if _RESERVED_MARKER.search(text):
        signals.append("reserved_marker")
    return ContentInspection(
        content_types=sorted(content_types),
        original_tokens=tokens,
        redundancy_score=round(redundancy, 4),
        density_score=round(density, 4),
        exactness_required=exactness_required,
        evidence_critical=evidence_critical,
        safety_signals=signals,
        metric_source=measurement.source,
    )


def decide_compression(
    inspection: ContentInspection,
    requested_level: CompressionLevel = CompressionLevel.BALANCED,
    *,
    minimum_tokens: int | None = None,
) -> OptimizationDecision:
    policy = load_routing_config()["optimization"]
    minimum_tokens = minimum_tokens or int(policy["minimum_input_tokens"])
    risk_policy = policy["information_risk"]
    if requested_level == CompressionLevel.NONE:
        return OptimizationDecision(
            requested_level=requested_level,
            selected_level=CompressionLevel.NONE,
            eligible=False,
            estimated_information_risk=0,
            reasons=["Compression was disabled by the request."],
            skip_reason="request_disabled",
        )
    if inspection.original_tokens < minimum_tokens:
        return OptimizationDecision(
            requested_level=requested_level,
            selected_level=CompressionLevel.NONE,
            eligible=False,
            estimated_information_risk=0,
            reasons=["Input is below the minimum size for beneficial optimization."],
            skip_reason="input_too_small",
        )
    if "reserved_marker" in inspection.safety_signals:
        return OptimizationDecision(
            requested_level=requested_level,
            selected_level=CompressionLevel.NONE,
            eligible=False,
            estimated_information_risk=float(risk_policy["reserved_marker"]),
            reasons=["Input contains a reserved CORA marker and is preserved unchanged."],
            skip_reason="reserved_marker",
        )
    if "code" in inspection.content_types:
        return OptimizationDecision(
            requested_level=requested_level,
            selected_level=CompressionLevel.NONE,
            eligible=False,
            estimated_information_risk=float(risk_policy["code_bypass"]),
            reasons=["Source code defaults to byte-preserving bypass in the MVP."],
            skip_reason="code_preservation",
        )
    if inspection.evidence_critical:
        return OptimizationDecision(
            requested_level=requested_level,
            selected_level=CompressionLevel.CONSERVATIVE,
            eligible=True,
            estimated_information_risk=float(risk_policy["conservative"]),
            reasons=["Evidence-critical input permits only lossless conservative transforms."],
        )
    if (
        inspection.density_score > float(policy["dense_input_threshold"])
        and inspection.redundancy_score < float(policy["low_redundancy_threshold"])
    ):
        return OptimizationDecision(
            requested_level=requested_level,
            selected_level=CompressionLevel.NONE,
            eligible=False,
            estimated_information_risk=float(risk_policy["dense_bypass"]),
            reasons=["Input is dense and has little measurable redundancy."],
            skip_reason="already_dense",
        )
    selected = requested_level
    risk = float(risk_policy[selected.value])
    return OptimizationDecision(
        requested_level=requested_level,
        selected_level=selected,
        eligible=True,
        estimated_information_risk=risk,
        reasons=["Input size, risk, and redundancy permit deterministic optimization."],
    )
