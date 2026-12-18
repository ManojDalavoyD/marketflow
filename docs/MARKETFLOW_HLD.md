<style>
  @page {
    size: A4;
    margin: 12mm 12mm 14mm 12mm;
  }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    color: #0f172a;
    line-height: 1.45;
    font-size: 10pt;
  }
  .hero-banner {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #1d4ed8 100%);
    color: #ffffff;
    padding: 18px 22px;
    border-radius: 10px;
    margin-bottom: 12px;
  }
  .hero-banner h1 {
    color: #ffffff;
    border: none;
    margin: 0 0 6px 0;
    padding: 0;
    font-size: 21pt;
  }
  .hero-meta {
    font-size: 9.2pt;
    color: #dbeafe;
  }
  .tech-strip {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 8px;
    margin: 10px 0 14px 0;
  }
  .tech-badge {
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-top: 3px solid #2563eb;
    border-radius: 8px;
    padding: 8px 6px;
    text-align: center;
    font-size: 8.5pt;
    font-weight: 700;
    color: #1e293b;
  }
  .tech-badge span {
    display: block;
    font-size: 7.5pt;
    font-weight: 500;
    color: #64748b;
    margin-top: 2px;
  }
  .diagram-box {
    background: #ffffff;
    border: 1.5px solid #cbd5e1;
    border-radius: 10px;
    padding: 10px 10px 6px 10px;
    margin: 8px 0 12px 0;
  }
  h2 {
    font-size: 14pt;
    color: #1e3a8a;
    border-left: 4px solid #2563eb;
    padding-left: 10px;
    margin-top: 10px;
    margin-bottom: 8px;
  }
  h3 {
    font-size: 11pt;
    color: #1e293b;
    margin-top: 8px;
    margin-bottom: 4px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 6px 0 10px 0;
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
  .mermaid svg {
    width: 100% !important;
    max-width: 100% !important;
    height: auto !important;
    display: block;
    margin: 0 auto;
  }
  @media print {
    h1, h2, h3, h4 {
      break-after: avoid !important;
      page-break-after: avoid !important;
    }
    img, svg, table, thead, tbody, tr, pre, blockquote, .mermaid, .keep-together, .diagram-box, .tech-strip, .hero-banner {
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
  <h1>MarketFlow — High-Level Design (HLD)</h1>
  <div class="hero-meta">
    <strong>System:</strong> LBG Direct Mail Operations, Hygiene &amp; AI Governance Platform &nbsp;|&nbsp;
    <strong>Cloud:</strong> AWS <code>ap-southeast-2</code> (Terraform IaC) &nbsp;|&nbsp;
    <strong>Repo:</strong> github.com/ManojDalavoyD/marketflow
  </div>
</div>

<div class="tech-strip">
  <div class="tech-badge">
    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" style="margin:0 auto 4px;"><circle cx="12" cy="12" r="9" stroke="#0284c7" stroke-width="2"/><ellipse cx="12" cy="12" rx="9" ry="3.5" stroke="#0284c7" stroke-width="1.5"/><circle cx="12" cy="12" r="1.8" fill="#0284c7"/></svg>
    React 18 + Vite
    <span>TypeScript SPA</span>
  </div>
  <div class="tech-badge">
    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" style="margin:0 auto 4px;"><circle cx="12" cy="12" r="9" fill="#0d9488"/><path d="M13 6L8 13h4l-1 5 5-7h-4l1-5z" fill="#fff"/></svg>
    FastAPI
    <span>Python 3.11 REST</span>
  </div>
  <div class="tech-badge">
    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" style="margin:0 auto 4px;"><rect x="3" y="4" width="18" height="16" rx="3" fill="#ea580c"/><path d="M7 9h10M7 12h7M7 15h10" stroke="#fff" stroke-width="2" stroke-linecap="round"/></svg>
    ECS Fargate
    <span>4 Private Services</span>
  </div>
  <div class="tech-badge">
    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" style="margin:0 auto 4px;"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z" fill="#dc2626"/><circle cx="12" cy="12" r="3" fill="#fff"/></svg>
    Celery + Redis
    <span>Async Queue</span>
  </div>
  <div class="tech-badge">
    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" style="margin:0 auto 4px;"><ellipse cx="12" cy="6" rx="7" ry="3" fill="#2563eb"/><path d="M5 6v6c0 1.66 3.13 3 7 3s7-1.34 7-3V6" stroke="#2563eb" stroke-width="2" fill="#dbeafe"/><path d="M5 12v6c0 1.66 3.13 3 7 3s7-1.34 7-3v-6" stroke="#2563eb" stroke-width="2" fill="#eff6ff"/></svg>
    Dual RDS PG 16
    <span>CRM + Acxiom</span>
  </div>
  <div class="tech-badge">
    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" style="margin:0 auto 4px;"><path d="M4 7l8-4 8 4v10l-8 4-8-4V7z" fill="#16a34a"/><path d="M8 12l3 3 5-6" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
    5 S3 + Polars
    <span>1M Rows / 51.7s</span>
  </div>
</div>

## 1. High-Level System Context & AWS Cloud Topology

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

| Architectural Tier | Components | Key Design Decision |
|---|---|---|
| **Edge & Ingress** | `marketflow-dev-alb` (Public Subnets) | Layer-7 path routing (`/api/*` vs `/*`); single public entry point |
| **Private Compute** | 4 ECS Fargate Services (`awsvpc`) | Zero public IPs; ALB connects via VPC `local` route to private ENIs |
| **Async Broker** | ElastiCache Redis + Celery Beat + SQS | Offloads heavy 50k–1M row jobs (`USE_CELERY_DISPATCH=true`), avoiding `504` timeouts |
| **Data & Reference** | Dual RDS (`marketflow-dev-pg` + `leadflow-db`) + 5 S3 | Clean separation of Company CRM state vs Acxiom postal/compliance data |

</div>

<div class="page-break"></div>

## 2. VPC Network Isolation & Security Group Chaining

<div class="diagram-box keep-together">

```mermaid
flowchart TD
    INET["Internet / Partner S3"] -->|Port 80 / 443| ALBSG["Public Subnet: ALB-SG\nmarketflow-dev-alb"]
    ALBSG -->|":8000 / :80 via VPC Local Route"| ECSSG["Private Subnet: ECS-SG\nAPI · Worker · Beat · Frontend"]
    ECSSG -->|":5432 PostgreSQL & :6379 Redis"| DATASG["Private Subnet: Data-SG\nDual RDS + ElastiCache Redis"]
    SSM["SSM Bastion (No Public SSH)"] -.->|"Port Forward :15432 / :15433"| DATASG
```

</div>

<div class="keep-together">

| Security Boundary | Allowed Inbound Source | Purpose |
|---|---|---|
| **`ALB-SG`** | `0.0.0.0/0` on `80/443` | Public HTTPS/HTTP ingress for React UI & REST API |
| **`ECS-SG`** | `ALB-SG` only on `8000` & `80` | Blocks direct internet access to FastAPI & Nginx containers |
| **`Data-SG`** | `ECS-SG` & `SSM-SG` on `5432` & `6379` | Isolates PII, CRM tables, and Acxiom reference data in private subnets |
| **KMS & Secrets** | IAM Task Roles (`ecs_task_exec_role`) | Injects `DATABASE_URL`, `ACXIOM_DATABASE_URL`, `JWT_SECRET_KEY`, `PII_ENCRYPTION_KEY` at runtime |

</div>

<div class="page-break"></div>

## 3. 100% Visual-Order Pipeline Engine & AI/ML Flow

<div class="diagram-box keep-together">

```mermaid
flowchart TD
    A["Stage 1: Locked Intake\n1. File Upload · 2. Standardisation · 19. Beta Anomaly AI"] --> B["Stage 2: Rules & Hygiene\n3. Client Rules · 4. CASS · 5. NCOA · 20. Beta Fuzzy AI"]
    B --> C["Stage 3-4: Match & Split\n6. Media Link · 7. Universe · 8. Member Match · 9. Split"]
    C --> D["Stage 5: Suppression & Dedupe\n10. Global · 11. State Filter · 12. Dedupe · 13. Client Supp"]
    D --> E["Stage 6-7: Selection & Output\n14. Seed/Decoy · 15. AI Propensity · 16-18. Output CSV & PDFs"]
```

</div>

<div class="keep-together">

| Engine / AI Component | Technology & Verified Benchmark | HLD Responsibility |
|---|---|---|
| **Visual-Order Executor** | Polars + Apache Arrow (`51.74s` for `1M` rows) | Executes `sorted(nodes_json, key=order)` with Parquet stage checkpoints |
| **Custom Sandboxes** | Python AST (`{polars, re, math, datetime}`) & SQL (`SELECT`/`WITH`) | Allows partner-specific filters without container redeployment |
| **Production Propensity** | Logistic Propensity (`marketflow-propensity-v1`) | Scores mailable records (`HIGH`/`MED`/`LOW`) & drives `TOP_PROPENSITY` cap |
| **Experimental ML** | `HistGradientBoosting` (`400k` rows, `ROC-AUC = 0.8443`) | State & age conversion forecasting in DBM Reports |
| **Beta Guardrail & Fuzzy** | `IsolationForest` (`F1 = 0.9524`) & `TF-IDF` (`92.5%` repair) | Flags bot anomalies and repairs misspelled street names |

</div>

<div class="page-break"></div>

## 4. Dual-RDS, 5-Bucket S3 Data Lake & Governance

<div class="diagram-box keep-together">

```mermaid
flowchart LR
    LAND["S3: landing\nPartner Inbox"] --> RAW["S3: raw\nImmutable Input"]
    RAW --> PIPE["Polars Worker\n+ Parquet Checkpoints"]
    REF["S3: reference + Acxiom RDS\nCASS / NCOA / Suppressions"] --> PIPE
    SEED["S3: seed-decoy + RDS\nFMG QA Seeds"] --> PIPE
    PIPE --> OUT["S3: outputs\nMail CSV · Rejects · PDFs"]
    PIPE --> CRM["Company CRM RDS\nRuns · Lineage · DBM"]
```

</div>

<div class="keep-together">

| Governance & Data Control | HLD Mechanism |
|---|---|
| **Dual-RDS Separation** | `marketflow-dev-pg` owns operational runs/campaigns/lineage; `leadflow-db` owns Acxiom reference/exclusions |
| **4-Role RBAC** | `ADMIN`, `DATA_OPS`, `ANALYST`, `READ_ONLY` enforced on UI routes, FastAPI endpoints, and CSV exports |
| **Fernet PII Masking** | Encrypted at rest in `record_lineage`; masked (`J***`, `*** MAIN ST`, `****-**-12`) for `ANALYST` & `READ_ONLY` |
| **Maker-Checker Control** | Breaching stage `stop_pct` pauses job (`NEEDS_REVIEW`); requires second-person `ADMIN` approval in `/approvals` |
| **Audit & DBM Reporting** | Immutable `audit_logs`, `compliance_certificate.pdf`, `seed_decoy_qa_report.pdf`, and Amazon SES reports |

</div>
