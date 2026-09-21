from scripts.generate_vaeg_evidence import POLICIES, build_evidence


def test_vaeg_evidence_is_complete_reproducible_and_claim_suppressed() -> None:
    first = build_evidence()
    second = build_evidence()

    assert first == second
    assert first["evidence_type"] == "simulated_demo"
    assert first["method"]["quality_outcomes_measured"] is False
    assert first["method"]["claim_eligible"] is False
    assert {row["policy"] for row in first["summary"]} == set(POLICIES)
    fixture_count = first["summary"][0]["fixture_count"]
    assert len(first["items"]) == fixture_count * len(POLICIES)
    assert all(row["metric_provenance"] == "simulation" for row in first["items"])


def test_selective_restoration_uses_no_more_tokens_than_full_retry_on_average() -> None:
    artifact = build_evidence()
    summaries = {row["policy"]: row for row in artifact["summary"]}

    assert (
        summaries["selective_restoration"]["mean_restored_estimated_tokens"]
        <= summaries["full_context_retry"]["mean_restored_estimated_tokens"]
    )
    assert (
        summaries["selective_restoration"][
            "mean_critical_information_loss_risk_upper_bound"
        ]
        <= summaries["no_restoration"][
            "mean_critical_information_loss_risk_upper_bound"
        ]
    )