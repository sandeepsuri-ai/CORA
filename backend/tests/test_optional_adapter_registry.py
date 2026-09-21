import sys

from app.adapters import optional_plugin_registrations
from app.plugins import PluginImplementation, PluginRegistry, PluginStatus


def test_optional_adapters_register_disabled_without_importing_dependencies() -> None:
    optional_modules = {"llmlingua", "litellm", "trulens", "semantic_router"}
    before = optional_modules & sys.modules.keys()

    registrations = optional_plugin_registrations()
    registry = PluginRegistry.with_defaults(registrations)

    assert optional_modules & sys.modules.keys() == before
    assert len(registrations) == 5
    assert all(
        registration.manifest.implementation is PluginImplementation.ADAPTER
        for registration in registrations
    )
    assert all(
        registration.manifest.status is PluginStatus.DISABLED
        and registration.manifest.enabled is False
        for registration in registrations
    )
    assert [
        (manifest.kind.value, manifest.plugin_id)
        for manifest in registry.manifests()
        if manifest.implementation is PluginImplementation.ADAPTER
    ] == [
        (registration.manifest.kind.value, registration.manifest.plugin_id)
        for registration in registrations
    ]


def test_headroom_is_not_a_production_plugin_registration() -> None:
    plugin_ids = {
        registration.manifest.plugin_id
        for registration in optional_plugin_registrations()
    }

    assert "headroom" not in plugin_ids