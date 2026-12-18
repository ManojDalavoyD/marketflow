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

# MarketFlow — System & Cloud Architecture Deliverable

**Platform:** MarketFlow — LBG Direct Mail Operations, Hygiene & AI Governance Platform  
**Repository:** https://github.com/ManojDalavoyD/marketflow (`dev` & `main` branches)  
**Target Environment:** AWS `ap-southeast-2` (Sydney) · Terraform IaC (`infra/terraform/`)  

---

## 1. End-to-End Architecture Overview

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

<div class="page-break"></div>

## 2. Network, Ingress & Compute Layers

### 2.1 VPC Ingress & Security Group Chaining (`ALB` → `ECS` → `Data`)

<div class="keep-together">

```mermaid
flowchart LR
    User["User Browser\n(Internet)"] -->|HTTP :80 / HTTPS :443| IGW["Internet Gateway"]
    IGW --> ALB["ALB ENIs\n(Public Subnets)\nALB-SG: 80/443 from 0.0.0.0/0"]
    ALB -->|"/api/* · /docs · /health\nVPC local route -> 10.20.x.x:8000"| API["ECS API Task (awsvpc)\n(Private Subnet)\nECS-SG: 8000 from ALB-SG only"]
    ALB -->|"/* SPA Routes\nVPC local route -> 10.20.x.x:80"| FE["ECS Frontend Task (awsvpc)\n(Private Subnet)\nECS-SG: 80 from ALB-SG only"]
```

| Layer | Resource / Configuration | Purpose & Security Boundary |
|---|---|---|
| **Public Subnets** | `marketflow-dev-alb` (Layer-7 ALB) | Single public entry point; path-based routing (`/api/*` vs `/*`) + `/health` checks |
| **VPC Internal Routing** | Automatic `10.20.0.0/16 -> local` route | Routes ALB traffic directly to private ECS task ENI IPs (`target_type = "ip"`) |
| **Security Group Chaining** | `ALB-SG` → `ECS-SG` → `Data-SG` | Zero public DB/Redis exposure; `:5432` and `:6379` accept traffic only from `ECS-SG` |

</div>

### 2.2 ECS Fargate Services & Async Celery + Redis Orchestration

<div class="keep-together">

| ECS Service | Task Sizing | Responsibility |
|---|---|---|
| **`marketflow-dev-frontend`** | `256 CPU / 512 MB` | Serves compiled React 18 + Vite static assets via Nginx (`:80`) |
| **`marketflow-dev-api`** | `1024 CPU / 2048 MB` | FastAPI REST API (`:8000`); dispatches jobs via Redis (`USE_CELERY_DISPATCH=true`) to prevent ALB `504` timeouts |
| **`marketflow-dev-beat`** | `256 CPU / 512 MB` | Celery Beat scheduler polling `marketflow-dev-s3-intake-events` (SQS) every `60s` for S3 auto-intake |
| **`marketflow-dev-worker`** | `1024 CPU / 4096 MB` (`12 GB` for 1M runs) | Celery prefork worker executing Polars pipelines, ML scoring, Parquet checkpoints, PDFs, and SES emails |

</div>

<div class="page-break"></div>

## 3. Pipeline Execution Engine & AI / ML Architecture

### 3.1 100% Node-by-Node Visual-Order Execution (`backend/app/services/run_service.py`)

<div class="keep-together">

```mermaid
flowchart LR
    S1["1. File Upload\n& 2. Standardisation\n(Locked Order 1-2)"] --> LOOP["Visual Order Loop\nfor node in sorted(nodes_json, key=order)"]
    LOOP --> HYG["Rules, CASS,\nNCOA & Fuzzy AI"]
    HYG --> MATCH["Media Link, Universe,\nMember Match & Split"]
    MATCH --> SUPP["State Filter, Dedupe\n& Suppressions"]
    SUPP --> SEL["Seed/Decoy, AI Propensity\n& Tracking Key"]
    SEL --> OUT["Fulfilment QC,\nCSV, PDFs & DBM"]
```

| Engine Feature | Architectural Design |
|---|---|
| **Strict Visual Order** | Executes `sorted(nodes_json, key=order)` directly; dragging `NCOA` before `CASS` or inserting Custom Python/SQL runs in exact visual order |
| **Polars + Apache Arrow** | Multi-threaded Rust/SIMD columnar execution in memory (`1,000,000` rows in `51.74s` core pipeline on AWS) |
| **Parquet Checkpoints** | Saves stage `.parquet` snapshots to S3; Maker-Checker overrides (`NEEDS_REVIEW`) and retries resume from checkpoint |
| **Python AST Sandbox** | `ast.parse()` permits only `{polars, re, math, datetime}` and blocks `eval`/`exec`/`open`/`os`/`subprocess` |
| **SQL Read-Only Sandbox** | Permits only `SELECT` / `WITH` queries with SQLAlchemy bound parameters (`:partner_id`, `:product_code`, `:campaign_code`) |

</div>

### 3.2 AI & ML Engines (`backend/app/ml/`)

<div class="keep-together">

| Model | Algorithm & Training Data | Verified Metrics | Pipeline Integration |
|---|---|---|---|
| **Production Propensity** | Logistic Propensity (`marketflow-propensity-v1`) | `HIGH`/`MEDIUM`/`LOW` tiers | Ranks mailable records for `TOP_PROPENSITY` selection |
| **Experimental Responder** | `HistGradientBoosting` (`400,000` rows) | `ROC-AUC = 0.8443`, `Accuracy = 0.7817` | Beta US-State & Age forecasting in DBM Reports |
| **Beta Anomaly Guardrail** | `IsolationForest` (`5k` normal + `1k` anomaly) | `Precision = 0.9091`, `Recall = 1.0000`, `F1 = 0.9524` | Flags synthetic/bot batches (`AI_ANOMALY_RISK_HIGH`) |
| **Beta Fuzzy Address Repair** | `TF-IDF` + Cosine Similarity (`691` CASS rows) | `185 / 200 = 92.5%` repair accuracy | Repairs misspelled streets/suffixes post-CASS |

</div>

<div class="page-break"></div>

## 4. Data, Storage & Security Architecture

### 4.1 Dual-RDS PostgreSQL 16 + 5-Bucket S3 Data Lake

<div class="keep-together">

| Data Store | Identifier | Contents & Role |
|---|---|---|
| **Company CRM RDS** | `marketflow-dev-pg` (`DATABASE_URL`) | `users`, `partners`, `partner_layouts`, `campaigns`, `campaign_mailed_pool`, `partner_pipelines`, `widget_definitions`, `runs`, `run_step_metrics`, `record_lineage`, `dbm_job_reports`, `approval_requests`, `audit_logs` |
| **Acxiom Reference RDS** | `leadflow-db` (`ACXIOM_DATABASE_URL`) | USPS CASS address reference, NCOA movers, global/client suppression lists, regulatory state exclusions, FMG Seed/Decoy addresses |
| **S3: Landing** | `marketflow-dev-landing` | Partner auto-intake inbox (`partners/{code}/inbox/`) + staged UI uploads |
| **S3: Raw** | `marketflow-dev-raw` | Immutable archive of uploaded prospect files |
| **S3: Outputs** | `marketflow-dev-outputs` | `final_mail_file.csv`, `rejects_with_reasons.csv`, Parquet checkpoints, `compliance_certificate.pdf`, `seed_decoy_qa_report.pdf` |
| **S3: Reference Overlay** | `marketflow-dev-reference` | Dynamic `cass/` & `ncoa/` CSV/Parquet files merged at runtime with Acxiom RDS |
| **S3: Seed / Decoy** | `marketflow-dev-seed-decoy` | Dynamic FMG Seed/Decoy QA postal addresses merged with RDS |

</div>

### 4.2 Security, Governance & Observability

<div class="keep-together">

| Control Domain | Implementation |
|---|---|
| **4-Role RBAC** | `ADMIN`, `DATA_OPS`, `ANALYST`, `READ_ONLY` enforced in FastAPI (`require_roles`, `check_partner_access`) and React route guards |
| **PII Encryption & Masking** | Fernet-encrypted PII at rest in `record_lineage`; role-based masking (`J***`, `*** MAIN ST`, `****-**-12`) for `ANALYST` and `READ_ONLY` |
| **Maker-Checker Governance** | Stage `stop_pct` breach pauses run (`NEEDS_REVIEW`); `DATA_OPS` requests override, second-person `ADMIN` approves in `/approvals` |
| **Secrets, Logs & Mail** | KMS encryption at rest, AWS Secrets Manager (`marketflow-dev/app-secrets`), CloudWatch (`/ecs/marketflow-dev`), Amazon SES DBM reports, SSM Bastion |

</div>
