from __future__ import annotations

import ipaddress
import threading
from collections import defaultdict, deque
from collections.abc import Collection, Mapping, Sequence
from typing import Any
from urllib.parse import urlsplit

import httpx

from ..plugins import (
    OperationStatus,
    PluginImplementation,
    PluginKind,
    PluginManifest,
    PluginStatus,
    TelemetryExportResult,
)
from .base import (
    DisabledTelemetryExporter,
    JsonValue,
    TelemetryEnvelope,
    TelemetryEvent,
    TelemetryEventInput,
    TelemetryQueueStats,
    normalize_telemetry_event,
)


OTLP_HTTP_JSON_CONTENT_TYPE = "application/json"
_PLUGIN_ID = "otlp-http-telemetry-exporter"
_PLUGIN_VERSION = "1.0.0"
_CAPABILITIES = (
    "bounded-drop-newest-queue",
    "otlp-http-json",
    "recursive-redaction",
    "tenant-scoped-batches",
)
_BLOCKED_HOSTS = {
    "localhost",
    "metadata.google.internal",
    "metadata.azure.internal",
}


def validate_otlp_endpoint(
    endpoint: str, *, allowed_hosts: Collection[str] | None = None
) -> str:
    value = endpoint.strip()
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as error:
        raise ValueError("OTLP endpoint is invalid") from error
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("OTLP endpoint must use http or https")
    if not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("OTLP endpoint must have a host and no embedded credentials")
    if parsed.fragment:
        raise ValueError("OTLP endpoint must not contain a fragment")
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("OTLP endpoint port is invalid")

    host = parsed.hostname.casefold().rstrip(".")
    allowlist = (
        {item.casefold().rstrip(".") for item in allowed_hosts}
        if allowed_hosts is not None
        else None
    )
    if allowlist is not None and host not in allowlist:
        raise ValueError("OTLP endpoint host is not allowed")
    if allowlist is None:
        if host in _BLOCKED_HOSTS or host.endswith((".localhost", ".local", ".internal")):
            raise ValueError("OTLP endpoint host is not publicly routable")
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            raise ValueError("OTLP endpoint IP address is not publicly routable")
    return value


def _otlp_any_value(value: JsonValue) -> dict[str, Any]:
    if value is None:
        return {"stringValue": "null"}
    if isinstance(value, bool):
        return {"boolValue": value}
    if isinstance(value, int):
        return {"intValue": str(value)}
    if isinstance(value, float):
        return {"doubleValue": value}
    if isinstance(value, str):
        return {"stringValue": value}
    if isinstance(value, list):
        return {"arrayValue": {"values": [_otlp_any_value(item) for item in value]}}
    return {
        "kvlistValue": {
            "values": [
                {"key": key, "value": _otlp_any_value(item)}
                for key, item in sorted(value.items())
            ]
        }
    }


def _otlp_attributes(values: Mapping[str, JsonValue]) -> list[dict[str, Any]]:
    return [
        {"key": key, "value": _otlp_any_value(value)}
        for key, value in sorted(values.items())
    ]


def envelope_to_otlp_json(envelope: TelemetryEnvelope) -> dict[str, Any]:
    records = []
    for event in envelope.events:
        attributes: dict[str, JsonValue] = dict(event.attributes)
        attributes.update(
            {
                "cora.event.name": event.name,
                "cora.event.status": event.status,
                "cora.metric.provenance": event.provenance,
            }
        )
        records.append(
            {
                "timeUnixNano": str(event.timestamp_unix_nano),
                "severityText": "ERROR" if event.status == "failed" else "INFO",
                "body": {"stringValue": event.name},
                "attributes": _otlp_attributes(attributes),
            }
        )
    return {
        "resourceLogs": [
            {
                "resource": {
                    "attributes": _otlp_attributes(
                        {
                            "service.name": "cora",
                            "cora.telemetry.schema_version": envelope.schema_version,
                            "cora.tenant.id": envelope.tenant_id,
                            "cora.project.id": envelope.project_id,
                        }
                    )
                },
                "scopeLogs": [
                    {
                        "scope": {"name": "cora.telemetry", "version": _PLUGIN_VERSION},
                        "logRecords": records,
                    }
                ],
            }
        ]
    }


class OtlpTelemetryExporter:
    """Bounded OTLP/HTTP JSON exporter using deterministic drop-newest overflow."""

    plugin_kind = PluginKind.TELEMETRY_EXPORTER
    plugin_id = _PLUGIN_ID
    plugin_version = _PLUGIN_VERSION
    capabilities = _CAPABILITIES

    def __init__(
        self,
        endpoint: str | None = None,
        *,
        enabled: bool = False,
        queue_capacity: int = 256,
        batch_size: int = 64,
        timeout_seconds: float = 2.0,
        allowed_hosts: Collection[str] | None = None,
        headers: Mapping[str, str] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if queue_capacity < 1:
            raise ValueError("queue_capacity must be at least 1")
        if batch_size < 1:
            raise ValueError("batch_size must be at least 1")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")

        self.enabled = bool(enabled and endpoint)
        self.disabled_reason = None
        if enabled and not endpoint:
            self.disabled_reason = "OTLP endpoint is not configured."
        elif not enabled:
            self.disabled_reason = "OTLP telemetry export is disabled."
        self.endpoint = (
            validate_otlp_endpoint(endpoint, allowed_hosts=allowed_hosts)
            if self.enabled and endpoint is not None
            else None
        )
        self.queue_capacity = queue_capacity
        self.batch_size = batch_size
        self.timeout_seconds = timeout_seconds
        self._headers = dict(headers or {})
        self._transport = transport
        self._queue: deque[TelemetryEvent] = deque()
        self._lock = threading.Lock()
        self._accepted_count = 0
        self._exported_count = 0
        self._dropped_count = 0
        self._failed_count = 0

    @property
    def stats(self) -> TelemetryQueueStats:
        with self._lock:
            return TelemetryQueueStats(
                accepted_count=self._accepted_count,
                exported_count=self._exported_count,
                dropped_count=self._dropped_count,
                failed_count=self._failed_count,
                queued_count=len(self._queue),
            )

    @property
    def manifest(self) -> PluginManifest:
        return otlp_exporter_manifest(enabled=self.enabled, endpoint=self.endpoint)

    async def export(
        self, events: Sequence[TelemetryEventInput]
    ) -> TelemetryExportResult:
        if not self.enabled:
            return TelemetryExportResult(
                status=OperationStatus.NOT_APPLICABLE,
                exported_count=0,
                dropped_count=len(events),
                reason=self.disabled_reason,
            )

        accepted = 0
        dropped = 0
        for event in events:
            try:
                normalized = normalize_telemetry_event(event)
            except Exception:
                dropped += 1
                continue
            with self._lock:
                if len(self._queue) >= self.queue_capacity:
                    dropped += 1
                    continue
                self._queue.append(normalized)
                accepted += 1
        with self._lock:
            self._accepted_count += accepted
            self._dropped_count += dropped

        status = OperationStatus.COMPLETED if accepted else OperationStatus.REJECTED
        reason = None
        if dropped:
            reason = "Some events were dropped by validation or the drop-newest queue policy."
        return TelemetryExportResult(
            status=status,
            exported_count=accepted,
            dropped_count=dropped,
            reason=reason,
        )

    async def flush(self) -> TelemetryExportResult:
        if not self.enabled or self.endpoint is None:
            return TelemetryExportResult(
                status=OperationStatus.NOT_APPLICABLE,
                exported_count=0,
                dropped_count=0,
                reason=self.disabled_reason,
            )
        with self._lock:
            pending = tuple(self._queue)
            self._queue.clear()
        if not pending:
            return TelemetryExportResult(
                status=OperationStatus.NOT_APPLICABLE,
                exported_count=0,
                dropped_count=0,
                reason="Telemetry queue is empty.",
            )

        groups: dict[tuple[str, str], list[TelemetryEvent]] = defaultdict(list)
        for event in pending:
            groups[(event.tenant_id, event.project_id)].append(event)

        exported = 0
        failed = 0
        try:
            timeout = httpx.Timeout(self.timeout_seconds)
            headers = {**self._headers, "content-type": OTLP_HTTP_JSON_CONTENT_TYPE}
            async with httpx.AsyncClient(
                timeout=timeout,
                transport=self._transport,
                follow_redirects=False,
                trust_env=False,
            ) as client:
                for scope in groups.values():
                    for offset in range(0, len(scope), self.batch_size):
                        batch = scope[offset : offset + self.batch_size]
                        try:
                            response = await client.post(
                                self.endpoint,
                                headers=headers,
                                json=envelope_to_otlp_json(
                                    TelemetryEnvelope.from_events(batch)
                                ),
                            )
                            response.raise_for_status()
                            exported += len(batch)
                        except Exception:
                            failed += len(batch)
        except Exception:
            failed += len(pending) - exported - failed

        with self._lock:
            self._exported_count += exported
            self._failed_count += failed
            self._dropped_count += failed
        return TelemetryExportResult(
            status=(
                OperationStatus.COMPLETED
                if failed == 0
                else OperationStatus.REJECTED
            ),
            exported_count=exported,
            dropped_count=failed,
            reason=None if failed == 0 else "One or more OTLP batches failed to export.",
        )


OTLPExporter = OtlpTelemetryExporter


def otlp_exporter_manifest(
    *,
    enabled: bool = False,
    endpoint: str | None = None,
    allowed_hosts: Collection[str] | None = None,
) -> PluginManifest:
    active = bool(enabled and endpoint)
    if active and endpoint is not None:
        validate_otlp_endpoint(endpoint, allowed_hosts=allowed_hosts)
    return PluginManifest(
        plugin_id=_PLUGIN_ID,
        kind=PluginKind.TELEMETRY_EXPORTER,
        version=_PLUGIN_VERSION,
        implementation=PluginImplementation.ADAPTER,
        enabled=active,
        available=True,
        capabilities=_CAPABILITIES,
        data_egress=True,
        status=PluginStatus.READY if active else PluginStatus.DISABLED,
        reason=None if active else "OTLP telemetry export is disabled by default.",
    )


def build_otlp_exporter(
    *, enabled: bool = False, endpoint: str | None = None, **kwargs: Any
) -> OtlpTelemetryExporter | DisabledTelemetryExporter:
    if not enabled or endpoint is None:
        return DisabledTelemetryExporter()
    return OtlpTelemetryExporter(endpoint, enabled=True, **kwargs)