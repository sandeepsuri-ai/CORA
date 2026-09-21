from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from ..schemas import AgentRunRequest, ModelSpec, TaskProfile


@dataclass(frozen=True)
class Generation:
    answer: Any
    input_tokens: int
    output_tokens: int
    latency_ms: int
    token_source: str = "estimated"
    finish_reason: str | None = "stop"


class ProviderError(Exception):
    def __init__(self, message: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


class Provider(Protocol):
    def generate(
        self, model: ModelSpec, request: AgentRunRequest, profile: TaskProfile
    ) -> Generation: ...

    def health(self) -> bool: ...