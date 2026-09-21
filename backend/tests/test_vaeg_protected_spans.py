from app.planning.protected_spans import (
    ProtectedSpanCategory,
    assess_critical_information_loss,
    extract_protected_spans,
    select_restoration_spans,
)


def test_extracts_typed_spans_with_opaque_stable_ids() -> None:
    context = (
        'Policy: Never send account_id="ACCT-42" after 2026-09-19.\n'
        'Call lookup_customer(customer_id="7") and preserve citation [12].'
    )

    first = extract_protected_spans(
        context, tenant_id="tenant-a", project_id="project-a", run_id="run-a"
    )
    second = extract_protected_spans(
        context, tenant_id="tenant-a", project_id="project-a", run_id="run-a"
    )

    assert first == second
    assert first
    categories = {span.category for span in first}
    assert ProtectedSpanCategory.SAFETY_CONSTRAINT in categories
    assert ProtectedSpanCategory.TOOL_PARAMETER in categories
    assert ProtectedSpanCategory.DATE in categories
    assert ProtectedSpanCategory.CITATION in categories
    assert all(len(span.span_id) == 24 for span in first)
    assert all("ACCT-42" not in span.span_id for span in first)


def test_scope_changes_span_identity() -> None:
    context = "The required invoice total is $1,240.50."

    tenant_a = extract_protected_spans(context, tenant_id="tenant-a")
    tenant_b = extract_protected_spans(context, tenant_id="tenant-b")

    assert [span.content_sha256 for span in tenant_a] == [span.content_sha256 for span in tenant_b]
    assert [span.span_id for span in tenant_a] != [span.span_id for span in tenant_b]


def test_loss_assessment_uses_conservative_upper_bound() -> None:
    original = "Do not exceed budget 9001 before 2026-09-19."
    transformed = "Do not exceed budget."
    spans = extract_protected_spans(original)

    assessment = assess_critical_information_loss(spans, original, transformed)

    assert assessment.omitted_span_ids
    assert assessment.estimate.value > 0
    assert assessment.estimate.upper_bound >= assessment.estimate.value
    assert assessment.estimate.provenance == "deterministic_formula"


def test_verifier_directed_restoration_selects_omitted_numeric_evidence() -> None:
    original = '{"invoice_total": 9001, "region": "centralindia"}'
    transformed = '{"region": "centralindia"}'
    spans = extract_protected_spans(original)
    assessment = assess_critical_information_loss(spans, original, transformed)

    selection = select_restoration_spans(
        spans,
        assessment,
        original,
        failed_evaluators=("required_fields", "exact_match"),
        max_characters=200,
    )

    assert selection.spans
    assert "invoice_total" in selection.restored_text or "9001" in selection.restored_text
    assert selection.estimated_tokens > 0
    assert selection.trace_summary().get("span_ids")
    assert original not in str(selection.trace_summary())


def test_restoration_rejects_content_when_integrity_hash_no_longer_matches() -> None:
    original = "Required account_id=ACCT-42."
    spans = extract_protected_spans(original)
    assessment = assess_critical_information_loss(spans, original, "Required account.")

    selection = select_restoration_spans(
        spans,
        assessment,
        "X" * len(original),
        failed_evaluators=("required_fields",),
    )

    assert selection.spans == ()
    assert selection.restored_text == ""
