from __future__ import annotations

import hashlib
import json
from typing import Any, Sequence

from pydantic import BaseModel, Field

from ..optimization_models import ExecutionPlan
from .nodes import EdgeType, NodeType
from .protected_spans import ProtectedSpan, SpanRiskAssessment, span_category_counts


PLANNER_VERSION = "vaeg-0.1"


class ExecutionNode(BaseModel):
    node_id: str
    node_type: NodeType
    parameters: dict[str, Any] = Field(default_factory=dict)
    estimates: dict[str, Any] = Field(default_factory=dict)


class ExecutionEdge(BaseModel):
    source: str
    target: str
    edge_type: EdgeType
    condition: str | None = None


class ExecutionGraph(BaseModel):
    graph_id: str
    planner_version: str = PLANNER_VERSION
    nodes: tuple[ExecutionNode, ...]
    edges: tuple[ExecutionEdge, ...]
    candidate_paths: dict[str, tuple[str, ...]]
    selected_path_id: str | None
    fallback_used: bool = False
    truncated: bool = False

    def trace_summary(
        self,
        spans: Sequence[ProtectedSpan],
        assessment: SpanRiskAssessment,
    ) -> dict[str, Any]:
        return {
            "graph_id": self.graph_id,
            "planner_version": self.planner_version,
            "selected_path_id": self.selected_path_id,
            "nodes_considered": len(self.nodes),
            "paths_feasible": len(self.candidate_paths),
            "fallback_used": self.fallback_used,
            "truncated": self.truncated,
            "critical_information": {
                "span_count": len(spans),
                "categories": span_category_counts(spans),
                "loss_risk": assessment.estimate.model_dump(mode="json"),
            },
        }


def build_execution_graph(
    plans: Sequence[ExecutionPlan],
    spans: Sequence[ProtectedSpan],
    assessment: SpanRiskAssessment,
    *,
    fallback_used: bool = False,
    truncated: bool = False,
    max_nodes: int | None = None,
) -> ExecutionGraph:
    nodes: dict[str, ExecutionNode] = {}
    edges: dict[tuple[str, str, EdgeType], ExecutionEdge] = {}
    candidate_paths: dict[str, tuple[str, ...]] = {}

    input_id = _node_id(NodeType.INPUT_CONTEXT, {"protected_span_count": len(spans)})
    protection_id = _node_id(
        NodeType.PROTECTED_SPAN_EXTRACTION,
        {"extractor_version": assessment.estimate.model_version},
    )
    nodes[input_id] = ExecutionNode(
        node_id=input_id,
        node_type=NodeType.INPUT_CONTEXT,
        parameters={"content_redacted": True},
    )
    nodes[protection_id] = ExecutionNode(
        node_id=protection_id,
        node_type=NodeType.PROTECTED_SPAN_EXTRACTION,
        parameters={
            "span_count": len(spans),
            "categories": span_category_counts(spans),
        },
        estimates={"critical_information_loss": assessment.estimate.model_dump(mode="json")},
    )
    _add_edge(edges, input_id, protection_id, EdgeType.SEQUENCE)

    for plan in plans:
        path = [input_id, protection_id]
        previous = protection_id
        if plan.context_variant == "optimized":
            transform_id = _node_id(
                NodeType.CONTEXT_TRANSFORMATION,
                {
                    "strategy": plan.compression_strategy,
                    "level": str(plan.compression_level),
                    "plan_id": plan.plan_id,
                },
            )
            nodes[transform_id] = ExecutionNode(
                node_id=transform_id,
                node_type=NodeType.CONTEXT_TRANSFORMATION,
                parameters={
                    "strategy": plan.compression_strategy,
                    "level": str(plan.compression_level),
                },
                estimates={
                    "information_risk": plan.estimated_information_risk,
                    "information_risk_upper_bound": plan.critical_information_loss_risk_upper_bound,
                    "evidence_confidence": plan.evidence_confidence,
                    "provenance": plan.estimate_provenance,
                },
            )
            _add_edge(edges, previous, transform_id, EdgeType.SEQUENCE)
            previous = transform_id
            path.append(transform_id)

        cache_id = _node_id(NodeType.CACHE_LOOKUP, {"plan_id": plan.plan_id})
        model_id = _node_id(
            NodeType.MODEL_EXECUTION,
            {"plan_id": plan.plan_id, "provider": plan.provider, "model_id": plan.model_id},
        )
        verify_id = _node_id(
            NodeType.DETERMINISTIC_VERIFICATION,
            {"plan_id": plan.plan_id, "strategy": plan.verification_strategy},
        )
        final_id = _node_id(NodeType.FINALIZATION, {"plan_id": plan.plan_id})
        nodes[cache_id] = ExecutionNode(node_id=cache_id, node_type=NodeType.CACHE_LOOKUP)
        nodes[model_id] = ExecutionNode(
            node_id=model_id,
            node_type=NodeType.MODEL_EXECUTION,
            parameters={
                "provider": plan.provider,
                "model_id": plan.model_id,
                "max_output_tokens": plan.max_output_tokens,
                "reasoning_effort": plan.reasoning_effort,
            },
            estimates={
                "input_tokens": plan.expected_input_tokens,
                "output_tokens": plan.expected_output_tokens,
                "total_cost_usd": plan.expected_total_cost_usd,
                "verified_success_probability": plan.expected_success_probability,
                "cost_per_verified_success_usd": plan.expected_cost_per_verified_success_usd,
                "provenance": plan.estimate_provenance,
            },
        )
        nodes[verify_id] = ExecutionNode(
            node_id=verify_id,
            node_type=NodeType.DETERMINISTIC_VERIFICATION,
            parameters={"strategy": plan.verification_strategy},
        )
        nodes[final_id] = ExecutionNode(node_id=final_id, node_type=NodeType.FINALIZATION)
        _add_edge(edges, previous, cache_id, EdgeType.SEQUENCE)
        _add_edge(edges, cache_id, model_id, EdgeType.CACHE_MISS)
        _add_edge(edges, model_id, verify_id, EdgeType.SEQUENCE)
        _add_edge(edges, verify_id, final_id, EdgeType.VERIFIED)
        path.extend((cache_id, model_id, verify_id))

        if "restore_protected_spans" in plan.fallback_sequence:
            restore_id = _node_id(
                NodeType.CONTEXT_RESTORATION,
                {"plan_id": plan.plan_id, "policy": "selective"},
            )
            nodes[restore_id] = ExecutionNode(
                node_id=restore_id,
                node_type=NodeType.CONTEXT_RESTORATION,
                parameters={
                    "policy": "selective",
                    "candidate_span_ids": list(assessment.omitted_span_ids),
                    "content_redacted": True,
                },
                estimates={
                    "input_tokens": plan.estimated_restoration_tokens,
                    "expected_cost_usd": plan.expected_restoration_cost_usd,
                    "provenance": "deterministic_formula",
                },
            )
            restored_model_id = _node_id(
                NodeType.MODEL_EXECUTION,
                {
                    "plan_id": plan.plan_id,
                    "provider": plan.provider,
                    "model_id": plan.model_id,
                    "phase": "selective_restoration_retry",
                },
            )
            restored_verify_id = _node_id(
                NodeType.DETERMINISTIC_VERIFICATION,
                {
                    "plan_id": plan.plan_id,
                    "strategy": plan.verification_strategy,
                    "phase": "selective_restoration_retry",
                },
            )
            nodes[restored_model_id] = ExecutionNode(
                node_id=restored_model_id,
                node_type=NodeType.MODEL_EXECUTION,
                parameters={
                    "provider": plan.provider,
                    "model_id": plan.model_id,
                    "context_variant": "selective_restored",
                },
            )
            nodes[restored_verify_id] = ExecutionNode(
                node_id=restored_verify_id,
                node_type=NodeType.DETERMINISTIC_VERIFICATION,
                parameters={"strategy": plan.verification_strategy},
            )
            _add_edge(edges, verify_id, restore_id, EdgeType.MISSING_EVIDENCE)
            _add_edge(edges, restore_id, restored_model_id, EdgeType.RETRY)
            _add_edge(edges, restored_model_id, restored_verify_id, EdgeType.SEQUENCE)
            _add_edge(edges, restored_verify_id, final_id, EdgeType.VERIFIED)
            path.extend((restore_id, restored_model_id, restored_verify_id))

        path.append(final_id)
        candidate_paths[plan.plan_id] = tuple(path)

    if not plans:
        abstain_id = _node_id(NodeType.ABSTAIN, {"reason": "no_feasible_path"})
        nodes[abstain_id] = ExecutionNode(
            node_id=abstain_id,
            node_type=NodeType.ABSTAIN,
            parameters={"reason": "no_feasible_path"},
        )
        _add_edge(edges, protection_id, abstain_id, EdgeType.ABSTAIN)

    graph_payload = {
        "nodes": sorted(nodes),
        "edges": sorted((source, target, edge_type.value) for source, target, edge_type in edges),
        "paths": {key: list(value) for key, value in sorted(candidate_paths.items())},
    }
    graph_id = hashlib.sha256(
        json.dumps(graph_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:24]
    if max_nodes is not None and len(nodes) > max_nodes:
        raise ValueError("VAEG graph node limit exceeded.")
    return ExecutionGraph(
        graph_id=graph_id,
        nodes=tuple(sorted(nodes.values(), key=lambda node: node.node_id)),
        edges=tuple(sorted(edges.values(), key=lambda edge: (edge.source, edge.target, edge.edge_type))),
        candidate_paths=candidate_paths,
        selected_path_id=plans[0].plan_id if plans else None,
        fallback_used=fallback_used,
        truncated=truncated,
    )


def _node_id(node_type: NodeType, parameters: dict[str, Any]) -> str:
    encoded = json.dumps(parameters, sort_keys=True, separators=(",", ":"), default=str)
    digest = hashlib.sha256(f"{node_type.value}:{encoded}".encode("utf-8")).hexdigest()[:16]
    return f"{node_type.value}:{digest}"


def _add_edge(
    edges: dict[tuple[str, str, EdgeType], ExecutionEdge],
    source: str,
    target: str,
    edge_type: EdgeType,
) -> None:
    edges[(source, target, edge_type)] = ExecutionEdge(
        source=source,
        target=target,
        edge_type=edge_type,
    )