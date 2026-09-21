from __future__ import annotations

from ..schemas import AgentRunRequest, ModelSpec, TaskProfile
from .base import Generation, Provider, ProviderError


class ProviderRegistry:
    def __init__(self, providers: dict[str, Provider], default: Provider | None = None) -> None:
        self.providers = providers
        self.default = default

    def health(self) -> bool:
        return any(provider.health() for provider in self.providers.values())

    def generate(
        self, model: ModelSpec, request: AgentRunRequest, profile: TaskProfile
    ) -> Generation:
        provider = self.providers.get(model.provider, self.default)
        if provider is None:
            raise ProviderError(
                f"Provider '{model.provider}' is not registered.", retryable=False
            )
        return provider.generate(model, request, profile)