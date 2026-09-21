from __future__ import annotations

import hashlib
import hmac
import httpx
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

from fastapi.testclient import TestClient

from app.database import RunStore
from app.main import create_app
from app.webhooks import HttpxWebhookTransport, WebhookDeliveryWorker, run_delivery_loop


class RecordingTransport:
    def __init__(self, statuses: list[int]) -> None:
        self.statuses = statuses
        self.calls: list[tuple[str, bytes, dict[str, str]]] = []

    def post(self, url: str, body: bytes, headers: dict[str, str]) -> int:
        self.calls.append((url, body, headers))
        return self.statuses.pop(0)


class StopAfterOneBatch:
    def __init__(self, stop_event: Event) -> None:
        self.stop_event = stop_event
        self.calls = 0

    def process_batch(self) -> dict[str, int]:
        self.calls += 1
        self.stop_event.set()
        return {"claimed": 1, "delivered": 1, "retry": 0, "dlq": 0}


def test_delivery_loop_polls_until_stopped() -> None:
    stop_event = Event()
    worker = StopAfterOneBatch(stop_event)
    output: list[str] = []
    heartbeats: list[bool] = []

    run_delivery_loop(
        worker,  # type: ignore[arg-type]
        poll_interval_seconds=0.1,
        stop_event=stop_event,
        emit=output.append,
        heartbeat=lambda: heartbeats.append(True),
    )

    assert worker.calls == 1
    assert heartbeats == [True]
    assert output == ['{"claimed": 1, "delivered": 1, "dlq": 0, "retry": 0}']


def test_webhook_delivery_is_signed_and_idempotent(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'delivery.db').as_posix()}")
    webhook = store.create_webhook(
        "demo-tenant", "demo-project", "https://hooks.example/events", ["run.completed"]
    )
    event_id = store.enqueue_event(
        "demo-tenant", "demo-project", "run.completed", {"run_id": "run-1"}
    )
    transport = RecordingTransport([204])
    worker = WebhookDeliveryWorker(store, transport, b"s" * 32, clock=lambda: 100.0)

    result = worker.process_batch()

    assert result == {"claimed": 1, "delivered": 1, "retry": 0, "dlq": 0}
    url, body, headers = transport.calls[0]
    assert url == webhook["url"]
    assert headers["X-CORA-Event-ID"] == event_id
    assert len(headers["X-CORA-Idempotency-Key"]) == 64
    derived = hmac.new(b"s" * 32, webhook["id"].encode(), hashlib.sha256).digest()
    expected = hmac.new(
        derived,
        headers["X-CORA-Timestamp"].encode() + b"." + body,
        hashlib.sha256,
    ).hexdigest()
    assert headers["X-CORA-Signature"] == f"sha256={expected}"
    assert worker.process_batch()["claimed"] == 0


def test_retry_exhaustion_moves_delivery_to_dlq(tmp_path: Path) -> None:
    now = [100.0]
    store = RunStore(f"sqlite:///{(tmp_path / 'dlq.db').as_posix()}")
    store.create_webhook(
        "demo-tenant", "demo-project", "https://hooks.example/events", ["run.failed"]
    )
    store.enqueue_event("demo-tenant", "demo-project", "run.failed", {"run_id": "run-2"})
    worker = WebhookDeliveryWorker(
        store, RecordingTransport([503, 503]), b"s" * 32,
        max_attempts=2, clock=lambda: now[0],
    )

    assert worker.process_batch()["retry"] == 1
    now[0] = 103.0
    assert worker.process_batch()["dlq"] == 1
    assert worker.process_batch()["claimed"] == 0


def test_transport_error_retries_delivery(tmp_path: Path) -> None:
    class FailingTransport:
        def post(self, url: str, body: bytes, headers: dict[str, str]) -> int:
            raise httpx.ConnectError("temporary DNS failure")

    store = RunStore(f"sqlite:///{(tmp_path / 'transport-retry.db').as_posix()}")
    store.create_webhook(
        "demo-tenant", "demo-project", "https://hooks.example/events", ["run.failed"]
    )
    store.enqueue_event("demo-tenant", "demo-project", "run.failed", {"run_id": "run-3"})
    worker = WebhookDeliveryWorker(
        store, FailingTransport(), b"s" * 32, max_attempts=2, clock=lambda: 100.0
    )

    assert worker.process_batch()["retry"] == 1


def test_review_claim_is_single_owner_and_resolution_is_scoped(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{(tmp_path / 'reviews.db').as_posix()}")
    client = TestClient(app)
    review_id = app.state.store.enqueue_review(
        "demo-tenant", "demo-project", "run-review", "verification", {"answer": None}
    )

    def claim(reviewer: str):
        return app.state.store.claim_review(
            review_id, "demo-tenant", "demo-project", reviewer, 100.0
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        claimed = list(pool.map(claim, ["reviewer-a", "reviewer-b"]))

    winners = [item for item in claimed if item is not None]
    assert len(winners) == 1
    reviewer = winners[0]["claimed_by"]
    denied = app.state.store.resolve_review(
        review_id, "demo-tenant", "demo-project", "other", "approved", ""
    )
    resolved = client.post(
        f"/api/v1/reviews/{review_id}/resolve",
        json={"reviewer": reviewer, "resolution": "approved", "notes": "verified"},
    )

    assert denied is False
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert app.state.store.list_reviews("other", "demo-project") == []


def test_delivery_time_dns_rebinding_is_rejected(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.webhooks.socket.getaddrinfo",
        lambda *args: [(2, 1, 6, "", ("169.254.169.254", 0))],
    )

    try:
        HttpxWebhookTransport().post("https://hooks.example/events", b"{}", {})
    except ValueError as error:
        assert "private or reserved" in str(error)
    else:
        raise AssertionError("private DNS resolution was accepted")


def test_concurrent_webhook_claim_has_one_owner(tmp_path: Path) -> None:
    store = RunStore(f"sqlite:///{(tmp_path / 'delivery-claim.db').as_posix()}")
    store.create_webhook(
        "demo-tenant", "demo-project", "https://hooks.example/events", ["run.completed"]
    )
    store.enqueue_event("demo-tenant", "demo-project", "run.completed", {"run_id": "run"})

    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(
            lambda worker: store.claim_webhook_deliveries(worker, 100.0, 60),
            ["worker-a", "worker-b"],
        ))

    assert sum(len(batch) for batch in claims) == 1
