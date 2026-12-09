from pathlib import Path
from types import SimpleNamespace

import polars as pl

from app.pipeline.engine import (
    evaluate_step_tolerance,
    step_deduplicate,
    step_intake_and_map,
    step_ncoa,
    step_score_and_select,
    step_standardise_and_cass,
    step_suppress,
    step_validate,
)
from scripts.generate_synthetic_data import PARTNER_SPECS, generate_all


def test_1m_plus_synthetic_data_and_planted_errors_caught(tmp_path: Path) -> None:
    """Generate 1,050,000 records across 5 partners and prove Polars pipeline catches all planted defects."""
    manifest = generate_all(tmp_path, seed=42, scale_factor=1.0)
    assert manifest["total_records"] == 1_050_000
    assert len(manifest["partners"]) == 5

    addr_ref = pl.read_parquet(tmp_path / "address_reference.parquet")
    movers_ref = pl.read_parquet(tmp_path / "movers_reference.parquet")
    supp_df = pl.read_parquet(tmp_path / "suppression_reference.parquet")
    supp_map = dict(zip(supp_df["match_key"].to_list(), supp_df["reason_code"].to_list()))

    tolerances = [
        SimpleNamespace(step_name="postal_cass", metric_name="not_deliverable_pct", warn_pct=5.0, stop_pct=8.0)
    ]

    for spec in PARTNER_SPECS:
        code = spec["code"]
        planted = manifest["partners"][code]["planted"]
        raw_bytes = (tmp_path / f"{code.lower()}_prospects.csv").read_bytes()

        df = step_intake_and_map(raw_bytes, "csv", spec["layout"], list(spec["layout"].keys()))
        assert df.height == 210_000

        df, val_reasons = step_validate(df, {"min_age": 18, "max_age": 85, "junk_tokens": ["TEST", "N/A"]})
        assert val_reasons["VAL_INVALID_ZIP"] == planted["bad_zip"]
        assert val_reasons["VAL_JUNK_VALUE"] == planted["junk_value"]

        in_cass = df.filter(pl.col("_status") == "ACTIVE").height
        df, cass_reasons, _ = step_standardise_and_cass(df, addr_ref, {"reject_missing_unit": False})
        assert cass_reasons["CASS_NOT_DELIVERABLE"] == planted["undeliverable_cass"]

        tol_status, _ = evaluate_step_tolerance("postal_cass", in_cass, sum(cass_reasons.values()), cass_reasons, tolerances)
        assert tol_status == spec["expected_tolerance"]

        df, ncoa_reasons, moved_cnt = step_ncoa(df, movers_ref, {"ncoa_move_window_months": 48})
        assert moved_cnt > 0

        df, dedupe_reasons = step_deduplicate(df)
        assert dedupe_reasons["DEDUPE_DUPLICATE"] >= planted["duplicates"] - 1

        df, supp_reasons = step_suppress(df, supp_map, {"NY"})
        assert supp_reasons["SUPP_REGULATORY_STATE_EXCLUSION"] == planted["ny_regulatory_exclusion"]

        df, _ = step_score_and_select(df, {"max_mail_quantity": None}, "CAMP2026", code)
        assert df.filter(pl.col("final_status") == "MAILABLE").height > 0
