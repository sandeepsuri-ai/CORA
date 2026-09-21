from decimal import Decimal
from pathlib import Path

from sqlalchemy.orm import Session

from app.database import RunRecord, RunStore, UsageMeterRecord
from app.money import quantize_usd, sum_usd


def test_usd_values_use_explicit_quantization_and_decimal_sums() -> None:
    assert quantize_usd("0.000000005") == Decimal("0.00000001")
    assert quantize_usd("0.000000004") == Decimal("0.00000000")
    assert sum_usd([0.1, 0.2]) == Decimal("0.30000000")


def test_authoritative_billing_storage_and_json_boundary(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'money.db').as_posix()}")
    with Session(store.engine) as session:
        session.add(
            RunRecord(
                id="run-money",
                tenant_id="demo-tenant",
                project_id="demo-project",
                status="COMPLETED",
                task_type="classification",
                prompt_preview="",
                attempt_count=1,
                total_input_tokens=1,
                total_output_tokens=1,
                estimated_cost_usd=0.3,
                latency_ms=1,
                quality_score=1,
                response_json="{}",
            )
        )
        session.commit()

    store.record_usage(
        "demo-tenant",
        "demo-project",
        {
            "run_id": "run-money",
            "total_input_tokens": 1,
            "total_output_tokens": 1,
            "estimated_cost_usd": 0.1 + 0.2,
            "baseline_comparison": {"estimated_cost_usd": "0.400000005"},
            "status": "COMPLETED",
        },
    )
    store.import_provider_invoice(
        "demo-tenant",
        "demo-project",
        {
            "provider": "provider",
            "invoice_id": "decimal-invoice",
            "currency": "USD",
            "period_start": "2026-09-01",
            "period_end": "2026-09-30",
            "items": [
                {
                    "run_id": "run-money",
                    "amount_usd": "0.300000005",
                    "input_tokens": 1,
                    "output_tokens": 1,
                }
            ],
        },
    )

    with Session(store.engine) as session:
        usage = session.query(UsageMeterRecord).one()
        assert usage.estimated_cost_usd == Decimal("0.30000000")
        assert usage.baseline_cost_usd == Decimal("0.40000001")

    reconciliation = store.billing_reconciliation("demo-tenant", "demo-project")
    assert reconciliation["estimated_total_usd"] == 0.3
    assert reconciliation["provider_billed_total_usd"] == 0.30000001