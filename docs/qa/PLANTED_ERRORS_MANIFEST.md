# MarketFlow — Planted-Errors Manifest (1,050,000 Synthetic Records)

Generated deterministically (`seed=42`) by [`backend/scripts/generate_synthetic_data.py`](../../backend/scripts/generate_synthetic_data.py) using `Faker` + `Polars`.

## Summary by Partner (210,000 Records Each = 1,050,000 Total)

| Partner | Rows | Bad ZIP | Junk (`TEST`) | Undeliverable (CASS) | NCOA Movers | Suppressed (DNM/Deceased) | NY Regulatory Excl | Duplicates | Expected Tolerance Gate |
|---|---|---|---|---|---|---|---|---|---|
| **BANK_A** | 210,000 | 2,100 (1%) | 1,050 (0.5%) | 4,200 (2%) | 4,200 (2%) | 4,200 (2%) | 2,100 (1%) | 4,200 (2%) | **OK (`COMPLETED`)** |
| **BANK_B** | 210,000 | 2,100 (1%) | 2,100 (1%) | 4,200 (2%) | 6,300 (3%) | 4,200 (2%) | 2,100 (1%) | 3,150 (1.5%) | **OK (`COMPLETED`)** |
| **BANK_C** | 210,000 | 2,100 (1%) | 1,050 (0.5%) | **12,600 (6%)** | 4,200 (2%) | 4,200 (2%) | 2,100 (1%) | 4,200 (2%) | **`WARNING`** (5% ≤ 6% < 8%) |
| **BANK_D** | 210,000 | 2,100 (1%) | 2,100 (1%) | **25,200 (12%)** | 4,200 (2%) | 4,200 (2%) | 2,100 (1%) | 4,200 (2%) | **`STOP` (`NEEDS_REVIEW`)** (12% ≥ 8%) |
| **BANK_E** | 210,000 | 2,100 (1%) | 1,050 (0.5%) | 4,200 (2%) | 4,200 (2%) | 6,300 (3%) | 10,500 (5%) | 8,400 (4%) | **OK (`COMPLETED`)** |

## Automated Proof
`backend/tests/test_synthetic_1m_benchmark.py` generates **1,050,000 records**, runs them through the Polars pipeline engine (`step_intake_and_map`, `step_validate`, `step_standardise_and_cass`, `step_ncoa`, `step_deduplicate`, `step_suppress`, `evaluate_step_tolerance`, `step_score_and_select`), and asserts exact detection of every planted defect category and `WARNING` / `STOP` tolerance gate.
