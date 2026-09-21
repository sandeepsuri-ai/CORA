from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class CircuitState:
    failures: int = 0
    opened_at: float | None = None


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 3, cooldown_seconds: float = 30.0) -> None:
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self._states: dict[str, CircuitState] = {}

    def allow(self, key: str) -> bool:
        state = self._states.get(key)
        if state is None or state.opened_at is None:
            return True
        if time.monotonic() - state.opened_at >= self.cooldown_seconds:
            state.opened_at = None
            state.failures = max(0, self.failure_threshold - 1)
            return True
        return False

    def record_success(self, key: str) -> None:
        self._states[key] = CircuitState()

    def record_failure(self, key: str) -> None:
        state = self._states.setdefault(key, CircuitState())
        state.failures += 1
        if state.failures >= self.failure_threshold:
            state.opened_at = time.monotonic()

    def snapshot(self) -> dict[str, dict[str, int | str]]:
        return {
            key: {
                "failures": state.failures,
                "state": "open" if state.opened_at is not None else "closed",
            }
            for key, state in self._states.items()
        }
