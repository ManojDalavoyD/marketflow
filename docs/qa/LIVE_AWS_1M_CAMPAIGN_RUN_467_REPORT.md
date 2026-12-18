<style>
  @page {
    size: A4;
    margin: 12mm 12mm 14mm 12mm;
  }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    color: #0f172a;
    line-height: 1.4;
    font-size: 9.4pt;
  }
  .hero-banner {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #1d4ed8 100%);
    color: #ffffff;
    padding: 15px 20px;
    border-radius: 10px;
    margin-bottom: 10px;
  }
  .hero-banner h1 {
    color: #ffffff;
    border: none;
    margin: 0 0 4px 0;
    padding: 0;
    font-size: 18pt;
  }
  .hero-banner code { background: rgba(255,255,255,0.18); color: #ffffff; padding: 1px 5px; border-radius: 4px; }
  .hero-meta {
    font-size: 8.6pt;
    color: #dbeafe;
  }
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin: 8px 0 12px 0;
  }
  .kpi-card {
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-top: 3px solid #2563eb;
    border-radius: 8px;
    padding: 7px 9px;
  }
  .kpi-label {
    font-size: 7.2pt;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #475569;
    font-weight: 700;
  }
  .kpi-val {
    font-size: 12pt;
    font-weight: 800;
    color: #0f172a;
    margin-top: 2px;
  }
  .diagram-box {
    background: #ffffff;
    border: 1.5px solid #cbd5e1;
    border-radius: 10px;
    padding: 8px 8px 4px 8px;
    margin: 6px 0 10px 0;
  }
  h2 {
    font-size: 13pt;
    color: #1e3a8a;
    border-left: 4px solid #2563eb;
    padding-left: 9px;
    margin-top: 6px;
    margin-bottom: 6px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 4px 0 9px 0;
    font-size: 8.3pt;
  }
  th {
    background-color: #1e3a8a;
    color: #ffffff;
    text-align: left;
    padding: 5px 7px;
    border: 1px solid #cbd5e1;
  }
  td {
    padding: 4px 7px;
    border: 1px solid #cbd5e1;
    vertical-align: top;
  }
  tr:nth-child(even) td {
    background-color: #f8fafc;
  }
  code {
    background: #f1f5f9;
    padding: 1px 3px;
    border-radius: 3px;
    font-size: 7.9pt;
  }
  .mermaid svg {
    width: 100% !important;
    max-width: 100% !important;
    max-height: 205px !important;
    height: auto !important;
    display: block;
    margin: 0 auto;
  }
  @media print {
    h1, h2, h3, h4 {
      break-after: avoid !important;
      page-break-after: avoid !important;
    }
    img, svg, table, thead, tbody, tr, pre, blockquote, .mermaid, .keep-together, .diagram-box, .kpi-grid, .hero-banner {
      break-inside: avoid !important;
      page-break-inside: avoid !important;
    }
  }
  .keep-together {
    break-inside: avoid !important;
    page-break-inside: avoid !important;
  }
  .page-break {
    page-break-after: always;
    break-after: page;
  }
</style>

<div class="hero-banner">
  <h1>MarketFlow — Live AWS 1,000,000-Row Execution Report (Job #467)</h1>
  <div class="hero-meta">
    <strong>Environment:</strong> AWS <code>ap-southeast-2</code> (Account <code>814389022130</code>) &nbsp;|&nbsp;
    <strong>Campaign:</strong> <code>ALLY_1M_DEMO_2026</code> &nbsp;|&nbsp;
    <strong>Date:</strong> 2026-12-16 (17:03–17:08 IST)
  </div>
</div>

<div class="kpi-grid">
  <div class="kpi-card">
    <div class="kpi-label">Input Volume</div>
    <div class="kpi-val">1,000,000 Rows</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">Core Polars Time</div>
    <div class="kpi-val">51.74 Seconds</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">Full E2E Celery</div>
    <div class="kpi-val">297.17s (4m 57s)</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">Final Mailable</div>
    <div class="kpi-val">800,002 (80.0%)</div>
  </div>
</div>

## 1. Campaign & Infrastructure Configuration

<div class="keep-together">

| Campaign Field | Configured Value | Job / Infra Parameter | Configured Value |
|---|---|---|---|
| **Campaign ID / Code** | `46` / `ALLY_1M_DEMO_2026` | **Job / Run ID** | `467` (`STATUS=COMPLETED`) |
| **Partner Bank** | `Ally Financial Inc. (ALLY, id=17)` | **Input File** | `ally_1000000_1m_80pct.csv` (`90.52 MB`) |
| **Product / Offer** | `WHOLE_LIFE` / `OFR_ALLY_1M_2026` | **Pipeline** | `ALLY Production Cross-Sell &amp; Seed QA (v3)` |
| **Spoken Key** | `SPK_ALLY_1M` | **Rule Overrides** | `max_mail_qty=1,000,000`, `stop_pct=25.0%` |
| **Target Volume / Budget** | `1,000,000` / `$650,000.00` (`$0.65`/pc) | **ECS Worker** | `marketflow-dev-worker:6` (`2 vCPU / 12 GB`) |
| **Allowed States** | `AK, AL, AR, AZ, CT, DE, GA, IL, MI, TX` | **Celery Task ID** | `3a26061c-9462-45b6-8c4b-da22d0c5a546` |
| **Post-Run Spend** | `$520,001.30` (`199,998` vol left) | **DBM Report ID** | `440` (`email_dispatched=true` via SES) |

</div>

<div class="page-break"></div>

## 2. 1,000,000-Row Pipeline Waterfall & Reason Codes

<div class="diagram-box keep-together">

```mermaid
flowchart LR
    IN["1. Intake\n1,000,000 rows\n(90.52 MB)"] --> VAL["2. Client Rules\n-60,000 (6.0%)\n940,000 pass"]
    VAL --> HYG["3-4. CASS & NCOA\n940,000 pass\n(0 drops)"]
    HYG --> SUPP["5. State Filter\n-60,000 (NY/FL/MA)\n880,000 pass"]
    SUPP --> DED["6. Deduplication\n-80,000 (9.09%)\n800,000 pass"]
    DED --> OUT["7. Output + 2 Seeds\n800,002 Mailable\n200,000 Rejected"]
```

</div>

### 2.1 Stage-by-Stage Counts & Rejection Reasons (DBM Report `#440`)

<div class="keep-together">

| Step | Pipeline Stage | In | Passed | Rejected | Tolerance Status | Exact Reason Code Breakdown |
|---:|---|---:|---:|---:|---|---|
| 1 | `intake` | `1,000,000` | `1,000,000` | `0` | `OK` | Validated UTF-8, 8 cols, SHA-256 unique |
| 2 | `validation` | `1,000,000` | `940,000` | `60,000` | `WARNING` (`6.0% >= 3.0%`) | `VAL_AGE_OUT_OF_RANGE`: `20k` · `VAL_JUNK_VALUE`: `20k` · `VAL_INVALID_ZIP`: `10k` · `VAL_INVALID_STATE`: `10k` |
| 3 | `postal_cass` | `940,000` | `940,000` | `0` | `OK` | USPS address standardization &amp; ZIP+4 enrichment |
| 4 | `postal_ncoa` | `940,000` | `940,000` | `0` | `OK` | National Change of Address mover check |
| 5 | `suppression` | `940,000` | `880,000` | `60,000` | `OK` | `SUPP_REGULATORY_STATE_EXCLUSION`: `60,000` (`NY`, `FL`, `MA`) |
| 6 | `deduplication` | `880,000` | `800,000` | `80,000` | `WARNING` (`9.09% >= 5.0%`) | `DEDUPE_DUPLICATE`: `40,000` · `DEDUPE_HOUSEHOLD_MERGED`: `40,000` |
| 7 | `selection` | `800,000` | `800,000` | `0` | `OK` | `TOP_PROPENSITY` + `2` FMG Seed/Decoy QA records injected |
| **Total** | **Final Mail Output** | **`1,000,000`** | **`800,002`** | **`200,000`** | **`COMPLETED`** | **`80.0%` Clean Mailable + `2` QA Seeds** |

</div>

<div class="page-break"></div>

## 3. Recorded AWS Timestamps, AI Scoring & S3 Artifacts

### 3.1 CloudWatch & S3 Checkpoint Execution Timeline

<div class="keep-together">

| Milestone | Timestamp (IST) | Elapsed | Recorded AWS Artifact / Log |
|---|---|---:|---|
| Run Created (`QUEUED`) | `17:03:14.915` | `0.00s` | `POST /api/v1/runs/from-intake` (`run_id=467`) |
| Celery Worker Received | `17:03:15.965` | `1.05s` | `execute_run_task[3a26061c-9462-45b6-8c4b-da22d0c5a546]` |
| `intake.parquet` &amp; `validation.parquet` | `17:03:19` – `17:03:22` | `~7s` | `4.51 MB` &amp; `5.58 MB` in `s3://marketflow-dev-outputs/checkpoints/17/467/` |
| `postal_cass.parquet` &amp; `postal_ncoa.parquet` | `17:03:52` – `17:03:53` | `~38s` | `5.62 MB` &amp; `6.35 MB` in `s3://marketflow-dev-outputs/checkpoints/17/467/` |
| `deduplication.parquet` &amp; `suppression.parquet` | `17:04:01` – `17:04:03` | `~48s` | `9.18 MB` &amp; `9.18 MB` in `s3://marketflow-dev-outputs/checkpoints/17/467/` |
| `final_mail_file.csv` &amp; `rejects_with_reasons.csv` | `17:04:05` – `17:04:07` | **`51.74s`** | `127.89 MB` (`800,002` rows) &amp; `44.17 MB` (`200,000` rows) |
| DB Lineage, AI, PDFs, DBM `#440` &amp; SES Email | `17:08:13.135` | **`297.17s`** | `compliance_certificate.pdf` (`2,941 B`), `seed_decoy_qa_report.pdf` (`1,760 B`) |

</div>

### 3.2 AI/ML Propensity Summary & Generated S3 Deliverables

<div class="keep-together">

| AI Engine / S3 Artifact | Verified Output / File Size |
|---|---|
| **`marketflow-propensity-v1`** | `evaluated_mailable_count=5,000` · `likely_converters=5,000` (`HIGH` tier) · **`87.95%` predicted rate** |
| **`HistGradientBoosting (US-State Beta)`** | State scores (`>= 25%` threshold): `IL` (`86.3%`), `AZ` (`85.6%`), `AL` (`44.4%`), `AR` (`29.9%`), `AK` (`19.6%`) |
| **Final Mail &amp; Rejects CSVs** | `runs/17/467/final_mail_file.csv` (`127.89 MB`) · `runs/17/467/rejects_with_reasons.csv` (`44.17 MB`) |
| **Compliance &amp; Seed QA PDFs** | `runs/run_467/compliance_certificate.pdf` (`2,941 B`) · `runs/run_467/seed_decoy_qa_report.pdf` (`1,760 B`) |

</div>
