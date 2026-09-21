from __future__ import annotations

import hashlib
import hmac
import json
import ipaddress
import socket
import time
from collections.abc import Callable
from threading import Event
from typing import Protocol
from urllib.parse import urlsplit

import httpx

from .database import RunStore


class WebhookTransport(Protocol):
    def post(self, url: str, body: bytes, headers: dict[str, str]) -> int: ...


class WebhookBatchProcessor(Protocol):
    def process_batch(self, limit: int = 10) -> dict[str, int]: ...


def run_delivery_loop(
    worker: WebhookBatchProcessor,
    *,
    poll_interval_seconds: float,
    stop_event: Event,
    emit: Callable[[str], None] = print,
    heartbeat: Callable[[], None] | None = None,
) -> None:
    while not stop_event.is_set():
        totals = worker.process_batch()
        if heartbeat is not None:
            heartbeat()
        if totals["claimed"]:
            emit(json.dumps(totals, sort_keys=True))
        stop_event.wait(poll_interval_seconds)


class HttpxWebhookTransport:
    def __init__(self, timeout_seconds: float = 10.0) -> None:
        self.timeout_seconds = timeout_seconds

    def post(self, url: str, body: bytes, headers: dict[str, str]) -> int:
        hostname = urlsplit(url).hostname
        if not hostname:
            raise ValueError("Webhook URL has no hostname.")
        local_development = hostname in {"localhost", "127.0.0.1", "::1"}
        for result in socket.getaddrinfo(hostname, None):
            address = ipaddress.ip_address(result[4][0])
            if not address.is_global and not local_development:
                raise ValueError("Webhook hostname resolves to a private or reserved address.")
        response = httpx.post(
            url,
            content=body,
            headers=headers,
            timeout=self.timeout_seconds,
            follow_redirects=False,
        )
        return response.status_code


class WebhookDeliveryWorker:
    def __init__(
        self,
        store: RunStore,
        transport: WebhookTransport,
        signing_key: bytes,
        *,
        worker_id: str = "webhook-worker",
        max_attempts: int = 3,
        lease_seconds: int = 60,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if len(signing_key) < 32:
            raise ValueError("Webhook signing key must contain at least 32 bytes.")
        self.store = store
        self.transport = transport
        self.signing_key = signing_key
        self.worker_id = worker_id
        self.max_attempts = max_attempts
        self.lease_seconds = lease_seconds
        self.clock = clock

    def process_batch(self, limit: int = 10) -> dict[str, int]:
        now = self.clock()
        deliveries = self.store.claim_webhook_deliveries(
            self.worker_id, now, self.lease_seconds, limit
        )
        totals = {"claimed": len(deliveries), "delivered": 0, "retry": 0, "dlq": 0}
        for delivery in deliveries:
            body = json.dumps(
                {
                    "id": delivery["event_id"],
                    "type": delivery["event_type"],
                    "data": delivery["payload"],
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            timestamp = str(int(now))
            derived_key = hmac.new(
                self.signing_key,
                delivery["webhook_id"].encode("utf-8"),
                hashlib.sha256,
            ).digest()
            signature = hmac.new(
                derived_key,
                timestamp.encode("ascii") + b"." + body,
                hashlib.sha256,
            ).hexdigest()
            status_code: int | None = None
            error: str | None = None
            try:
                status_code = self.transport.post(
                    delivery["url"],
                    body,
                    {
                        "Content-Type": "application/json",
                        "X-CORA-Event-ID": delivery["event_id"],
                        "X-CORA-Idempotency-Key": delivery["idempotency_key"],
                        "X-CORA-Timestamp": timestamp,
                        "X-CORA-Signature": f"sha256={signature}",
                    },
                )
                delivered = 200 <= status_code < 300
                retryable = status_code in {408, 429} or status_code >= 500
                if not delivered:
                    error = f"HTTP {status_code}"
            except (TimeoutError, httpx.TimeoutException, socket.gaierror):
                delivered = False
                retryable = True
                error = "timeout"
            except httpx.TransportError as exception:
                delivered = False
                retryable = True
                error = type(exception).__name__
            except Exception as exception:
                delivered = False
                retryable = False
                error = type(exception).__name__
            state = self.store.finish_webhook_delivery(
                delivery["id"],
                delivered=delivered,
                retryable=retryable,
                now_epoch=now,
                max_attempts=self.max_attempts,
                status_code=status_code,
                error=error,
            )
            totals[state] += 1
            self.store.audit(
                delivery["tenant_id"],
                delivery["project_id"],
                self.worker_id,
                f"webhook.{state}",
                "success" if state == "delivered" else "failure",
                {
                    "event_id": delivery["event_id"],
                    "webhook_id": delivery["webhook_id"],
                    "attempt": delivery["attempt_count"] + 1,
                },
            )
        return totals
