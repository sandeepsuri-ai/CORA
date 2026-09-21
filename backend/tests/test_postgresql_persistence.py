import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import inspect, text

from app.database import RunStore
from app.engine import CoraEngine
from app.schemas import AgentRunRequest


POSTGRES_URL = os.getenv("CORA_TEST_POSTGRES_URL")


@pytest.mark.skipif(not POSTGRES_URL, reason="CORA_TEST_POSTGRES_URL is not configured")
def test_postgresql_run_cache_and_encrypted_reference_schema() -> None:
    assert POSTGRES_URL is not None
    store = RunStore(POSTGRES_URL)
    with store.engine.begin() as connection:
        connection.execute(text("DELETE FROM cache_events"))
        connection.execute(text("DELETE FROM semantic_cache_entries"))
        connection.execute(text("DELETE FROM cache_entries"))
        connection.execute(text("DELETE FROM runs"))

    result = CoraEngine(store).run(AgentRunRequest(
        prompt="Classify PostgreSQL persistence",
        retention_mode="full",
    ))

    assert store.get_run(result.run_id, result.project_id) is not None
    tables = set(inspect(store.engine).get_table_names())
    assert {"runs", "semantic_cache_entries", "reference_objects"} <= tables


@pytest.mark.skipif(not POSTGRES_URL, reason="CORA_TEST_POSTGRES_URL is not configured")
def test_postgresql_rate_limit_reservation_is_atomic() -> None:
    assert POSTGRES_URL is not None
    store = RunStore(POSTGRES_URL)
    project_id = str(uuid4())

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(
            lambda _: store.reserve_rate_limit(project_id, 100.0, 60, 5),
            range(12),
        ))

    assert sum(result["allowed"] for result in results) == 5