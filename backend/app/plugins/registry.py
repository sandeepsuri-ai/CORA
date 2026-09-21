from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .contracts import (
    NoOpContextAnalyzer,
    NoOpGuardrailProvider,
    NoOpRoutingPolicyLearner,
    NoOpTelemetryExporter,
)
from .manifest import (
    PluginImplementation,
    PluginKind,
    PluginManifest,
    PluginReadiness,
    PluginStatus,
)


_REQUIRED_METHODS: dict[PluginKind, tuple[str, ...]] = {
    PluginKind.CONTEXT_ANALYZER: ("analyze",),
    PluginKind.CONTEXT_OPTIMIZER: ("analyze", "compress", "restore"),
    PluginKind.REVERSIBLE_STORE: ("put", "get", "delete", "purge"),
    PluginKind.CACHE_PROVIDER: ("get", "put", "invalidate"),
    PluginKind.TASK_PROFILER: ("profile",),
    PluginKind.MODEL_ROUTER: ("rank",),
    PluginKind.MODEL_PROVIDER: ("generate", "health"),
    PluginKind.RESPONSE_VERIFIER: ("verify",),
    PluginKind.GUARDRAIL_PROVIDER: ("check_input", "check_output"),
    PluginKind.TELEMETRY_EXPORTER: ("export",),
    PluginKind.ROUTING_POLICY_LEARNER: ("train", "evaluate", "propose"),
}


@dataclass(frozen=True)
class PluginRegistration:
    manifest: PluginManifest
    plugin: object


@dataclass(frozen=True)
class PluginLookup:
    manifest: PluginManifest
    readiness: PluginReadiness
    plugin: object | None


class PluginRegistry:
    def __init__(self) -> None:
        self._registrations: dict[tuple[PluginKind, str], PluginRegistration] = {}

    @classmethod
    def with_defaults(
        cls, builtins: Iterable[PluginRegistration] = ()
    ) -> "PluginRegistry":
        registry = cls()
        registry.register_many((*builtins, *_default_noop_registrations()))
        return registry

    def register(self, registration: PluginRegistration) -> None:
        manifest = registration.manifest
        key = (manifest.kind, manifest.plugin_id)
        if key in self._registrations:
            raise ValueError(
                f"Plugin '{manifest.plugin_id}' is already registered for kind '{manifest.kind.value}'."
            )

        declared_kind = getattr(registration.plugin, "plugin_kind", manifest.kind)
        try:
            declared_kind = PluginKind(declared_kind)
        except ValueError as error:
            raise TypeError(f"Plugin '{manifest.plugin_id}' declares an invalid kind.") from error
        if declared_kind is not manifest.kind:
            raise ValueError(
                f"Plugin '{manifest.plugin_id}' declares kind '{declared_kind.value}', "
                f"not '{manifest.kind.value}'."
            )

        declared_id = getattr(registration.plugin, "plugin_id", manifest.plugin_id)
        if declared_id != manifest.plugin_id:
            raise ValueError(
                f"Plugin ID '{declared_id}' does not match manifest ID '{manifest.plugin_id}'."
            )

        missing = tuple(
            method
            for method in _REQUIRED_METHODS[manifest.kind]
            if not callable(getattr(registration.plugin, method, None))
        )
        if missing:
            methods = ", ".join(missing)
            raise TypeError(
                f"Plugin '{manifest.plugin_id}' does not conform to "
                f"'{manifest.kind.value}'; missing callable methods: {methods}."
            )
        self._registrations[key] = registration

    def register_many(self, registrations: Iterable[PluginRegistration]) -> None:
        for registration in sorted(registrations, key=_registration_sort_key):
            self.register(registration)

    def lookup(
        self,
        kind: PluginKind,
        plugin_id: str,
        *,
        optional_dependency: str | None = None,
    ) -> PluginLookup:
        registration = self._registrations.get((kind, plugin_id))
        if registration is not None:
            return PluginLookup(
                manifest=registration.manifest,
                readiness=PluginReadiness.from_manifest(registration.manifest),
                plugin=registration.plugin,
            )

        reason = f"Plugin '{plugin_id}' is not registered."
        if optional_dependency:
            reason = f"Optional dependency '{optional_dependency}' is not available."
        manifest = PluginManifest(
            plugin_id=plugin_id,
            kind=kind,
            version="0.0.0",
            implementation=PluginImplementation.ADAPTER,
            enabled=True,
            available=False,
            optional_dependency=optional_dependency,
            status=PluginStatus.DEGRADED,
            reason=reason,
        )
        return PluginLookup(
            manifest=manifest,
            readiness=PluginReadiness.from_manifest(manifest),
            plugin=None,
        )

    def list(self, kind: PluginKind | None = None) -> tuple[PluginRegistration, ...]:
        registrations = self._registrations.values()
        if kind is not None:
            registrations = (
                registration
                for registration in registrations
                if registration.manifest.kind is kind
            )
        return tuple(sorted(registrations, key=_registration_sort_key))

    def manifests(self, kind: PluginKind | None = None) -> tuple[PluginManifest, ...]:
        return tuple(registration.manifest for registration in self.list(kind))

    def readiness(self, kind: PluginKind | None = None) -> tuple[PluginReadiness, ...]:
        return tuple(PluginReadiness.from_manifest(manifest) for manifest in self.manifests(kind))


def _registration_sort_key(registration: PluginRegistration) -> tuple[str, str]:
    return registration.manifest.kind.value, registration.manifest.plugin_id


def _default_noop_registrations() -> tuple[PluginRegistration, ...]:
    reason = "Plugin category is disabled by default."
    plugins: tuple[tuple[PluginKind, str, object], ...] = (
        (PluginKind.CONTEXT_ANALYZER, "noop-context-analyzer", NoOpContextAnalyzer()),
        (
            PluginKind.GUARDRAIL_PROVIDER,
            "noop-guardrail-provider",
            NoOpGuardrailProvider(),
        ),
        (
            PluginKind.TELEMETRY_EXPORTER,
            "noop-telemetry-exporter",
            NoOpTelemetryExporter(),
        ),
        (
            PluginKind.ROUTING_POLICY_LEARNER,
            "noop-routing-policy-learner",
            NoOpRoutingPolicyLearner(),
        ),
    )
    return tuple(
        PluginRegistration(
            manifest=PluginManifest(
                plugin_id=plugin_id,
                kind=kind,
                version="1.0.0",
                implementation=PluginImplementation.NOOP,
                enabled=False,
                available=True,
                status=PluginStatus.DISABLED,
                reason=reason,
            ),
            plugin=plugin,
        )
        for kind, plugin_id, plugin in plugins
    )