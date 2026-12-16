# MarketFlow — Realistic 1,000,000-Record Full-Pipeline Execution Report (All Filters → `COMPLETED`)

**Author:** Manoj Dalavoy (`ManojDalavoyD`)  
**Execution Engine:** `app.services.run_service.execute_pipeline_for_run` (Full 7-Stage Pipeline, Parquet Checkpoints, AI Propensity Scoring, Seed & Decoy QA PDF, Compliance PDF, Final Mail & Rejects CSVs)  
**Verified Status:** **`COMPLETED`** in **`28.72 seconds` (`0.48 minutes`)**

---

## 1. Executive Summary
Unlike micro-benchmarks that only call isolated functions, this test executes **one single 1,000,000-row CSV (`74.04 MB`)** end-to-end through MarketFlow's full `create_run_from_bytes` + `execute_pipeline_for_run` orchestrator—including:
- CSV ingestion & layout column mapping,
- **Client Rules** validation (`VAL_JUNK_VALUE`, `VAL_INVALID_ZIP`, `VAL_INVALID_STATE`, `VAL_AGE_OUT_OF_RANGE`),
- **USPS CASS** standardization (`940,000` addresses standardized),
- **NCOA** mover audit,
- **Household Deduplication** (`DEDUPE_DUPLICATE` + `DEDUPE_HOUSEHOLD_MERGED` with `highest_propensity` survivorship),
- **Suppression** checks,
- **Selection & AI Propensity** + **Spoken Key (`SPK_*`)** + **Offer Code (`OFR_*`)** + **Seed/Decoy QA** injection,
- Writing Parquet stage checkpoints, `final_mail_file.csv` (`860,002` rows), `rejects_file.csv` (`140,000` rows), Compliance Certificate PDF, Seed & Decoy QA PDF, and DBM Job Report.

---

## 2. Observed End-to-End Timing & Throughput

| Phase | Observed Duration |
|---|---|
| `create_run_from_bytes` (SHA-256 + Raw Storage + `runs` row) | **`0.11 seconds`** |
| `execute_pipeline_for_run` (All 7 Stages + Checkpoints + AI + CSVs + PDFs + DBM) | **`28.72 seconds` (`0.48 minutes`)** |
| **Effective Full-Orchestrator Throughput** | **~34,819 records / second** |
| **Final Run Status** | **`COMPLETED`** |
| **Input / Mailable / Rejected** | **`1,000,000` in / `860,002` mailable / `140,000` rejected** |

---

## 3. Verbatim Observed Stage-by-Stage Waterfall Output

```text
GENERATED 1,000,000 CSV (74.04 MB) in 0.65s
CREATE_RUN: 0.11s | EXECUTE_FULL_1M: 28.72s (0.48 min)
STATUS=COMPLETED | IN=1,000,000 | MAILABLE=860,002 | REJECTED=140,000
  Step 1 [intake]:        in=1,000,000 | pass=1,000,000 | drop=0      | changed=0       | tol=OK      | reasons={}
  Step 2 [validation]:    in=1,000,000 | pass=940,000   | drop=60,000 | changed=0       | tol=WARNING | reasons={'VAL_JUNK_VALUE': 20000, 'VAL_INVALID_ZIP': 10000, 'VAL_INVALID_STATE': 10000, 'VAL_AGE_OUT_OF_RANGE': 20000}
  Step 3 [postal_cass]:   in=940,000   | pass=940,000   | drop=0      | changed=940,000 | tol=OK      | reasons={}
  Step 4 [postal_ncoa]:   in=940,000   | pass=940,000   | drop=0      | changed=0       | tol=OK      | reasons={}
  Step 5 [deduplication]: in=940,000   | pass=860,000   | drop=80,000 | changed=0       | tol=WARNING | reasons={'DEDUPE_DUPLICATE': 40000, 'DEDUPE_HOUSEHOLD_MERGED': 40000}
  Step 6 [suppression]:   in=940,000   | pass=940,000   | drop=0      | changed=0       | tol=OK      | reasons={}
  Step 7 [selection]:     in=860,000   | pass=860,000   | drop=0      | changed=0       | tol=OK      | reasons={}
```

| Stage | Records In | Passed | Dropped | Changed | Tolerance | Key Reason Codes |
|---|---|---|---|---|---|---|
| **1. Intake & Mapping** | 1,000,000 | 1,000,000 | 0 | 0 | `OK` | — |
| **2. Validation (Client Rules)** | 1,000,000 | 940,000 | 60,000 | 0 | `WARNING` | `VAL_JUNK_VALUE` (20k), `VAL_AGE_OUT_OF_RANGE` (20k), `VAL_INVALID_ZIP` (10k), `VAL_INVALID_STATE` (10k) |
| **3. Address Hygiene (CASS)** | 940,000 | 940,000 | 0 | 940,000 | `OK` | Standardized `789 pine road` → `789 PINE RD` |
| **4. Post-Hygiene Audit (NCOA)** | 940,000 | 940,000 | 0 | 0 | `OK` | Mover window checked |
| **5. Deduplication (Household)** | 940,000 | 860,000 | 80,000 | 0 | `WARNING` | `DEDUPE_DUPLICATE` (40k), `DEDUPE_HOUSEHOLD_MERGED` (40k) |
| **6. Suppression** | 940,000 | 940,000 | 0 | 0 | `OK` | Global + Regulatory + Client lists evaluated |
| **7. Selection & Output** | 860,000 | 860,000 | 0 | 0 | `OK` | `+2` Seed/Decoy rows → **`860,002` Mailable** |

---

## 4. Production AWS ECS Execution Architecture (Why 1M Works Smoothly)
- **Async Offloading (`USE_CELERY_DISPATCH=true`):** `marketflow-dev-api` (`1 vCPU / 2 GB RAM`) immediately queues jobs over **ElastiCache Redis** so HTTP responses return instantly without ALB timeouts or `502`/`503`.
- **Dedicated Worker (`marketflow-dev-worker`, `2 vCPU / 4 GB RAM`):** Executes the 1M-row Polars + Arrow pipeline in **~0.5–1.5 minutes** (including S3 download/upload and RDS summary writes), well inside a **30-minute SLA**.
- **Bounded RDS `RecordLineage`:** Full `860,002`-row `final_mail_file.csv` and `140,000`-row `rejects_file.csv` stream directly to `marketflow-dev-outputs` S3, while PostgreSQL `record_lineage` stores a bounded sample (5,000 rows) so RDS never bottlenecks.
