from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, field_validator, model_validator


class PluginKind(StrEnum):
    CONTEXT_ANALYZER = "context_analyzer"
    CONTEXT_OPTIMIZER = "context_optimizer"
    REVERSIBLE_STORE = "reversible_store"
    CACHE_PROVIDER = "cache_provider"
    TASK_PROFILER = "task_profiler"
    MODEL_ROUTER = "model_router"
    MODEL_PROVIDER = "model_provider"
    RESPONSE_VERIFIER = "response_verifier"
    GUARDRAIL_PROVIDER = "guardrail_provider"
    TELEMETRY_EXPORTER = "telemetry_exporter"
    ROUTING_POLICY_LEARNER = "routing_policy_learner"


class PluginImplementation(StrEnum):
    BUILTIN = "builtin"
    ADAPTER = "adapter"
    NOOP = "noop"


class PluginStatus(StrEnum):
    READY = "ready"
    DISABLED = "disabled"
    DEGRADED = "degraded"


_SEMANTIC_VERSION = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)


class PluginManifest(BaseModel):
    model_config = ConfigDict(frozen=True)

    plugin_id: str
    kind: PluginKind
    version: str
    implementation: PluginImplementation
    enabled: bool = True
    available: bool = True
    capabilities: tuple[str, ...] = ()
    data_egress: bool = False
    optional_dependency: str | None = None
    status: PluginStatus = PluginStatus.READY
    reason: str | None = None

    @field_validator("plugin_id")
    @classmethod
    def validate_plugin_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("plugin_id must not be empty")
        return value

    @field_validator("version")
    @classmethod
    def validate_version(cls, value: str) -> str:
        if not _SEMANTIC_VERSION.fullmatch(value):
            raise ValueError("version must be a semantic version")
        return value

    @field_validator("capabilities")
    @classmethod
    def normalize_capabilities(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(sorted({capability.strip() for capability in value if capability.strip()}))
        if len(normalized) != len(value):
            raise ValueError("capabilities must be nonempty and unique")
        return normalized

    @field_validator("optional_dependency", "reason")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("optional text fields must not be empty")
        return value

    @model_validator(mode="after")
    def validate_status(self) -> "PluginManifest":
        if not self.enabled:
            if self.status is not PluginStatus.DISABLED or self.reason is None:
                raise ValueError("disabled plugins require disabled status and a reason")
            return self
        if not self.available:
            if self.status is not PluginStatus.DEGRADED or self.reason is None:
                raise ValueError("unavailable plugins require degraded status and a reason")
            return self
        if self.status is PluginStatus.DISABLED:
            raise ValueError("enabled plugins cannot have disabled status")
        if self.status is PluginStatus.DEGRADED and self.reason is None:
            raise ValueError("degraded plugins require a reason")
        if self.status is PluginStatus.READY and self.reason is not None:
            raise ValueError("ready plugins cannot have a degraded reason")
        return self


class PluginReadiness(BaseModel):
    model_config = ConfigDict(frozen=True)

    plugin_id: str
    kind: PluginKind
    ready: bool
    enabled: bool
    available: bool
    status: PluginStatus
    reason: str | None = None
    optional_dependency: str | None = None

    @classmethod
    def from_manifest(cls, manifest: PluginManifest) -> "PluginReadiness":
        return cls(
            plugin_id=manifest.plugin_id,
            kind=manifest.kind,
            ready=manifest.status is PluginStatus.READY,
            enabled=manifest.enabled,
            available=manifest.available,
            status=manifest.status,
            reason=manifest.reason,
            optional_dependency=manifest.optional_dependency,
        )