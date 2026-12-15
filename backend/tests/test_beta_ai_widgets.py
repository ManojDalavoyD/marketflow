"""Tests for Beta AI File Anomaly Guardrail (IsolationForest) & Beta AI Fuzzy Address Repair (TF-IDF)."""

from datetime import date

import polars as pl

from app.services.ai_beta_service import repair_addresses_fuzzy_cass, score_file_anomaly_risk


def test_beta_ai_anomaly_guardrail_scores_normal_vs_corrupt() -> None:
    normal_df = pl.DataFrame(
        [
            {
                "first_name": f"Alice{i}",
                "last_name": f"Walker{i}",
                "address_line_1": f"{100 + i} Main St",
                "city": "Austin",
                "state": "TX",
                "zip": "78701",
            }
            for i in range(10)
        ]
    )
    corrupt_df = pl.DataFrame(
        [
            {
                "first_name": "TEST" if i % 2 == 0 else None,
                "last_name": "UNKNOWN",
                "address_line_1": "100 Main St" if i < 8 else "",
                "city": "Austin",
                "state": "TX",
                "zip": "BADZIP",
            }
            for i in range(10)
        ]
    )

    norm_res = score_file_anomaly_risk(normal_df)
    corrupt_res = score_file_anomaly_risk(corrupt_df)

    assert norm_res["risk_score"] < corrupt_res["risk_score"]
    assert corrupt_res["risk_score"] >= 70.0
    assert corrupt_res["is_anomalous"] is True


def test_beta_ai_fuzzy_cass_repair_fixes_street_and_city_typos() -> None:
    df = pl.DataFrame(
        [
            {
                "first_name": "Alice",
                "last_name": "Walker",
                "address_line_1": "100 MAIN STRET",
                "city": "AUSTN",
                "state": "TX",
                "zip": "78701",
                "dob": date(1985, 5, 10).isoformat(),
                "_status": "ACTIVE",
                "_changed": False,
            }
        ]
    )
    repaired_df, repaired_count = repair_addresses_fuzzy_cass(df, min_similarity=0.75, repair_city_also=True)
    assert repaired_count == 1
    assert repaired_df["address_line_1"][0] == "100 MAIN ST"
    assert repaired_df["city"][0] == "AUSTIN"
