<style>
  @page {
    size: A4;
    margin: 16mm 14mm;
  }
  @media print {
    h1, h2, h3 {
      break-after: avoid;
      page-break-after: avoid;
    }
    table, pre, blockquote, .mermaid, .keep-together {
      break-inside: avoid;
      page-break-inside: avoid;
    }
    tr {
      break-inside: avoid;
      page-break-inside: avoid;
    }
  }
  .page-break {
    page-break-after: always;
    break-after: page;
  }
</style>

# MarketFlow — Project Deliverables & Verification Summary

**Project:** MarketFlow (LBG Direct Mail Operations & Governance Platform)  
**Repository:** https://github.com/ManojDalavoyD/marketflow (`dev` & `main` branches synced)  
**Date:** December 18, 2026  

---

## 1. Executive Summary & Core Deliverables

MarketFlow is an enterprise Direct Mail Operations platform built to ingest, validate, standardize (CASS/NCOA), deduplicate, suppress, score with AI/ML, and govern multi-bank direct-mail campaigns at up to **1,000,000+ rows per job**.

<div class="keep-together">

| Deliverable Area | Artifact / Implementation | Status |
|---|---|---|
| **Backend API & Pipeline Engine** | FastAPI + Polars + SQLAlchemy (`backend/app/`) | Delivered & Verified |
| **Async Distributed Workers** | Celery + ElastiCache Redis + SQS Beat Poller (`backend/app/worker.py`) | Delivered & Verified |
| **Frontend Web Application** | React 18 + TypeScript + Vite SPA (`frontend/src/`) | Delivered & Verified |
| **Cloud Infrastructure (IaC)** | Terraform AWS Stack (`infra/terraform/`) in `ap-southeast-2` | Delivered (Torn down post-verification to save credits) |
| **AI & ML Engines** | 4 Trained/Calibrated Models (`backend/app/ml/`) | Delivered & Retrained |
| **1M-Row Live AWS Benchmark** | Campaign `ALLY_1M_DEMO_2026` / Job `#467` | Completed (`51.74s` Polars / `297.17s` E2E) |
| **Automated QA Suites** | 300 Playwright E2E Tests + 100+ `pytest` Tests | Delivered & Verified |
| **Documentation & Demo Packs** | Architecture, ML, User Manual, Deployment, 10-Bank & Live CSVs | Delivered & Synced |

</div>

<div class="page-break"></div>

## 2. Application & Functional Deliverables

### 2.1 Core Platform Capabilities (`frontend/src/pages/` & `backend/app/api/routes/`)

<div class="keep-together">

| Module / Page | Delivered Capabilities | Key File(s) |
|---|---|---|
| **Jobs Overview (`/`)** | Live KPI cards, partner error-rate trends, search/date filters, `QUEUED`, `RUNNING`, `ACTIVE_QUEUE`, `COMPLETED`, `NEEDS_REVIEW`, `FAILED` filters, pagination | `DashboardPage.tsx`, `runs.py` |
| **File Intake (`/intake`)** | Pre-check gate (format, size, UTF-8, SHA-256 duplicate guard), AI Auto-Map Columns, Target Campaign (active-only per bank), S3 staging | `IntakePage.tsx`, `intake.py` |
| **New Job (`/upload`)** | Bank-scoped active campaign dropdown, customer/responder suppression toggles, direct link passing `?partner_id=` to Pipeline Designer | `UploadPage.tsx`, `runs.py` |
| **Pipeline Designer (`/pipeline-designer`)** | 100% node-by-node visual execution (`for node in sorted(nodes_json, key=order)`), locked Intake nodes (`1` & `2`), Skip/Move/Settings, Validate/Draft/Publish | `PipelineDesignerPage.tsx`, `widgets.py` |
| **Widget Registry (`/widgets`)** | 18 core builtin widgets + 2 Beta AI widgets + Custom Python (AST-sandboxed `transform(df, settings)`) & SQL (`SELECT`/`WITH`-only) widgets + Archive/Delete | `WidgetsPage.tsx`, `run_service.py` |
| **Campaigns (`/campaigns`)** | Managed campaigns with Start/End date guard (`End >= Start`), budget, `$0.65` cost/piece, control holdout %, licensed states, Active-only view, Pause/Activate, Delete | `CampaignsPage.tsx`, `campaigns.py` |
| **Run Detail (`/runs/:id`)** | Hygiene Diff Banner (Raw vs USPS ZIP+4), Pipeline Execution Map, 25-row paginated Customer Records (`All`, `Accepted`, `Rejected`, `Transformed`, `AI`), CSV & PDF downloads | `RunDetailPage.tsx`, `certificate_service.py` |
| **Maker-Checker (`/approvals`)** | Tolerance threshold pause (`NEEDS_REVIEW`) requiring second-person override approval before checkpoint resume | `ApprovalsPage.tsx`, `approval_service.py` |
| **DBM Reports (`/dbm-reports`)** | Search & verification status filter, acceptance/cost KPI strip, quick CSV/PDF exports, paginated AI & ML predictions, SES email dispatch | `DbmReportsPage.tsx`, `dbm.py` |
| **Rules & Sandbox (`/rules`)** | Dry-run draft rules/thresholds against completed runs without mutating DB or S3 outputs (`IntakeError` handled as `HTTP 400`) | `RulesSandboxPage.tsx`, `sandbox_service.py` |
| **4-Role RBAC & PII Masking** | `ADMIN`, `DATA_OPS`, `ANALYST`, `READ_ONLY` enforced across all UI routes, API endpoints, and CSV/lineage exports (Fernet PII encryption + role masking) | `pii.py`, `deps.py` |

</div>

<div class="page-break"></div>

## 3. AWS Cloud & Infrastructure Deliverables

All cloud resources were provisioned via Terraform (`infra/terraform/`) in **`ap-southeast-2` (Sydney)** and verified live before being cleanly destroyed via `terraform destroy` to preserve Free Tier credits (the platform runs identically in local SQLite + local S3 mode).

<div class="keep-together">

```mermaid
flowchart LR
    User["User Browser"] --> ALB["Application Load Balancer\nmarketflow-dev-alb"]
    ALB -->|"/api/* · /docs · /health"| API["ECS Fargate: API\n1024 CPU / 2048 MB\nUSE_CELERY_DISPATCH=true"]
    ALB -->|"/*"| FE["ECS Fargate: Frontend\nNginx + React SPA"]
    API -->|Task Queue| REDIS[("ElastiCache Redis")]
    BEAT["ECS Fargate: Beat\nSQS Poller (60s)"] -->|Auto-Intake| REDIS
    REDIS --> WRK["ECS Fargate: Worker\nCelery + Polars"]
    S3L["S3: landing"] -->|ObjectCreated| SQS["SQS: s3-intake-events"] --> BEAT
    API & WRK --> RDS1[("RDS 1: marketflow-dev-pg\nCompany CRM")]
    API & WRK --> RDS2[("RDS 2: leadflow-db\nAcxiom Reference")]
    WRK --> S3O["S3: raw · outputs · reference · seed-decoy"]
    WRK --> SES["Amazon SES (DBM Email)"]
```

</div>

<div class="keep-together">

| Layer | AWS Resource / Configuration | Purpose |
|---|---|---|
| **Ingress** | `marketflow-dev-alb` (Public Subnets) | Layer-7 HTTP routing & `/health` checks to private ECS tasks |
| **Compute** | `marketflow-dev-cluster` (`api`, `worker`, `beat`, `frontend`) | Serverless Fargate containers in private subnets (`awsvpc`) |
| **Queue & Cache** | ElastiCache Redis + SQS (`s3-intake-events`) | Async job execution (prevents ALB 504s) + S3 auto-intake |
| **Dual Databases** | `marketflow-dev-pg` + `leadflow-db` (PostgreSQL 16) | Separation of Company CRM/Run state and Acxiom reference/suppression |
| **Data Lake (5 S3)** | `landing`, `raw`, `outputs`, `reference`, `seed-decoy` | Staged files, immutable raw, CSV/Parquet/PDF outputs, dynamic CASS/NCOA & Seed overlays |
| **Security & Ops** | KMS, Secrets Manager, CloudWatch (`/ecs/marketflow-dev`), SSM Bastion | Encryption at rest, secret injection, centralized logs, private DB tunneling |

</div>

<div class="page-break"></div>

## 4. AI / ML Engine & 1M-Row Benchmark Deliverables

### 4.1 AI & ML Models (`backend/app/ml/`)

<div class="keep-together">

| Model | Algorithm & Training Scope | Verified Metrics | Pipeline Role |
|---|---|---|---|
| **Production Propensity** | Logistic Propensity (`marketflow-propensity-v1`) | High/Med/Low tiers + rationale | Ranks mailable records & powers `TOP_PROPENSITY` selection |
| **Experimental Responder** | `HistGradientBoosting` (`400,000` training rows) | `ROC-AUC = 0.8443`, `Accuracy = 0.7817` | Beta US-State & Age conversion scoring in DBM Reports |
| **Beta Anomaly Guardrail** | `IsolationForest` (`5,000` normal + `1,000` anomaly) | `Precision = 0.9091`, `Recall = 1.0000`, `F1 = 0.9524` | Flags synthetic/bot rows (`AI_ANOMALY_RISK_HIGH`) at Stage 1 |
| **Beta Fuzzy Address Repair** | `TF-IDF` + Cosine Similarity (`691` CASS rows) | `185 / 200 = 92.5%` repair accuracy | Repairs misspelled street names/suffixes after CASS |

</div>

### 4.2 Live AWS 1,000,000-Row Execution Proof (`Job #467`, Campaign `ALLY_1M_DEMO_2026`)

<div class="keep-together">

| Metric | Recorded Value |
|---|---|
| **Input File** | `ally_1000000_1m_80pct.csv` (`1,000,000` rows, `94,915,981` bytes / `90.52 MB`) |
| **Core Polars Pipeline Runtime** | **`51.74 seconds`** (`intake` through `final_mail_file.csv` & `rejects_with_reasons.csv`) |
| **Full End-to-End Celery Task Runtime** | **`297.17 seconds` (`4 min 57.17 sec`)** (includes DB persistence, AI scoring, PDFs, DBM `#440`, SES email) |
| **Waterfall Breakdown** | `1,000,000` In → `-60,000` Validation → `-60,000` Regulatory State → `-80,000` Dedupe → **`800,002` Mailable** (`800,000` clean + `2` Seeds) |
| **Generated Outputs** | `final_mail_file.csv` (`127.89 MB`), `rejects_with_reasons.csv` (`44.17 MB`), `compliance_certificate.pdf`, `seed_decoy_qa_report.pdf`, 6 Parquet checkpoints |

</div>

<div class="page-break"></div>

## 5. Quality Assurance, Documentation & Demo Pack Deliverables

### 5.1 Automated Testing & Verification

<div class="keep-together">

| Suite | Scope | Verified Result | Location |
|---|---|---|---|
| **Playwright E2E Suite** | 8 spec files covering 4-role RBAC (56 UI + 36 API checks), 50 custom pipelines (100 tests), visual order, sandboxes, PDFs, lineage | `298/300` initial + `23/23` post-fix re-run (`Flow 21` & `Flow 42` fixed) | `C:\Users\manoj.d\Desktop\MARKETFLOW_E2E\` |
| **Backend `pytest` Suite** | API, pipeline engine, RBAC, campaigns, DBM, S3 overlay | Targeted suites passing (`test_campaigns_and_state_rules.py`, `test_dbm_reports_and_ai.py`, `test_rbac_audit_matrix.py`) | `backend/tests/` |
| **Build & Lint Gates** | TypeScript (`tsc -b`), Vite (`vite build`), Ruff (`ruff check`) | All passing (`0` errors) | `frontend/` & `backend/` |

</div>

### 5.2 Documentation & Demo Data Assets

<div class="keep-together">

| Deliverable | Description | Path |
|---|---|---|
| **Architecture & Flow** | AWS Cloud, Visual Order, Dual Intake, and Dual-RDS Mermaid diagrams | `docs/architecture/ARCHITECTURE_AND_FLOW.md` |
| **ML & AI Engine Guide** | Model architectures, training datasets, metrics, and retraining flowcharts | `docs/architecture/ML_MODELS_AND_AI_ENGINE.md` |
| **Operator User Manual** | End-to-end Mermaid workflow, RBAC matrix, and screen-by-screen guides | `docs/USER_MANUAL.md` |
| **Deployment Guide** | Terraform, ECR/ECS rolling deploy, SSM Bastion, and cost-cleanup commands | `docs/deployment/DEPLOYMENT_GUIDE.md` |
| **1M-Row Live Report** | Full audit report of AWS `ALLY_1M_DEMO_2026` / `Job #467` | `docs/qa/LIVE_AWS_1M_CAMPAIGN_RUN_467_REPORT.md` |
| **10-Bank × 500-Row Pack** | 10 bank-matched CSVs + Truist 75% CSV + TD Bank S3 Auto-Pull CSV + Playbook | `docs/qa/DEMO_10_BANKS_500_ROWS_GUIDE.md` & Desktop folders |
| **5 Live Demo Threshold CSVs** | `80%`, `90%`, `60%`, `35%` breach, and Beta AI CSVs for `AL, AK, AZ, FL, CT` | `C:\Users\manoj.d\Desktop\MARKETFLOW_LIVE_DEMO_CSVS\` |

</div>
