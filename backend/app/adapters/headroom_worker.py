from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal


CONTRACT_VERSION = "cora.headroom.benchmark.v1"
RESULT_PROVENANCE = frozenset({"third_party_simulated", "locally_measured"})
_FORBIDDEN_OPERATIONS = frozenset({"mcp", "proxy", "serve", "server"})
_PASSTHROUGH_ENVIRONMENT = frozenset({
    "COMSPEC",
    "HOME",
    "LOCALAPPDATA",
    "PATH",
    "PATHEXT",
    "SYSTEMDRIVE",
    "SYSTEMROOT",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "WINDIR",
})

ProcessRunner = Callable[..., subprocess.CompletedProcess[bytes]]
ExecutableResolver = Callable[[str], str | None]


@dataclass(frozen=True)
class HeadroomWorkerConfig:
    enabled: bool = False
    executable: str = "headroom"
    command_args: tuple[str, ...] = ()
    timeout_seconds: float = 30.0
    max_input_bytes: int = 1_048_576
    max_output_bytes: int = 4_194_304
    allow_network: bool = False
    expected_version: str | None = None

    def __post_init__(self) -> None:
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if self.max_input_bytes <= 0 or self.max_output_bytes <= 0:
            raise ValueError("input and output byte limits must be positive")
        if any(not argument for argument in self.command_args):
            raise ValueError("command_args cannot contain empty values")


@dataclass(frozen=True)
class HeadroomWorkerStatus:
    status: Literal["disabled", "not_installed", "ready", "rejected"]
    ready: bool
    enabled: bool
    executable: str | None
    reason: str | None
    manifest: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class HeadroomBenchmarkResult:
    status: Literal[
        "completed",
        "disabled",
        "not_installed",
        "rejected",
        "timeout",
        "process_error",
        "malformed_output",
        "oversized_input",
        "oversized_output",
    ]
    fixture_id: str | None
    reason: str | None = None
    output: dict[str, Any] | None = None
    attribution: dict[str, Any] | None = None
    worker_metrics: dict[str, Any] = field(default_factory=dict)
    manifest: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def sanitize_environment(
    source: Mapping[str, str] | None = None,
    *,
    allow_network: bool = False,
) -> dict[str, str]:
    source = os.environ if source is None else source
    environment = {
        key: value
        for key, value in source.items()
        if key.upper() in _PASSTHROUGH_ENVIRONMENT
    }
    environment.update({
        "HEADROOM_BEACON": "off",
        "DO_NOT_TRACK": "1",
        "HEADROOM_OFFLINE": "0" if allow_network else "1",
        "HEADROOM_ALLOW_NETWORK": "1" if allow_network else "0",
        "HF_HUB_OFFLINE": "0" if allow_network else "1",
        "TRANSFORMERS_OFFLINE": "0" if allow_network else "1",
    })
    if not allow_network:
        environment["NO_PROXY"] = "*"
    return environment


def headroom_manifest(
    *,
    executable: str | None,
    package_version: str | None = None,
    enabled: bool,
    available: bool,
) -> dict[str, Any]:
    return {
        "component": "headroom",
        "purpose": "benchmark_only",
        "enabled": enabled,
        "available": available,
        "executable": executable,
        "process_isolated": True,
        "mcp_isolated": True,
        "production_registration": False,
        "data_egress": "explicit_opt_in" if enabled else "disabled",
        "network_default": "best_effort_offline",
        "network_enforcement": "external_process_not_os_sandboxed",
        "telemetry": {
            "enabled": False,
            "controls": {"HEADROOM_BEACON": "off", "DO_NOT_TRACK": "1"},
        },
        "license": {
            "spdx": "Apache-2.0",
            "notice_required": True,
            "notice": (
                "Headroom is an external Apache-2.0 component. Preserve its "
                "LICENSE and applicable NOTICE attribution when distributed."
            ),
            "source_copied": False,
        },
        "sbom": {
            "package": "headroom-ai",
            "version": package_version,
            "version_captured": package_version is not None,
            "executable": executable,
        },
    }


class HeadroomBenchmarkWorker:
    def __init__(
        self,
        config: HeadroomWorkerConfig | None = None,
        *,
        runner: ProcessRunner = subprocess.run,
        resolver: ExecutableResolver = shutil.which,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.config = config or HeadroomWorkerConfig()
        self._runner = runner
        self._resolver = resolver
        self._clock = clock

    def status(self) -> HeadroomWorkerStatus:
        if not self.config.enabled:
            manifest = headroom_manifest(
                executable=None, enabled=False, available=False
            )
            return HeadroomWorkerStatus(
                status="disabled",
                ready=False,
                enabled=False,
                executable=None,
                reason="Headroom benchmark worker is disabled by default.",
                manifest=manifest,
            )
        executable = self._resolver(self.config.executable)
        if executable is None:
            manifest = headroom_manifest(
                executable=self.config.executable, enabled=True, available=False
            )
            return HeadroomWorkerStatus(
                status="not_installed",
                ready=False,
                enabled=True,
                executable=self.config.executable,
                reason="External Headroom executable was not found.",
                manifest=manifest,
            )
        if not _is_headroom_executable(executable):
            manifest = headroom_manifest(
                executable=executable, enabled=True, available=False
            )
            return HeadroomWorkerStatus(
                status="rejected",
                ready=False,
                enabled=True,
                executable=executable,
                reason="Configured executable is not a Headroom executable.",
                manifest=manifest,
            )
        manifest = headroom_manifest(
            executable=executable,
            package_version=self.config.expected_version,
            enabled=True,
            available=True,
        )
        return HeadroomWorkerStatus(
            status="ready",
            ready=True,
            enabled=True,
            executable=executable,
            reason=None,
            manifest=manifest,
        )

    def run_benchmark(self, request: Mapping[str, Any]) -> HeadroomBenchmarkResult:
        fixture_id = _fixture_id(request)
        guard_reason = _benchmark_guard_reason(request, self.config.command_args)
        if guard_reason is not None:
            return self._result("rejected", fixture_id, reason=guard_reason)

        readiness = self.status()
        if not readiness.ready:
            return HeadroomBenchmarkResult(
                status=readiness.status,
                fixture_id=fixture_id,
                reason=readiness.reason,
                manifest=readiness.manifest,
            )

        payload = {
            "contract": CONTRACT_VERSION,
            "purpose": "benchmark",
            "network_allowed": self.config.allow_network,
            "request": dict(request),
        }
        input_bytes = json.dumps(
            payload, ensure_ascii=True, separators=(",", ":")
        ).encode("utf-8")
        if len(input_bytes) > self.config.max_input_bytes:
            return self._result(
                "oversized_input",
                fixture_id,
                reason=(
                    f"Serialized request exceeds {self.config.max_input_bytes} bytes."
                ),
                executable=readiness.executable,
            )

        command = [readiness.executable or self.config.executable, *self.config.command_args]
        started = self._clock()
        try:
            completed = self._runner(
                command,
                input=input_bytes,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                check=False,
                timeout=self.config.timeout_seconds,
                env=sanitize_environment(allow_network=self.config.allow_network),
            )
        except subprocess.TimeoutExpired:
            duration_ms = round((self._clock() - started) * 1000, 3)
            return self._result(
                "timeout",
                fixture_id,
                reason=f"Headroom process exceeded {self.config.timeout_seconds} seconds.",
                executable=readiness.executable,
                duration_ms=duration_ms,
            )
        except OSError as error:
            duration_ms = round((self._clock() - started) * 1000, 3)
            return self._result(
                "process_error",
                fixture_id,
                reason=f"Headroom process could not start: {type(error).__name__}.",
                executable=readiness.executable,
                duration_ms=duration_ms,
            )

        duration_ms = round((self._clock() - started) * 1000, 3)
        stdout = _as_bytes(completed.stdout)
        if len(stdout) > self.config.max_output_bytes:
            return self._result(
                "oversized_output",
                fixture_id,
                reason=f"Headroom output exceeds {self.config.max_output_bytes} bytes.",
                executable=readiness.executable,
                duration_ms=duration_ms,
                output_bytes=len(stdout),
            )
        if completed.returncode != 0:
            return self._result(
                "process_error",
                fixture_id,
                reason=f"Headroom process exited with code {completed.returncode}.",
                executable=readiness.executable,
                duration_ms=duration_ms,
                output_bytes=len(stdout),
            )
        try:
            output = json.loads(stdout.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._result(
                "malformed_output",
                fixture_id,
                reason="Headroom output is not one UTF-8 JSON object.",
                executable=readiness.executable,
                duration_ms=duration_ms,
                output_bytes=len(stdout),
            )
        if not isinstance(output, dict) or not isinstance(
            output.get("optimized_context"), str
        ):
            return self._result(
                "malformed_output",
                fixture_id,
                reason="Headroom output must contain string field optimized_context.",
                executable=readiness.executable,
                duration_ms=duration_ms,
                output_bytes=len(stdout),
            )
        provenance = output.get("provenance", "third_party_simulated")
        if provenance not in RESULT_PROVENANCE:
            return self._result(
                "malformed_output",
                fixture_id,
                reason="Headroom output has unsupported provenance.",
                executable=readiness.executable,
                duration_ms=duration_ms,
                output_bytes=len(stdout),
            )
        version = output.get("version") or self.config.expected_version
        if version is not None and not isinstance(version, str):
            return self._result(
                "malformed_output",
                fixture_id,
                reason="Headroom output version must be a string.",
                executable=readiness.executable,
                duration_ms=duration_ms,
                output_bytes=len(stdout),
            )
        attribution = {
            "component": "headroom",
            "version": version,
            "executable": readiness.executable,
            "provenance": provenance,
        }
        manifest = headroom_manifest(
            executable=readiness.executable,
            package_version=version,
            enabled=True,
            available=True,
        )
        return HeadroomBenchmarkResult(
            status="completed",
            fixture_id=fixture_id,
            output=output,
            attribution=attribution,
            worker_metrics={
                "duration_ms": duration_ms,
                "input_bytes": len(input_bytes),
                "output_bytes": len(stdout),
                "provenance": "locally_measured",
            },
            manifest=manifest,
        )

    def _result(
        self,
        status: Any,
        fixture_id: str | None,
        *,
        reason: str,
        executable: str | None = None,
        duration_ms: float | None = None,
        output_bytes: int | None = None,
    ) -> HeadroomBenchmarkResult:
        metrics: dict[str, Any] = {"provenance": "locally_measured"}
        if duration_ms is not None:
            metrics["duration_ms"] = duration_ms
        if output_bytes is not None:
            metrics["output_bytes"] = output_bytes
        return HeadroomBenchmarkResult(
            status=status,
            fixture_id=fixture_id,
            reason=reason,
            worker_metrics=metrics,
            manifest=headroom_manifest(
                executable=executable,
                package_version=self.config.expected_version,
                enabled=self.config.enabled,
                available=executable is not None,
            ),
        )


def _fixture_id(request: Mapping[str, Any]) -> str | None:
    value = request.get("fixture_id")
    return value if isinstance(value, str) else None


def _benchmark_guard_reason(
    request: Mapping[str, Any], command_args: Sequence[str]
) -> str | None:
    if request.get("purpose") != "benchmark":
        return "Headroom worker accepts benchmark purpose only."
    operation = request.get("operation", "compress")
    if operation != "compress":
        return "Headroom worker accepts compression benchmark operations only."
    lowered_args = {argument.lower().lstrip("-") for argument in command_args}
    if lowered_args & _FORBIDDEN_OPERATIONS:
        return "Headroom MCP, proxy, and server commands are forbidden."
    return None


def _is_headroom_executable(executable: str) -> bool:
    executable_name = executable.replace("\\", "/").rsplit("/", 1)[-1]
    return Path(executable_name).stem.lower().startswith("headroom")


def _as_bytes(value: bytes | str | None) -> bytes:
    if value is None:
        return b""
    return value.encode("utf-8") if isinstance(value, str) else value