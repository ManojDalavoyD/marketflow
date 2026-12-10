# MarketFlow — AI Prompt Log & Code Review Guide

This log records the key prompts, architectural design decisions, and line-level rationale used to build **MarketFlow** (LBG Direct-Mail Data Quality & Cost Optimization Platform) so every commit can be explained clearly during engineering reviews.

---

## 1. 7-Stage Polars Pipeline & US Postal Hygiene (`backend/app/pipeline/engine.py`)
- **Prompt Intent:** Build a deterministic, vectorized Polars pipeline supporting intake layout mapping, validation, USPS CASS address standardization/ZIP enrichment, NCOALink mover updates, household/individual deduplication, suppression, and scoring.
- **Key Decisions & Review Notes:**
  - **Why Polars?** Vectorized columnar execution processes 1M+ prospect rows in seconds with minimal memory overhead compared to row-by-row Python loops.
  - **CASS Standardization (`step_standardise_and_cass`):** Normalizes US state names/abbreviations (`IL`, `CALIFORNIA -> CA`), street suffixes (`STREET -> ST`, `ROAD -> RD`, `APARTMENT -> APT`), enriches missing `zip5`/`city`/`state` from `address_reference`, and flags multi-unit DPV validation.
  - **Household Deduplication (`step_deduplicate`):** Uses normalized `std_address_line_1 + zip5` (`household` mode) or `first_name + last_name + address + zip5` (`individual` mode) so multiple residents under one roof receive a single consolidated mailpiece with explicit `DUP_HOUSEHOLD` reason codes.

## 2. Dual-RDS Separation (`backend/app/db/session.py`, `init_db.py`)
- **Prompt Intent:** Enforce strict regulatory separation between third-party vendor prospect/compliance data and LBG's internal customer records.
- **Key Decisions & Review Notes:**
  - `DATABASE_URL` hosts MarketFlow operational tables + `crm_customer_feed` (`EXISTING_CUSTOMER`, `PRIOR_RESPONDER`).
  - `ACXIOM_DATABASE_URL` connects to an isolated `acxiom_vendor` PostgreSQL database hosting `acxiom_suppression_feed` (`DO_NOT_MAIL`, `DECEASED`), `address_reference`, `movers_reference`, and `reference_datasets`.

## 3. Multi Job-Only Suppression Lists (`backend/app/api/routes/suppression.py`, `run_service.py`, `UploadPage.tsx`)
- **Prompt Intent:** Allow operators to attach multiple `EXISTING_CUSTOMER` / `PRIOR_RESPONDER` suppression lists per job (from LBG CRM RDS, CSV upload, or manual lines) without polluting global lists or other jobs.
- **Key Decisions & Review Notes:**
  - `POST /api/v1/suppression/job-only` persists each list with `status = ARCHIVED` and links their IDs in `run.job_suppression_list_ids`.
  - `_load_active_suppression_map` loads `ACTIVE` global lists (`DO_NOT_MAIL`, `DECEASED`) + product-scoped `ACTIVE` lists + only the `job_suppression_list_ids` attached to that specific `Run`.

## 4. Step-Level Parquet Checkpoint Retry (`backend/app/services/run_service.py`, `runs.py`)
- **Prompt Intent:** Allow `FAILED` runs to resume from the last completed stage without re-uploading or re-running earlier stages.
- **Key Decisions & Review Notes:**
  - After each stage (`intake` through `suppression`), `execute_pipeline_for_run` writes `checkpoints/{partner_id}/{run_id}/{step}.parquet` to S3/local storage.
  - `POST /api/v1/runs/{run_id}/retry` checks the highest recorded `RunStepMetric.step_order`, loads the matching Parquet checkpoint, and continues from the next stage.

## 5. RBAC, PII Encryption & Maker-Checker (`backend/app/core/security.py`, `pii.py`, `deps.py`, `approval_service.py`)
- **Prompt Intent:** Enforce least-privilege 4-role RBAC (`Admin`, `Data Operations`, `Analyst`, `Read-only`), partner isolation, PII masking, and dual-control approvals.
- **Key Decisions & Review Notes:**
  - PII fields (`first_name`, `last_name`, `address_1`, `dob`) are Fernet-encrypted at rest in `record_lineage` and masked for `Analyst` / `Read-only` roles via `format_pii_record`.
  - Self-approval is explicitly blocked in `approval_service.py` (`maker_user_id != checker_user_id`).

## 6. Hands-Free S3 Auto-Intake, SES & Private RDS Bastion (`intake_service.py`, `worker.py`, `infra/terraform/main.tf`)
- **Prompt Intent:** Automate partner CSV ingestion from S3 without manual intervention, notify partners/DBM via AWS SES, and inspect private RDS securely.
- **Key Decisions & Review Notes:**
  - S3 `marketflow-dev-landing` emits `ObjectCreated` events to SQS `marketflow-dev-s3-intake-events`; `marketflow-dev-beat` schedules `consume_sqs_intake_task` every minute on `marketflow-dev-worker` with SHA-256 duplicate protection (`IngestedFile`).
  - `marketflow-dev-pg` stays `publicly_accessible = false` in private subnets; `marketflow-dev-ssm-bastion` has zero inbound ports and forwards `localhost:15432 -> RDS:5432` over AWS SSM.
