<style>
  @page {
    size: A4;
    margin: 11mm 12mm 13mm 12mm;
  }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    color: #0f172a;
    line-height: 1.4;
    font-size: 9.2pt;
  }
  .hero-banner {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #1d4ed8 100%);
    color: #ffffff;
    padding: 14px 18px;
    border-radius: 10px;
    margin-bottom: 9px;
  }
  .hero-banner h1 {
    color: #ffffff;
    border: none;
    margin: 0 0 4px 0;
    padding: 0;
    font-size: 18pt;
  }
  .hero-banner code {
    background: rgba(255,255,255,0.18);
    color: #ffffff;
    padding: 1px 5px;
    border-radius: 4px;
  }
  .hero-meta {
    font-size: 8.6pt;
    color: #dbeafe;
  }
  .tech-strip {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 7px;
    margin: 7px 0 10px 0;
  }
  .tech-badge {
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-top: 3px solid #2563eb;
    border-radius: 8px;
    padding: 6px 5px;
    text-align: center;
    font-size: 8pt;
    font-weight: 700;
    color: #1e293b;
  }
  .tech-badge span {
    display: block;
    font-size: 7pt;
    font-weight: 500;
    color: #64748b;
    margin-top: 2px;
  }
  .diagram-box {
    background: #ffffff;
    border: 1.5px solid #cbd5e1;
    border-radius: 10px;
    padding: 7px 8px 4px 8px;
    margin: 5px 0 8px 0;
  }
  .callout {
    background: #eff6ff;
    border-left: 4px solid #2563eb;
    border-radius: 0 8px 8px 0;
    padding: 7px 11px;
    margin: 6px 0 8px 0;
    font-size: 8.6pt;
  }
  h2 {
    font-size: 12.6pt;
    color: #1e3a8a;
    border-left: 4px solid #2563eb;
    padding-left: 9px;
    margin-top: 6px;
    margin-bottom: 5px;
  }
  h3 {
    font-size: 10pt;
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
    padding: 3.8px 6px;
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
    max-height: 190px !important;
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
  <h1>MarketFlow &mdash; Complete System &amp; Cloud Architecture</h1>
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

### 1.1 Architectural Tier Breakdown &amp; Technology Choices

<div class="keep-together">

| Architectural Tier | Components | Why Chosen Over Alternatives &amp; Design Benefit |
|---|---|---|
| **Edge &amp; Ingress** | `marketflow-dev-alb` (Public Subnets) | Layer-7 path routing (`/api/*` vs `/*`), `/health` target checks, zero public exposure of backend/DB |
| **Frontend SPA** | React 18 + TypeScript + Vite + Nginx | Strict compile-time safety (`tsc -b`), fast bundle (`110 kB` gzipped), interactive flowchart designer |
| **API &amp; Compute** | FastAPI + 4 ECS Fargate Services | Async OpenAPI validation + serverless Fargate containers (`awsvpc` ENIs) with zero EC2 patching |
| **Async Broker** | ElastiCache Redis + Celery Beat + SQS | Decouples HTTP intake from 50k–1M row runs (`USE_CELERY_DISPATCH=true`), eliminating ALB `504` timeouts |
| **Data Processing** | Polars + Apache Arrow (Rust/SIMD) | Multi-threaded columnar execution (`51.74s` for `1M` rows vs minutes/OOM in Pandas) + Parquet checkpoints |
| **Data &amp; Reference** | Dual RDS (`marketflow-dev-pg` + `leadflow-db`) + 5 S3 | Isolates Company CRM state from Acxiom postal/compliance data; S3 stores raw, outputs &amp; reference overlays |

</div>

<div class="callout">
  <strong>Core Design Goal:</strong> Support multi-bank direct mail governance (10 partner banks, 4 RBAC roles, Maker-Checker circuit breakers) while processing 1,000,000+ prospect records cleanly with full row-level lineage and zero browser/ALB timeouts.
</div>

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

### 2.1 Security Group Chaining, NACL &amp; IAM Controls

<div class="keep-together">

| Security Boundary | Scope &amp; State | Inbound / Outbound Rule &amp; Purpose in MarketFlow |
|---|---|---|
| **`ALB-SG` (Security Group)** | Resource-level, **Stateful** | Allows `:80/:443` from `0.0.0.0/0`; return responses allowed automatically |
| **`ECS-SG` (Security Group)** | ENI-level (`awsvpc`), **Stateful** | Allows `:8000` (API) &amp; `:80` (Frontend) **only from `ALB-SG`** — never directly from the internet |
| **`Data-SG` (Security Group)** | RDS &amp; Redis, **Stateful** | Allows `:5432` (PostgreSQL) &amp; `:6379` (Redis) **only from `ECS-SG`** &amp; `SSM-SG` |
| **VPC NACL** | Subnet-level, **Stateless** | Perimeter Allow/Deny filter evaluated in rule-number order (requires explicit ephemeral return ports) |
| **SSM Bastion Tunnel** | EC2 in VPC (No SSH port `22`) | AWS Systems Manager port-forwarding (`localhost:15432` / `:15433`) for secure pgAdmin access to private RDS |
| **KMS &amp; Secrets Manager** | IAM Task Execution Role | Encrypts S3/RDS at rest; injects `DATABASE_URL`, `ACXIOM_DATABASE_URL`, `JWT_SECRET_KEY`, `PII_ENCRYPTION_KEY` |

</div>

### 2.2 ALB Path Routing &amp; Zero-Downtime Rolling Deployment Flow

<div class="keep-together">

| Request Path Pattern | Target Group &amp; Port | Health Check &amp; Deployment Behavior |
|---|---|---|
| `/api/*`, `/docs`, `/health`, `/openapi.json` | `marketflow-dev-api-tg` (`:8000`) | Polls `/health` (`200 OK`); ECS registers new task ENI IP before draining old tasks |
| `/*` (All SPA Routes) | `marketflow-dev-fe-tg` (`:80`) | Polls `/` (`200 OK`); Nginx serves `index.html` fallback for React Router |

</div>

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

### 3.1 ECS Service Sizing, Celery Concurrency &amp; Scaling Strategy

<div class="keep-together">

| ECS Service / Queue | Task Sizing | Concurrency &amp; Scaling Behavior |
|---|---|---|
| **`marketflow-dev-api`** | `1024 CPU / 2048 MB` | Handles HTTP CRUD, auth, intake validation; offloads pipeline runs to Redis (`201 QUEUED` in `&lt;200ms`) |
| **`marketflow-dev-worker`** | `1024 CPU / 4096 MB` (`12 GB` for 1M) | `MainProcess` forks `ForkPoolWorker` per task; scaling `desiredCount` horizontally adds instant queue capacity |
| **`marketflow-dev-beat`** | `256 CPU / 512 MB` | Single lightweight scheduler triggering `consume_sqs_intake_task` every `60s` |
| **`marketflow-dev-frontend`** | `256 CPU / 512 MB` | Stateless Nginx container serving React SPA static assets |

</div>

### 3.2 Dual Intake Paths &amp; Failure Recovery

<div class="keep-together">

| Intake Path | Entry Mechanism | Validation &amp; Recovery Guarantees |
|---|---|---|
| **UI Staged Intake** | `/intake` &rarr; `/upload` | Runs 6 pre-check gates (extension, size, UTF-8, columns, SHA-256 duplicate, layout mapping) + AI Auto-Map |
| **S3 Auto-Intake** | `s3://landing/partners/{code}/inbox/` | S3 `ObjectCreated` &rarr; SQS &rarr; Beat auto-creates `Run` using partner's published pipeline &amp; active layout |
| **Checkpoint Recovery** | S3 `.parquet` per stage | If a worker crashes or a stage pauses (`NEEDS_REVIEW`), `retry_failed_run` / Approval resumes from checkpoint |

</div>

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

### 4.1 Visual-Order Execution, Sandboxes &amp; Governance Controls

<div class="keep-together">

| Architectural Mechanism | Internal Design &amp; Business Guarantee |
|---|---|
| **100% Visual-Order Loop** | `run_service.py` iterates `for node in sorted(nodes_json, key=order)` &mdash; dragging `NCOA` above `CASS` or inserting Custom Python/SQL executes in exact canvas order |
| **Locked Stage 1 Gates** | `1. File Upload` and `2. File Standardisation` are locked (`No Skip / No Move`) so every file passes schema &amp; checksum verification |
| **Maker-Checker Circuit Breaker** | Breaching `stop_pct` pauses job (`NEEDS_REVIEW`) and saves `.parquet` checkpoint; `DATA_OPS` requests override, second-person `ADMIN` approves in `/approvals` |
| **Python AST &amp; SQL Sandboxes** | Python permits `{polars, re, math, datetime}` (blocks `os`/`open`/`eval`/`subprocess`); SQL permits read-only `SELECT`/`WITH` queries only |
| **Rules Sandbox (`/rules`)** | Dry-runs draft rules/tolerances against historical runs in memory with zero DB/S3 mutation (`IntakeError` &rarr; `HTTP 400`) |

</div>

<div class="callout">
  <strong>Why 100% Visual Order Matters:</strong> Banks can tailor execution order per campaign (e.g., running Custom Age/Tier filtering or State Exclusions before CASS/NCOA to avoid paying postal hygiene costs on ineligible records).
</div>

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

### 5.1 AI/ML Models &amp; Live AWS `ALLY_1M_DEMO_2026` (`Job #467`) Proof

<div class="keep-together">

| Model / Benchmark Milestone | Metrics / Recorded AWS Timing | Purpose / Verified Output |
|---|---|---|
| **Production Propensity** | Logistic (`marketflow-propensity-v1`) | Scores mailable rows (`HIGH`/`MEDIUM`/`LOW`) + rationale (`87.95%` predicted rate on `Job #467`) |
| **Experimental Responder** | `HistGradientBoosting` (`400k` rows, `ROC-AUC = 0.8443`) | Beta US-State &amp; Age conversion forecast (`IL: 86.3%`, `AZ: 85.6%`, `AL: 44.4%`, `AR: 29.9%`, `AK: 19.6%`) |
| **Beta Anomaly Guardrail** | `IsolationForest` (`5k+1k` rows, `F1 = 0.9524`) | Flags synthetic/bot files (`AI_ANOMALY_RISK_HIGH`) at Stage 1 (`Precision=0.9091`, `Recall=1.0000`) |
| **Beta Fuzzy Address Repair** | `TF-IDF` + Cosine Similarity (`691` CASS rows) | Repairs misspelled streets/suffixes post-CASS (`185/200 = 92.5%` repair accuracy) |
| **1M Core Polars Pipeline** | **`51.74 seconds`** (`17:03:14` &rarr; `17:04:06 IST`) | Wrote 6 Parquet checkpoints + `final_mail_file.csv` (`127.89 MB`) + `rejects` (`44.17 MB`) |
| **1M End-to-End Celery Task** | **`297.17 seconds` (`4m 57s`)** | Persisted RDS lineage, AI scores, Compliance/Seed PDFs, DBM `#440`, SES email |

</div>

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

### 6.1 Storage Inventory, Dual-RDS Separation &amp; Security Governance

<div class="keep-together">

| Store / Control | AWS Identifier | Role &amp; Governance Rule |
|---|---|---|
| **Company CRM RDS** | `marketflow-dev-pg` (`DATABASE_URL`) | Operational `users`, `partners`, `campaigns`, `partner_pipelines`, `runs`, `record_lineage`, `dbm_job_reports`, `approvals`, `audit_logs` |
| **Acxiom Reference RDS** | `leadflow-db` (`ACXIOM_DATABASE_URL`) | External USPS CASS reference, NCOA movers, global/client suppressions, state exclusions, FMG seeds |
| **5 Amazon S3 Buckets** | `landing`, `raw`, `outputs`, `reference`, `seed-decoy` | Staged intake, immutable raw, CSV/Parquet/PDFs, dynamic `cass/`/`ncoa/` &amp; Seed overlays merged at runtime |
| **4-Role RBAC &amp; PII** | `ADMIN`, `DATA_OPS`, `ANALYST`, `READ_ONLY` | Fernet AES encryption at rest in `record_lineage`; masked PII (`J***`, `*** MAIN ST`, `****-**-12`) for `ANALYST`/`READ_ONLY` |
| **Audit, PDFs &amp; Delivery** | CloudWatch, Amazon SES, `fpdf2` | Immutable `audit_logs`, `compliance_certificate.pdf`, `seed_decoy_qa_report.pdf`, automated DBM emails |
| **Local Offline Parity** | `STORAGE_BACKEND=local` + SQLite | Full platform &amp; 300-test Playwright E2E compatibility locally with `$0/hr` AWS cost when cloud is torn down |

</div>
