<style>
  @page {
    size: A4;
    margin: 12mm 12mm 14mm 12mm;
  }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    color: #0f172a;
    line-height: 1.42;
    font-size: 9.6pt;
  }
  .hero-banner {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #1d4ed8 100%);
    color: #ffffff;
    padding: 16px 20px;
    border-radius: 10px;
    margin-bottom: 10px;
  }
  .hero-banner h1 {
    color: #ffffff;
    border: none;
    margin: 0 0 5px 0;
    padding: 0;
    font-size: 19pt;
  }
  .hero-meta {
    font-size: 8.8pt;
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
    font-size: 7.4pt;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #475569;
    font-weight: 700;
  }
  .kpi-val {
    font-size: 11.5pt;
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
    padding-left: 10px;
    margin-top: 8px;
    margin-bottom: 6px;
  }
  h3 {
    font-size: 10.5pt;
    color: #1e293b;
    margin-top: 8px;
    margin-bottom: 4px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 5px 0 9px 0;
    font-size: 8.4pt;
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
    font-size: 8.2pt;
  }
  .mermaid svg {
    width: 100% !important;
    max-width: 100% !important;
    max-height: 225px !important;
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
    <strong>Scope:</strong> Package Layout, Sequence Flows, Dual-RDS Schema, Polars Engine, Sandboxes, ML Features &amp; Security &nbsp;|&nbsp;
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

## 1. End-to-End Request & Async Execution Sequence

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

### 1.1 Backend & Frontend Codebase Module Map

<div class="keep-together">

| Module Path | Key Files | Low-Level Responsibility |
|---|---|---|
| `backend/app/api/routes/` | `runs.py`, `intake.py`, `campaigns.py`, `widgets.py`, `dbm.py`, `rules.py`, `approvals.py`, `suppression.py` | FastAPI routers, Pydantic validation, RBAC (`require_roles`), partner isolation (`check_partner_access`) |
| `backend/app/services/` | `run_service.py`, `sandbox_service.py`, `approval_service.py`, `certificate_service.py`, `dbm_service.py` | Visual-order orchestration, Parquet checkpoints, dry-run sandbox, Maker-Checker resume, PDF & SES |
| `backend/app/pipeline/` | `engine.py`, `reason_codes.py` | Vectorized Polars steps (`step_intake_and_map`, `step_validate`, `step_standardise_and_cass`, `step_ncoa`, `step_deduplicate`, `step_suppress`, `step_score_and_select`) |
| `backend/app/ml/` | `propensity.py`, `experimental_ml.py`, `anomaly_guardrail.py`, `fuzzy_cass.py` | Logistic propensity, `HistGradientBoosting`, `IsolationForest`, and `TF-IDF` fuzzy matcher |
| `backend/app/core/` | `config.py`, `security.py`, `pii.py` | Settings, JWT auth, Fernet PII encryption (`encrypt_pii`/`decrypt_pii`), role-based masking |
| `frontend/src/pages/` | `DashboardPage.tsx`, `IntakePage.tsx`, `UploadPage.tsx`, `PipelineDesignerPage.tsx`, `RunDetailPage.tsx`, `DbmReportsPage.tsx`, `CampaignsPage.tsx` | React 18 TypeScript pages, zoom/pan flowchart designer, paginated tables, CSV/PDF downloaders |

</div>

<div class="page-break"></div>

## 2. Database Schema & Dual-RDS Entity-Relationship Design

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

### 2.1 Primary CRM RDS (`marketflow-dev-pg`) vs. Acxiom RDS (`leadflow-db`)

<div class="keep-together">

| Table (`Database`) | Primary Columns & Constraints | Purpose |
|---|---|---|
| `users` (`CRM`) | `id`, `email (UQ)`, `hashed_password`, `role (Enum)`, `partner_ids (JSON)` | Authentication & 4-role partner-scoped RBAC |
| `partners` & `partner_layouts` (`CRM`) | `partner_id (FK)`, `column_map (JSON)`, `mandatory_source_columns`, `s3_landing_prefix` | Partner onboarding, column mapping, S3 auto-intake prefix |
| `campaigns` & `campaign_mailed_pool` (`CRM`) | `campaign_code (UQ)`, `product_code`, `start_date`, `end_date`, `target_mail_volume`, `control_holdout_pct`, `allowed_states` | Multi-wave volume caps, budget tracking, state allow-lists, holdouts |
| `widget_definitions` & `partner_pipelines` (`CRM`) | `key (UQ)`, `execution_mode (BUILTIN/PYTHON/SQL)`, `custom_code`, `nodes_json (JSON)`, `status (DRAFT/PUBLISHED)` | Widget catalog & versioned visual pipeline definitions |
| `runs` (`CRM`) | `id`, `partner_id (FK)`, `campaign_id (FK nullable)`, `pipeline_id (FK)`, `status`, `sha256_checksum`, `mail_output_key`, `rejects_output_key` | Master job state, S3 artifact keys, and tolerance pause state |
| `run_step_metrics` & `record_lineage` (`CRM`) | `run_id (FK)`, `step_order`, `in_count`, `passed_count`, `rejected_count`, `reason_counts`; `encrypted_first_name/address_1/dob`, `step_trail` | Per-widget waterfall metrics & Fernet-encrypted row-level audit trail |
| `dbm_job_reports` & `approval_requests` (`CRM`) | `stage_breakdown`, `ai_conversion_summary`, `experimental_ml_summary`, `verification_status`; `entity_type`, `status`, `requested_by`, `decided_by` | Automated DBM audit reports & two-person Maker-Checker approvals |
| `cass_address_ref`, `ncoa_movers_ref`, `suppression_lists`, `regulatory_exclusions`, `seed_decoy_ref` (`Acxiom`) | Standardized USPS streets/ZIP+4, mover pairs, DNC/deceased lists, state+product bans, FMG Seed addresses | External reference data merged with `marketflow-dev-reference` & `marketflow-dev-seed-decoy` S3 |

</div>

<div class="page-break"></div>

## 3. Polars Pipeline Internals, Checkpointing & Sandboxes

### 3.1 `execute_pipeline_for_run(...)` Execution Logic (`backend/app/services/run_service.py`)

<div class="keep-together">

| Execution Phase | Internal Function / Mechanism | Low-Level Behavior |
|---|---|---|
| **1. Intake & Guardrails** | `step_intake_and_map(...)` | Validates file extension, byte size, UTF-8/delimiter, SHA-256 duplicate guard (`REJECTED_AT_INTAKE`), maps source headers to canonical Polars `Utf8` columns |
| **2. Visual-Order Loop** | `for node in sorted(nodes_json, key=order)` | Iterates enabled nodes strictly by `order`. Nodes `1` & `2` are locked; nodes `3+` execute in exact user-arranged order |
| **3. Rules & Hygiene** | `step_validate`, `step_standardise_and_cass`, `step_ncoa` | Vectorized Polars regex/range checks (`VAL_*`), USPS suffix/ZIP+4 standardization against Acxiom + S3 `cass/`, mover updates from `ncoa/` |
| **4. Match, Split & Suppress** | `step_suppress`, `step_deduplicate` | Enforces regulatory exclusions (`SUPP_REGULATORY_STATE_EXCLUSION`), campaign `allowed_states`, global/client CRM suppressions, and `STRICT` (`1-Mail-Per-Roof`) or relaxed dedupe (`DEDUPE_*`) |
| **5. Tolerance Circuit Breaker** | `evaluate_step_tolerance(...)` | Computes `rejected_pct = rejected / in_count * 100`. `>= warn_pct` sets `WARNING`; `>= stop_pct` saves checkpoint & pauses run (`NEEDS_REVIEW`) |
| **6. Parquet Checkpoints** | `checkpoints/{partner_id}/{run_id}/{step}.parquet` | Written to `marketflow-dev-outputs`; allows Maker-Checker resume or `retry_failed_run` without re-running prior stages |
| **7. Selection, Seeds & Outputs** | `step_score_and_select`, `certificate_service.py` | Applies `control_holdout_pct`, injects FMG Seed/Decoy rows (`RDS + S3`), caps at `max_mail_qty` (`TOP_PROPENSITY`), exports CSVs (`sep=','` or `'|'`) & PDFs |

</div>

### 3.2 Custom Widget Sandboxes (`widgets.py` & `run_service.py`)

<div class="keep-together">

| Sandbox Mode | Author-Time Validation (`/api/v1/widgets/validate-code`) | Runtime Execution (`_run_custom_widgets_for_stage`) |
|---|---|---|
| **`PYTHON`** | Parses `ast.parse(code)`. Permits **only** imports `{polars, re, math, datetime}`. Blocks `eval`, `exec`, `open`, `__import__`, `compile`. Verifies `def transform(...)` | Compiles with restricted `__builtins__` (`len`, `int`, `str`, `float`, `bool`, `min`, `max`, `dict`, `list`, `set`, `tuple`, `range`, `enumerate`, `abs`, `round`, `isinstance`) + `_safe_import`; passes `(df, merged_settings, csi_flags)` |
| **`SQL`** | Normalizes SQL uppercase; blocks DDL/DML (`DROP`, `DELETE`, `TRUNCATE`, `ALTER`, `UPDATE`, `INSERT`, `GRANT`, `REVOKE`); requires `SELECT` or `WITH` | Executes via `db.execute(text(raw_sql), sql_params)` binding `:partner_id`, `:product_code`, `:campaign_code` + widget settings |

</div>

<div class="page-break"></div>

## 4. API Contracts, AI/ML Schemas & Cryptography

### 4.1 Core REST API Contracts (`backend/app/api/routes/`)

<div class="keep-together">

| Endpoint | Method | Auth Roles | Request / Query Contract | Response / Behavior |
|---|---|---|---|---|
| `/api/v1/intake/check` | `POST` | `ADMIN`, `DATA_OPS` | Multipart `partner_id`, `campaign_code`, `file` | Runs pre-check gate, stages file in S3 `landing`, returns `IntakeCheckResponse` |
| `/api/v1/runs/from-intake` | `POST` | `ADMIN`, `DATA_OPS` | Form `intake_check_id`, `pipeline_id`, `job_rule_set_json`, `run_async` | Creates `Run`, dispatches Celery task (`201 QUEUED`) |
| `/api/v1/runs` | `GET` | All 4 Roles | `?partner_id=&status=QUEUED\|RUNNING\|ACTIVE_QUEUE&limit=` | Returns partner-scoped runs + `step_metrics` |
| `/api/v1/runs/{id}/download/{type}` | `GET` | All 4 Roles | `type` in `{mail, rejects, certificate, seed-decoy-qa.pdf, mid-layer-report}` | Streams CSV (with role PII masking; O(1) raw return for `ADMIN`/`DATA_OPS`) or PDF |
| `/api/v1/campaigns` | `POST`/`DELETE` | `ADMIN`, `DATA_OPS` | `CampaignCreate` (`end_date >= start_date`); `DELETE /{id}` | Creates campaign or safely deletes while unlinking `runs.campaign_id` |
| `/api/v1/rules/sandbox` | `POST` | `ADMIN`, `DATA_OPS`, `ANALYST` | `{run_id, draft_config, draft_tolerances}` | Dry-runs pipeline without DB mutation (`IntakeError` → `HTTP 400`) |
| `/api/v1/dbm/reports` | `GET` | All 4 Roles | `?partner_code=&verification_status=&search=` | Lists DBM reports + AI summaries & masked predictions |

</div>

### 4.2 AI/ML Feature Schemas & PII Cryptography (`app/core/pii.py`)

<div class="keep-together">

| Component | Exact Input Features / Keys | Output & Security Guarantee |
|---|---|---|
| **`marketflow-propensity-v1`** | DPV confirmation, address stability, propensity score, age segment (`35–54` prime, `55+`) | `conversion_probability`, `conversion_tier` (`HIGH`/`MEDIUM`/`LOW`), `ai_rationale` |
| **`HistGradientBoosting`** | `State` (one-hot US state) + `Age` (derived from `date_of_birth`) | `ml_probability`, `ml_likely` (`>= 25%` threshold), `ml_reason` (`400k` rows, `ROC-AUC = 0.8443`) |
| **`IsolationForest` & `TF-IDF`** | Row token/ZIP/DOB anomaly features; raw street string vs `691` CASS rows | Flags `AI_ANOMALY_RISK_HIGH` (`F1 = 0.9524`); repairs street typos (`92.5%` accuracy) |
| **Fernet PII & Masking** | `PII_ENCRYPTION_KEY` (AES-128-CBC + HMAC-SHA256) | `ADMIN`/`DATA_OPS`: unmasked; `ANALYST`/`READ_ONLY`: `J***`, `*** MAIN ST`, `****-**-12` |

</div>
