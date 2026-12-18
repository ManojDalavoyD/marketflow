# MarketFlow — AWS & System Architecture

MarketFlow is LBG's enterprise direct-mail operations, postal hygiene, and AI governance platform. It decouples interactive web requests from high-volume Polars batch execution across private AWS VPC subnets.

---

## 1. AWS Deployment Architecture

```mermaid
flowchart TB
    U["User Browser\nReact 18 + TypeScript SPA"] -->|HTTP / HTTPS| ALB["Application Load Balancer\nmarketflow-dev-alb (Public Subnets)"]
    ALB -->|"/* UI Routes"| FE["ECS: Frontend\nNginx SPA (:80)"]
    ALB -->|"/api/* · /docs · /health"| API["ECS: FastAPI Service (:8000)"]

    subgraph ECS["Amazon ECS Fargate (marketflow-dev-cluster · Private Subnets)"]
        FE
        API
        BEAT["ECS: Celery Beat\n(60s SQS Poller)"]
        WRK["ECS: Celery + Polars Worker"]
    end

    API -->|Dispatch job| REDIS[("ElastiCache Redis (:6379)")]
    SQS["Amazon SQS:\ns3-intake-events"] --> BEAT -->|Auto-intake task| REDIS
    REDIS -->|Dequeue run| WRK
    API -->|Config, RBAC & status| CRM[("Company CRM RDS:\nmarketflow-dev-pg")]
    WRK -->|Metrics & lineage| CRM
    WRK -->|CASS, NCOA & Seeds| ACX[("Acxiom RDS:\nleadflow-db")]
    API -->|Raw file upload| S3["5 Amazon S3 Buckets:\nlanding · raw · outputs · reference · seed-decoy"]
    WRK -->|Inputs, checkpoints & PDFs| S3
    WRK -->|DBM notifications| SES["Amazon SES"]
```

### End-to-End Execution Flow & Architectural Rationale

1. **Public Ingress & Private VPC Isolation:** All browser and API traffic enters through `marketflow-dev-alb` in public subnets. Using VPC internal `local` routing and `awsvpc` ENI target groups, the ALB forwards SPA routes to Nginx (`:80`) and API calls to FastAPI (`:8000`) without exposing any container or database to the internet.
2. **Async Queue Decoupling:** With `USE_CELERY_DISPATCH=true`, FastAPI validates permissions, persists the raw file to S3, creates a `QUEUED` job in `marketflow-dev-pg`, and pushes the task ID to ElastiCache Redis. This returns `201 Created` in milliseconds so 50k–1M row jobs never hit ALB `504` timeouts.
3. **High-Throughput Processing & Dual-RDS Isolation:** The Celery worker pulls the job, merges external postal/compliance data from Acxiom RDS (`leadflow-db`) and S3 reference overlays, runs the vectorized Polars pipeline, writes CSV/Parquet/PDF deliverables to S3, and dispatches DBM reports via Amazon SES.

---

## 2. Compute Services, Data Stores & Security

Provisioned via Terraform IaC in `ap-southeast-2`, the platform separates stateless web/API tiers from stateful PostgreSQL 16 databases, Redis queues, and a 5-bucket S3 data lake.

### ECS Fargate Microservices

| Service | Sizing & Architectural Role |
|---|---|
| `marketflow-dev-api` | `1024 CPU / 2048 MB`. FastAPI REST server handling JWT auth, 4-role RBAC, intake pre-checks, campaign/pipeline CRUD, Rules Sandbox dry-runs, and Celery task dispatch. |
| `marketflow-dev-worker` | `1024 CPU / 4096 MB` (`12 GB` for 1M runs). Celery prefork worker executing Polars transformations, ML scoring, Parquet checkpoints, PDF certificates, and SES mail. |
| `marketflow-dev-beat` | `256 CPU / 512 MB`. Lightweight scheduler polling `marketflow-dev-s3-intake-events` (SQS) every 60 seconds for hands-free partner file drops in S3. |
| `marketflow-dev-frontend` | `256 CPU / 512 MB`. Nginx container serving the React 18 + TypeScript + Vite SPA inside private subnets behind the ALB. |

### Dual-RDS Separation & 5-Bucket S3 Data Lake

| Store | Identifier & Purpose |
|---|---|
| **Company CRM RDS** | `marketflow-dev-pg` (PostgreSQL 16). Owns operational state: `users`, `partners`, `partner_layouts`, `campaigns`, `partner_pipelines`, `runs`, `record_lineage`, `dbm_job_reports`, and `approvals`. |
| **Acxiom Reference RDS** | `leadflow-db` (PostgreSQL 16). Isolates third-party compliance data: USPS CASS address reference, NCOA movers, global/client suppressions, state exclusions, and FMG Seed/Decoy addresses. |
| **5 Amazon S3 Buckets** | `landing` (partner inbox & staged files), `raw` (immutable raw CSVs), `outputs` (mail/reject CSVs, Parquet checkpoints, PDFs), `reference` (dynamic CASS/NCOA), `seed-decoy` (FMG seeds). |
| **Redis & SQS** | ElastiCache Redis queues Celery tasks from API and Beat; SQS captures S3 `ObjectCreated` events so partner drops trigger automated runs without manual uploads. |

### Zero-Trust Networking, PII Encryption & Verified Scale

Security Groups chain strictly from edge to data (`ALB-SG -> ECS-SG -> Data-SG`), ensuring ports `5432` and `6379` are reachable only from ECS tasks and the SSM Bastion. Sensitive PII in `record_lineage` is Fernet AES-encrypted at rest and masked for `ANALYST` and `READ_ONLY` roles. On live AWS ECS, Campaign `ALLY_1M_DEMO_2026` (Job `#467`, `1,000,000` rows) completed core Polars execution in `51.74s` and full end-to-end processing in `297.17s`.

---

## 3. 100% Visual-Order Pipeline & AI/ML Stages

Unlike rigid stage-locked systems, MarketFlow executes nodes in exact top-to-bottom visual order (`for node in sorted(nodes_json, key=order)`) using Polars + Apache Arrow, while locking Stage 1 intake gates.

### Intake, Validation & Postal Hygiene

| Widget | Responsibility |
|---|---|
| **1 File upload (Locked)** | Validates file extension, byte limit, UTF-8/delimiter, column count, and SHA-256 duplicate checksum before staging. |
| **2 File standardisation (Locked)** | Maps partner CSV/XLSX headers via active Partner Layout (or AI Auto-Map) into canonical `Utf8` columns. |
| **19 Beta AI anomaly guardrail** | `IsolationForest` (`F1 = 0.9524`) flags synthetic/bot batches (`AI_ANOMALY_RISK_HIGH`) before downstream processing. |
| **3 Client rules** | Vectorized checks for required fields, ZIP5, US state, age range, and junk tokens (`VAL_INVALID_ZIP`, `VAL_JUNK_VALUE`, etc.). |
| **4 Address hygiene (CASS)** | Standardizes streets to USPS format, appends ZIP+4, and verifies DPV deliverability against Acxiom RDS + S3 `cass/`. |
| **5 Post-hygiene audit (NCOA)** | Applies National Change of Address mover updates from Acxiom RDS + S3 `ncoa/` overlay. |
| **20 Beta AI fuzzy CASS** | `TF-IDF` cosine similarity (`92.5%` accuracy) repairs misspelled street names and suffixes post-CASS. |

### Audience Linking, Matching & Suppression

| Widget | Responsibility |
|---|---|
| **6 Media link & 7 Universe** | Attaches campaign `offer_code` and merges incoming records with the configured campaign universe. |
| **8 Member match & 9 Split** | Identifies existing CRM customers and filters to `ALL`, `PROSPECT_ONLY`, or `MEMBER_ONLY`. |
| **10 Global & 11 State filter** | Drops DNC/deceased records and enforces regulatory product-state bans + campaign licensed `allowed_states`. |
| **12 Deduplication** | Runs `STRICT` (`1-Mail-Per-Roof` household merge) or relaxed individual deduplication (`DEDUPE_*`). |
| **13 Client suppression** | Applies JIT CRM exclusion lists and prior-responder suppression rules. |

### Selection, AI Propensity & Fulfilment Output

| Widget | Responsibility |
|---|---|
| **14 Seed / decoy QA** | Injects FMG Seed/Decoy QA postal addresses merged from Acxiom RDS and S3 `marketflow-dev-seed-decoy`. |
| **15 Selection & AI propensity** | Applies `control_holdout_pct`, scores with `marketflow-propensity-v1` & `HistGradientBoosting` (`ROC-AUC 0.8443`), and caps at `max_mail_qty`. |
| **16–18 Spoken key, QC & Output** | Assigns Spoken Keys (`MF-000001`), runs Fulfilment QC, and writes Mail/Rejects CSVs + PDFs. |

---

## 4. Configuration, Governance & Delivery

Every published pipeline unifies a partner's column layout, active campaign budget/state controls, custom widget logic, and tolerance thresholds into an auditable, repeatable release.

### Design-Time Configuration & Extensibility

| Platform Module | Architectural Responsibility |
|---|---|
| **Pipeline Designer** | Interactive zoom/pan flowchart where DataOps arranges widgets, tunes per-node settings, validates dependencies, and publishes partner-scoped versions. |
| **Widget Registry & Sandboxes** | Supports custom Python (AST-sandboxed `polars`/`re`/`math`/`datetime`, blocking `os`/`open`/`eval`) and read-only SQL (`SELECT`/`WITH`) widgets without redeploying containers. |
| **Rules Sandbox** | Dry-runs draft rules and tolerance thresholds in memory against historical S3 raw files without mutating production RDS tables or outputs. |
| **Campaign Governance** | Enforces `ACTIVE`-only campaign selection across Intake/Upload, `end_date >= start_date`, volume caps, `$0.65`/piece spend tracking, and control holdouts. |

### Maker-Checker Circuit Breakers & Checkpointing

As each node completes, the worker records input, pass, and rejection counts alongside a stage `.parquet` checkpoint in S3. If a stage's rejection percentage breaches its configured `stop_pct`, execution halts safely in `NEEDS_REVIEW` instead of mailing corrupted data.

An operator (`DATA_OPS`) can either reject the file back to the partner or request an override; a second independent user (`ADMIN`) must approve in `/approvals` to resume the job directly from its saved Parquet checkpoint.

### Deliverables, Reporting & Deployment Parity

| Output / Capability | Purpose & Operational Guarantee |
|---|---|
| **Accepted & Rejects CSVs** | `final_mail_file.csv` (with ZIP+4, Spoken Key, Offer Code, Seeds) and `rejects_with_reasons.csv`, with role-based PII masking applied at download. |
| **Compliance & Seed PDFs** | `compliance_certificate.pdf` and `seed_decoy_qa_report.pdf` generated via `fpdf2` for audit sign-off. |
| **DBM Reports & SES** | Automated DBM Team portal with search/verification filters, AI/ML conversion tables, and Amazon SES email delivery. |
| **Cloud & Local Parity** | Deployed via ECR/ECS rolling updates and Terraform IaC; runs identically offline with SQLite + `STORAGE_BACKEND=local` (verified by 300 Playwright E2E tests). |
