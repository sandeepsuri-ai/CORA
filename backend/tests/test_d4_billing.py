from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_provider_invoice_reconciles_usage_without_relabeling_estimates(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'billing.db').as_posix()}"))
    run = client.post(
        "/api/v1/agent/run", json={"prompt": "Classify invoice request"}
    ).json()

    imported = client.post(
        "/api/v1/billing/invoices",
        json={
            "provider": "mock-provider",
            "invoice_id": "invoice-1",
            "currency": "USD",
            "period_start": "2026-09-01",
            "period_end": "2026-09-30",
            "items": [
                {
                    "run_id": run["run_id"],
                    "amount_usd": 0.001,
                    "input_tokens": 20,
                    "output_tokens": 5,
                }
            ],
        },
    )
    duplicate = client.post(
        "/api/v1/billing/invoices",
        json={
            "provider": "mock-provider",
            "invoice_id": "invoice-1",
            "currency": "USD",
            "period_start": "2026-09-01",
            "period_end": "2026-09-30",
            "items": [{"run_id": run["run_id"], "amount_usd": 9, "input_tokens": 0, "output_tokens": 0}],
        },
    )
    reconciliation = client.get("/api/v1/billing/reconciliation")

    assert imported.status_code == 200
    assert imported.json()["imported"] is True
    assert duplicate.json()["imported"] is False
    assert reconciliation.status_code == 200
    body = reconciliation.json()
    assert body["authoritative_invoice_present"] is True
    assert body["matched_runs"] == 1
    assert body["provider_billed_total_usd"] == 0.001
    assert body["items"][0]["estimated_cost_usd"] == run["estimated_cost_usd"]
    assert body["items"][0]["provider_billed_cost_usd"] == 0.001


def test_invoice_rejects_unknown_or_cross_project_runs(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'billing-scope.db').as_posix()}"))

    response = client.post(
        "/api/v1/billing/invoices",
        json={
            "provider": "provider",
            "invoice_id": "cross-scope",
            "currency": "USD",
            "period_start": "2026-09-01",
            "period_end": "2026-09-30",
            "items": [{"run_id": "unknown-run", "amount_usd": 1, "input_tokens": 1, "output_tokens": 1}],
        },
    )

    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_INVOICE_SCOPE"
