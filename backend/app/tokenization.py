from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

import tiktoken


@dataclass(frozen=True)
class TokenMeasurement:
    tokens: int
    source: str
    tokenizer_id: str


class TokenCounter(Protocol):
    def measure(self, text: str | None, model: str | None = None) -> TokenMeasurement: ...


class CharacterTokenCounter:
    tokenizer_id = "character-estimate-v1"

    def measure(self, text: str | None, model: str | None = None) -> TokenMeasurement:
        del model
        return TokenMeasurement(
            tokens=max(1, math.ceil(len(text or "") / 4)),
            source="estimated",
            tokenizer_id=self.tokenizer_id,
        )


class TikTokenCounter:
    def __init__(self, fallback: TokenCounter | None = None) -> None:
        self.fallback = fallback or CharacterTokenCounter()

    @staticmethod
    @lru_cache(maxsize=32)
    def _encoding(model: str | None) -> tuple[object, str]:
        if model:
            try:
                return tiktoken.encoding_for_model(model), f"tiktoken:{model}"
            except KeyError:
                pass
        return tiktoken.get_encoding("cl100k_base"), "tiktoken:cl100k_base"

    @lru_cache(maxsize=2048)
    def measure(self, text: str | None, model: str | None = None) -> TokenMeasurement:
        if not text:
            return TokenMeasurement(tokens=0, source="measured_local", tokenizer_id="tiktoken:empty")
        try:
            encoding, tokenizer_id = self._encoding(model)
            tokens = len(encoding.encode(text))
        except (LookupError, TypeError, ValueError, OSError):
            return self.fallback.measure(text, model)
        return TokenMeasurement(
            tokens=tokens,
            source="measured_local",
            tokenizer_id=tokenizer_id,
        )


CHARACTER_TOKEN_COUNTER = CharacterTokenCounter()
MODEL_TOKEN_COUNTER = TikTokenCounter(CHARACTER_TOKEN_COUNTER)


def measure_tokens(text: str | None, model: str | None = None) -> TokenMeasurement:
    return MODEL_TOKEN_COUNTER.measure(text, model)


def estimate_tokens(text: str | None) -> int:
    return CHARACTER_TOKEN_COUNTER.measure(text).tokens
