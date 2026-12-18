<style>
  @page {
    size: A4;
    margin: 14mm 14mm 16mm 14mm;
  }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    color: #0f172a;
    line-height: 1.45;
    font-size: 10.5pt;
  }
  h1 {
    font-size: 20pt;
    color: #0f172a;
    border-bottom: 2.5px solid #1d4ed8;
    padding-bottom: 6px;
    margin-bottom: 10px;
  }
  h2 {
    font-size: 14pt;
    color: #1e3a8a;
    border-left: 4px solid #2563eb;
    padding-left: 10px;
    margin-top: 14px;
    margin-bottom: 8px;
  }
  h3 {
    font-size: 11.5pt;
    color: #1e293b;
    margin-top: 10px;
    margin-bottom: 6px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 12px 0;
    font-size: 9.2pt;
  }
  th {
    background-color: #1e3a8a;
    color: #ffffff;
    text-align: left;
    padding: 6px 8px;
    border: 1px solid #cbd5e1;
  }
  td {
    padding: 5px 8px;
    border: 1px solid #cbd5e1;
    vertical-align: top;
  }
  tr:nth-child(even) td {
    background-color: #f8fafc;
  }
  img, svg {
    max-width: 100% !important;
    height: auto !important;
    display: block;
    margin: 8px auto;
  }
  @media print {
    h1, h2, h3, h4 {
      break-after: avoid !important;
      page-break-after: avoid !important;
    }
    img, svg, table, thead, tbody, tr, pre, blockquote, .mermaid, .keep-together {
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

# MarketFlow — Final Project Deliverables & Architecture Submission

**Platform:** MarketFlow — LBG Direct Mail Operations, Hygiene & AI Governance Platform  
**Repository:** https://github.com/ManojDalavoyD/marketflow (`dev` & `main` branches synced)  
**Submission Date:** December 18, 2026  

---

## 1. Executive Summary & Deliverables Matrix

MarketFlow is an enterprise Direct Mail Operations platform built to ingest, validate, standardize (USPS CASS/NCOA), deduplicate (`1-Mail-Per-Roof`), suppress, score with AI/ML, and govern multi-bank direct-mail campaigns at **1,000,000+ rows per job**.

<div class="keep-together">

| # | Deliverable Category | Key Artifacts Delivered | Verification Status |
|---:|---|---|---|
| 1 | **Full-Stack Web Platform** | React 18 + TypeScript SPA (`frontend/`) & FastAPI REST API (`backend/`) | Built (`tsc -b`, `vite`) & Verified Live |
| 2 | **100% Visual Pipeline Engine** | 18 Core + 2 Beta AI + Custom Python (AST) & SQL (Read-Only) Widgets | Verified (`Flow 21` Visual Order) |
| 3 | **AWS Cloud Infrastructure (IaC)** | Terraform (`infra/terraform/`) for ALB, ECS Fargate, Redis, Dual-RDS, 5 S3, SQS, SES | Deployed & Verified; Torn down post-demo |
| 4 | **AI / ML Scoring & Guardrails** | 4 Models (`Propensity`, `HistGradientBoosting`, `IsolationForest`, `TF-IDF CASS`) | Trained & Benchmarked |
| 5 | **1,000,000-Row AWS Benchmark** | Campaign `ALLY_1M_DEMO_2026` / Job `#467` on AWS ECS Fargate | `51.74s` Polars / `297.17s` E2E |
| 6 | **Automated QA & E2E Suites** | 300 Playwright E2E Tests (8 specs) + Backend `pytest` & `ruff` suites | `298/300` + `23/23` Post-Fix Re-Run |
| 7 | **Documentation & Demo Packs** | Architecture, ML, User Manual, Deployment, 1M Report, 10-Bank & Threshold CSVs | Committed & Synced (`dev` & `main`) |

</div>

<div class="page-break"></div>

## 2. End-to-End Cloud & System Architecture

<div class="keep-together">

```mermaid
flowchart TB
    subgraph Client["1. Client & Edge"]
        U["User Browser (React 18 + TypeScript + Vite SPA)"]
        S3Drop["Partner SFTP / S3 Inbox Drop"]
    end

    subgraph VPC["2. AWS VPC (10.20.0.0/16) — Public & Private Subnets"]
        ALB["Application Load Balancer (marketflow-dev-alb :80/:443)\nPublic Subnets · ALB-SG"]

        subgraph ECS["3. Private Subnets — ECS Fargate (marketflow-dev-cluster · ECS-SG)"]
            FE["marketflow-dev-frontend\nNginx SPA (:80) · 256 CPU / 512 MB"]
            API["marketflow-dev-api\nFastAPI + Uvicorn (:8000) · 1024 CPU / 2048 MB\nUSE_CELERY_DISPATCH=true"]
            BEAT["marketflow-dev-beat\nCelery Beat (60s SQS Poller) · 256 CPU / 512 MB"]
            WRK["marketflow-dev-worker\nCelery + Polars + scikit-learn\n1024 CPU / 4096 MB (12 GB for 1M runs)"]
        end

        subgraph Data["4. Private Data Tier (Data-SG — Port 5432/6379 from ECS-SG only)"]
            REDIS[("ElastiCache Redis (:6379)\nCelery Broker + Result Cache")]
            RDS1[("Company CRM RDS (:5432)\nmarketflow-dev-pg (PostgreSQL 16)")]
            RDS2[("Acxiom Reference RDS (:5432)\nleadflow-db (PostgreSQL 16)")]
        end
    end

    subgraph AWS_Svc["5. Managed S3, Messaging & Security"]
        S3L["S3: marketflow-dev-landing"] -->|ObjectCreated| SQS["SQS: s3-intake-events"]
        S3R["S3: marketflow-dev-raw"]
        S3O["S3: marketflow-dev-outputs\n(CSV · Parquet · PDFs)"]
        S3REF["S3: marketflow-dev-reference\n(cass/ · ncoa/ overlay)"]
        S3SD["S3: marketflow-dev-seed-decoy\n(FMG Seed QA addresses)"]
        SES["Amazon SES\n(DBM & Partner Emails)"]
        SM["Secrets Manager + KMS\n(DB URLs · JWT · Fernet PII Key)"]
    end

    U --> ALB
    ALB -->|"/*"| FE
    ALB -->|"/api/* · /docs · /health"| API
    API -->|execute_run_task.delay| REDIS
    SQS --> BEAT -->|consume_sqs_intake_task| REDIS
    REDIS --> WRK
    API & WRK --> RDS1 & RDS2
    WRK --> S3L & S3R & S3O & S3REF & S3SD & SES
    S3Drop --> S3L
    SM -.-> ECS
```

</div>

<div class="keep-together">

### Architecture Highlights
- **Network Isolation:** Public ALB in public subnets routes over VPC internal `local` routing (`awsvpc` ENI private IPs) to ECS containers in private subnets. Security Groups enforce strict chaining (`ALB-SG` → `ECS-SG` → `Data-SG`).
- **Async Decoupling:** `USE_CELERY_DISPATCH=true` pushes heavy jobs to **ElastiCache Redis**, preventing ALB `504` timeouts and allowing **Celery Beat** to trigger S3 auto-intake jobs from **SQS** every 60 seconds.
- **Dual-RDS + 5-Bucket Data Lake:** `marketflow-dev-pg` isolates Company CRM/job state from `leadflow-db` (Acxiom reference/compliance). Five S3 buckets store staged intake, immutable raw files, outputs/Parquet checkpoints/PDFs, dynamic CASS/NCOA overlays, and FMG Seed/Decoy addresses.

</div>

<div class="page-break"></div>

## 3. Application Modules, Pipeline Engine & Governance

<div class="keep-together">

| Screen / Route | Key Functionality Delivered | Backend Owner |
|---|---|---|
| **Jobs Overview (`/`)** | KPI cards, partner error trends, search/date filters, `QUEUED`, `RUNNING`, `ACTIVE_QUEUE`, `COMPLETED`, `NEEDS_REVIEW`, `FAILED` filters | `runs.py` |
| **File Intake (`/intake`)** | Format/UTF-8/size/SHA-256 pre-checks, AI Auto-Map Columns, active-only bank campaign filter, S3 staging | `intake.py` |
| **New Job (`/upload`)** | Active bank campaign selection, existing/responder suppression toggles, `?partner_id=` pass-through to Pipeline Designer | `runs.py` |
| **Pipeline Designer (`/pipeline-designer`)** | 100% visual-order execution (`sorted(nodes_json, key=order)`), locked Intake nodes (`1` & `2`), Skip/Move/Settings, Publish | `widgets.py` |
| **Widget Registry (`/widgets`)** | 18 core builtin + 2 Beta AI + Custom Python (AST-sandboxed `transform(df, settings)`) & SQL (`SELECT`/`WITH`-only) widgets | `widgets.py`, `run_service.py` |
| **Campaigns (`/campaigns`)** | Start/End date validation (`End >= Start`), volume caps, `$0.65` cost/piece, control holdout %, state allow-lists, Delete | `campaigns.py` |
| **Run Detail (`/runs/:id`)** | Hygiene Diff Banner (Raw vs USPS ZIP+4), Execution Map, 25-row paginated Customer Records (`All`/`Accepted`/`Rejected`/`Transformed`/`AI`), CSV & PDF downloads | `runs.py`, `certificate_service.py` |
| **Maker-Checker (`/approvals`)** | Automatic pause (`NEEDS_REVIEW`) on stage `stop_pct` breach; second-person approval resumes from Parquet checkpoint | `approval_service.py` |
| **DBM Reports (`/dbm-reports`)** | Search & verification filter, acceptance/cost KPI strip, quick CSV/PDF export, paginated AI/ML predictions, SES email dispatch | `dbm.py` |
| **Rules Sandbox (`/rules`)** | Dry-run draft rules/thresholds on historical runs without mutating production DB or S3 (`IntakeError` returns `HTTP 400`) | `sandbox_service.py` |

</div>

<div class="keep-together">

### Security, RBAC & PII Controls
- **4-Role RBAC (`ADMIN`, `DATA_OPS`, `ANALYST`, `READ_ONLY`):** Enforced across React routes, FastAPI endpoints (`require_roles`, `check_partner_access`), and data exports.
- **PII Encryption & Masking (`app/core/pii.py`):** Fernet-encrypted at rest in `record_lineage`; dynamically masked (`J***`, `*** MAIN ST`, `****-**-12`) for `ANALYST` and `READ_ONLY` in UI tables, APIs, and CSV downloads.

</div>

<div class="page-break"></div>

## 4. AI / ML Engines & 1,000,000-Row AWS Benchmark

### 4.1 AI & ML Models (`backend/app/ml/`)

<div class="keep-together">

| Model | Algorithm & Training Dataset | Verified Benchmark Metrics | Role in MarketFlow |
|---|---|---|---|
| **Production Propensity** | Logistic Propensity (`marketflow-propensity-v1`) | `HIGH`/`MEDIUM`/`LOW` tiers + rationale | Ranks mailable prospects & powers `TOP_PROPENSITY` cap selection |
| **Experimental Responder** | `HistGradientBoosting` (`400,000` records) | `ROC-AUC = 0.8443`, `Accuracy = 0.7817` | Beta US-State & Age conversion forecast in DBM Reports |
| **Beta Anomaly Guardrail** | `IsolationForest` (`5,000` normal + `1,000` anomaly) | `Precision = 0.9091`, `Recall = 1.0000`, `F1 = 0.9524` | Flags synthetic/bot rows (`AI_ANOMALY_RISK_HIGH`) at Stage 1 |
| **Beta Fuzzy Address Repair** | `TF-IDF` + Cosine Similarity (`691` CASS rows) | `185 / 200 = 92.5%` repair accuracy | Repairs misspelled street names/suffixes post-CASS |

</div>

### 4.2 Live AWS 1M-Row Execution Proof (`Campaign ALLY_1M_DEMO_2026` / `Job #467`)

<div class="keep-together">

```mermaid
flowchart LR
    IN["Intake\n1,000,000 rows\n(90.52 MB)"] --> VAL["Client Rules\n-60,000\n(940,000 pass)"]
    VAL --> HYG["CASS + NCOA\n940,000 pass\n(0 drops)"]
    HYG --> SUPP["State Filter\n-60,000 (NY/FL/MA)\n(880,000 pass)"]
    SUPP --> DED["Deduplication\n-80,000\n(800,000 pass)"]
    DED --> OUT["Final Output + 2 Seeds\n800,002 Mailable\nCore: 51.74s | E2E: 297.17s"]
```

| Metric | Recorded Live AWS Result |
|---|---|
| **Core Polars Pipeline (`intake` → `final_mail_file.csv`)** | **`51.74 seconds`** |
| **Full End-to-End Celery Task (DB + AI + PDFs + DBM `#440` + SES)** | **`297.17 seconds` (`4 min 57.17 sec`)** |
| **Generated Outputs (`s3://marketflow-dev-outputs/`)** | `final_mail_file.csv` (`127.89 MB`), `rejects_with_reasons.csv` (`44.17 MB`), `compliance_certificate.pdf`, `seed_decoy_qa_report.pdf`, 6 Parquet checkpoints |

</div>

<div class="page-break"></div>

## 5. Quality Assurance, Documentation & Demo Assets

### 5.1 Automated Verification Summary

<div class="keep-together">

| Suite | Coverage | Result | Location |
|---|---|---|---|
| **Playwright E2E Suite** | 8 specs: 56 UI RBAC + 36 API RBAC checks, 50 custom pipelines (`100` tests), visual order, sandboxes, PDFs, lineage | `298/300` initial + `23/23` post-fix re-run (`Flow 21` & `Flow 42`) | `C:\Users\manoj.d\Desktop\MARKETFLOW_E2E\` |
| **Backend `pytest` & `ruff`** | Campaigns, DBM/AI, RBAC/masking, S3 reference overlay, lint | Targeted suites & `ruff check` passing | `backend/tests/` |
| **Frontend Build** | `tsc -b && vite build` | `0` errors (`dist/` production bundle) | `frontend/` |

</div>

### 5.2 Documentation & Demo Data Packs

<div class="keep-together">

| Artifact | Purpose | Path |
|---|---|---|
| **Architecture & Flow** | AWS Cloud, Visual Order, Dual Intake, and Dual-RDS Mermaid diagrams | `docs/architecture/ARCHITECTURE_AND_FLOW.md` |
| **ML & AI Engine Guide** | Model specs, training data, metrics, and retraining workflow | `docs/architecture/ML_MODELS_AND_AI_ENGINE.md` |
| **Operator User Manual** | End-to-end Mermaid workflow, RBAC matrix, and screen-by-screen guide | `docs/USER_MANUAL.md` |
| **Deployment Guide** | Terraform, ECR/ECS rolling deploy, SSM Bastion, and teardown steps | `docs/deployment/DEPLOYMENT_GUIDE.md` |
| **1M-Row Live Report** | Complete timestamped audit report for `ALLY_1M_DEMO_2026` / `Job #467` | `docs/qa/LIVE_AWS_1M_CAMPAIGN_RUN_467_REPORT.md` |
| **10-Bank × 500-Row Pack** | 10 bank-matched CSVs + Truist `75%` CSV + TD Bank S3 Auto-Pull CSV + Playbook | `docs/qa/DEMO_10_BANKS_500_ROWS_GUIDE.md` |
| **5 Live Demo Threshold CSVs** | `80%`, `90%`, `60%`, `35%` stop breach, and Beta AI CSVs (`AL, AK, AZ, FL, CT`) | `C:\Users\manoj.d\Desktop\MARKETFLOW_LIVE_DEMO_CSVS\` |

</div>
