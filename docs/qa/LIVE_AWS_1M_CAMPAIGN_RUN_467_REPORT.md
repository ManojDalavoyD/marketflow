# Live AWS 1,000,000-Row Campaign & Pipeline Execution Report (Job #467)

**Environment:** AWS `ap-southeast-2` (Account `814389022130`) · `marketflow-dev-cluster`  
**Live UI URL:** http://marketflow-dev-alb-1217732477.ap-southeast-2.elb.amazonaws.com/runs/467  
**Execution Date:** `2026-12-16` (`17:03:15 – 17:08:13 IST` / `11:33:14 – 11:38:13 UTC`)

---

## 1. Executive Summary

A brand-new campaign (**`ALLY_1M_DEMO_2026`**, ID `46`) was created for **Ally Financial Inc. (`ALLY`, Partner ID `17`)**, and a live **1,000,000-row (`94,915,981 bytes` / `90.52 MB`)** prospect file (`ally_1000000_1m_80pct.csv`) was executed end-to-end through the **18-widget visual pipeline** (`ALLY Production Cross-Sell & Seed QA (v3)`, `pipeline_id=343`) on the upgraded **12 GB ECS Fargate Celery Worker** (`marketflow-dev-worker:6`).

- **Core Polars Pipeline Time (Intake → `final_mail_file.csv`):** **`51.74 seconds`** (`11:33:14.915Z` → `11:34:06.650Z`)
- **Total End-to-End Celery Task Time (including DB persistence, AI scoring, PDFs, DBM report & SES email):** **`297.17 seconds` (`4 min 57.17 sec`)** (`11:33:15.965Z` → `11:38:13.135Z`)
- **Final Outcome:** `COMPLETED` — **`800,002` Mailable** (`800,000` clean prospects + `2` injected Seed/Decoy QA records) and **`200,000` Rejected** (`20.0%` filtered across Validation, Regulatory State Suppression, and Deduplication).

---

## 2. Campaign Created (`ALLY_1M_DEMO_2026`)

| Field | Value |
|---|---|
| **Campaign ID** | `46` |
| **Campaign Code** | `ALLY_1M_DEMO_2026` |
| **Campaign Name** | `Ally Financial Inc. - 1M Production Demo` |
| **Partner** | `Ally Financial Inc.` (`ALLY`, `partner_id=17`) |
| **Product Code** | `WHOLE_LIFE` |
| **Offer Code** | `OFR_ALLY_1M_2026` |
| **Spoken Key** | `SPK_ALLY_1M` |
| **Active Window** | `2026-12-16` to `2027-06-30` |
| **Target Mail Volume** | `1,000,000` |
| **Budget (USD)** | `$650,000.00` |
| **Cost Per Piece (USD)** | `$0.65` |
| **Control Holdout %** | `0.0%` |
| **Allowed States** | `AK`, `AL`, `AR`, `AZ`, `CT`, `DE`, `GA`, `IL`, `MI`, `TX` |
| **Post-Run Campaign Stats** | `run_count=1`, `mailed_count=800,002`, `remaining_volume=199,998`, `estimated_spend_usd=$520,001.30` |

---

## 3. Job & Infrastructure Configuration

| Parameter | Value |
|---|---|
| **Job / Run ID** | `467` |
| **Intake Check ID** | `116` (`intake_staged/partner_17/394201a11bf8_ally_1000000_1m_80pct.csv`) |
| **Input File** | `ally_1000000_1m_80pct.csv` (`1,000,000` rows, `8` columns, `94,915,981` bytes) |
| **SHA-256** | `394201a11bf87e4008fcfefeac5cc34c952166f563c1aa3f7fcf16ccdba9b028` |
| **Pipeline** | `ALLY Production Cross-Sell & Seed QA (v3)` (`pipeline_id=343`) |
| **Job Rule Overrides** | `max_mail_qty=1,000,000`, `validation_stop_threshold=25.0%`, `dedupe_stop_threshold=25.0%`, `suppression_stop_threshold=25.0%` |
| **ECS Worker Task Def** | `marketflow-dev-worker:6` (`2048 CPU` / `12288 MB` RAM) |
| **Celery Task ID** | `3a26061c-9462-45b6-8c4b-da22d0c5a546` (`app.worker.execute_run_task`) |
| **DBM Report ID** | `440` (`email_dispatched=true` → `dalavoymanoj610@gmail.com`) |

---

## 4. 1M-Row Pipeline Waterfall Flowchart

```mermaid
flowchart TD
    IN["1. File Intake & Standardisation\n1,000,000 rows (90.52 MB)\n17:03:19 IST"] --> VAL["2. Client Rules Validation\nIn: 1,000,000 | Pass: 940,000 | Drop: 60,000\nVAL_AGE_OUT_OF_RANGE: 20k · VAL_JUNK_VALUE: 20k\nVAL_INVALID_ZIP: 10k · VAL_INVALID_STATE: 10k\n17:03:22 IST (+3s)"]
    VAL --> CASS["3. Address Hygiene (CASS)\nIn: 940,000 | Pass: 940,000 | Drop: 0\n17:03:52 IST (+30s)"]
    CASS --> NCOA["4. Post-Hygiene Audit (NCOA)\nIn: 940,000 | Pass: 940,000 | Drop: 0\n17:03:53 IST (+1s)"]
    NCOA --> SUPP["5. Regulatory State Suppression\nIn: 940,000 | Pass: 880,000 | Drop: 60,000\nSUPP_REGULATORY_STATE_EXCLUSION (NY, FL, MA)\n17:04:03 IST"]
    SUPP --> DEDUPE["6. Household & Individual Deduplication\nIn: 880,000 | Pass: 800,000 | Drop: 80,000\nDEDUPE_DUPLICATE: 40k · DEDUPE_HOUSEHOLD_MERGED: 40k\n17:04:01 IST"]
    DEDUPE --> SEL["7. Selection, Seed/Decoy QA & Tracking Key\nIn: 800,000 | Pass: 800,000 + 2 Seeds\nfinal_mail_file.csv (127.89 MB) · rejects_with_reasons.csv (44.17 MB)\n17:04:07 IST"]
    SEL --> DB["8. DB Persistence, AI Propensity, PDFs & SES Email\n800,002 Mailable · DBM Report #440\ncompliance_certificate.pdf · seed_decoy_qa_report.pdf\n17:08:13 IST (Total: 297.17s)"]
```

---

## 5. Exact Stage-by-Stage Results & Timing

### 5.1 Waterfall Counts & Reason Codes (from DBM Report `#440`)

| Step | Stage | Records In | Passed | Rejected | Status | Reason Breakdown |
|---:|---|---:|---:|---:|---|---|
| 1 | `intake` | `1,000,000` | `1,000,000` | `0` | `OK` | — |
| 2 | `validation` | `1,000,000` | `940,000` | `60,000` | `WARNING` (`6.00% >= 3.0%`) | `VAL_AGE_OUT_OF_RANGE`: `20,000`<br>`VAL_JUNK_VALUE`: `20,000`<br>`VAL_INVALID_ZIP`: `10,000`<br>`VAL_INVALID_STATE`: `10,000` |
| 3 | `postal_cass` | `940,000` | `940,000` | `0` | `OK` | — |
| 4 | `postal_ncoa` | `940,000` | `940,000` | `0` | `OK` | — |
| 5 | `suppression` | `940,000` | `880,000` | `60,000` | `OK` | `SUPP_REGULATORY_STATE_EXCLUSION`: `60,000` |
| 6 | `deduplication` | `880,000` | `800,000` | `80,000` | `WARNING` (`9.09% >= 5.0%`) | `DEDUPE_DUPLICATE`: `40,000`<br>`DEDUPE_HOUSEHOLD_MERGED`: `40,000` |
| 7 | `selection` | `800,000` | `800,000` | `0` | `OK` | — |
| **Total** | **Final Output (with 2 Seed/Decoy QA rows)** | **`1,000,000`** | **`800,002`** | **`200,000`** | **`COMPLETED`** | **80.0% Clean Mailable + 2 QA Seeds** |

### 5.2 Recorded AWS Timestamps (CloudWatch + S3 Checkpoints)

| Milestone | Timestamp (IST) | Elapsed | Artifact / Event |
|---|---|---:|---|
| Run Created (`QUEUED`) | `17:03:14.915` | `0.00s` | `POST /api/v1/runs/from-intake` (`run_id=467`) |
| Worker Received Task | `17:03:15.965` | `1.05s` | Celery `execute_run_task[3a26061c-...]` |
| `intake.parquet` written | `17:03:19` | `~4s` | `s3://marketflow-dev-outputs/checkpoints/17/467/intake.parquet` (`4.51 MB`) |
| `validation.parquet` written | `17:03:22` | `~7s` | `s3://marketflow-dev-outputs/checkpoints/17/467/validation.parquet` (`5.58 MB`) |
| `postal_cass.parquet` written | `17:03:52` | `~37s` | `s3://marketflow-dev-outputs/checkpoints/17/467/postal_cass.parquet` (`5.62 MB`) |
| `postal_ncoa.parquet` written | `17:03:53` | `~38s` | `s3://marketflow-dev-outputs/checkpoints/17/467/postal_ncoa.parquet` (`6.35 MB`) |
| `deduplication.parquet` written | `17:04:01` | `~46s` | `s3://marketflow-dev-outputs/checkpoints/17/467/deduplication.parquet` (`9.18 MB`) |
| `suppression.parquet` written | `17:04:03` | `~48s` | `s3://marketflow-dev-outputs/checkpoints/17/467/suppression.parquet` (`9.18 MB`) |
| `final_mail_file.csv` written | `17:04:05` | `~50s` | `s3://marketflow-dev-outputs/runs/17/467/final_mail_file.csv` (`127.89 MB`) |
| `rejects_with_reasons.csv` written | `17:04:07` | `~52s` | `s3://marketflow-dev-outputs/runs/17/467/rejects_with_reasons.csv` (`44.17 MB`) |
| PDFs + DBM Report + SES Email | `17:08:13.135` | **`297.17s`** | `seed_decoy_qa_report.pdf`, `compliance_certificate.pdf`, Celery `succeeded` |

---

## 6. AI & ML Scoring Summary (DBM Report `#440`)

- **Production Conversion Model (`marketflow-propensity-v1`):**
  - Evaluated Mailable Sample: `5,000`
  - Likely Converters: `5,000` (`HIGH` tier: `5,000`, `MEDIUM`: `0`, `LOW`: `0`)
  - Predicted Conversion Rate: **`87.95%`**
- **Experimental Beta Model (`HistGradientBoosting (US-State Beta)`):**
  - Threshold: `>= 25.0%`
  - Sample State Breakdown: `IL` (`86.3%`), `AZ` (`85.6%`), `AL` (`44.4%`), `AR` (`29.9%`), `AK` (`19.6%`)

---

## 7. Generated S3 Output Artifacts (`s3://marketflow-dev-outputs/`)

- `runs/17/467/final_mail_file.csv` — `127,889,363` bytes (`127.89 MB`)
- `runs/17/467/rejects_with_reasons.csv` — `44,174,953` bytes (`44.17 MB`)
- `runs/run_467/compliance_certificate.pdf` — `2,941` bytes
- `runs/run_467/seed_decoy_qa_report.pdf` — `1,760` bytes
- `checkpoints/17/467/{intake,validation,postal_cass,postal_ncoa,deduplication,suppression}.parquet`
