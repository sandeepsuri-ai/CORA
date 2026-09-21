from __future__ import annotations

import copy
import re
from typing import Any


PATTERNS = (
    (re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE), "[redacted-email]"),
    (re.compile(r"(?<!\d)(?:\+?\d[\d\s().-]{7,}\d)(?!\d)"), "[redacted-phone]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[redacted-id]"),
)


def redact_text(value: str) -> str:
    result = value
    for pattern, replacement in PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def redact_value(value: Any) -> Any:
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    if isinstance(value, dict):
        return {key: redact_value(item) for key, item in value.items()}
    return value


def apply_retention(payload: dict[str, Any], mode: str) -> dict[str, Any]:
    retained = copy.deepcopy(payload)
    if mode == "full":
        return retained
    if mode == "metadata_only":
        retained["answer"] = None
        retained["prompt_preview"] = "[content not retained]"
        retained["_prompt_preview"] = "[content not retained]"
        retained["_request_payload"] = None
        for attempt in retained.get("attempts", []):
            attempt["answer"] = None
        return retained
    retained["answer"] = redact_value(retained.get("answer"))
    retained["_prompt_preview"] = redact_value(retained.get("_prompt_preview"))
    for attempt in retained.get("attempts", []):
        attempt["answer"] = redact_value(attempt.get("answer"))
    request_payload = retained.get("_request_payload")
    if isinstance(request_payload, dict):
        for field in ("prompt", "context", "expected_answer", "context_segments"):
            request_payload[field] = redact_value(request_payload.get(field))
    return retained
