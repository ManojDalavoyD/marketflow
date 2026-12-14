# MarketFlow — Enterprise Architecture & Data Flow

**MarketFlow** is LBG's enterprise direct-mail data quality, postal hygiene, compliance suppression, campaign pooling, tolerance control, and AI propensity platform. It replaces opaque third-party vendor processing with a transparent, auditable, configurable in-house system built on **FastAPI**, **Polars**, **React (TypeScript)**, **Dual PostgreSQL RDS**, and **AWS ECS/S3/SQS/SES**.

---

## 1. High-Level AWS & System Architecture

```mermaid
flowchart TB
    subgraph Users["Enterprise Users (4-Role RBAC)"]
        Admin["Admin"]
        Ops["Data Operations"]
        Analyst["Analyst (Partner-Scoped)"]
        RO["Read-Only (PII Masked)"]
    end

    subgraph Edge["AWS Application Load Balancer (ALB)"]
        ALB["ALB HTTP/HTTPS Listener"]
    end

    subgraph ECS["Amazon ECS Fargate (marketflow-dev-cluster)"]
        FE["Frontend SPA\nReact 18 + Vite + Nginx"]
        API["FastAPI Backend\nREST API + OpenAPI + RBAC"]
        Worker["Celery Worker\n7-Stage Polars Pipeline"]
        Beat["Celery Beat (60s)\nSQS S3 Intake Poller"]
    end

    subgraph Storage["Storage, Messaging & Notifications"]
        S3L[("S3 Landing\npartners/&lt;code&gt;/inbox/")]
        SQS["Amazon SQS\ns3-intake-events + DLQ"]
        S3O[("S3 Raw / Outputs / Ref\nCSVs · PDFs · Parquet Checkpoints")]
        SES["Amazon SES\nPartner & DBM Alerts"]
        SM["AWS Secrets Manager\nDB URLs · JWT · Fernet Key"]
    end

    subgraph DualRDS["Isolated Dual PostgreSQL 16 RDS (Private VPC)"]
        RDS1[("Company / LBG RDS\nUsers · Partners · Campaigns · Mailed Pool\nRuns · Lineage · RuleSets · CRM Feed · DBM")]
        RDS2[("Acxiom Vendor RDS\nDO_NOT_MAIL · DECEASED\nCASS AddressRef · NCOALink MoversRef")]
    end

    Users --> ALB
    ALB -->|"/"| FE
    ALB -->|"/api/*, /docs, /health"| API
    S3L -->|"ObjectCreated"| SQS --> Beat --> Worker
    API --> Worker
    API --> RDS1
    API --> RDS2
    Worker --> RDS1
    Worker --> RDS2
    Worker --> S3O
    Worker --> SES
    SM -.-> API
    SM -.-> Worker
```

---

## 2. 7-Stage Polars Pipeline & Checkpoint Flow

```mermaid
flowchart LR
    S0["0. Intake & Layout\nSHA-256 Guard · Auto-Map"] --> S1["1. Validation\nAge · Required · Junk Tokens"]
    S1 --> S2["2. CASS / DPV\nZIP+4 · Missing Unit Rule"]
    S2 --> S3["3. NCOALink\nMove Window (18–48m)"]
    S3 --> S4["4. Deduplication\nStrict/Std/Relaxed + Survivorship\n+ Household Roof Merge"]
    S4 --> S5["5. Suppression & State\nAcxiom + CRM + Job-Only\n+ Campaign Pool + State Rules"]
    S5 --> S6["6. Selection & AI\nHoldout · Cap · Propensity\n+ US-State ML (Beta)"]
    S6 --> OUT["Outputs\nmailable.csv · rejects.csv\nCompliance PDF · DBM Report"]
```

- **Step-Level Parquet Checkpoints:** Each stage writes an intermediate Parquet checkpoint to S3 (`outputs/checkpoints/{run_id}/{step}.parquet`), allowing `FAILED` or `NEEDS_REVIEW` jobs to resume without re-running completed stages.
- **Tolerance & Maker-Checker Gate:** If any stage breaches `stop_pct`, the run pauses in `NEEDS_REVIEW` and queues a `TOLERANCE_OVERRIDE` request for Admin/Ops approval.
- **Configurable Deduplication:** Supports `strict` (`Name+Addr+ZIP9`), `standard` (`Name+Addr+ZIP5`), and `relaxed` (`Last+FirstInitial+Addr+ZIP5`) match keys, plus `most_recent_then_most_complete`, `most_complete`, and `highest_propensity` survivorship.

---

## 3. Core Design Principles & Governance

1. **Dual-RDS Governance:** Prospect & LBG CRM data (`DATABASE_URL`) is physically separated from third-party Acxiom suppression & USPS CASS/NCOA reference data (`ACXIOM_DATABASE_URL`).
2. **RBAC & PII Protection:** Strict 4-role model (`ADMIN`, `DATA_OPS`, `ANALYST`, `READ_ONLY`) with partner-scoped isolation (`deps.py`) and Fernet-encrypted PII masked for `READ_ONLY` exports (`pii.py`).
3. **Hands-Free Partner S3 Onboarding:** Onboarding a partner via `POST /api/v1/partners` automatically creates `partners/<code>/inbox/` in `marketflow-dev-landing`.
4. **AI Propensity & Experimental US-State ML (Beta):** Combines deterministic/weighted scoring with a `HistGradientBoostingClassifier` (`us_state_propensity_model.joblib`, ROC-AUC `0.8315`) surfaced separately in DBM Reports.

---

## 4. Detailed Documentation Index

- **Database Schema (Dual RDS + ER Diagram):** [`docs/architecture/DATABASE_SCHEMA.md`](docs/architecture/DATABASE_SCHEMA.md)
- **Tools & Tech Stack:** [`docs/architecture/TOOLS_AND_TECH_STACK.md`](docs/architecture/TOOLS_AND_TECH_STACK.md)
- **Deployment & Operations Runbook:** [`docs/deployment/DEPLOYMENT_GUIDE.md`](docs/deployment/DEPLOYMENT_GUIDE.md)
- **UI Design System:** [`docs/design/UI_DESIGN_SYSTEM.md`](docs/design/UI_DESIGN_SYSTEM.md)
- **Rules Schema & Thresholds:** [`docs/jira/RULES_SCHEMA_AND_THRESHOLDS.md`](docs/jira/RULES_SCHEMA_AND_THRESHOLDS.md)
- **CASS/NCOA Research & Planted Errors:** [`docs/research/CASS_NCOA_RESEARCH_NOTE.md`](docs/research/CASS_NCOA_RESEARCH_NOTE.md) · [`docs/qa/PLANTED_ERRORS_MANIFEST.md`](docs/qa/PLANTED_ERRORS_MANIFEST.md)
