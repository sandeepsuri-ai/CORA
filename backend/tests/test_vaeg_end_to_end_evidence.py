from scripts.generate_vaeg_end_to_end_evidence import build_evidence


def test_vaeg_end_to_end_evidence_is_paired_complete_and_reproducible() -> None:
    first = build_evidence()
    second = build_evidence()

    assert first == second
    assert first["evidence_type"] == "simulated_demo"
    assert first["dataset"]["fixture_count"] == 18
    assert {row["arm"] for row in first["arms"]} == {"legacy", "shadow", "candidate"}
    assert len(first["items"]) == 54
    assert all(len(row["cost"]) == 6 for row in first["items"])
    assert all(row["metric_provenance"] == "simulated_demo" for row in first["items"])


def test_shadow_is_non_authoritative_and_promotion_is_fail_closed() -> None:
    artifact = build_evidence()
    rows = {(row["fixture_id"], row["arm"]): row for row in artifact["items"]}

    for fixture_id in {row["fixture_id"] for row in artifact["items"]}:
        legacy = rows[(fixture_id, "legacy")]
        shadow = rows[(fixture_id, "shadow")]
        assert shadow["status"] == legacy["status"]
        assert shadow["quality_score"] == legacy["quality_score"]
        assert shadow["model_path"] == legacy["model_path"]
        assert shadow["cost"]["total_usd"] == legacy["cost"]["total_usd"]
        assert shadow["planner"]["decision_applied"] is False

    paired = artifact["paired_candidate_vs_legacy"]
    assert paired["promotion_eligible"] is all(paired["gates"].values())
    assert "The 18-fixture corpus is authored" in artifact["limitations"][1]