# MarketFlow — Architecture & End-to-End Flow

**Platform:** MarketFlow — LBG Enterprise Direct-Mail Data Quality & Cost Optimization Platform  
**Author:** Manoj Dalavoy (`ManojDalavoyD`)

---

## 1. High-Level AWS Cloud & Compute Architecture

MarketFlow runs as a **containerized modular monolith + asynchronous Celery/Redis worker architecture** on **AWS ECS Fargate** (`ap-southeast-2`), backed by **Dual PostgreSQL RDS** instances and **5 encrypted Amazon S3 buckets**.

```mermaid
flowchart TB
    User["User Browser / Analyst / Ops"] -->|"HTTP / REST + JWT"| ALB["AWS Application Load Balancer (marketflow-dev-alb)"]

    ALB -->|"/* Static SPA"| FE["ECS Fargate: marketflow-dev-frontend (Nginx + React 18 Vite)"]
    ALB -->|"/api/* /docs /health"| API["ECS Fargate: marketflow-dev-api (FastAPI, 1 vCPU / 2 GB, USE_CELERY_DISPATCH=true)"]

    API -->|"Enqueue Run (execute_run_task)"| Redis["Amazon ElastiCache Redis 7 (Broker & Result Backend)"]
    Beat["ECS Fargate: marketflow-dev-beat (60s SQS Poller + Cleanup Cron)"] -->|"Schedule Tasks"| Redis
    Redis -->|"Dispatch Heavy Jobs"| Worker["ECS Fargate: marketflow-dev-worker (Celery + Polars + Arrow + ML, 2 vCPU / 4 GB)"]

    S3Land["S3: marketflow-dev-landing (Partner inbox/ + Staged Files)"] -->|"ObjectCreated Event"| SQS["Amazon SQS Queue"]
    SQS -->|"Polled every 60s"| Beat

    API -->|"Metadata / Auth / Campaigns"| RDS1["Company RDS PostgreSQL (marketflow-dev-pg)"]
    Worker -->|"Reference / Rules / Metrics / Bounded Lineage"| RDS1
    Worker -->|"DO_NOT_MAIL & DECEASED"| RDS2["Acxiom Vendor RDS PostgreSQL (leadflow-db)"]

    API -->|"Raw & Staged Reads/Writes"| S3Land
    API -->|"Immutable Raw Archive"| S3Raw["S3: marketflow-dev-raw"]
    Worker -->|"Parquet Checkpoints + Final CSV + PDFs"| S3Out["S3: marketflow-dev-outputs"]
    Worker -->|"Dynamic cass/ & ncoa/ Overlay"| S3Ref["S3: marketflow-dev-reference"]
    Worker -->|"Random FMG Seed Sampling"| S3Seed["S3: marketflow-dev-seed-decoy"]
    Worker -->|"HTML Summary + PDF Attachments"| SES["Amazon SES"]
    API --> CW["Amazon CloudWatch Logs (/ecs/marketflow-dev)"]
    Worker --> CW
```

### Why This Architecture?
- **Polars + Apache Arrow over Pandas or PySpark:** Multi-threaded Rust execution processes **1,000,000 rows through all 7 stages in `28.72 seconds` (`0.48 minutes`)** inside a single 4 GB Fargate worker—without Spark JVM spin-up overhead or Pandas memory bloat.
- **Celery + Redis (`USE_CELERY_DISPATCH=true`):** Decouples HTTP intake from heavy data crunching so launching 50k–1M row jobs never triggers ALB timeouts or `502`/`503` errors on `marketflow-dev-api`.
- **Dual-RDS Isolation:** Physically separates external vendor suppression (`leadflow-db` / `acxiom_suppression_feed`) from internal LBG campaign, CRM, and pipeline governance (`marketflow-dev-pg`).
- **5 Purpose-Built S3 Buckets:** Separates untrusted landing drops, immutable raw archives, Parquet checkpoints/outputs, dynamic reference overlays, and Seed/Decoy QA addresses.

---

## 2. 100% Node-by-Node Visual Pipeline Execution Flow

Stage 1 (`File Upload` & `File Standardisation`) is locked as a required entry gate. Every enabled widget across **Stages 2–6** executes in the **exact top-to-bottom visual order** configured in `PartnerPipeline.nodes_json` (including reordered `NCOA` before `CASS`, `Deduplication` before `Suppression`, and custom `PYTHON`/`SQL` widgets).

```mermaid
flowchart TD
    Start["Raw File (UI Staged or S3 inbox/)"] --> S1["Stage 1 (Locked): 1. File Upload & 2. File Standardisation"]
    S1 -->|"Missing Mandatory Cols / Empty"| RejIntake["REJECTED_AT_INTAKE"]
    S1 -->|"Optional Beta AI Guardrail"| Anomaly{"19. IsolationForest Risk >= Threshold?"}
    Anomaly -->|"Yes"| Pause1["NEEDS_REVIEW (AI_ANOMALY_RISK_HIGH)"]
    Anomaly -->|"No / Skipped"| InitCols["Initialize Baseline std_* & zip5 Columns + Save intake.parquet"]

    InitCols --> Loop["Visual Order Loop (for node in sorted nodes_json by order)"]
    Loop -->|"3. Client Rules"| Rules["Age Bounds, Junk Tokens, ZIP/State Validation -> VAL_*"]
    Loop -->|"20. AI Fuzzy Repair"| Fuzzy["TF-IDF Cosine Match over CASS -> Auto-Heal Typos"]
    Loop -->|"4. Address Hygiene"| CASS["USPS Pub 28 Standardisation + DPV + ZIP+4"]
    Loop -->|"5. NCOA"| NCOA["MoversReference Lookup (18/48m window) -> NCOA_MOVED"]
    Loop -->|"7. Universe Assembly"| Univ["Merge Non-Product CRM Clients for Cross-Sell"]
    Loop -->|"8-9. Member Match & Split"| Split["Tag MEMBER/PROSPECT + Apply Split Strategy"]
    Loop -->|"10-13. Drops / State / Dedupe / Supp"| Supp["Global Drops, State Filter, Household/Individual Dedupe, Client Suppression"]
    Loop -->|"Custom PYTHON / SQL"| Custom["AST-Sandboxed Polars or Read-Only SELECT/WITH RDS Query"]

    Rules & CASS & Supp --> Tol{"Tolerance Breached (STOP)?"}
    Tol -->|"Yes (and override_stop=False)"| Pause2["Save Parquet Checkpoint -> NEEDS_REVIEW (Approvals Queue)"]
    Pause2 -->|"Approved via Maker-Checker"| Resume["POST /runs/{id}/retry -> Reload Parquet Checkpoint"]
    Tol -->|"No / OK / WARNING"| S7["Stage 7: 14. Seed/Decoy QA -> 15. Selection & AI Propensity -> 16. Tracking Key (offer_code + spoken_key) -> 17. Fulfillment QC -> 18. Mail-Ready Output"]

    S7 --> Out["Stream final_mail_file.csv + rejects_file.csv + PDFs to S3 + DBM Report + SES"]
```

---

## 3. Dual Intake Paths (Manual 5-Gate UI vs. 60s S3 Auto-Intake)

```mermaid
sequenceDiagram
    autonumber
    participant Op as Operator / Partner Bank
    participant UI as Intake & New Job UI
    participant API as FastAPI (marketflow-dev-api)
    participant S3 as S3 Landing / Raw
    participant SQS as SQS + Celery Beat (60s)
    participant Worker as Celery Worker (Polars + ML)
    participant RDS as Dual PostgreSQL RDS

    alt Path A: Manual 5-Gate UI Intake (/intake -> /upload)
        Op->>UI: Upload CSV/XLSX & select Partner + Campaign
        UI->>API: POST /api/v1/intake/check (O(1) header + byte count + SHA-256)
        API->>S3: Stage file in marketflow-dev-landing (idempotent on sha256)
        UI->>API: POST /api/v1/runs/from-intake
        API->>RDS: Insert Run (QUEUED) + resolve Bank Default or Custom Pipeline
        API->>Worker: Enqueue execute_run_task.delay(run.id) via Redis
    else Path B: Zero-Touch S3 Auto-Intake
        Op->>S3: Drop CSV into partners/<slug>/inbox/
        S3->>SQS: Emit ObjectCreated event
        SQS->>Worker: Celery Beat triggers consume_sqs_intake_task every 60s
        Worker->>RDS: Resolve Partner Default Pipeline (partners.default_pipeline_id)
        Worker->>RDS: Create Run (RUNNING)
    end

    Worker->>S3: Load optional cass/ & ncoa/ overlays + seed-decoy bucket
    Worker->>RDS: Load Rules, CASS, NCOA, CRM, Acxiom suppression sets
    Worker->>S3: Write Parquet checkpoints, final_mail_file.csv, rejects_file.csv, PDFs
    Worker->>RDS: Save RunStepMetrics, bounded RecordLineage (<=5,000), DbmJobReport
```

---

## 4. Dual-RDS + S3 Data Lake Overlay Architecture

MarketFlow supports **both** PostgreSQL RDS reference/seed tables and dynamic S3 flat-file overlays (`.csv` and `.parquet`) without code changes:

```mermaid
flowchart LR
    RDS_CASS["RDS: address_reference"] --> MergeCASS["Polars Diagonal Merge + Unique(std_address_line_1, zip5)"]
    S3_CASS["S3: marketflow-dev-reference/cass/*.csv|parquet"] --> MergeCASS
    MergeCASS --> EngineCASS["4. Address Hygiene (CASS)"]

    RDS_NCOA["RDS: movers_reference"] --> MergeNCOA["Polars Diagonal Merge + Unique(name, old_addr, old_zip5)"]
    S3_NCOA["S3: marketflow-dev-reference/ncoa/*.csv|parquet"] --> MergeNCOA
    MergeNCOA --> EngineNCOA["5. Post-Hygiene Audit (NCOA)"]

    RDS_Seed["RDS: seed_decoy_addresses"] --> MergeSeed["Dedupe & random.sample(limit=seed_count)"]
    S3_Seed["S3: marketflow-dev-seed-decoy/*.csv|parquet"] --> MergeSeed
    MergeSeed --> EngineSeed["14. Seed / Decoy QA + seed_decoy_qa_report.pdf"]
```
