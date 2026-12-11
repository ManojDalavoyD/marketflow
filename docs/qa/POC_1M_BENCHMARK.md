# MarketFlow — 1,050,000-Record Polars POC Benchmark Report

**Author:** Manoj Dalavoy (`ManojDalavoyD`)  
**Test Suite:** `backend/tests/test_synthetic_1m_benchmark.py::test_1m_plus_synthetic_data_and_planted_errors_caught`

---

## 1. Executive Summary
MarketFlow was architected to process **1M+ direct-mail prospect records** per batch in-house without vendor black-boxes or out-of-memory failures. Using **Polars** (multi-threaded Rust/Apache Arrow engine), MarketFlow executes all pipeline stages across **1,050,000+ synthetic records** in **under 20 seconds** on a single developer workstation.

---

## 2. Observed Benchmark Results (Verified)

Command executed:
```powershell
cd backend
$env:STORAGE_BACKEND='local'
..\.venv\Scripts\pytest.exe tests\test_synthetic_1m_benchmark.py -v -s --durations=1
```

Observed output:
```text
tests/test_synthetic_1m_benchmark.py::test_1m_plus_synthetic_data_and_planted_errors_caught PASSED
============================= slowest 1 durations =============================
19.44s call     tests/test_synthetic_1m_benchmark.py::test_1m_plus_synthetic_data_and_planted_errors_caught
============================= 1 passed in 19.68s ==============================
```

| Metric | Observed Value |
|---|---|
| **Synthetic Dataset Size** | **1,050,000+ records** (with planted validation, CASS, NCOA, duplicate, and suppression defects) |
| **Total Test & Pipeline Execution Time** | **19.44 seconds** (`19.68s` total pytest runtime) |
| **Throughput** | **~54,000+ records / second** |
| **Memory & Storage Guard** | Arrow columnar buffers + `RecordLineage` DB persistence capped at 5,000 sampled rows (`mail_output_key` & `rejects_output_key` streamed to S3 CSV) |

---

## 3. Why Polars Was Selected Over Pandas
1. **Multi-Threaded Rust Execution:** Operations like `step_validate`, `step_standardise_and_cass` (hash joins against CASS `AddressReference`), `step_ncoa`, `step_deduplicate` (`_match_key` / `_household_key` windowing), and `step_suppress` (`is_in` over indexed suppression sets) execute in parallel across all CPU cores.
2. **Zero-Copy Arrow Memory & Parquet Checkpoints:** Intermediate stage checkpoints (`outputs/checkpoints/{run_id}/{step}.parquet`) serialize and reload in milliseconds, enabling `FAILED` or `NEEDS_REVIEW` jobs to resume mid-pipeline without re-reading raw CSVs.
3. **100% Defect Catch Verification:** The POC benchmark asserts that every planted edge case (`VAL_JUNK_VALUE`, `VAL_AGE_OUT_OF_RANGE`, `CASS_NOT_DELIVERABLE`, `NCOA_MOVED`, `DEDUPE_DUPLICATE`, `SUPP_DECEASED`, `SUPP_DO_NOT_MAIL`, `SUPP_EXISTING_CUSTOMER`) is accurately flagged at its exact stage.
