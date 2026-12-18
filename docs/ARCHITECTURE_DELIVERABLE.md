<style>
  @page {
    size: A4;
    margin: 13mm 13mm 15mm 13mm;
  }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    color: #0f172a;
    line-height: 1.48;
    font-size: 10pt;
  }
  .hero-banner {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #1d4ed8 100%);
    color: #ffffff;
    padding: 18px 20px;
    border-radius: 10px;
    margin-bottom: 14px;
  }
  .hero-banner h1 {
    color: #ffffff;
    border-bottom: none;
    margin: 0 0 6px 0;
    padding: 0;
    font-size: 20pt;
  }
  .hero-meta {
    font-size: 9.2pt;
    color: #dbeafe;
  }
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin: 10px 0 14px 0;
  }
  .kpi-card {
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-top: 3px solid #2563eb;
    border-radius: 8px;
    padding: 8px 10px;
  }
  .kpi-label {
    font-size: 7.8pt;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #475569;
    font-weight: 700;
  }
  .kpi-val {
    font-size: 13pt;
    font-weight: 800;
    color: #0f172a;
    margin-top: 2px;
  }
  .callout {
    background: #eff6ff;
    border-left: 4px solid #2563eb;
    border-radius: 0 8px 8px 0;
    padding: 9px 12px;
    margin: 8px 0 12px 0;
    font-size: 9.3pt;
  }
  h1 {
    font-size: 20pt;
    color: #0f172a;
    border-bottom: 2.5px solid #1d4ed8;
    padding-bottom: 6px;
    margin-bottom: 10px;
  }
  h2 {
    font-size: 13.5pt;
    color: #1e3a8a;
    border-left: 4px solid #2563eb;
    padding-left: 10px;
    margin-top: 12px;
    margin-bottom: 8px;
  }
  h3 {
    font-size: 11pt;
    color: #1e293b;
    margin-top: 10px;
    margin-bottom: 5px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 12px 0;
    font-size: 9pt;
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
    img, svg, table, thead, tbody, tr, pre, blockquote, .mermaid, .keep-together, .kpi-grid, .callout, .hero-banner {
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
  <h1>MarketFlow — System &amp; Cloud Architecture Deliverable</h1>
  <div class="hero-meta">
    <strong>Platform:</strong> LBG Direct Mail Operations, Hygiene &amp; AI Governance &nbsp;|&nbsp;
    <strong>Cloud:</strong> AWS <code>ap-southeast-2</code> (Terraform IaC) &nbsp;|&nbsp;
    <strong>Repo:</strong> github.com/ManojDalavoyD/marketflow
  </div>
</div>

<div class="kpi-grid">
  <div class="kpi-card">
    <div class="kpi-label">Compute Tier</div>
    <div class="kpi-val">4 ECS Fargate</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">Data Tier</div>
    <div class="kpi-val">Dual RDS + 5 S3</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">Pipeline Engine</div>
    <div class="kpi-val">Polars + Celery</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">1M-Row Proof</div>
    <div class="kpi-val">51.74s Core</div>
  </div>
</div>

## 1. End-to-End Production Architecture

<div class="keep-together">

```mermaid
flowchart TB
    subgraph Client["1. Client & Partner Edge"]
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

<div class="callout">
  <strong>Architectural Principle:</strong> Zero public exposure for compute or databases. Only the Layer-7 ALB sits in public subnets; all 4 ECS services, ElastiCache Redis, and both PostgreSQL 16 RDS instances communicate strictly inside private VPC subnets.
</div>

<div class="page-break"></div>

## 2. Network, Ingress & Async Compute Architecture

### 2.1 How the ALB Communicates with Private-Subnet ECS Tasks

<div class="keep-together">

```mermaid
flowchart LR
    User["User Browser\n(Internet)"] -->|HTTP :80 / HTTPS :443| IGW["Internet Gateway"]
    IGW --> ALB["ALB ENIs\n(Public Subnets)\nALB-SG: 80/443 from 0.0.0.0/0"]
    ALB -->|"/api/* · /docs · /health\nVPC local route -> 10.20.x.x:8000"| API["ECS API Task (awsvpc)\n(Private Subnet)\nECS-SG: 8000 from ALB-SG only"]
    ALB -->|"/* SPA Routes\nVPC local route -> 10.20.x.x:80"| FE["ECS Frontend Task (awsvpc)\n(Private Subnet)\nECS-SG: 80 from ALB-SG only"]
```

| Network Layer | AWS Component | Routing & Firewall Mechanics |
|---|---|---|
| **Public Ingress** | `marketflow-dev-alb` (Layer-7 ALB) | Terminates HTTP/HTTPS; evaluates Listener Rules (`/api/*`, `/docs`, `/health` vs `/*`); runs `/health` (`200 OK`) target checks |
| **VPC Internal Backbone** | `10.20.0.0/16 -> local` Route | Public and private subnets share the same VPC CIDR, so ALB reaches private ECS ENIs directly without Internet/NAT hops |
| **Dynamic IP Registration** | ECS `awsvpc` + `target_type="ip"` | Every launching Fargate task registers its private ENI IP into the ALB Target Group for zero-downtime rolling deployments |
| **Stateful SG Chaining** | `ALB-SG` → `ECS-SG` → `Data-SG` | `ECS-SG` accepts `:8000/:80` only from `ALB-SG`; `Data-SG` accepts `:5432/:6379` only from `ECS-SG` |

</div>

### 2.2 Async Queueing & Task Distribution (Celery + ElastiCache Redis + Beat)

<div class="keep-together">

| Service / Component | Sizing & Config | Architectural Role |
|---|---|---|
| **`marketflow-dev-api`** | `1024 CPU / 2048 MB` (`USE_CELERY_DISPATCH=true`) | Validates intake, writes raw CSV to S3, creates `QUEUED` run in RDS, pushes `execute_run_task(run_id)` to Redis, returns `201` immediately (no ALB `504`) |
| **`ElastiCache Redis`** | `:6379` (Private Subnet) | In-memory Celery message broker decoupling web API latency from heavy batch execution |
| **`marketflow-dev-beat`** | `256 CPU / 512 MB` | Schedules `consume_sqs_intake_task` every `60s` to poll SQS (`s3-intake-events`) for automated partner S3 drops |
| **`marketflow-dev-worker`** | `1024 CPU / 4096 MB` (`12 GB` for 1M runs) | `ForkPoolWorker` pulls one job at a time from Redis; Polars parallelizes row transforms across CPU threads using Apache Arrow |

</div>

<div class="page-break"></div>

## 3. Pipeline Execution Engine & AI / ML Architecture

### 3.1 100% Node-by-Node Visual-Order Engine (`backend/app/services/run_service.py`)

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

| Capability | Internal Implementation |
|---|---|
| **Visual-Order Execution** | Iterates `sorted(nodes_json, key=order)`; reordering `NCOA` above `CASS` or inserting Custom Python/SQL executes in exact canvas order |
| **Vectorized Polars Engine** | Columnar Apache Arrow execution across CPU threads (`1,000,000` rows in `51.74s` core pipeline on AWS ECS) |
| **Parquet Stage Checkpoints** | Writes `.parquet` per stage to S3; Maker-Checker overrides (`NEEDS_REVIEW`) and retries resume from checkpoint |
| **Python AST Sandbox** | `ast.parse()` permits only `{polars, re, math, datetime}` and blocks `eval`, `exec`, `open`, `os`, `subprocess` |
| **SQL Read-Only Sandbox** | Permits only `SELECT` / `WITH` queries using bound parameters (`:partner_id`, `:product_code`, `:campaign_code`) |

</div>

### 3.2 AI & ML Models (`backend/app/ml/`)

<div class="keep-together">

| Model | Algorithm & Training Scope | Verified Metrics | Runtime Function |
|---|---|---|---|
| **Production Propensity** | Logistic Propensity (`marketflow-propensity-v1`) | `HIGH`/`MEDIUM`/`LOW` tiers + rationale | Scores mailable rows & drives `TOP_PROPENSITY` selection |
| **Experimental Responder** | `HistGradientBoosting` (`400,000` rows) | `ROC-AUC = 0.8443`, `Accuracy = 0.7817` | Beta US-State & Age conversion forecast in DBM Reports |
| **Beta Anomaly Guardrail** | `IsolationForest` (`5k` normal + `1k` anomaly) | `Precision = 0.9091`, `Recall = 1.0000`, `F1 = 0.9524` | Flags synthetic/bot files (`AI_ANOMALY_RISK_HIGH`) at Stage 1 |
| **Beta Fuzzy Address Repair** | `TF-IDF` + Cosine Similarity (`691` CASS rows) | `185 / 200 = 92.5%` repair accuracy | Repairs misspelled streets/suffixes post-CASS |

</div>

<div class="page-break"></div>

## 4. Dual-RDS Data Lake, Storage & Security Architecture

### 4.1 Dual PostgreSQL 16 RDS & 5-Bucket S3 Topology

<div class="keep-together">

| Store | AWS Identifier | Stored Entities & Architectural Purpose |
|---|---|---|
| **Company CRM RDS** | `marketflow-dev-pg` (`DATABASE_URL`) | `users`, `partners`, `partner_layouts`, `campaigns`, `campaign_mailed_pool`, `partner_pipelines`, `widget_definitions`, `runs`, `run_step_metrics`, `record_lineage`, `dbm_job_reports`, `approval_requests`, `audit_logs` |
| **Acxiom Reference RDS** | `leadflow-db` (`ACXIOM_DATABASE_URL`) | USPS CASS reference, NCOA movers, global/client suppression lists, regulatory state exclusions, FMG Seed/Decoy addresses |
| **S3: Landing** | `marketflow-dev-landing` | Partner auto-intake inbox (`partners/{code}/inbox/`) + staged UI files |
| **S3: Raw** | `marketflow-dev-raw` | Immutable raw prospect uploads (SHA-256 checksummed) |
| **S3: Outputs** | `marketflow-dev-outputs` | `final_mail_file.csv`, `rejects_with_reasons.csv`, Parquet checkpoints, `compliance_certificate.pdf`, `seed_decoy_qa_report.pdf` |
| **S3: Reference Overlay** | `marketflow-dev-reference` | Dynamic `cass/` & `ncoa/` CSV/Parquet files merged at runtime with Acxiom RDS |
| **S3: Seed / Decoy** | `marketflow-dev-seed-decoy` | Dynamic FMG Seed/Decoy QA postal addresses merged with RDS |

</div>

### 4.2 Security, Governance & Observability Controls

<div class="keep-together">

| Control Domain | Implementation Details |
|---|---|
| **4-Role RBAC** | `ADMIN`, `DATA_OPS`, `ANALYST`, `READ_ONLY` enforced at FastAPI dependencies (`require_roles`, `check_partner_access`) and React route guards |
| **PII Encryption & Masking** | Fernet encryption at rest in `record_lineage` (`PII_ENCRYPTION_KEY`); dynamic role masking (`J***`, `*** MAIN ST`, `****-**-12`) for `ANALYST` and `READ_ONLY` |
| **Maker-Checker Governance** | Stage `stop_pct` breach pauses job (`NEEDS_REVIEW`); `DATA_OPS` requests override, second-person `ADMIN` approves in `/approvals` |
| **Secrets, Logs & Delivery** | AWS KMS + Secrets Manager (`marketflow-dev/app-secrets`), CloudWatch (`/ecs/marketflow-dev`), Amazon SES DBM emails, SSM Bastion for private RDS |

</div>
