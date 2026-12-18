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
    padding: 14px 18px;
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
    margin: 8px 0 10px 0;
  }
  .kpi-card {
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-top: 3px solid #2563eb;
    border-radius: 8px;
    padding: 6px 8px;
  }
  .kpi-label {
    font-size: 7.2pt;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #475569;
    font-weight: 700;
  }
  .kpi-val {
    font-size: 11pt;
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
    font-size: 12.8pt;
    color: #1e3a8a;
    border-left: 4px solid #2563eb;
    padding-left: 9px;
    margin-top: 6px;
    margin-bottom: 6px;
  }
  h3 {
    font-size: 10.2pt;
    color: #1e293b;
    margin-top: 7px;
    margin-bottom: 4px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 4px 0 8px 0;
    font-size: 8.1pt;
  }
  th {
    background-color: #1e3a8a;
    color: #ffffff;
    text-align: left;
    padding: 4px 6px;
    border: 1px solid #cbd5e1;
  }
  td {
    padding: 3.5px 6px;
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
    font-size: 7.8pt;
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
  <h1>MarketFlow — Low-Level Design (LLD)</h1>
  <div class="hero-meta">
    <strong>Scope:</strong> Package Layout, Workflows, 20-Widget Specs, State Machines, Dual-RDS Schema, API Contracts, ML &amp; Security &nbsp;|&nbsp;
    <strong>Repo:</strong> github.com/ManojDalavoyD/marketflow
  </div>
</div>

<div class="kpi-grid">
  <div class="kpi-card">
    <div class="kpi-label">Widgets &amp; Nodes</div>
    <div class="kpi-val">18 Core + 2 Beta</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">ORM Entities</div>
    <div class="kpi-val">13+ Tables (PG16)</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">ML &amp; AI Stack</div>
    <div class="kpi-val">4 Trained Models</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">Security</div>
    <div class="kpi-val">4-Role RBAC + AES</div>
  </div>
</div>

## 1. End-to-End Request & Async Celery Execution Sequence

<div class="diagram-box keep-together">

```mermaid
sequenceDiagram
    participant UI as React SPA
    participant API as FastAPI (:8000)
    participant S3 as Amazon S3
    participant RDS as CRM RDS
    participant RD as ElastiCache Redis
    participant WRK as Celery + Polars
    participant ACX as Acxiom RDS

    UI->>API: POST /api/v1/runs/upload (CSV + pipeline_id)
    API->>S3: Put raw CSV (marketflow-dev-raw)
    API->>RDS: Insert Run (status=QUEUED)
    API->>RD: execute_run_task.delay(run.id)
    API-->>UI: 201 Created (QUEUED)
    RD->>WRK: ForkPoolWorker dequeues run.id
    WRK->>ACX: Load CASS, NCOA, Suppressions, Seeds
    WRK->>S3: Write stage .parquet + mail/reject CSVs + PDFs
    WRK->>RDS: Save step_metrics, record_lineage, dbm_job_reports (COMPLETED)
```

</div>

### 1.1 Codebase Package & Responsibility Matrix

<div class="keep-together">

| Module Path | Key Files | Low-Level Responsibility |
|---|---|---|
| `backend/app/api/routes/` | `runs.py`, `intake.py`, `campaigns.py`, `widgets.py`, `dbm.py`, `rules.py`, `approvals.py`, `suppression.py` | FastAPI routers, Pydantic schemas, JWT/RBAC (`require_roles`), partner isolation (`check_partner_access`) |
| `backend/app/services/` | `run_service.py`, `sandbox_service.py`, `approval_service.py`, `certificate_service.py`, `dbm_service.py`, `storage.py` | Visual-order pipeline loop, Parquet checkpoints, dry-run sandbox, Maker-Checker resume, PDF & SES, S3/Local storage |
| `backend/app/pipeline/` | `engine.py`, `reason_codes.py` | Vectorized Polars steps (`step_intake_and_map`, `step_validate`, `step_standardise_and_cass`, `step_ncoa`, `step_deduplicate`, `step_suppress`, `step_score_and_select`) |
| `backend/app/ml/` | `propensity.py`, `experimental_ml.py`, `anomaly_guardrail.py`, `fuzzy_cass.py` | Logistic propensity, `HistGradientBoosting`, `IsolationForest`, and `TF-IDF` fuzzy matcher |
| `backend/app/core/` | `config.py`, `security.py`, `pii.py` | Environment config, JWT tokens, Fernet PII encryption (`encrypt_pii`/`decrypt_pii`), role-based masking |
| `frontend/src/pages/` | `DashboardPage.tsx`, `IntakePage.tsx`, `UploadPage.tsx`, `PipelineDesignerPage.tsx`, `RunDetailPage.tsx`, `DbmReportsPage.tsx`, `CampaignsPage.tsx` | React 18 TypeScript SPA, zoom/pan flowchart designer, paginated tables, CSV/PDF downloaders |

</div>

<div class="page-break"></div>

## 2. Complete 20-Widget Execution & Reason-Code Matrix

Every widget in `sorted(nodes_json, key=order)` operates on the in-memory Polars `DataFrame` (`df`). Nodes `1` and `2` are locked at Stage 1; nodes `3–20` plus custom `PYTHON`/`SQL` widgets execute in exact visual order.

<div class="keep-together">

| Order | Widget Key | Stage | Mode | Input / Output &amp; Key Reason Codes |
|---:|---|---|---|---|
| 1 | `file_upload` | 1. Intake | `BUILTIN` | Checks extension, size, UTF-8/delimiter, SHA-256 duplicate (`INTAKE_*` → `REJECTED_AT_INTAKE`) |
| 2 | `file_standardisation` | 1. Intake | `BUILTIN` | Maps partner headers via `PartnerLayout.column_map` to canonical `Utf8` fields |
| 3 | `client_rules` | 2. Rules | `BUILTIN` | Validates required cols, ZIP5, US state, age range, junk tokens (`VAL_INVALID_ZIP`, `VAL_INVALID_STATE`, `VAL_AGE_OUT_OF_RANGE`, `VAL_JUNK_VALUE`) |
| 4 | `address_hygiene` | 2. Rules | `BUILTIN` | USPS CASS standardization (`PINE RD`, `ZIP+4`, `dpv_confirmed`) from Acxiom RDS + S3 `cass/` |
| 5 | `post_hygiene_audit` | 2. Rules | `BUILTIN` | NCOA mover address updates (`ncoa_updated`) from Acxiom RDS + S3 `ncoa/` |
| 6 | `media_link` | 3. Linking | `BUILTIN` | Attaches creative/offer metadata (`offer_code`) from active campaign |
| 7 | `universe_assembly` | 3. Linking | `BUILTIN` | Combines intake pool with campaign universe context |
| 8 | `member_match` | 4. Match | `BUILTIN` | Matches incoming rows against Company CRM customer table (`is_existing_customer`) |
| 9 | `prospect_member_split` | 4. Match | `BUILTIN` | Filters `ALL`, `PROSPECT_ONLY`, or `MEMBER_ONLY` (`SUPP_EXISTING_CUSTOMER`) |
| 10 | `global_drops` | 5. Suppress | `BUILTIN` | Drops DNC, deceased, and opt-out records from Acxiom global suppression (`SUPP_GLOBAL_*`) |
| 11 | `state_filter` | 5. Suppress | `BUILTIN` | Enforces regulatory exclusions + campaign `allowed_states` (`SUPP_REGULATORY_STATE_EXCLUSION`) |
| 12 | `deduplication` | 5. Suppress | `BUILTIN` | `STRICT` (`1-Mail-Per-Roof`) or relaxed individual dedupe (`DEDUPE_DUPLICATE`, `DEDUPE_HOUSEHOLD_MERGED`) |
| 13 | `client_suppression` | 5. Suppress | `BUILTIN` | Applies JIT CRM & prior-responder suppression (`SUPP_PRIOR_RESPONDER`, `SUPP_CLIENT_*`) |
| 14 | `sd_file_build` | 6. Selection | `BUILTIN` | Injects FMG Seed/Decoy QA postal addresses from RDS + S3 `marketflow-dev-seed-decoy` |
| 15 | `selection` | 6. Selection | `BUILTIN` | Applies `control_holdout_pct`, scores propensity, caps at `max_mail_qty` (`SEL_OVER_CAP`, `SEL_CONTROL_HOLDOUT`) |
| 16 | `spoken_key` | 6. Selection | `BUILTIN` | Generates unique tracking key (`MF-000001`, `campaign.spoken_key`) |
| 17 | `fulfilment_qc` | 7. Output | `BUILTIN` | Final postal & completeness QC before print shop export |
| 18 | `letter_shop_output` | 7. Output | `BUILTIN` | Writes `final_mail_file.csv` (`sep=','` or `'|'`), `rejects_with_reasons.csv`, PDFs, DBM report |
| 19 | `ai_anomaly_guardrail` | 1. Intake | `BETA AI` | `IsolationForest` flags synthetic/bot batches (`AI_ANOMALY_RISK_HIGH`) |
| 20 | `ai_fuzzy_cass` | 2. Rules | `BETA AI` | `TF-IDF` Cosine Similarity repairs misspelled street names/suffixes (`92.5%` accuracy) |

</div>

<div class="page-break"></div>

## 3. Workflow 1: Maker-Checker Tolerance Breach & Checkpoint Resume

<div class="diagram-box keep-together">

```mermaid
flowchart LR
    RUN["Stage Execution\n(e.g. Client Rules)"] --> CHK{"rejected_pct\n>= stop_pct?"}
    CHK -->|No| NEXT["Next Visual Node\n(Save .parquet)"]
    CHK -->|Yes| PAUSE["Pause Run: NEEDS_REVIEW\nSave Stage Parquet + Notify"]
    PAUSE --> OPS["DATA_OPS Reviews /runs/:id"]
    OPS -->|Reject| REJ["REJECTED_BY_REVIEW\nEmail Partner"]
    OPS -->|Request Override| APP["Pending in /approvals\n(Maker-Checker Gate)"]
    APP -->|Second-Person ADMIN Approves| RES["Load Parquet Checkpoint\nResume Remaining Nodes -> COMPLETED"]
```

</div>

### 3.1 `RunStatusEnum` State Machine & Transition Rules

<div class="keep-together">

| From State | Trigger / Condition | To State | Actor / Service |
|---|---|---|---|
| `QUEUED` | Celery `ForkPoolWorker` dequeues `execute_run_task(run_id)` | `RUNNING` | `app/worker.py` |
| `RUNNING` | Intake fails format, UTF-8, mandatory columns, or SHA-256 duplicate | `REJECTED_AT_INTAKE` | `step_intake_and_map` |
| `RUNNING` | Any stage breaches configured `stop_pct` tolerance threshold | `NEEDS_REVIEW` | `evaluate_step_tolerance` |
| `NEEDS_REVIEW` | `DATA_OPS` selects **Reject File & Email Partner** | `REJECTED_BY_REVIEW` | `runs.py` (`POST /review`) |
| `NEEDS_REVIEW` | `DATA_OPS` requests override → **different `ADMIN`** approves in `/approvals` | `RUNNING` → `COMPLETED` | `approval_service.py` |
| `RUNNING` | Unhandled worker/DB error (retriable from latest S3 `.parquet` checkpoint) | `FAILED` | `retry_failed_run` |
| `RUNNING` | All visual-order widgets finish + CSVs/PDFs/DBM report persisted | `COMPLETED` | `run_service.py` |

</div>

### 3.2 Custom Widget Sandboxes (`widgets.py` & `run_service.py`)

<div class="keep-together">

| Sandbox Mode | Author-Time Validation (`/api/v1/widgets/validate-code`) | Runtime Execution (`_run_custom_widgets_for_stage`) |
|---|---|---|
| **`PYTHON`** | Parses `ast.parse(code)`. Permits **only** `{polars, re, math, datetime}`. Blocks `eval`, `exec`, `open`, `__import__`, `compile`. Verifies `def transform(...)` | Restricted `__builtins__` + `_safe_import`; executes `transform(df, merged_settings, csi_flags)` in memory and tracks dropped `source_row_id`s |
| **`SQL`** | Normalizes uppercase SQL; blocks `DROP`, `DELETE`, `TRUNCATE`, `ALTER`, `UPDATE`, `INSERT`, `GRANT`, `REVOKE`; requires `SELECT` or `WITH` | Executes `db.execute(text(raw_sql), sql_params)` binding `:partner_id`, `:product_code`, `:campaign_code` + settings |

</div>

<div class="page-break"></div>

## 4. Workflow 2: S3 Auto-Intake & Rules Sandbox Dry-Run

<div class="diagram-box keep-together">

```mermaid
flowchart LR
    DROP["Partner Drops CSV\ns3://landing/partners/{code}/inbox/"] --> SQS["SQS Event\n(s3-intake-events)"]
    SQS --> BEAT["Celery Beat\nPolls Every 60s"]
    BEAT --> AUTO["Resolve Partner + Active Pipeline\nCreate QUEUED Run -> Redis"]
    AUTO --> WRK["Celery Worker\nExecutes Visual Pipeline"]
    SB["Rules Sandbox (/rules)\nDraft Config + run_id"] -.->|"Read-Only Dry-Run\nNo DB/S3 Mutation"| SIM["In-Memory Polars Sim\nCompare Current vs Draft"]
```

</div>

### 4.1 Dual Intake Paths vs. Rules Sandbox Comparison

<div class="keep-together">

| Workflow | Trigger Path | Storage & Audit Behavior | Guardrails |
|---|---|---|---|
| **UI Staged Intake** | `/intake` → `POST /api/v1/intake/check` → `/upload` → `POST /api/v1/runs/from-intake` | Stages file in `intake_staged/`, validates layout mapping, creates `Run` | Enforces 48h expiry, SHA-256 duplicate check, active campaign filter |
| **S3 Auto-Intake** | Partner drops CSV to `s3://marketflow-dev-landing/partners/{code}/inbox/` | SQS → Beat (`consume_sqs_intake_task`) → Celery `execute_run_task` | Ignores non-inbox prefixes; uses partner's published pipeline & active layout |
| **Rules Sandbox** | `/rules` → `POST /api/v1/rules/sandbox` (`run_id`, `draft_config`, `draft_tolerances`) | Reads immutable raw CSV from S3 `raw` and simulates full waterfall | Zero DB/S3 writes; `IntakeError` returns clean `HTTP 400 Bad Request` |

</div>

### 4.2 Stage-by-Stage S3 Output & Checkpoint Layout (`marketflow-dev-outputs`)

<div class="keep-together">

| S3 Key Pattern | Format | Contents & Retention Role |
|---|---|---|
| `checkpoints/{partner_id}/{run_id}/{step}.parquet` | Apache Parquet | Intermediate stage DataFrame snapshots for Maker-Checker resume & retry |
| `runs/{partner_id}/{run_id}/final_mail_file.csv` | CSV / Pipe-Delimited | Final mailable records + USPS ZIP+4 + Spoken Key + Offer Code + Seeds |
| `runs/{partner_id}/{run_id}/rejects_with_reasons.csv` | CSV | All dropped records tagged with exact `reject_reason_code` & stage |
| `runs/run_{run_id}/compliance_certificate.pdf` | PDF (`fpdf2`) | Signed job summary, AI propensity stats, waterfall, and postal attestation |
| `runs/run_{run_id}/seed_decoy_qa_report.pdf` | PDF (`fpdf2`) | FMG Seed/Decoy QA injection verification & Acxiom filtering ratio report |

</div>

<div class="page-break"></div>

## 5. Database Schema (Dual-RDS ER Design & Table Specs)

<div class="diagram-box keep-together">

```mermaid
erDiagram
    PARTNERS ||--o{ PARTNER_LAYOUTS : owns
    PARTNERS ||--o{ PARTNER_PIPELINES : configures
    PARTNERS ||--o{ CAMPAIGNS : scopes
    PARTNERS ||--o{ RUNS : submits
    CAMPAIGNS ||--o{ RUNS : tracks
    CAMPAIGNS ||--o{ CAMPAIGN_MAILED_POOL : pools
    RUNS ||--o{ RUN_STEP_METRICS : records
    RUNS ||--o{ RECORD_LINEAGE : traces
    RUNS ||--o| DBM_JOB_REPORTS : summarizes
    RUNS ||--o{ APPROVAL_REQUESTS : governs
```

</div>

### 5.1 Dual-RDS PostgreSQL 16 Table Specifications

<div class="keep-together">

| Table (`RDS Instance`) | Key Columns & Foreign Keys | Purpose & Cardinality |
|---|---|---|
| `users` (`CRM`) | `id (PK)`, `email (UQ)`, `hashed_password`, `role (Enum)`, `partner_ids (JSON)` | User accounts & partner-scoped RBAC |
| `partners` & `partner_layouts` (`CRM`) | `partner_id (FK)`, `column_map (JSON)`, `mandatory_source_columns`, `s3_landing_prefix`, `is_active` | Partner bank registry, active CSV/XLSX layouts, S3 inbox prefix |
| `campaigns` & `campaign_mailed_pool` (`CRM`) | `campaign_code (UQ)`, `partner_id (FK)`, `product_code`, `start_date`, `end_date`, `target_mail_volume`, `control_holdout_pct`, `allowed_states` | Multi-wave campaign caps, budget (`$0.65`/pc), state allow-lists, cross-wave dedupe pool |
| `widget_definitions` & `partner_pipelines` (`CRM`) | `key (UQ)`, `execution_mode`, `custom_code`, `nodes_json (JSON)`, `version`, `status (DRAFT/PUBLISHED/ARCHIVED)` | Builtin/Beta/Custom widget registry & versioned visual pipelines |
| `runs` (`CRM`) | `id (PK)`, `partner_id (FK)`, `campaign_id (FK nullable)`, `pipeline_id (FK)`, `status`, `sha256_checksum`, `mail_output_key`, `rejects_output_key` | Master job tracking, S3 artifact pointers, tolerance pause state |
| `run_step_metrics` & `record_lineage` (`CRM`) | `run_id (FK)`, `step_order`, `in_count`, `passed_count`, `rejected_count`, `reason_counts`; `encrypted_first_name/address_1/dob`, `step_trail` | Per-widget waterfall metrics & Fernet-encrypted row-level audit trail |
| `dbm_job_reports` & `approval_requests` (`CRM`) | `stage_breakdown`, `ai_conversion_summary`, `experimental_ml_summary`, `verification_status`; `entity_type`, `status`, `requested_by`, `decided_by` | DBM reporting portal, AI summaries & two-person Maker-Checker records |
| `cass_address_ref`, `ncoa_movers_ref`, `suppression_lists`, `regulatory_exclusions`, `seed_decoy_ref` (`Acxiom`) | Standardized USPS streets/ZIP+4, mover pairs, DNC/deceased lists, state+product bans, FMG Seed addresses | External Acxiom RDS (`leadflow-db`) merged at runtime with `marketflow-dev-reference` & `marketflow-dev-seed-decoy` S3 |

</div>

<div class="page-break"></div>

## 6. REST API Contracts, AI/ML Schemas & PII Cryptography

### 6.1 Core REST API Contracts (`backend/app/api/routes/`)

<div class="keep-together">

| Endpoint | Method | Permitted Roles | Request Contract | Response / Key Behavior |
|---|---|---|---|---|
| `/api/v1/intake/check` | `POST` | `ADMIN`, `DATA_OPS` | Multipart `partner_id`, `campaign_code`, `file` | Pre-checks file, stages in S3 `landing`, returns `IntakeCheckResponse` |
| `/api/v1/runs/from-intake` | `POST` | `ADMIN`, `DATA_OPS` | Form `intake_check_id`, `pipeline_id`, `job_rule_set_json`, `run_async` | Creates `Run`, dispatches Celery task (`201 QUEUED`) |
| `/api/v1/runs` | `GET` | All 4 Roles | `?partner_id=&status=QUEUED\|RUNNING\|ACTIVE_QUEUE&limit=` | Returns partner-scoped runs + `step_metrics` |
| `/api/v1/runs/{id}/download/{type}` | `GET` | All 4 Roles | `type` in `{mail, rejects, certificate, seed-decoy-qa.pdf, mid-layer-report}` | Streams CSV (role PII masked; O(1) raw for `ADMIN`/`DATA_OPS`) or PDF |
| `/api/v1/lineage` | `GET` | All 4 Roles | `?run_id=&final_status=MAILABLE\|REJECTED&limit=200` | Returns paginated, role-masked `RecordLineageResponse` |
| `/api/v1/campaigns` | `POST`/`DELETE` | `ADMIN`, `DATA_OPS` | `CampaignCreate` (`end_date >= start_date`); `DELETE /{id}` | Creates campaign or safely deletes while unlinking `runs.campaign_id` |
| `/api/v1/rules/sandbox` | `POST` | `ADMIN`, `DATA_OPS`, `ANALYST` | `{run_id, draft_config, draft_tolerances}` | Dry-runs pipeline without DB mutation (`IntakeError` → `HTTP 400`) |
| `/api/v1/dbm/reports` | `GET` | All 4 Roles | `?partner_code=&verification_status=&search=` | Lists DBM reports + AI summaries & masked predictions |

</div>

### 6.2 AI/ML Feature Schemas & Fernet PII Masking Matrix (`app/core/pii.py`)

<div class="keep-together">

| Model / Security Component | Input Features / Fields | Output Schema & Threshold / Masking Rule |
|---|---|---|
| **`marketflow-propensity-v1`** | DPV confirmation, address stability, propensity score, age segment (`35–54` prime, `55+`) | `conversion_probability`, `conversion_tier` (`HIGH`/`MEDIUM`/`LOW`), `ai_rationale` |
| **`HistGradientBoosting`** | `State` (US state) + `Age` (derived from `date_of_birth`), `400k` training rows | `ml_probability`, `ml_likely` (`>= 25%` threshold), `ml_reason` (`ROC-AUC = 0.8443`, `Acc = 0.7817`) |
| **`IsolationForest` & `TF-IDF`** | Token/ZIP/DOB anomaly features (`5k+1k` rows); raw street vs `691` CASS rows | `AI_ANOMALY_RISK_HIGH` (`F1 = 0.9524`); fuzzy street repair (`185/200 = 92.5%`) |
| **Fernet PII Encryption** | `first_name`, `last_name`, `address_line_1`, `dob` (`PII_ENCRYPTION_KEY`) | AES-128-CBC + HMAC-SHA256 encrypted at rest in `record_lineage` |
| **Role-Based Masking** | `ADMIN` & `DATA_OPS` vs `ANALYST` & `READ_ONLY` | Unmasked for `ADMIN`/`DATA_OPS`; `J***`, `*** MAIN ST`, `****-**-12` for `ANALYST`/`READ_ONLY` |

</div>
