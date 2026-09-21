from pathlib import Path

from fastapi.testclient import TestClient

from app import engine, live_benchmark
from app.database import RunStore
from app.live_benchmark import LiveBenchmarkRunner
from app.main import create_app
from app.schemas import BenchmarkDataset
from app.settings import Settings


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self.payload


class FakeClient:
    calls: list[dict] = []

    def __init__(self, *args, **kwargs) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        return None

    def post(self, url: str, **kwargs) -> FakeResponse:
        self.calls.append({"url": url, "payload": kwargs["json"]})
        system = kwargs["json"]["messages"][0]["content"]
        content = '{"label":"account_access","confidence":0.96}' if "Classification" in system or "classification" in system.lower() else "A concise professional update."
        return FakeResponse({"choices": [{"message": {"content": content}}], "usage": {"prompt_tokens": 10, "completion_tokens": 5}})


def settings() -> Settings:
    return Settings(
        live_benchmark_enabled=True,
        live_azure_endpoint="https://example.openai.azure.com",
        live_azure_api_key="test-secret",
        live_azure_deployment_economical="economical-deployment",
        live_azure_deployment_frontier="frontier-deployment",
        live_economical_input_price_per_million=0.2,
        live_economical_output_price_per_million=0.8,
        live_frontier_input_price_per_million=2.0,
        live_frontier_output_price_per_million=8.0,
        live_benchmark_repeats=2,
    )


def tiny_dataset() -> BenchmarkDataset:
    return BenchmarkDataset.model_validate(
        {
            "dataset_id": "cora-live-test",
            "version": "1.0.0",
            "frozen_at": "2026-09-17T00:00:00Z",
            "methodology": "Frozen test methodology.",
            "description": "Two safe test cases.",
            "fixtures": [
                {
                    "id": "classification-1",
                    "split": "evaluation",
                    "prompt": "Classify this support ticket: password reset",
                    "task_type": "classification",
                    "expected_answer": {"label": "account_access", "confidence": 0.96},
                    "quality_threshold": 1.0,
                    "risk_level": "low",
                    "eligible_tiers": ["small", "large"],
                    "verification_methods": ["allowed_labels", "exact_match"],
                    "expected_route": ["small"],
                },
                {
                    "id": "rewrite-1",
                    "split": "evaluation",
                    "prompt": "Rewrite this as a professional update",
                    "task_type": "rewriting",
                    "rubric": {"meaning": 0.5, "tone": 0.5},
                    "quality_threshold": 0.8,
                    "risk_level": "medium",
                    "eligible_tiers": ["small", "large"],
                    "verification_methods": ["non_empty", "rubric"],
                    "expected_route": ["small"],
                },
            ],
        }
    )


def test_live_benchmark_uses_two_deployments_and_actual_usage(monkeypatch, tmp_path: Path) -> None:
    FakeClient.calls = []
    monkeypatch.setattr(engine.httpx, "Client", FakeClient)
    monkeypatch.setattr(live_benchmark, "load_benchmark_dataset", lambda _: tiny_dataset())
    judge_calls: list[dict] = []

    def fake_judge(url: str, **kwargs) -> FakeResponse:
        judge_calls.append({"url": url, "payload": kwargs["json"]})
        return FakeResponse({"choices": [{"message": {"content": '{"score":0.95,"passed":true,"reason":"meets rubric"}'}}], "usage": {"prompt_tokens": 20, "completion_tokens": 6}})

    monkeypatch.setattr(live_benchmark.httpx, "post", fake_judge)
    result = LiveBenchmarkRunner(
        RunStore(f"sqlite:///{(tmp_path / 'live.db').as_posix()}"), settings()
    ).run("cora-live-test", repeats=2)

    assert result["evidence_type"] == "live_azure"
    assert result["observation_count"] == 9
    assert result["token_source"] == "azure_provider_usage"
    assert any("economical-deployment" in call["url"] for call in FakeClient.calls)
    assert any("frontier-deployment" in call["url"] for call in FakeClient.calls)
    assert judge_calls
    assert all(row["verification_estimated_cost_usd"] > 0 for row in result["items"] if row["task_type"] == "rewriting")
    provider_payloads = " ".join(str(call["payload"]) for call in FakeClient.calls)
    assert "expected_answer" not in provider_payloads
    assert "0.96" not in provider_payloads


def test_live_benchmark_readiness_does_not_expose_secrets(tmp_path: Path) -> None:
    response = TestClient(create_app(f"sqlite:///{(tmp_path / 'ready.db').as_posix()}")).get(
        "/api/v1/benchmark/live/readiness"
    )

    assert response.status_code == 200
    assert "key" not in response.text.lower()
    assert response.json()["configured"] is False
