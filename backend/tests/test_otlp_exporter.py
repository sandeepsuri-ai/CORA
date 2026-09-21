import asyncio
import json

import httpx
import pytest

from app.plugins import OperationStatus, PluginStatus, TelemetryExporter
from app.telemetry import (
    DisabledTelemetryExporter,
    OtlpTelemetryExporter,
    TelemetryEnvelope,
    TelemetryEvent,
    build_otlp_exporter,
    normalize_telemetry_event,
    otlp_exporter_manifest,
    validate_otlp_endpoint,
)


def _event(name: str = "run.completed", **attributes: object) -> dict[str, object]:
    return {
        "name": name,
        "tenant_id": "tenant-a",
        "project_id": "project-a",
        "status": "completed",
        "provenance": "provider_reported",
        "attributes": attributes,
    }


def test_nested_sensitive_data_is_removed_before_queueing() -> None:
    exporter = OtlpTelemetryExporter(
        "https://collector.example.test/v1/logs",
        enabled=True,
        transport=httpx.MockTransport(lambda request: httpx.Response(200)),
    )
    event = _event(
        prompt="raw prompt",
        prompt_tokens=42,
        nested={
            "context": "private context",
            "answer": "private answer",
            "api_key": "sk-supersecret",
            "reference_ids": ["ref-123"],
            "referenceId": "ref-camel-case",
            "safe": "owner@example.com used password=hunter2",
        },
    )

    result = asyncio.run(exporter.export([event]))

    queued = exporter._queue[0]
    serialized = json.dumps(dict(queued.attributes))
    assert result.status is OperationStatus.COMPLETED
    assert "raw prompt" not in serialized
    assert "private context" not in serialized
    assert "private answer" not in serialized
    assert "sk-supersecret" not in serialized
    assert "ref-123" not in serialized
    assert "ref-camel-case" not in serialized
    assert "owner@example.com" not in serialized
    assert "hunter2" not in serialized
    assert queued.attributes["prompt_tokens"] == 42
    assert "tenant-a" == queued.tenant_id
    assert "project-a" == queued.project_id


def test_normalized_types_require_and_preserve_single_tenant_scope() -> None:
    first = normalize_telemetry_event(_event(value=1))
    second = normalize_telemetry_event(_event(value=2))
    envelope = TelemetryEnvelope.from_events([first, second])

    assert envelope.tenant_id == "tenant-a"
    assert envelope.project_id == "project-a"
    assert envelope.events == (first, second)
    with pytest.raises(ValueError, match="cannot mix"):
        TelemetryEnvelope.from_events(
            [
                first,
                TelemetryEvent("run.completed", "tenant-b", "project-a"),
            ]
        )
    with pytest.raises(ValueError, match="tenant_id"):
        normalize_telemetry_event({"name": "invalid", "project_id": "project-a"})


def test_bounded_queue_drops_newest_and_reports_counters() -> None:
    exporter = OtlpTelemetryExporter(
        "https://collector.example.test/v1/logs",
        enabled=True,
        queue_capacity=2,
        transport=httpx.MockTransport(lambda request: httpx.Response(200)),
    )

    result = asyncio.run(
        exporter.export([_event("first"), _event("second"), _event("third")])
    )

    assert result.exported_count == 2
    assert result.dropped_count == 1
    assert [event.name for event in exporter._queue] == ["first", "second"]
    assert exporter.stats.accepted_count == 2
    assert exporter.stats.dropped_count == 1
    assert exporter.stats.queued_count == 2


def test_flush_separates_tenants_and_never_exports_raw_prompt() -> None:
    payloads: list[dict[str, object]] = []

    def capture(request: httpx.Request) -> httpx.Response:
        payloads.append(json.loads(request.content))
        return httpx.Response(200)

    exporter = OtlpTelemetryExporter(
        "https://collector.example.test/v1/logs",
        enabled=True,
        transport=httpx.MockTransport(capture),
    )
    events = [
        _event(prompt="tenant a raw prompt"),
        {
            **_event(prompt="tenant b raw prompt"),
            "tenant_id": "tenant-b",
            "project_id": "project-b",
        },
    ]
    asyncio.run(exporter.export(events))

    result = asyncio.run(exporter.flush())

    serialized = json.dumps(payloads)
    assert result.exported_count == 2
    assert len(payloads) == 2
    assert "tenant a raw prompt" not in serialized
    assert "tenant b raw prompt" not in serialized
    for payload in payloads:
        resource_logs = payload["resourceLogs"]
        assert isinstance(resource_logs, list) and len(resource_logs) == 1
        scope_logs = resource_logs[0]["scopeLogs"]
        assert len(scope_logs) == 1
        assert len(scope_logs[0]["logRecords"]) == 1


def test_timeout_or_transport_failure_is_bounded_and_does_not_raise() -> None:
    requests: list[httpx.Request] = []

    def fail(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        raise httpx.ReadTimeout("collector timed out", request=request)

    exporter = OtlpTelemetryExporter(
        "https://collector.example.test/v1/logs",
        enabled=True,
        timeout_seconds=0.25,
        transport=httpx.MockTransport(fail),
    )

    queued = asyncio.run(exporter.export([_event()]))
    flushed = asyncio.run(exporter.flush())

    assert queued.status is OperationStatus.COMPLETED
    assert flushed.status is OperationStatus.REJECTED
    assert flushed.exported_count == 0
    assert flushed.dropped_count == 1
    assert exporter.stats.failed_count == 1
    assert exporter.stats.queued_count == 0
    assert requests[0].extensions["timeout"] == {
        "connect": 0.25,
        "read": 0.25,
        "write": 0.25,
        "pool": 0.25,
    }


@pytest.mark.parametrize(
    "endpoint",
    [
        "file:///tmp/collector",
        "http://localhost:4318/v1/logs",
        "http://127.0.0.1:4318/v1/logs",
        "http://169.254.169.254/latest/meta-data",
        "https://user:password@collector.example/v1/logs",
    ],
)
def test_endpoint_validation_rejects_unsafe_destinations(endpoint: str) -> None:
    with pytest.raises(ValueError):
        validate_otlp_endpoint(endpoint)


def test_explicit_allowlist_permits_private_collector_and_rejects_other_hosts() -> None:
    endpoint = "http://127.0.0.1:4318/v1/logs"

    assert validate_otlp_endpoint(endpoint, allowed_hosts={"127.0.0.1"}) == endpoint
    with pytest.raises(ValueError, match="not allowed"):
        validate_otlp_endpoint(
            "https://collector.bad.example/v1/logs",
            allowed_hosts={"collector.good.example"},
        )


def test_successful_flush_uses_otlp_http_json_and_result_metadata() -> None:
    requests: list[httpx.Request] = []

    def capture(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(204)

    exporter = OtlpTelemetryExporter(
        "https://collector.example.test/v1/logs",
        enabled=True,
        batch_size=1,
        transport=httpx.MockTransport(capture),
    )
    asyncio.run(exporter.export([_event(cost_usd=0.001)]))

    result = asyncio.run(exporter.flush())

    payload = json.loads(requests[0].content)
    record = payload["resourceLogs"][0]["scopeLogs"][0]["logRecords"][0]
    attributes = {
        item["key"]: item["value"] for item in record["attributes"]
    }
    assert result.status is OperationStatus.COMPLETED
    assert result.exported_count == 1
    assert requests[0].headers["content-type"] == "application/json"
    assert record["body"] == {"stringValue": "run.completed"}
    assert attributes["cora.event.status"] == {"stringValue": "completed"}
    assert attributes["cora.metric.provenance"] == {
        "stringValue": "provider_reported"
    }
    assert exporter.stats.exported_count == 1


def test_exporter_is_disabled_by_default_and_manifest_declares_egress() -> None:
    default_exporter = build_otlp_exporter()
    direct_exporter = OtlpTelemetryExporter()

    assert isinstance(default_exporter, DisabledTelemetryExporter)
    assert isinstance(default_exporter, TelemetryExporter)
    assert direct_exporter.enabled is False
    result = asyncio.run(direct_exporter.export([_event()]))
    assert result.status is OperationStatus.NOT_APPLICABLE
    assert result.exported_count == 0
    assert result.dropped_count == 1

    disabled_manifest = otlp_exporter_manifest()
    enabled_manifest = otlp_exporter_manifest(
        enabled=True, endpoint="https://collector.example.test/v1/logs"
    )
    assert disabled_manifest.status is PluginStatus.DISABLED
    assert disabled_manifest.enabled is False
    assert enabled_manifest.status is PluginStatus.READY
    assert enabled_manifest.data_egress is True