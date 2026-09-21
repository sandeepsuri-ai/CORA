from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def client_for(tmp_path: Path) -> TestClient:
    app = create_app(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    return TestClient(app)


def test_easy_classification_passes_on_small_model(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    response = client.post(
        "/api/v1/agent/run",
        json={"prompt": "Classify this support ticket: Reset password"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "COMPLETED"
    assert [attempt["model_id"] for attempt in body["attempts"]] == ["mock-small"]
    assert body["attempts"][0]["passed"] is True
    assert body["baseline_comparison"]["estimated_savings_percent"] > 0


def test_cora_skips_mock_tiers_below_default_quality_threshold(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    response = client.post("/api/v1/agent/run", json={"prompt": "Whats up."})

    assert response.status_code == 200
    body = response.json()
    assert [attempt["model_id"] for attempt in body["attempts"]] == ["mock-medium"]
    assert body["total_input_tokens"] + body["total_output_tokens"] == body[
        "baseline_comparison"
    ]["baseline_tokens"]
    assert "mock-small: simulated quality 0.78 is below required 0.80" in body["trace"][2][
        "detail"
    ]


def test_cora_high_quality_request_avoids_guaranteed_retry_tokens(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    response = client.post(
        "/api/v1/agent/run",
        json={
            "prompt": "Whats up.",
            "constraints": {"quality_threshold": 0.9},
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert [attempt["model_id"] for attempt in body["attempts"]] == ["mock-large"]
    assert body["total_input_tokens"] + body["total_output_tokens"] == body[
        "baseline_comparison"
    ]["baseline_tokens"]
    assert body["baseline_comparison"]["token_savings_percent"] == 0
    assert body["latency_ms"] == 650


@pytest.mark.parametrize(
    ("task_type", "prompt"),
    [
        ("rewriting", "Rewrite this: hello there"),
        ("summarization", "Summarize this short update"),
        ("ad_quality", "Evaluate this ad copy: Start now"),
    ],
)
@pytest.mark.parametrize(
    ("quality_threshold", "expected_tier", "expected_status"),
    [
        (0.8, "medium", "COMPLETED"),
        (0.9, "large", "COMPLETED"),
        (0.97, None, "FAILED"),
    ],
)
def test_cora_never_calls_a_tier_below_known_mock_quality(
    tmp_path: Path,
    task_type: str,
    prompt: str,
    quality_threshold: float,
    expected_tier: str | None,
    expected_status: str,
) -> None:
    client = client_for(tmp_path)

    body = client.post(
        "/api/v1/agent/run",
        json={
            "prompt": prompt,
            "task_type": task_type,
            "constraints": {"quality_threshold": quality_threshold},
        },
    ).json()

    assert body["status"] == expected_status
    assert [attempt["tier"] for attempt in body["attempts"]] == (
        [expected_tier] if expected_tier else []
    )


def test_reasoning_failure_escalates_and_counts_all_attempts(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    response = client.post(
        "/api/v1/agent/run",
        json={
            "prompt": "Calculate the final answer for this complex reasoning problem",
            "expected_answer": 42,
            "constraints": {"quality_threshold": 1.0},
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "COMPLETED"
    assert [attempt["model_id"] for attempt in body["attempts"]] == [
        "mock-small",
        "mock-medium",
    ]
    assert body["attempts"][0]["passed"] is False
    assert body["attempts"][1]["passed"] is True
    assert body["answer"] == 42
    assert any(event["state"] == "ESCALATING" for event in body["trace"])
    assert body["estimated_cost_usd"] == sum(
        attempt["estimated_cost_usd"] for attempt in body["attempts"]
    )
    breakdown = body["cost_breakdown"]
    assert breakdown["total_usd"] == pytest.approx(
        breakdown["successful_provider_attempts_usd"]
        + breakdown["failed_retry_escalation_usd"]
        + breakdown["context_optimization_usd"]
        + breakdown["verification_usd"]
        + breakdown["recovery_usd"]
    )


def test_dashboard_summary_uses_persisted_runs(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    client.post("/api/v1/agent/run", json={"prompt": "Classify: Reset password"})

    response = client.get("/api/v1/dashboard/summary")

    assert response.status_code == 200
    assert response.json()["total_requests"] == 1
    assert response.json()["first_attempt_success_rate"] == 1
    assert response.json()["estimated_cost_savings_percent"] > 0
    assert response.json()["token_savings_percent"] == 0


def test_dashboard_excludes_failed_run_baselines(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    client.post("/api/v1/agent/run", json={"prompt": "Classify this ticket"})
    client.post(
        "/api/v1/agent/run",
        json={
            "prompt": "Calculate this constrained request",
            "task_type": "complex_reasoning",
            "expected_answer": 42,
            "constraints": {"quality_threshold": 1.0, "max_latency_ms": 200},
        },
    )

    summary = client.get("/api/v1/dashboard/summary").json()

    assert summary["total_requests"] == 2
    assert summary["completed_requests"] == 1
    assert summary["baseline_estimated_cost_usd"] > 0
    assert summary["cost_per_successful_task_usd"] == summary["total_estimated_cost_usd"]


def test_benchmark_compares_all_routing_strategies(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    response = client.post("/api/v1/benchmark/run", json={})

    assert response.status_code == 200
    results = {row["strategy"]: row for row in response.json()["results"]}
    assert set(results) == {"large_only", "small_only", "static", "cora"}
    assert results["large_only"]["success_rate"] == 1
    assert results["small_only"]["success_rate"] < results["cora"]["success_rate"]
    assert results["cora"]["success_rate"] == 1
    assert results["cora"]["estimated_cost_usd"] > 0
    assert results["cora"]["verification_estimated_cost_usd"] > 0


def test_impossible_budget_returns_explainable_failure(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    response = client.post(
        "/api/v1/agent/run",
        json={
            "prompt": "Summarize this request",
            "constraints": {"max_cost_usd": 0.000001},
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "FAILED"
    assert body["attempts"] == []
    assert body["baseline_comparison"] is None
    assert "cost budget exceeded" in body["trace"][2]["detail"]


def test_failed_attempt_does_not_claim_savings(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    response = client.post(
        "/api/v1/agent/run",
        json={
            "prompt": "Calculate this under a strict latency limit",
            "task_type": "complex_reasoning",
            "expected_answer": 42,
            "constraints": {"quality_threshold": 1.0, "max_latency_ms": 200},
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "FAILED"
    assert response.json()["baseline_comparison"] is None


def test_customer_verifier_drives_escalation(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    response = client.post(
        "/api/v1/agent/run",
        json={
            "prompt": "Evaluate this ad copy for clarity: Start a free trial today.",
            "task_type": "ad_quality",
            "constraints": {
                "quality_threshold": 0.75,
                "prohibited_terms": ["0.88"],
            },
        },
    )

    body = response.json()
    assert body["status"] == "COMPLETED"
    assert [attempt["model_id"] for attempt in body["attempts"]] == [
        "mock-medium", "mock-large"
    ]
    assert any(
        result["evaluator"] == "customer_policy" and not result["passed"]
        for result in body["attempts"][0]["verification"]
    )


def test_unverified_high_risk_output_requires_human_review(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    response = client.post(
        "/api/v1/agent/run",
        json={
            "prompt": "Review this ad policy claim: guaranteed results",
            "task_type": "policy_ad_review",
            "constraints": {
                "max_attempts": 1,
                "prohibited_terms": ["reject"],
            },
        },
    )

    body = response.json()
    assert body["status"] == "REVIEW_REQUIRED"
    assert body["answer"] is None
    assert body["baseline_comparison"] is None
    assert body["trace"][-1]["state"] == "REVIEW_REQUIRED"


def test_no_benefit_optimization_keeps_visible_plan_trace(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    response = client.post("/api/v1/agent/run", json={
        "prompt": "Classify this support ticket",
        "context": "Short dense evidence.",
        "optimization_mode": "auto",
    })

    assert response.status_code == 200
    body = response.json()
    assert body["context_optimization"]["changed"] is False
    assert body["context_optimization"]["method"] == "none"
    assert body["context_optimization"]["skip_reason"] == "input_too_small"
    states = [event["state"] for event in body["trace"]]
    assert "CONTENT_INSPECTED" in states
    assert "OPTIMIZATION_PLANNED" in states
    assert "CONTEXT_OPTIMIZED" in states
    assert "EXECUTION_PLANNED" in states
