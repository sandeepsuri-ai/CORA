from __future__ import annotations

import argparse
import json
import os
import signal
from pathlib import Path
from threading import Event

from app.database import RunStore, sqlite_url
from app.settings import get_settings
from app.webhooks import HttpxWebhookTransport, WebhookDeliveryWorker, run_delivery_loop


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Deliver queued CORA webhooks.")
    parser.add_argument("--forever", action="store_true", help="Poll until terminated.")
    args = parser.parse_args(argv)
    settings = get_settings()
    settings.validate_operating_posture()
    if settings.webhook_signing_key is None:
        raise SystemExit("CORA_WEBHOOK_SIGNING_KEY is required.")
    if not settings.webhook_delivery_enabled:
        raise SystemExit("CORA_WEBHOOK_DELIVERY_ENABLED=true is required.")
    store = RunStore(
        os.getenv("CORA_DATABASE_URL") or sqlite_url(Path("cora.db").resolve()),
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_timeout_seconds=settings.database_pool_timeout_seconds,
        pool_recycle_seconds=settings.database_pool_recycle_seconds,
        pool_pre_ping=settings.database_pool_pre_ping,
    )
    try:
        worker = WebhookDeliveryWorker(
            store,
            HttpxWebhookTransport(timeout_seconds=settings.webhook_timeout_seconds),
            settings.webhook_signing_key.get_secret_value().encode("utf-8"),
            max_attempts=settings.webhook_max_attempts,
        )
        if not args.forever:
            print(json.dumps(worker.process_batch(), sort_keys=True))
            return
        stop_event = Event()
        health_path = Path(os.getenv("CORA_WEBHOOK_HEALTH_PATH", "/tmp/cora-webhook-worker.ready"))
        signal.signal(signal.SIGTERM, lambda *_: stop_event.set())
        signal.signal(signal.SIGINT, lambda *_: stop_event.set())
        run_delivery_loop(
            worker,
            poll_interval_seconds=settings.webhook_poll_interval_seconds,
            stop_event=stop_event,
            heartbeat=health_path.touch,
        )
    finally:
        store.engine.dispose()


if __name__ == "__main__":
    main()