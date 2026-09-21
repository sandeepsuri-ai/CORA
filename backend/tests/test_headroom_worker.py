import ast
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from app.adapters.headroom_worker import (
    CONTRACT_VERSION,
    HeadroomBenchmarkWorker,
    HeadroomWorkerConfig,
    headroom_manifest,
    sanitize_environment,
)
from scripts.run_headroom_benchmark import build_report


HEADROOM_PATH = "C:\\isolated\\headroom.exe"


def request(**overrides: Any) -> dict[str, Any]:
    value = {
        "purpose": "benchmark",
        "operation": "compress",
        "fixture_id": "ctx-eval-json-1",
        "prompt": "Summarize records.",
        "context": "[]",
    }
    value.update(overrides)
    return value


def worker_with(
    runner: Any,
    **config: Any,
) -> HeadroomBenchmarkWorker:
    return HeadroomBenchmarkWorker(
        HeadroomWorkerConfig(enabled=True, **config),
        runner=runner,
        resolver=lambda _: HEADROOM_PATH,
    )


def valid_process(**overrides: Any) -> subprocess.CompletedProcess[bytes]:
    payload = {
        "optimized_context": "[]",
        "version": "0.37.0",
        "provenance": "locally_measured",
    }
    payload.update(overrides)
    return subprocess.CompletedProcess(
        [HEADROOM_PATH], 0, stdout=json.dumps(payload).encode(), stderr=b""
    )


def test_disabled_and_missing_executable_are_structured() -> None:
    disabled = HeadroomBenchmarkWorker().status()
    missing = HeadroomBenchmarkWorker(
        HeadroomWorkerConfig(enabled=True), resolver=lambda _: None
    ).status()

    assert disabled.status == "disabled"
    assert disabled.ready is False
    assert missing.status == "not_installed"
    assert missing.ready is False
    assert missing.manifest["production_registration"] is False


def test_runner_uses_no_shell_bounded_json_and_sanitized_environment() -> None:
    observed: dict[str, Any] = {}

    def runner(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        observed.update({"command": command, **kwargs})
        return valid_process()

    result = worker_with(runner).run_benchmark(request())
    payload = json.loads(observed["input"])

    assert result.status == "completed"
    assert observed["shell"] is False
    assert observed["timeout"] == 30.0
    assert observed["command"] == [HEADROOM_PATH]
    assert payload["contract"] == CONTRACT_VERSION
    assert payload["purpose"] == "benchmark"
    assert payload["network_allowed"] is False
    assert observed["env"]["HEADROOM_BEACON"] == "off"
    assert observed["env"]["DO_NOT_TRACK"] == "1"
    assert observed["env"]["HEADROOM_OFFLINE"] == "1"
    assert observed["env"]["HEADROOM_ALLOW_NETWORK"] == "0"


def test_environment_drops_provider_secrets_and_network_is_opt_in() -> None:
    source = {
        "PATH": "safe-path",
        "OPENAI_API_KEY": "secret",
        "AZURE_OPENAI_API_KEY": "secret",
        "AWS_SECRET_ACCESS_KEY": "secret",
        "HTTP_PROXY": "http://credential@proxy",
    }

    offline = sanitize_environment(source)
    online = sanitize_environment(source, allow_network=True)

    assert offline["PATH"] == "safe-path"
    assert offline["NO_PROXY"] == "*"
    assert offline["HF_HUB_OFFLINE"] == "1"
    assert online["HEADROOM_ALLOW_NETWORK"] == "1"
    assert online["HEADROOM_OFFLINE"] == "0"
    assert "NO_PROXY" not in online
    assert not ({"OPENAI_API_KEY", "AZURE_OPENAI_API_KEY", "AWS_SECRET_ACCESS_KEY", "HTTP_PROXY"} & offline.keys())


def test_timeout_is_structured() -> None:
    def runner(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    result = worker_with(runner, timeout_seconds=0.25).run_benchmark(request())

    assert result.status == "timeout"
    assert result.reason == "Headroom process exceeded 0.25 seconds."
    assert result.worker_metrics["provenance"] == "locally_measured"


@pytest.mark.parametrize(
    ("completed", "expected_status"),
    [
        (subprocess.CompletedProcess([HEADROOM_PATH], 0, stdout=b"not-json", stderr=b""), "malformed_output"),
        (subprocess.CompletedProcess([HEADROOM_PATH], 0, stdout=b"{}", stderr=b""), "malformed_output"),
        (subprocess.CompletedProcess([HEADROOM_PATH], 2, stdout=b"", stderr=b"secret"), "process_error"),
    ],
)
def test_malformed_and_failed_process_output_is_structured(
    completed: subprocess.CompletedProcess[bytes], expected_status: str
) -> None:
    result = worker_with(lambda *args, **kwargs: completed).run_benchmark(request())

    assert result.status == expected_status
    assert "secret" not in (result.reason or "")


def test_oversized_input_and_output_never_become_results() -> None:
    calls = 0

    def runner(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        nonlocal calls
        calls += 1
        return subprocess.CompletedProcess(
            [HEADROOM_PATH], 0, stdout=b"x" * 65, stderr=b""
        )

    oversized_input = worker_with(runner, max_input_bytes=64).run_benchmark(
        request(context="x" * 100)
    )
    oversized_output = worker_with(runner, max_output_bytes=64).run_benchmark(request())

    assert oversized_input.status == "oversized_input"
    assert oversized_output.status == "oversized_output"
    assert calls == 1


def test_result_has_component_version_executable_provenance_and_sbom() -> None:
    result = worker_with(lambda *args, **kwargs: valid_process()).run_benchmark(request())

    assert result.attribution == {
        "component": "headroom",
        "version": "0.37.0",
        "executable": HEADROOM_PATH,
        "provenance": "locally_measured",
    }
    assert result.worker_metrics["provenance"] == "locally_measured"
    assert result.manifest["license"]["spdx"] == "Apache-2.0"
    assert result.manifest["license"]["notice_required"] is True
    assert result.manifest["sbom"]["version"] == "0.37.0"
    assert result.manifest["sbom"]["version_captured"] is True


def test_benchmark_only_and_mcp_guards_run_before_process() -> None:
    def unexpected_runner(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        raise AssertionError("guarded requests must not start a process")

    worker = worker_with(unexpected_runner)
    production = worker.run_benchmark(request(purpose="production"))
    generation = worker.run_benchmark(request(operation="generate"))
    mcp = worker_with(unexpected_runner, command_args=("mcp",)).run_benchmark(request())

    assert production.status == "rejected"
    assert generation.status == "rejected"
    assert mcp.status == "rejected"


def test_worker_source_has_no_headroom_or_mcp_import() -> None:
    import app.adapters.headroom_worker as module

    source = Path(module.__file__).read_text(encoding="utf-8")
    imported_roots = {
        alias.name.split(".")[0]
        for node in ast.walk(ast.parse(source))
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for alias in node.names
    }

    assert "headroom" not in imported_roots
    assert "mcp" not in imported_roots


def test_manifest_surfaces_notice_and_external_only_posture() -> None:
    manifest = headroom_manifest(
        executable=HEADROOM_PATH,
        package_version="0.37.0",
        enabled=True,
        available=True,
    )

    assert manifest["process_isolated"] is True
    assert manifest["mcp_isolated"] is True
    assert manifest["production_registration"] is False
    assert manifest["network_default"] == "best_effort_offline"
    assert manifest["network_enforcement"] == "external_process_not_os_sandboxed"
    assert manifest["license"]["source_copied"] is False
    assert "NOTICE" in manifest["license"]["notice"]


def test_script_reads_frozen_a6_dataset_without_running_when_disabled() -> None:
    report = build_report(HeadroomBenchmarkWorker())

    assert report["dataset_id"] == "cora-superset-v1"
    assert report["dataset_version"] == "1.1.0"
    assert report["dataset_split"] == "evaluation"
    assert report["fixture_count"] == 18
    assert report["execution_status"]["status"] == "disabled"
    assert report["items"] == []
    assert report["labels"]["evidence_written_by_default"] is False
    assert report["labels"]["host_model_usage_included"] is False
    assert "not an OS sandbox" in report["labels"]["network_isolation"]