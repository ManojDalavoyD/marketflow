# MarketFlow — Enterprise Architecture & Data Flow

**MarketFlow** is LBG's enterprise direct-mail data quality, postal hygiene, compliance suppression, tolerance control, and campaign-ready output platform. It replaces opaque third-party vendor processing with a transparent, auditable, configurable in-house system built on **FastAPI**, **Polars**, **React (TypeScript)**, **PostgreSQL**, and **AWS**.

---

## 1. High-Level System Architecture

```mermaid
flowchart LR
    subgraph Clients["Enterprise Users (RBAC)"]
        Admin["Admin"]
        DataOps["Data Operations"]
        Analyst["Analyst (Partner-Scoped)"]
        ReadOnly["Read-Only (PII Masked)"]
    end

    subgraph Frontend["React + TypeScript SPA (Vite / Nginx)"]
        UI["Jobs Overview · New Job · Job Workspace\nDBM Reports · Approvals · Suppression · Rules · Partners · Admin"]
    end

    subgraph AWS_Edge["AWS ALB & API Layer"]
        ALB["Application Load Balancer"]
        API["FastAPI Backend (ECS Fargate)"]
        Worker["Async Worker / S3 Poller (ECS Fargate)"]
    end

    subgraph Pipeline["7-Stage Polars Pipeline Engine"]
        S1["1. Intake & Layout Map"]
        S2["2. Validation"]
        S3["3. CASS / DPV Postal"]
        S4["4. NCOALink Movers"]
        S5["5. Deduplication"]
        S6["6. Suppression & State Rules"]
        S7["7. Selection & AI Scoring"]
        S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7
    end

    subgraph Storage["Data, Storage & Notifications"]
        RDS[("PostgreSQL (RDS)\nRules · Runs · Lineage · Ref Tables · Audit")]
        S3[("Amazon S3 / Local Storage\nLanding · Raw · Outputs · Reference")]
        SQS["Amazon SQS\nS3 Intake Events"]
        SES["Amazon SES\nPartner & DBM Alerts"]
    end

    Clients --> UI --> ALB --> API
    API --> Pipeline
    S3 --> SQS --> Worker --> Pipeline
    Pipeline --> RDS
    Pipeline --> S3
    API --> SES
```

---

## 2. Core Design Principles

1. **Configuration Over Code:** All validation bounds (`min_age`, `max_age`, `junk_tokens`), postal windows, deduplication keys, suppression lists, state/product exclusions, and step-level tolerance thresholds (`warn_pct`, `stop_pct`) live in versioned database configuration—never hardcoded in Python.
2. **Polars Vectorized Processing:** Chosen over Pandas for multi-threaded Rust execution, columnar memory efficiency on 1M+ prospect records, and lazy/zero-copy joins against CASS/NCOA reference datasets.
3. **1 CSV = 1 Full-Screen Job Workspace:** Users manage jobs from the **Jobs Overview** card grid (`/`) and inspect complete stage-by-stage metrics, reason codes, record lineage (`All` / `Accepted` / `Rejected` / `AI Forecast`), and downloadable CSVs inside `/runs/:id`.
4. **Dual-Control Maker-Checker Governance:** Rule activations, suppression list uploads, and tolerance-breach overrides (`NEEDS_REVIEW`) require second-person approval in `/approvals`.
5. **Environment Parity via Clean Adapters:** `STORAGE_BACKEND` (`local` / `s3`) and `NOTIFICATION_BACKEND` (`log` / `smtp` / `ses`) switch cleanly between local development and AWS production via environment variables.

---

## 3. Seven-Stage Pipeline & US Postal Rules

| Stage | Name | Processing & Business Rules | Output / Reason Codes |
| :--- | :--- | :--- | :--- |
| **1** | **Intake & Layout Mapping** | Reads CSV/XLSX, validates non-empty & mandatory partner columns via active `PartnerLayout`, computes SHA-256 checksum, archives immutable raw file. | `REJECTED_AT_INTAKE` if invalid/missing layout |
| **2** | **Validation** | Enforces required fields (`first_name`, `last_name`, `address_line_1`), rejects junk tokens (`TEST`, `N/A`, `UNKNOWN`, `DUMMY`, `NONE`, `XXX`), validates 5/9-digit ZIP, US state (2-letter or full state name), past DOB, and configurable age range (`18–85`). Missing `zip`/`city`/`state` pass to CASS for enrichment. | `VAL_MISSING_REQUIRED`, `VAL_JUNK_VALUE`, `VAL_INVALID_ZIP`, `VAL_INVALID_STATE`, `VAL_INVALID_DOB`, `VAL_AGE_OUT_OF_RANGE` |
| **3** | **USPS CASS & DPV Hygiene** | Normalizes names, full US state names (all 50 states + DC → 2-letter code), and USPS Pub 28 street/unit tokens (`STREET→ST`, `NORTH→N`, `APARTMENT→APT`, `BOULEVARD→BLVD`, etc.). Matches `address_reference` to assign `ZIP+4`, enrich missing `zip5`/`city`/`state`, and set DPV (`Y`, `S`, `N`). | `CASS_NOT_DELIVERABLE`, `CASS_MISSING_UNIT` |
| **4** | **USPS NCOALink Movers** | Matches `(std_first_name, std_last_name, std_address_line_1, zip5)` against `movers_reference` within configurable move window (`48` months). Updates to current address + `ZIP+4` while preserving old address for audit. | `NCOA_MOVED` (updated & retained) |
| **5** | **Deduplication** | Builds match key (`std_last_name`, `std_first_name`, `std_address_line_1`, `zip9`) across the file and campaign, keeping the most recent / most complete survivor. | `DEDUPE_DUPLICATE` |
| **6** | **Suppression & State Rules** | Applies `ACTIVE` suppression lists (`DO_NOT_MAIL`, `DECEASED`, `EXISTING_CUSTOMER`, `PRIOR_RESPONDER`) matching `(first, last, address, zip5)` plus active `StateProductExclusion` (`product_code` + `state`). Global lists (`product_code = NULL`) apply to all runs; product-scoped lists only suppress matching `product_code` jobs (enabling cross-sell). | `SUPP_DO_NOT_MAIL`, `SUPP_DECEASED`, `SUPP_EXISTING_CUSTOMER`, `SUPP_PRIOR_RESPONDER`, `SUPP_REGULATORY_STATE_EXCLUSION` |
| **7** | **Selection & AI Scoring** | Computes propensity score, decile, and conversion probability (`ai_propensity_service.py`), applies optional mail quantity cap & holdout %, and writes `mail_ready.csv` + `rejects_with_reasons.csv` + `DbmJobReport`. | `SEL_OVER_CAP`, `SEL_CONTROL_HOLDOUT` |

---

## 4. Error-Rate Tolerances & Maker-Checker Flow

Every stage evaluates configured `ToleranceRule` thresholds (`warn_pct`, `stop_pct`) on the active `RuleSet`:

- **Below `warn_pct`:** `OK` — pipeline proceeds.
- **`warn_pct` ≤ rate < `stop_pct`:** `WARNING` — logged on stage card and DBM report; pipeline proceeds.
- **Rate ≥ `stop_pct`:** `STOP` — pipeline **pauses immediately** (`NEEDS_REVIEW`), creates a `RUN_OVERRIDE` approval request in `/approvals`, and notifies DBM + Partner contact. A second user must **Approve to Continue** or **Reject Back to Partner** with an audit comment.

### Maker-Checker Approval Types
- `RULE_CHANGE`: Activating a drafted `RuleSet` & tolerances.
- `SUPPRESSION_UPLOAD`: Activating a single or bulk CSV `SuppressionList` (`DO_NOT_MAIL`, `DECEASED`, `EXISTING_CUSTOMER`, `PRIOR_RESPONDER`).
- `RUN_OVERRIDE`: Resuming or rejecting a `NEEDS_REVIEW` job.

---

## 5. Security, RBAC & PII Protection

| Capability / Route | Admin | Data Operations | Analyst | Read-Only |
| :--- | :---: | :---: | :---: | :---: |
| **Jobs Overview (`/`) & Job Workspace (`/runs/:id`)** | All Partners | All Partners | Assigned Partners | Assigned Partners (Masked) |
| **New Job / Upload (`/upload`)** | Yes | Yes | No | No |
| **DBM Reports & AI (`/dbm-reports`)** | Yes (Verify) | Yes (Verify) | Yes (Verify) | View Only (Masked) |
| **Approvals Queue (`/approvals`)** | Yes (2nd person) | Yes (2nd person) | Rule/Run only | No |
| **Suppression & Bulk CSV (`/suppression`)** | Yes | Yes | No | No |
| **Rules & Sandbox (`/rules`)** | Yes | Yes | View / Sandbox | No |
| **Partners & Layouts (`/partners`)** | Yes | Yes | No | No |
| **Admin, S3 Scan, Purge & Users (`/admin`)** | Yes | No | No | No |

- **PII Encryption & Masking:** Sensitive fields are encrypted at rest and masked in screens/exports for `Read-only` users (`pii.py` `UNMASKED_PII_ROLES`).
- **Partner Isolation:** Users with scoped `partner_ids` can never access another partner's runs, lineage, or approvals (`deps.py`).
- **Immutable Audit Trail:** Every login, access request decision, rule change, suppression upload, tolerance override, and data purge is recorded in `audit_logs` with actor, timestamp, old value, and new value.

---

## 6. Database & Startup Baseline Seeding

`init_db()` and `seed_initial_data()` (`backend/app/db/init_db.py`) ensure both local SQLite and AWS RDS PostgreSQL initialize idempotently with:
- **4 Seeded RBAC Users:** `admin@lbg.com`, `ops@lbg.com`, `analyst@lbg.com`, `readonly@lbg.com`
- **Baseline Partner & Layout:** `BANK_A` (`First Horizon Bank`) with standard CSV mapping
- **Active Baseline `RuleSet` v1:** Validation, Postal, Dedupe, Selection rules & default tolerances
- **USPS CASS & NCOALink Reference Datasets:** `USPS CASS Baseline v1` (`address_reference`) and `USPS NCOALink Baseline v1` (`movers_reference`)
- **Baseline Suppression Lists & Regulatory Exclusion:** Active `DO_NOT_MAIL`, `DECEASED`, `EXISTING_CUSTOMER` (`TERM_LIFE`), `PRIOR_RESPONDER` (`TERM_LIFE`), and `TERM_LIFE_A` `NY` state exclusion

---

## 7. Automated Ingestion & AWS Deployment Topology

- **Automated S3 Intake:** Partner files dropped into `s3://<landing-bucket>/partners/<partner>/inbox/` trigger **S3 → SQS (`marketflow-dev-s3-intake-events`)** or scheduled **S3 Scan (`poll_all_partners_landing`)**, guarded by SHA-256 duplicate-file detection in `ingested_files`.
- **AWS Infrastructure (`infra/terraform/`):**
  - **VPC & ALB:** Public ALB routing `/` to Frontend ECS and `/api/*` + `/health` to Backend API ECS.
  - **ECS Fargate Services:** `marketflow-dev-frontend`, `marketflow-dev-api`, `marketflow-dev-worker` (`ap-southeast-2`).
  - **RDS PostgreSQL:** Managed relational store for metadata, rules, reference datasets, lineage, and audit logs.
  - **Amazon S3:** Dedicated landing, raw archive, outputs, and reference buckets.
  - **Amazon SES & Secrets Manager:** `NOTIFICATION_BACKEND=ses` for DBM/Partner alerts; secrets injected from `marketflow-dev/app-secrets`.

---

## 8. Repository Structure

```text
MarketFlow/
├── ARCHITECTURE.md                     # Complete system architecture & data flow
├── backend/
│   ├── app/
│   │   ├── api/routes/                 # FastAPI endpoints (auth, runs, dbm, suppression, rules, partners, approvals, operations, reference, audit)
│   │   ├── core/                       # Config, JWT security, PII encryption/masking
│   │   ├── db/                         # SQLAlchemy base, session, init_db & baseline seeders
│   │   ├── models/                     # ORM models across all 12 modules
│   │   ├── pipeline/                   # Polars 7-stage vectorized engine (USPS CASS/NCOA/Dedupe/Suppress/Score)
│   │   ├── schemas/                    # Pydantic v2 request/response contracts
│   │   └── services/                   # Run orchestration, AI propensity, rules, intake, storage, notifications, sandbox
│   └── tests/                          # 29+ pytest suites (RBAC, pipeline, 1M benchmark, US CASS/NCOA, suppression)
├── frontend/
│   └── src/
│       ├── config/rbac.ts              # Role-to-route & permission matrix
│       ├── components/                 # Standardized Enterprise UI System (AppLayout, Card, Button, Table, FileDropzone, Toast)
│       └── pages/                      # Jobs Overview, New Job, Full-Screen Job Workspace, DBM Reports, Approvals, Suppression, Rules, Partners, Admin
├── docs/                               # UI Design System & supplementary flow notes
└── infra/terraform/                    # AWS VPC, ALB, ECS, ECR, RDS, S3, SQS, SES, Secrets Manager IaC
```
