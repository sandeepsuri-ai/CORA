from __future__ import annotations

from typing import Any


HEADROOM_CATEGORY_COVERAGE: list[dict[str, Any]] = [
    {"category": "content_routing", "covered": True, "maturity": "foundation", "implementation": "JSON tables, logs, prose, AST-validated Python, and bitmap recompression"},
    {"category": "reversible_retrieval", "covered": True, "maturity": "foundation", "implementation": "TTL retrieval IDs governed by tenant retention"},
    {"category": "library", "covered": True, "maturity": "foundation", "implementation": "ContextOptimizer and optimize_image Python APIs"},
    {"category": "proxy", "covered": True, "maturity": "production-oriented", "implementation": "OpenAI chat and responses compatibility with automatic history optimization"},
    {"category": "agent_wrapping", "covered": True, "maturity": "foundation", "implementation": "Generic cora wrap command for OpenAI-compatible agents"},
    {"category": "mcp", "covered": True, "maturity": "production-oriented", "implementation": "Compress, retrieve, stats, image, memory, learning, routing, and benchmark tools"},
    {"category": "cross_agent_memory", "covered": True, "maturity": "foundation", "implementation": "Process-shared, project-scoped, deduplicated memory with agent provenance"},
    {"category": "failure_learning", "covered": True, "maturity": "foundation", "implementation": "Evidence-counted recommendations from persisted failed runs"},
    {"category": "output_shaping", "covered": True, "maturity": "foundation", "implementation": "Verbosity steering and resume-after-tool reasoning-effort routing"},
    {"category": "cache_alignment", "covered": True, "maturity": "production-oriented", "implementation": "Versioned exact cache plus tenant-scoped persistent conservative semantic reuse with current re-verification"},
    {"category": "analytics", "covered": True, "maturity": "foundation", "implementation": "Per-operation and aggregate character-estimated token metrics"},
]


def capability_manifest() -> dict[str, Any]:
    covered = sum(1 for item in HEADROOM_CATEGORY_COVERAGE if item["covered"])
    return {
        "comparison_basis": "headroom_feature_categories",
        "covered_categories": covered,
        "total_categories": len(HEADROOM_CATEGORY_COVERAGE),
        "category_overlap_percent": round(covered / len(HEADROOM_CATEGORY_COVERAGE) * 100, 2),
        "implementation_depth_parity_claimed": False,
        "benchmark_parity_claimed": False,
        "categories": HEADROOM_CATEGORY_COVERAGE,
        "cora_differentiators": ["adaptive_model_routing", "verification_escalation", "governance", "human_review_boundary", "durable_routing_experiments"],
    }