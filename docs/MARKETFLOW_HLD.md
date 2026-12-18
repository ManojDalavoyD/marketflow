<style>
  @page {
    size: A4;
    margin: 12mm 12mm 14mm 12mm;
  }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    color: #0f172a;
    line-height: 1.46;
    font-size: 9.5pt;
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
    font-size: 19pt;
  }
  .hero-banner code {
    background: rgba(255,255,255,0.18);
    color: #ffffff;
    padding: 1px 5px;
    border-radius: 4px;
  }
  .hero-meta {
    font-size: 8.8pt;
    color: #dbeafe;
  }
  .tech-strip {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 7px;
    margin: 8px 0 12px 0;
  }
  .tech-badge {
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-top: 3px solid #2563eb;
    border-radius: 8px;
    padding: 7px 5px;
    text-align: center;
    font-size: 8.2pt;
    font-weight: 700;
    color: #1e293b;
  }
  .tech-badge span {
    display: block;
    font-size: 7.2pt;
    font-weight: 500;
    color: #64748b;
    margin-top: 2px;
  }
  .diagram-box {
    background: #ffffff;
    border: 1.5px solid #cbd5e1;
    border-radius: 10px;
    padding: 8px 8px 4px 8px;
    margin: 6px 0 10px 0;
  }
  .callout {
    background: #eff6ff;
    border-left: 4px solid #2563eb;
    border-radius: 0 8px 8px 0;
    padding: 8px 12px;
    margin: 8px 0 10px 0;
    font-size: 9pt;
    color: #1e293b;
  }
  h2 {
    font-size: 13pt;
    color: #1e3a8a;
    border-left: 4px solid #2563eb;
    padding-left: 9px;
    margin-top: 8px;
    margin-bottom: 6px;
  }
  h3 {
    font-size: 10.4pt;
    color: #1e293b;
    margin-top: 9px;
    margin-bottom: 4px;
  }
  p {
    margin: 0 0 7px 0;
    color: #334155;
    text-align: justify;
  }
  ul {
    margin: 4px 0 8px 0;
    padding-left: 18px;
  }
  li {
    margin-bottom: 3px;
    color: #334155;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 4px 0 9px 0;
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
    padding: 4.5px 7px;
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
    font-size: 8pt;
  }
  .mermaid svg {
    width: 100% !important;
    max-width: 100% !important;
    max-height: 195px !important;
    height: auto !important;
    display: block;
    margin: 0 auto;
  }
  @media print {
    h1, h2, h3, h4 {
      break-after: avoid !important;
      page-break-after: avoid !important;
    }
    img, svg, table, thead, tbody, tr, pre, blockquote, .mermaid, .keep-together, .diagram-box, .tech-strip, .hero-banner, .callout {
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
  <h1>MarketFlow &mdash; High-Level Architecture &amp; Design (HLD)</h1>
  <div class="hero-meta">
    <strong>System:</strong> LBG Direct Mail Operations, Hygiene &amp; AI Governance &nbsp;|&nbsp;
    <strong>Cloud:</strong> AWS <code>ap-southeast-2</code> (Terraform IaC) &nbsp;|&nbsp;
    <strong>Repo:</strong> github.com/ManojDalavoyD/marketflow
  </div>
</div>

<div class="tech-strip">
  <div class="tech-badge">
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" style="margin:0 auto 3px;"><circle cx="12" cy="12" r="9" stroke="#0284c7" stroke-width="2"/><ellipse cx="12" cy="12" rx="9" ry="3.5" stroke="#0284c7" stroke-width="1.5"/><circle cx="12" cy="12" r="1.8" fill="#0284c7"/></svg>
    React 18 + Vite
    <span>TypeScript SPA</span>
  </div>
  <div class="tech-badge">
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" style="margin:0 auto 3px;"><circle cx="12" cy="12" r="9" fill="#0d9488"/><path d="M13 6L8 13h4l-1 5 5-7h-4l1-5z" fill="#fff"/></svg>
    FastAPI
    <span>Python 3.11 REST</span>
  </div>
  <div class="tech-badge">
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" style="margin:0 auto 3px;"><rect x="3" y="4" width="18" height="16" rx="3" fill="#ea580c"/><path d="M7 9h10M7 12h7M7 15h10" stroke="#fff" stroke-width="2" stroke-linecap="round"/></svg>
    ECS Fargate
    <span>4 Private Services</span>
  </div>
  <div class="tech-badge">
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" style="margin:0 auto 3px;"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z" fill="#dc2626"/><circle cx="12" cy="12" r="3" fill="#fff"/></svg>
    Celery + Redis
    <span>Async Queue</span>
  </div>
  <div class="tech-badge">
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" style="margin:0 auto 3px;"><ellipse cx="12" cy="6" rx="7" ry="3" fill="#2563eb"/><path d="M5 6v6c0 1.66 3.13 3 7 3s7-1.34 7-3V6" stroke="#2563eb" stroke-width="2" fill="#dbeafe"/><path d="M5 12v6c0 1.66 3.13 3 7 3s7-1.34 7-3v-6" stroke="#2563eb" stroke-width="2" fill="#eff6ff"/></svg>
    Dual RDS PG 16
    <span>CRM + Acxiom</span>
  </div>
  <div class="tech-badge">
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" style="margin:0 auto 3px;"><path d="M4 7l8-4 8 4v10l-8 4-8-4V7z" fill="#16a34a"/><path d="M8 12l3 3 5-6" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
    5 S3 + Polars
    <span>1M Rows / 51.7s</span>
  </div>
</div>

## 1. End-to-End AWS Cloud &amp; System Context

<div class="diagram-box keep-together">

```mermaid
flowchart LR
    U["User Browser\nReact 18 + Vite"] -->|HTTP :80| ALB["AWS ALB\nPublic Subnets"]
    ALB -->|"/* UI"| FE["ECS: Frontend\nNginx SPA :80"]
    ALB -->|"/api/* API"| API["ECS: FastAPI\n:8000"]
    API -->|Queue Job| REDIS[("ElastiCache\nRedis :6379")]
    SQS["SQS Intake\nEvents"] --> BEAT["ECS: Beat\n60s Poller"] --> REDIS
    REDIS --> WRK["ECS: Worker\nCelery + Polars"]
    WRK --> RDS[("Dual RDS PG 16\nCRM + Acxiom")]
    WRK --> S3["5 S3 Buckets\n& Amazon SES"]
```

</div>

<div class="keep-together">

| Architectural Tier | Components | Why Chosen &amp; Design Benefit |
|---|---|---|
| **Edge &amp; Ingress** | `marketflow-dev-alb` (Public Subnets) | Layer-7 HTTP routing (`/api/*` vs `/*`), `/health` checks, single public entry point |
| **Private Compute** | 4 ECS Fargate Services (`awsvpc`) | Serverless containers with zero host patching and zero public IPs |
| **Async Broker** | ElastiCache Redis + Celery Beat + SQS | Offloads heavy 50k–1M row jobs (`USE_CELERY_DISPATCH=true`), avoiding ALB `504` timeouts |
| **Data &amp; Reference** | Dual RDS (`marketflow-dev-pg` + `leadflow-db`) + 5 S3 | Clean separation of Company CRM state vs Acxiom postal/compliance data |

</div>

### Executive Architectural Narrative

MarketFlow is engineered as a cloud-native, multi-bank direct mail operations platform supporting 10 financial partner institutions, strict regulatory compliance, and 1,000,000+ row campaign batches. Rather than coupling file ingestion and heavy data hygiene to synchronous HTTP request handlers, the platform isolates interactive web traffic (`marketflow-dev-api` and `marketflow-dev-frontend`) from asynchronous batch compute (`marketflow-dev-worker` and `marketflow-dev-beat`).

When an operator uploads a prospect file or drops a batch into an S3 partner inbox, FastAPI immediately verifies role permissions, writes the immutable raw payload to S3, creates a `QUEUED` job record in PostgreSQL, and dispatches the run ID to ElastiCache Redis. This ensures sub-second UI responsiveness while allowing dedicated Polars workers to execute postal standardization, household deduplication, AI scoring, and PDF certificate generation reliably in the background.

<div class="page-break"></div>

## 2. VPC Network Isolation, ALB Routing &amp; Security Boundaries

<div class="diagram-box keep-together">

```mermaid
flowchart LR
    INET["Internet"] -->|":80 / :443"| ALBSG["Public Subnet\nALB-SG"]
    ALBSG -->|":8000 / :80\nVPC Local Route"| ECSSG["Private Subnet\nECS-SG (4 Services)"]
    ECSSG -->|":5432 PG / :6379 Redis"| DATASG["Private Subnet\nData-SG (Dual RDS + Redis)"]
    SSM["SSM Bastion"] -.->|":15432 / :15433"| DATASG
```

</div>

### 2.1 Security Group vs. Network ACL &amp; IAM Boundaries

<div class="keep-together">

| Boundary | Scope &amp; State | Inbound / Outbound Rule in MarketFlow |
|---|---|---|
| **`ALB-SG` (Security Group)** | Resource-level, **Stateful** | Allows `:80/:443` from `0.0.0.0/0`; return traffic allowed automatically |
| **`ECS-SG` (Security Group)** | ENI-level (`awsvpc`), **Stateful** | Allows `:8000` (API) &amp; `:80` (Frontend) **only from `ALB-SG`** |
| **`Data-SG` (Security Group)** | RDS &amp; Redis, **Stateful** | Allows `:5432` (PostgreSQL) &amp; `:6379` (Redis) **only from `ECS-SG`** &amp; `SSM-SG` |
| **VPC NACL** | Subnet-level, **Stateless** | Perimeter Allow/Deny filter evaluated in rule-number order |
| **KMS &amp; Secrets** | IAM Task Execution Role | Injects `DATABASE_URL`, `ACXIOM_DATABASE_URL`, `JWT_SECRET_KEY`, `PII_ENCRYPTION_KEY` |

</div>

### 2.2 How ALB Reaches Private ECS Tasks &amp; Zero-Trust Controls

All ECS Fargate containers run in `awsvpc` network mode inside private VPC subnets with no public IP addresses assigned. Because the public subnets (hosting `marketflow-dev-alb`) and private subnets belong to the same `10.20.0.0/16` VPC CIDR, every route table contains an automatic `local` route that lets the ALB forward traffic directly to private task ENIs over AWS's internal backbone without traversing the Internet Gateway or a NAT Gateway.

- **Path-Based Target Routing:** ALB Listener Rules inspect every Layer-7 request: paths matching `/api/*`, `/docs`, `/health`, and `/openapi.json` route to the FastAPI Target Group (`:8000`), while all remaining UI routes (`/*`) route to the Nginx SPA Target Group (`:80`).
- **Secrets &amp; Bastion Governance:** Database credentials, Fernet PII encryption keys, and JWT secrets are stored in AWS Secrets Manager encrypted with KMS and injected into ECS containers at startup. Administrative pgAdmin access to private RDS instances is permitted solely through AWS Systems Manager (SSM) Session Manager port-forwarding, eliminating open SSH (`port 22`) exposure.

<div class="page-break"></div>

## 3. Async Queueing, Celery Distribution &amp; S3 Auto-Intake Workflow

<div class="diagram-box keep-together">

```mermaid
flowchart LR
    API["FastAPI API\nexecute_run_task.delay"] -->|Push JSON| REDIS[("ElastiCache Redis\nTask Broker")]
    S3L["S3: landing/inbox"] -->|ObjectCreated| SQS["SQS Queue"] --> BEAT["Celery Beat\n60s Poller"] --> REDIS
    REDIS --> MAIN["Worker MainProcess"]
    MAIN --> W1["ForkPoolWorker\nPolars Multi-Thread"]
```

</div>

### 3.1 ECS Service Sizing, Celery Concurrency &amp; Dual Intake Paths

<div class="keep-together">

| Component / Path | Configuration | Architectural Behavior |
|---|---|---|
| **`marketflow-dev-api`** | `1024 CPU / 2048 MB` | Validates HTTP requests, stages raw CSV to S3, creates `QUEUED` run, returns `201` immediately |
| **`marketflow-dev-worker`** | `1024 CPU / 4096 MB` (`12 GB` for 1M) | Pulls 1 task per free `ForkPoolWorker`; Polars parallelizes rows across CPU threads |
| **`marketflow-dev-beat`** | `256 CPU / 512 MB` | Polls SQS `s3-intake-events` every `60s` and dispatches auto-intake jobs |
| **UI Staged Intake** | `/intake` &rarr; `/upload` | Runs 6 pre-check gates (SHA-256, UTF-8, size, layout mapping) before launching job |
| **S3 Auto-Intake** | `partners/{code}/inbox/` | Zero-touch partner file ingestion triggered by S3 ObjectCreated &rarr; SQS &rarr; Beat |

</div>

### 3.2 Task Distribution &amp; Backpressure Mechanics

MarketFlow separates **job-level orchestration** (handled by Celery and ElastiCache Redis) from **row-level parallelism** (handled inside each worker by Polars and Apache Arrow). When multiple banks submit campaigns simultaneously, FastAPI enqueues lightweight task messages into Redis, and each free `ForkPoolWorker` process pulls exactly one job at a time. Remaining jobs stay safely queued in Redis (`QUEUED` status in Jobs Overview) until a worker process finishes, preventing memory contention across concurrent large runs.

For automated partner feeds, S3 `ObjectCreated` notifications publish events to Amazon SQS (`marketflow-dev-s3-intake-events`). Every 60 seconds, `marketflow-dev-beat` triggers `consume_sqs_intake_task`, which resolves the partner bank from its `partners/{code}/inbox/` prefix, binds its active layout and published pipeline, and dispatches `execute_run_task` into the exact same Redis queue. Horizontal throughput scales linearly simply by increasing the `marketflow-dev-worker` ECS `desiredCount` with zero code changes.

<div class="page-break"></div>

## 4. 100% Visual-Order Pipeline &amp; Maker-Checker Workflow

<div class="diagram-box keep-together">

```mermaid
flowchart LR
    A["Stage 1: Intake\n1. Upload &middot; 2. Standardise\n19. Beta Anomaly AI"] --> B["Stage 2: Hygiene\n3. Rules &middot; 4. CASS\n5. NCOA &middot; 20. Fuzzy AI"]
    B --> C["Stage 3-4: Match\n6. Media &middot; 7. Universe\n8. Match &middot; 9. Split"]
    C --> D["Stage 5: Suppress\n10. Global &middot; 11. State\n12. Dedupe &middot; 13. Client"]
    D --> E["Stage 6-7: Output\n14. Seeds &middot; 15. AI Cap\n16-18. CSV &amp; PDFs"]
```

</div>

### 4.1 Execution Guarantees, Sandboxes &amp; Governance Controls

<div class="keep-together">

| Architectural Mechanism | Design &amp; Business Guarantee |
|---|---|
| **100% Visual-Order Loop** | Executes `for node in sorted(nodes_json, key=order)` &mdash; dragging `NCOA` above `CASS` or inserting Custom Python/SQL executes in exact visual order |
| **Maker-Checker Circuit Breaker** | Breaching `stop_pct` pauses job (`NEEDS_REVIEW`) and saves `.parquet` checkpoint; `DATA_OPS` requests override, second-person `ADMIN` approves in `/approvals` |
| **Python AST &amp; SQL Sandboxes** | Python permits `{polars, re, math, datetime}` (blocks `os`/`open`/`eval`); SQL permits read-only `SELECT`/`WITH` queries only |
| **Rules Sandbox (`/rules`)** | Dry-runs draft rules/thresholds against historical runs in memory with zero DB/S3 mutation |

</div>

### 4.2 Business Rationale &amp; Checkpoint Recovery

Traditional direct-mail engines hardcode stage execution order, forcing every partner into a rigid sequence. MarketFlow's **100% Visual-Order Engine** gives Operations full control: DataOps can reorder `NCOA` ahead of `CASS`, run regulatory state exclusions before paid postal hygiene, or insert custom Python/SQL business rules directly in Pipeline Designer. Only nodes `1. File Upload` and `2. File Standardisation` are locked to guarantee schema and SHA-256 integrity.

To protect against corrupted partner files, every stage evaluates `rejected_pct` against configured `warn_pct` and `stop_pct` thresholds. Breaching `stop_pct` halts execution in `NEEDS_REVIEW` and persists a stage `.parquet` checkpoint in S3. A `DATA_OPS` user can inspect exact drop reasons and request an override, which requires second-person `ADMIN` approval in `/approvals` before resuming cleanly from that checkpoint.

<div class="page-break"></div>

## 5. AI/ML Architecture &amp; 1,000,000-Row AWS Benchmark Proof

<div class="diagram-box keep-together">

```mermaid
flowchart LR
    IN["Intake\n1,000,000 rows\n(90.52 MB)"] --> VAL["Client Rules\n-60,000\n(940,000 pass)"]
    VAL --> HYG["CASS + NCOA\n940,000 pass\n(0 drops)"]
    HYG --> SUPP["State Filter\n-60,000 (NY/FL/MA)\n(880,000 pass)"]
    SUPP --> DED["Deduplication\n-80,000\n(800,000 pass)"]
    DED --> OUT["Final Output + 2 Seeds\n800,002 Mailable\nCore: 51.74s | E2E: 297.17s"]
```

</div>

### 5.1 AI/ML Models &amp; Live AWS `ALLY_1M_DEMO_2026` (`Job #467`) Timing

<div class="keep-together">

| Model / Benchmark Milestone | Metrics / Recorded AWS Timing | Purpose / Output |
|---|---|---|
| **Production Propensity** | Logistic (`marketflow-propensity-v1`) | `HIGH` / `MEDIUM` / `LOW` tiers + `TOP_PROPENSITY` ranking |
| **Experimental Responder** | `HistGradientBoosting` (`400k` rows, `ROC-AUC = 0.8443`) | Beta US-State &amp; Age conversion scoring in DBM Reports |
| **Beta Anomaly &amp; Fuzzy CASS** | `IsolationForest` (`F1 = 0.9524`), `TF-IDF` (`92.5%` repair) | Bot anomaly flagging (`AI_ANOMALY_RISK_HIGH`) &amp; street typo repair |
| **1M Core Polars Pipeline** | **`51.74 seconds`** (`17:03:14` &rarr; `17:04:06 IST`) | Wrote 6 Parquet checkpoints + `final_mail_file.csv` (`127.89 MB`) + `rejects` (`44.17 MB`) |
| **1M End-to-End Celery Task** | **`297.17 seconds` (`4m 57s`)** | Persisted RDS lineage, AI scores, Compliance/Seed PDFs, DBM `#440`, SES email |

</div>

### 5.2 AI/ML Governance &amp; Benchmark Takeaways

MarketFlow embeds machine learning at three operational checkpoints without sacrificing deterministic auditability. At intake, `IsolationForest` inspects structural token, ZIP, and birth-year distributions to catch synthetic or bot-generated partner files (`AI_ANOMALY_RISK_HIGH`). Post-CASS, the `TF-IDF` Cosine Similarity model recovers misspelled street names against `691` standardized USPS reference records (`92.5%` repair accuracy). Finally, at selection and reporting, `marketflow-propensity-v1` and the `400k`-row `HistGradientBoosting` Beta model provide both ranked mail selection (`TOP_PROPENSITY`) and per-state conversion forecasts.

On live AWS ECS Fargate (`marketflow-dev-worker:6`), executing `1,000,000` rows (`90.52 MB`) through all validation, CASS, NCOA, state exclusion, household deduplication, seed injection, and selection filters completed core Polars processing in **`51.74 seconds`**, producing `800,002` mailable records (`$520,001.30` estimated mail spend) and full RDS/PDF/SES persistence in **`4m 57s`**.

<div class="page-break"></div>

## 6. Dual-RDS Data Lake, 5 S3 Buckets &amp; Security Controls

<div class="diagram-box keep-together">

```mermaid
flowchart LR
    LAND["S3: landing\nPartner Inbox"] --> RAW["S3: raw\nImmutable Input"]
    RAW --> PIPE["Polars Worker\n+ Parquet Checkpoints"]
    REF["S3: reference + Acxiom RDS\nCASS / NCOA / Suppressions"] --> PIPE
    SEED["S3: seed-decoy + RDS\nFMG QA Seeds"] --> PIPE
    PIPE --> OUT["S3: outputs\nMail CSV &middot; Rejects &middot; PDFs"]
    PIPE --> CRM["Company CRM RDS\nRuns &middot; Lineage &middot; DBM"]
```

</div>

### 6.1 Storage Inventory &amp; Enterprise Security Matrix

<div class="keep-together">

| Store / Control | Identifier | Role &amp; Governance Rule |
|---|---|---|
| **Company CRM RDS** | `marketflow-dev-pg` (`DATABASE_URL`) | Operational runs, campaigns, pipelines, lineage, DBM reports, approvals, audit logs |
| **Acxiom Reference RDS** | `leadflow-db` (`ACXIOM_DATABASE_URL`) | USPS CASS reference, NCOA movers, global/client suppressions, state exclusions, FMG seeds |
| **5 Amazon S3 Buckets** | `landing`, `raw`, `outputs`, `reference`, `seed-decoy` | Staged intake, immutable raw, CSV/Parquet/PDFs, dynamic CASS/NCOA &amp; Seed overlays |
| **4-Role RBAC &amp; PII** | `ADMIN`, `DATA_OPS`, `ANALYST`, `READ_ONLY` | Fernet AES encryption at rest; masked PII (`J***`, `*** MAIN ST`, `****-**-12`) for `ANALYST`/`READ_ONLY` |
| **Audit &amp; Delivery** | CloudWatch, SES, `fpdf2` | Immutable `audit_logs`, `compliance_certificate.pdf`, `seed_decoy_qa_report.pdf`, SES DBM emails |

</div>

### 6.2 Dual-Database Isolation &amp; Compliance Architecture

Separating Company CRM state (`marketflow-dev-pg`) from third-party Acxiom reference and suppression tables (`leadflow-db`) mirrors real-world banking governance boundaries: external postal/DNC feeds can be refreshed independently without risking operational campaign or run-history tables. Dynamic S3 overlays in `marketflow-dev-reference` (`cass/`, `ncoa/`) and `marketflow-dev-seed-decoy` merge seamlessly with RDS tables at runtime so operations can drop updated reference or seed files without database migrations.

Across every UI screen, API endpoint, and CSV export, 4-role RBAC (`ADMIN`, `DATA_OPS`, `ANALYST`, `READ_ONLY`) enforces partner isolation and dynamic PII masking. Every run produces an immutable `compliance_certificate.pdf`, a `seed_decoy_qa_report.pdf`, and an automated DBM Team summary dispatched via Amazon SES.
