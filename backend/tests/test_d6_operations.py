from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.main import _database_migrations_current, create_app
from scripts.run_slo_smoke import (
    observation_from_response,
    summarize,
    summarize_observations,
)


def test_liveness_and_readiness_are_distinct(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{(tmp_path / 'operations.db').as_posix()}"))

    live = client.get("/api/v1/live")
    ready = client.get("/api/v1/ready")

    assert live.status_code == 200
    assert live.json() == {"status": "alive"}
    assert ready.status_code == 200
    assert ready.json() == {
        "status": "ready",
        "database_ready": True,
        "provider_ready": True,
        "reference_store_ready": True,
        "migration_ready": True,
        "webhook_worker_ready": True,
    }


def test_database_migration_readiness_requires_exact_head(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{(tmp_path / 'migration-ready.db').as_posix()}")
    expected = frozenset({"0012_financial_audit_retention"})

    assert _database_migrations_current(engine, expected) is False
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(64))"))
        connection.execute(text("INSERT INTO alembic_version VALUES ('0011_stale')"))
    assert _database_migrations_current(engine, expected) is False

    with engine.begin() as connection:
        connection.execute(text("DELETE FROM alembic_version"))
        connection.execute(
            text("INSERT INTO alembic_version VALUES ('0012_financial_audit_retention')")
        )
    assert _database_migrations_current(engine, expected) is True


def test_application_disposes_database_pool_on_shutdown(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{(tmp_path / 'shutdown.db').as_posix()}")

    with patch.object(app.state.store.engine, "dispose") as dispose:
        with TestClient(app) as client:
            assert client.get("/api/v1/live").status_code == 200

    dispose.assert_called_once_with()


def test_slo_summary_reports_percentiles_and_errors() -> None:
    report = summarize([100, 200, 300, 400, 500], failures=1)

    assert report["requests"] == 6
    assert report["failures"] == 1
    assert report["error_rate"] == 1 / 6
    assert report["p50_ms"] == 300
    assert report["p95_ms"] == 500


def test_slo_summary_separates_observed_and_reported_latency() -> None:
    observation = observation_from_response(
        {
            "latency_ms": 120,
            "attempts": [{"latency_ms": 40}, {"latency_ms": 80}],
            "demo_data": True,
        },
        observed_wall_ms=155,
    )

    report = summarize_observations([observation], failures=0)

    assert report["gate_latency_metric"] == "observed_wall_ms"
    assert report["p95_ms"] == 155
    assert report["components"]["api_reported_latency_ms"] == {
        "p50_ms": 120,
        "p95_ms": 120,
        "source": "simulated_demo_data",
    }
    assert report["components"]["api_reported_provider_latency_ms"]["p95_ms"] == 120
    assert report["components"]["cora_controlled_overhead_ms"] == {
        "p50_ms": 35,
        "p95_ms": 35,
        "source": "client_observed_residual_estimate",
        "includes_http_transport": True,
    }
