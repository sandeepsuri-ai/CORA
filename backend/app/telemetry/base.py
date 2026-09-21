from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping, Sequence, TypeAlias

from ..plugins import OperationStatus, PluginKind, TelemetryExportResult
from ..privacy import redact_text


JsonValue: TypeAlias = None | bool | int | float | str | list["JsonValue"] | dict[str, "JsonValue"]

_SECRET_KEY_PARTS = {
    "authorization",
    "credential",
    "password",
    "secret",
}
_CONTENT_KEY_PARTS = {"answer", "context", "prompt"}
_SAFE_AGGREGATE_SUFFIXES = ("_bytes", "_count", "_length", "_tokens")
_SENSITIVE_KEYS = {
    "api_key",
    "apikey",
    "access_token",
    "refresh_token",
    "reference",
    "reference_id",
    "reference_ids",
    "references",
    "compression_id",
}
_SECRET_PATTERNS = (
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"),
    re.compile(
        r"(?i)\b(api[_-]?key|access[_-]?token|password|secret)\s*[:=]\s*[^\s,;]+"
    ),
)


def _is_sensitive_key(key: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]+", "_", key.casefold()).strip("_")
    compact = normalized.replace("_", "")
    if normalized in _SENSITIVE_KEYS or compact in {
        "apikey",
        "accesstoken",
        "refreshtoken",
        "reference",
        "referenceid",
        "referenceids",
        "references",
        "compressionid",
    }:
        return True
    parts = set(normalized.split("_"))
    if parts & _SECRET_KEY_PARTS or "referenceid" in compact:
        return True
    return bool(parts & _CONTENT_KEY_PARTS) and not normalized.endswith(
        _SAFE_AGGREGATE_SUFFIXES
    )


def _redact_string(value: str) -> str:
    redacted = redact_text(value)
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub("[redacted-secret]", redacted)
    return redacted


def redact_telemetry_value(value: Any) -> JsonValue:
    """Return a JSON-safe copy with sensitive fields removed recursively."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return _redact_string(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Enum):
        return redact_telemetry_value(value.value)
    if hasattr(value, "model_dump"):
        return redact_telemetry_value(value.model_dump(mode="json"))
    if isinstance(value, Mapping):
        return {
            str(key): redact_telemetry_value(item)
            for key, item in value.items()
            if not _is_sensitive_key(str(key))
        }
    if isinstance(value, (list, tuple, set, frozenset)):
        return [redact_telemetry_value(item) for item in value]
    return _redact_string(str(value))


@dataclass(frozen=True)
class TelemetryEvent:
    name: str
    tenant_id: str
    project_id: str
    attributes: Mapping[str, JsonValue] = field(default_factory=dict)
    status: str = "completed"
    provenance: str = "measured"
    timestamp_unix_nano: int = field(default_factory=time.time_ns)

    def __post_init__(self) -> None:
        for field_name in ("name", "tenant_id", "project_id", "status", "provenance"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a nonempty string")
        if self.timestamp_unix_nano < 0:
            raise ValueError("timestamp_unix_nano must not be negative")
        object.__setattr__(self, "attributes", MappingProxyType(dict(self.attributes)))

    def redacted(self) -> "TelemetryEvent":
        attributes = redact_telemetry_value(self.attributes)
        if not isinstance(attributes, dict):
            attributes = {}
        return TelemetryEvent(
            name=self.name,
            tenant_id=self.tenant_id,
            project_id=self.project_id,
            attributes=attributes,
            status=self.status,
            provenance=self.provenance,
            timestamp_unix_nano=self.timestamp_unix_nano,
        )


TelemetryEventInput: TypeAlias = TelemetryEvent | Mapping[str, Any]


def normalize_telemetry_event(event: TelemetryEventInput) -> TelemetryEvent:
    if isinstance(event, TelemetryEvent):
        return event.redacted()
    if not isinstance(event, Mapping):
        raise TypeError("telemetry events must be TelemetryEvent instances or mappings")

    name = event.get("name", event.get("event_name", event.get("event", "cora.event")))
    timestamp = event.get("timestamp_unix_nano", time.time_ns())
    if isinstance(timestamp, datetime):
        timestamp = int(timestamp.timestamp() * 1_000_000_000)
    attributes = event.get("attributes")
    if attributes is None:
        reserved = {
            "name",
            "event_name",
            "event",
            "tenant_id",
            "project_id",
            "status",
            "provenance",
            "timestamp_unix_nano",
        }
        attributes = {key: value for key, value in event.items() if key not in reserved}
    if not isinstance(attributes, Mapping):
        raise TypeError("telemetry event attributes must be a mapping")

    normalized_attributes = redact_telemetry_value(attributes)
    if not isinstance(normalized_attributes, dict):
        normalized_attributes = {}
    return TelemetryEvent(
        name=str(name),
        tenant_id=str(event.get("tenant_id", "")),
        project_id=str(event.get("project_id", "")),
        attributes=normalized_attributes,
        status=str(event.get("status", "completed")),
        provenance=str(event.get("provenance", "measured")),
        timestamp_unix_nano=int(timestamp),
    )


@dataclass(frozen=True)
class TelemetryEnvelope:
    tenant_id: str
    project_id: str
    events: tuple[TelemetryEvent, ...]
    schema_version: str = "1.0"

    def __post_init__(self) -> None:
        object.__setattr__(self, "events", tuple(self.events))
        if not self.events:
            raise ValueError("telemetry envelopes require at least one event")
        if any(
            (event.tenant_id, event.project_id) != (self.tenant_id, self.project_id)
            for event in self.events
        ):
            raise ValueError("telemetry envelopes cannot mix tenant or project scopes")

    @classmethod
    def from_events(cls, events: Sequence[TelemetryEvent]) -> "TelemetryEnvelope":
        if not events:
            raise ValueError("telemetry envelopes require at least one event")
        scope = (events[0].tenant_id, events[0].project_id)
        if any((event.tenant_id, event.project_id) != scope for event in events):
            raise ValueError("telemetry envelopes cannot mix tenant or project scopes")
        return cls(tenant_id=scope[0], project_id=scope[1], events=tuple(events))


@dataclass(frozen=True)
class TelemetryQueueStats:
    accepted_count: int = 0
    exported_count: int = 0
    dropped_count: int = 0
    failed_count: int = 0
    queued_count: int = 0


class DisabledTelemetryExporter:
    plugin_kind = PluginKind.TELEMETRY_EXPORTER
    plugin_id = "disabled-otlp-telemetry-exporter"
    plugin_version = "1.0.0"
    capabilities: tuple[str, ...] = ()
    enabled = False

    @property
    def stats(self) -> TelemetryQueueStats:
        return TelemetryQueueStats()

    async def export(
        self, events: Sequence[TelemetryEventInput]
    ) -> TelemetryExportResult:
        return TelemetryExportResult(
            status=OperationStatus.NOT_APPLICABLE,
            exported_count=0,
            dropped_count=len(events),
            reason="OTLP telemetry export is disabled.",
        )

    async def flush(self) -> TelemetryExportResult:
        return TelemetryExportResult(
            status=OperationStatus.NOT_APPLICABLE,
            exported_count=0,
            dropped_count=0,
            reason="OTLP telemetry export is disabled.",
        )