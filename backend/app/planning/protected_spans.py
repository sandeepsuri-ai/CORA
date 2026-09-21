from __future__ import annotations

import hashlib
import hmac
import re
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from typing import Iterable, Sequence

from .provenance import Estimate, EstimateProvenance


EXTRACTOR_VERSION = "vaeg-spans-0.1"


class ProtectedSpanCategory(StrEnum):
    SAFETY_CONSTRAINT = "safety_constraint"
    CONTRACT_CONDITION = "contract_condition"
    INSTRUCTION = "instruction"
    TOOL_PARAMETER = "tool_parameter"
    JSON_KEY = "json_key"
    STACK_TRACE = "stack_trace"
    CODE_SYMBOL = "code_symbol"
    CITATION = "citation"
    IDENTIFIER = "identifier"
    DATE = "date"
    NUMBER = "number"
    NEGATION = "negation"
    NAMED_ENTITY = "named_entity"


@dataclass(frozen=True)
class ProtectedSpan:
    span_id: str
    category: ProtectedSpanCategory
    segment_id: str
    start: int
    end: int
    content_sha256: str
    priority: int
    confidence: float
    reference_id: str | None = None


@dataclass(frozen=True)
class SpanRiskAssessment:
    estimate: Estimate
    protected_span_count: int
    omitted_span_ids: tuple[str, ...]
    preserved_span_ids: tuple[str, ...]

    def trace_summary(self) -> dict[str, object]:
        return {
            "protected_span_count": self.protected_span_count,
            "omitted_span_ids": list(self.omitted_span_ids),
            "preserved_span_count": len(self.preserved_span_ids),
            "loss_risk": self.estimate.model_dump(mode="json"),
        }


@dataclass(frozen=True)
class RestorationSelection:
    spans: tuple[ProtectedSpan, ...]
    restored_text: str
    estimated_tokens: int
    reason_categories: tuple[str, ...]

    def trace_summary(self) -> dict[str, object]:
        return {
            "span_ids": [span.span_id for span in self.spans],
            "span_categories": dict(sorted(Counter(span.category.value for span in self.spans).items())),
            "estimated_tokens": self.estimated_tokens,
            "reason_categories": list(self.reason_categories),
        }


_PATTERN_SPECS: tuple[tuple[ProtectedSpanCategory, re.Pattern[str], int, float], ...] = (
    (
        ProtectedSpanCategory.SAFETY_CONSTRAINT,
        re.compile(r"(?im)^.*\b(?:safety|policy|prohibited|must not|never|do not)\b[^\n]*$"),
        100,
        0.98,
    ),
    (
        ProtectedSpanCategory.CONTRACT_CONDITION,
        re.compile(r"(?im)^.*\b(?:if|unless|provided that|subject to|condition|shall)\b[^\n]*$"),
        90,
        0.90,
    ),
    (
        ProtectedSpanCategory.INSTRUCTION,
        re.compile(r"(?im)^.*\b(?:must|required|requirement|ensure|return|include|exclude)\b[^\n]*$"),
        85,
        0.90,
    ),
    (
        ProtectedSpanCategory.STACK_TRACE,
        re.compile(r"(?im)^\s*(?:File \"[^\"]+\", line \d+.*|[A-Za-z_][\w.]*?(?:Error|Exception):.*)$"),
        85,
        0.99,
    ),
    (
        ProtectedSpanCategory.CITATION,
        re.compile(r"(?:https?://[^\s<>]+|\bdoi:\s*10\.\d{4,9}/\S+|\barXiv:\s*\d{4}\.\d{4,5}|\[\d+\])", re.IGNORECASE),
        80,
        0.98,
    ),
    (
        ProtectedSpanCategory.JSON_KEY,
        re.compile(r'"(?:[^"\\]|\\.)+"(?=\s*:)'),
        80,
        0.99,
    ),
    (
        ProtectedSpanCategory.TOOL_PARAMETER,
        re.compile(r"\b[A-Za-z_][A-Za-z0-9_.-]*\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s,;)]+)"),
        80,
        0.95,
    ),
    (
        ProtectedSpanCategory.DATE,
        re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}|(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2},?\s+\d{4})\b", re.IGNORECASE),
        75,
        0.98,
    ),
    (
        ProtectedSpanCategory.IDENTIFIER,
        re.compile(r"\b(?:[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}|[A-Z][A-Z0-9_-]{2,}|[A-Za-z]+_[A-Za-z0-9_]+)\b", re.IGNORECASE),
        75,
        0.94,
    ),
    (
        ProtectedSpanCategory.CODE_SYMBOL,
        re.compile(r"`[^`\n]+`|\b(?:class|def|function|interface|enum)\s+[A-Za-z_$][\w$]*"),
        70,
        0.95,
    ),
    (
        ProtectedSpanCategory.NUMBER,
        re.compile(r"(?<!\w)(?:[$€£]\s*)?-?\d+(?:[.,]\d+)*(?:\s*%|\s*(?:ms|s|MB|GB|tokens?))?(?!\w)", re.IGNORECASE),
        65,
        0.97,
    ),
    (
        ProtectedSpanCategory.NEGATION,
        re.compile(r"\b(?:no|not|never|neither|nor|without|cannot|can't|won't|mustn't|don't)\b", re.IGNORECASE),
        60,
        0.95,
    ),
    (
        ProtectedSpanCategory.NAMED_ENTITY,
        re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}\b"),
        45,
        0.70,
    ),
)

_VERIFIER_CATEGORY_MAP: dict[str, frozenset[ProtectedSpanCategory]] = {
    "required_fields": frozenset({
        ProtectedSpanCategory.JSON_KEY,
        ProtectedSpanCategory.TOOL_PARAMETER,
        ProtectedSpanCategory.IDENTIFIER,
    }),
    "json_schema": frozenset({
        ProtectedSpanCategory.JSON_KEY,
        ProtectedSpanCategory.TOOL_PARAMETER,
    }),
    "exact_match": frozenset({
        ProtectedSpanCategory.NUMBER,
        ProtectedSpanCategory.DATE,
        ProtectedSpanCategory.IDENTIFIER,
        ProtectedSpanCategory.CODE_SYMBOL,
    }),
    "safe_unit_test": frozenset({
        ProtectedSpanCategory.NUMBER,
        ProtectedSpanCategory.CODE_SYMBOL,
    }),
    "business_rules": frozenset({
        ProtectedSpanCategory.SAFETY_CONSTRAINT,
        ProtectedSpanCategory.CONTRACT_CONDITION,
        ProtectedSpanCategory.INSTRUCTION,
        ProtectedSpanCategory.NEGATION,
    }),
    "grounding": frozenset(ProtectedSpanCategory),
    "grounding_original": frozenset(ProtectedSpanCategory),
}


def extract_protected_spans(
    text: str,
    *,
    segment_id: str = "context-0",
    tenant_id: str | None = None,
    project_id: str | None = None,
    run_id: str | None = None,
    max_spans: int = 512,
) -> tuple[ProtectedSpan, ...]:
    if not text or max_spans < 1:
        return ()
    scope_hash = hashlib.sha256(
        "\x1f".join((tenant_id or "", project_id or "", run_id or "", segment_id)).encode("utf-8")
    ).hexdigest()
    found: dict[tuple[int, int, ProtectedSpanCategory], ProtectedSpan] = {}
    for category, pattern, priority, confidence in _PATTERN_SPECS:
        for match in pattern.finditer(text):
            start, end = match.span()
            value = text[start:end]
            content_hash = hashlib.sha256(value.encode("utf-8")).hexdigest()
            span_id = hashlib.sha256(
                f"{scope_hash}:{start}:{end}:{category.value}:{content_hash}".encode("ascii")
            ).hexdigest()[:24]
            found[(start, end, category)] = ProtectedSpan(
                span_id=span_id,
                category=category,
                segment_id=segment_id,
                start=start,
                end=end,
                content_sha256=content_hash,
                priority=priority,
                confidence=confidence,
            )
    prioritized = sorted(
        found.values(),
        key=lambda span: (-span.priority, span.start, span.end, span.category.value),
    )[:max_spans]
    return tuple(sorted(prioritized, key=lambda span: (span.start, span.end, span.category.value)))


def assess_critical_information_loss(
    spans: Sequence[ProtectedSpan],
    original_text: str,
    transformed_text: str,
    *,
    uncertainty_margin: float = 0.05,
) -> SpanRiskAssessment:
    if not spans:
        estimate = Estimate(
            value=0.0,
            lower_bound=0.0,
            upper_bound=min(1.0, uncertainty_margin),
            confidence=0.5,
            provenance=EstimateProvenance.DETERMINISTIC_FORMULA,
            model_version=EXTRACTOR_VERSION,
        )
        return SpanRiskAssessment(estimate, 0, (), ())

    normalized_transformed = _normalize(transformed_text)
    omitted: list[ProtectedSpan] = []
    preserved: list[ProtectedSpan] = []
    for span in spans:
        value = original_text[span.start:span.end]
        if _normalize(value) and _normalize(value) in normalized_transformed:
            preserved.append(span)
        else:
            omitted.append(span)

    total_weight = sum(span.priority * span.confidence for span in spans)
    omitted_weight = sum(span.priority * span.confidence for span in omitted)
    risk = omitted_weight / total_weight if total_weight else 0.0
    confidence = sum(span.confidence for span in spans) / len(spans)
    margin = uncertainty_margin + (1 - confidence) * 0.1
    estimate = Estimate(
        value=round(risk, 6),
        lower_bound=max(0.0, round(risk - margin, 6)),
        upper_bound=min(1.0, round(risk + margin, 6)),
        confidence=round(confidence, 6),
        provenance=EstimateProvenance.DETERMINISTIC_FORMULA,
        model_version=EXTRACTOR_VERSION,
        sample_count=len(spans),
    )
    return SpanRiskAssessment(
        estimate=estimate,
        protected_span_count=len(spans),
        omitted_span_ids=tuple(span.span_id for span in omitted),
        preserved_span_ids=tuple(span.span_id for span in preserved),
    )


def select_restoration_spans(
    spans: Sequence[ProtectedSpan],
    assessment: SpanRiskAssessment,
    original_text: str,
    failed_evaluators: Iterable[str],
    *,
    max_characters: int = 4_000,
) -> RestorationSelection:
    omitted_ids = set(assessment.omitted_span_ids)
    omitted = [span for span in spans if span.span_id in omitted_ids]
    failed = tuple(sorted(set(failed_evaluators)))
    preferred_categories = set().union(*(
        _VERIFIER_CATEGORY_MAP.get(evaluator, frozenset()) for evaluator in failed
    ))
    ranked = sorted(
        omitted,
        key=lambda span: (
            0 if span.category in preferred_categories else 1,
            -span.priority,
            span.start,
            span.end,
            span.span_id,
        ),
    )
    selected: list[ProtectedSpan] = []
    selected_ranges: list[tuple[int, int]] = []
    used = 0
    for span in ranked:
        if any(span.start >= start and span.end <= end for start, end in selected_ranges):
            continue
        value = original_text[span.start:span.end].strip()
        if not value:
            continue
        actual_hash = hashlib.sha256(
            original_text[span.start:span.end].encode("utf-8")
        ).hexdigest()
        if not hmac.compare_digest(actual_hash, span.content_sha256):
            continue
        required = len(value) + (1 if selected else 0)
        if used + required > max_characters:
            continue
        selected.append(span)
        selected_ranges.append((span.start, span.end))
        used += required
    selected.sort(key=lambda span: (span.start, span.end, span.category.value))
    values = [original_text[span.start:span.end].strip() for span in selected]
    restored_text = "\n".join(dict.fromkeys(value for value in values if value))
    return RestorationSelection(
        spans=tuple(selected),
        restored_text=restored_text,
        estimated_tokens=max(0, (len(restored_text) + 3) // 4),
        reason_categories=failed,
    )


def span_category_counts(spans: Sequence[ProtectedSpan]) -> dict[str, int]:
    return dict(sorted(Counter(span.category.value for span in spans).items()))


def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()
