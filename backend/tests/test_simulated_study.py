from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_simulated_panel_is_complete_blinded_and_explicit(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'panel.db').as_posix()}"))

    response = client.get("/api/v1/benchmark/simulated-panel")

    assert response.status_code == 200
    body = response.json()
    assert body["evidence_type"] == "simulated_llm_proxy_panel"
    assert body["fixture_count"] == 16
    assert body["annotator_count"] == 4
    assert body["human_annotators"] == 0
    assert body["live_provider_calls"] == 0
    assert body["paid_provider_calls"] == 0
    assert body["candidate_labels_blinded_during_annotation"] is True
    assert all(
        annotator["annotator_type"] == "simulated_llm_proxy"
        for annotator in body["annotators"]
    )


def test_simulated_panel_reports_agreement_and_majority_quality(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'agreement.db').as_posix()}"))

    body = client.get("/api/v1/benchmark/simulated-panel").json()

    assert 0 <= body["agreement"]["fleiss_kappa_binary_pass"] <= 1
    assert 0 <= body["agreement"]["pairwise_binary_agreement"] <= 1
    assert body["agreement"]["rating_units"] == 32
    strategies = {row["strategy"]: row for row in body["strategy_summary"]}
    assert set(strategies) == {"large_only", "cora"}
    assert strategies["large_only"]["strict_majority_passes"] < 16
    assert strategies["cora"]["strict_majority_passes"] < 16
    assert strategies["cora"]["simulated_cost_per_majority_pass_usd"] > 0


def test_simulated_invoice_reconciliation_is_non_authoritative(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'invoice.db').as_posix()}"))

    invoice = client.get("/api/v1/benchmark/simulated-panel").json()[
        "invoice_reconciliation"
    ]

    assert invoice["authoritative_invoice"] is False
    assert invoice["independent_from_telemetry"] is False
    assert invoice["source"] == "generated_from_same_simulated_usage"
    assert all(row["reconciled"] for row in invoice["rows"])
    assert all(row["difference_usd"] == 0 for row in invoice["rows"])