# MarketFlow — Jira Workspace: Epics, User Stories & Acceptance Criteria

**Project Key:** `MF`  
**Methodology:** Scrum / Story Points (Fibonacci: 1, 2, 3, 5, 8, 13)  
**Scope:** All 12 Functional & Enterprise Modules + Infrastructure/IaC + Synthetic Data & Research Deliverables  

---

## Summary of Epics

| Epic ID | Module / Area | Priority | Total Points |
|---|---|---|---|
| **MF-E1** | Module 1: File Intake & Layout Mapping | Highest | 18 |
| **MF-E2** | Module 2: Record Validation | Highest | 13 |
| **MF-E3** | Module 3: Standardisation & Simulated Postal (CASS / NCOA) | Highest | 21 |
| **MF-E4** | Module 4: Deduplication (Merge/Purge) | High | 13 |
| **MF-E5** | Module 5: Suppression & Regulatory Exclusions | Highest | 13 |
| **MF-E6** | Module 6: Error-Rate Tolerances, Run Control & Reporting | Highest | 21 |
| **MF-E7** | Module 7: Selection & Scoring (DBM) | Medium | 13 |
| **MF-E8** | Module 8: Dashboard & History | High | 10 |
| **MF-E9** | Module 9: Security, RBAC, Encryption & Maker-Checker | Highest | 21 |
| **MF-E10** | Module 10: Automated Ingestion & Orchestration (S3/SFTP/Celery) | High | 21 |
| **MF-E11** | Module 11: Audit, Observability, Lineage & Retention | Highest | 18 |
| **MF-E12** | Module 12: Administration, Versioning & Rules Sandbox | High | 18 |
| **MF-E13** | Platform Foundation, Docker & AWS Terraform IaC | Highest | 18 |
| **MF-E14** | Synthetic Data (1M+ Records), Planted-Error Manifest & E2E QA | High | 13 |
| **MF-E15** | Visual 7-Stage Pipeline Studio, 100% Node-by-Node Execution & Custom Widgets | Highest | 34 |
| **MF-E16** | Partner Bank Default Pipelines, S3 Auto-Run & Partner-Scoped Intake/Job UX | Highest | 21 |
| **MF-E17** | AI / ML Intelligence (IsolationForest, TF-IDF Fuzzy CASS, US-State Propensity) | High | 21 |
| **MF-E18** | Seed & Decoy QA, Hygiene Diff, 50-State Heatmap & Compliance Reporting | High | 13 |
| **MF-E19** | Dual-RDS + S3 Reference & Seed/Decoy Data Lake Compatibility | High | 13 |
| **MF-E20** | 300-Test Playwright E2E Suite, Security Sandboxes & Live Demo Readiness | Highest | 13 |

---

## MF-E1: Module 1 — File Intake & Layout Mapping
**Goal:** Allow analysts and automated jobs to ingest partner CSV/Excel files in varying layouts, map them to a canonical standard schema via reusable partner layout maps, reject malformed files with clear reasons, and preserve raw files untouched.

### MF-101: Upload CSV/Excel File via UI
- **Story Points:** 5 | **Priority:** Highest | **Role:** Analyst / Data Ops
- **As an** Analyst, **I want to** upload a partner CSV or Excel (`.xlsx`) file with partner, campaign, and received date metadata **so that** it can be processed reproducibly.
- **Acceptance Criteria:**
  - **Given** I am logged in with `Analyst` or `Data Operations` role and scoped to Partner A,
  - **When** I upload a `.csv` or `.xlsx` file and select Partner A, Campaign, and Received Date,
  - **Then** the raw file is stored untouched in S3/MinIO (`raw/{partner_id}/{run_id}/{filename}`) with SHA-256 checksum,
  - **And** a `runs` record is created with status `QUEUED` and metadata (`file_name`, `partner_id`, `campaign_id`, `received_date`, `uploaded_by`, `checksum`).

### MF-102: Reject Empty, Unreadable, or Missing-Mandatory-Column Files
- **Story Points:** 5 | **Priority:** Highest
- **As a** System, **I want to** reject empty, corrupt, or schema-incomplete files at intake **so that** broken files never enter the pipeline.
- **Acceptance Criteria:**
  - **Given** an uploaded file is 0 bytes, unreadable/corrupt, or missing any mandatory source column defined in the active layout map,
  - **When** the intake step inspects the file header and row count,
  - **Then** the run transitions to `REJECTED_AT_INTAKE`,
  - **And** a clear human-readable reason (e.g., `EMPTY_FILE`, `CORRUPT_FORMAT`, `MISSING_MANDATORY_COLUMN: zip_code`) is saved and shown in the UI.

### MF-103: Define & Reuse Partner Layout Maps
- **Story Points:** 8 | **Priority:** Highest
- **As a** Data Operations user, **I want to** define a column mapping (`source_column -> standard_field`) per partner and save it **so that** future files from that partner map automatically.
- **Acceptance Criteria:**
  - **Given** a partner file has custom headers (e.g., `FNAME`, `LNAME`, `ADDR1`, `POSTAL`),
  - **When** I map them to canonical fields (`first_name`, `last_name`, `address_line_1`, `zip`) and save the layout map (with version number),
  - **Then** the mapping is persisted in `partner_layouts`,
  - **And** the next upload or S3 arrival for that partner automatically applies the active layout map without manual re-mapping.

---

## MF-E2: Module 2 — Record Validation
**Goal:** Validate every mapped record against required fields, formats, and configurable age rules, tagging every failure with explicit reason codes.

### MF-201: Required Field & Format Validation (Polars)
- **Story Points:** 8 | **Priority:** Highest
- **As a** Pipeline Engine, **I want to** validate required fields and formats using Polars vectorized expressions **so that** millions of records are checked in seconds with zero silent drops.
- **Acceptance Criteria:**
  - **Given** a mapped dataset entering the Validation step,
  - **When** Polars evaluates required fields (`first_name`, `last_name`, `address_line_1`, `city`, `state`, `zip`) and formats (`zip` 5- or 9-digit, valid 2-letter US `state` code, `dob` as a real past date, `age` within configurable `[min_age, max_age]` from rules config, and junk-value checks like `TEST`/`N/A`),
  - **Then** every failed row is tagged with one or more explicit reason codes (e.g., `VAL_MISSING_ZIP`, `VAL_INVALID_STATE`, `VAL_AGE_OUT_OF_RANGE`),
  - **And** step counts (`in`, `passed`, `changed`, `rejected`) are recorded in `run_step_metrics`.

### MF-202: Configurable Validation Rules (No Hard-Coding)
- **Story Points:** 5 | **Priority:** High
- **As an** Admin/Data Ops user, **I want** age bounds and junk-value lists to live in versioned configuration **so that** validation rules can change without code deployments.
- **Acceptance Criteria:**
  - **Given** validation rules (`min_age`, `max_age`, `junk_tokens`, `required_fields`) exist in `rule_sets`,
  - **When** a run starts,
  - **Then** the pipeline loads the effective `rule_set` for that run date and records the `rule_set_version_id` on the run for auditability.

---

## MF-E3: Module 3 — Standardisation & Simulated Postal Processing (CASS / NCOA)
**Goal:** Normalise names/addresses, simulate USPS CASS + DPV + ZIP+4 using a self-built address reference table, simulate USPS NCOALink using a self-built movers table, and deliver the 1-page research note.

### MF-301: Name & Address Standardisation
- **Story Points:** 5 | **Priority:** Highest
- **As a** Pipeline Engine, **I want to** normalise names and street addresses **so that** downstream CASS, NCOA, and deduplication matching are accurate.
- **Acceptance Criteria:**
  - **Given** raw names and addresses (e.g., `"john  SMITH"`, `"123 north main street apartment 4b"`),
  - **When** the Standardisation step runs,
  - **Then** extra whitespace is collapsed, casing is standardised (UPPERCASE for postal fields), prefixes/suffixes (`MR`, `JR`, `SR`) are normalised, street types (`STREET -> ST`, `AVENUE -> AVE`), directionals (`NORTH -> N`), and unit designators (`APARTMENT -> APT`, `# -> APT`) are standardised,
  - **And** any modified record increments `changed` count and logs before/after values in record lineage.

### MF-302: Simulated CASS, ZIP+4 Assignment & DPV Flagging
- **Story Points:** 5 | **Priority:** Highest
- **As a** Pipeline Engine, **I want to** match standardised addresses against our Address Reference Table **so that** ZIP+4 is assigned and deliverability (DPV-style) is determined.
- **Acceptance Criteria:**
  - **Given** a versioned `address_reference` table (`std_address_line_1`, `std_city`, `std_state`, `zip5`, `zip4`, `is_multi_unit`, `valid_units`),
  - **When** a record is matched,
  - **Then** `zip4` is populated and `dpv_status` is set to `confirmed`, `missing_unit` (if multi-unit building without valid unit), or `not_deliverable` (if unmatched),
  - **And** `not_deliverable` (and optionally `missing_unit` per rule config) is tagged with reason code `CASS_NOT_DELIVERABLE` / `CASS_MISSING_UNIT`.

### MF-303: Simulated NCOA (Movers) Current-Address Update
- **Story Points:** 8 | **Priority:** Highest
- **As a** Pipeline Engine, **I want to** check records against our Movers Reference Table **so that** movers are updated to their current address while preserving the old address for audit.
- **Acceptance Criteria:**
  - **Given** a versioned `movers_reference` table (`std_first_name`, `std_last_name`, `old_std_address`, `old_zip5`, `new_address_line_1`, `new_city`, `new_state`, `new_zip5`, `new_zip4`, `move_date`),
  - **When** a record matches within the configured Move Update window (e.g., 18 or 48 months),
  - **Then** the record's address is replaced with the new current address and `new_zip4`, `ncoa_updated = true`,
  - **And** the old address is preserved in `record_lineage` (`before_value` / `after_value`) with reason/change code `NCOA_MOVED`.

### MF-304: Research Note on Real CASS & NCOALink
- **Story Points:** 3 | **Priority:** Medium
- **As a** Project Team, **I want** a concise 1-page research note on real USPS CASS certification and NCOALink licensing **so that** LBG understands cost, compliance, 95-day Move Update, 18/48-month tiers, and security requirements for future in-housing.
- **Acceptance Criteria:**
  - **Given** official USPS CASS & NCOALink documentation,
  - **When** the note is written (`docs/research/CASS_NCOA_RESEARCH_NOTE.md`),
  - **Then** it covers CASS certification, DPV/LACSLink, NCOALink 18 vs 48-month tiers, 95-day Move Update rule, and infrastructure/audit requirements in ~1 page.

---

## MF-E4: Module 4 — Deduplication (Merge/Purge)
**Goal:** Identify and merge duplicate prospects within a file and across files in the same campaign using configurable match keys and survivorship rules.

### MF-401: Intra-File & Cross-File Campaign Deduplication
- **Story Points:** 8 | **Priority:** High
- **As a** Pipeline Engine, **I want to** deduplicate records using a configurable match key (e.g., `std_last_name + std_address_line_1 + zip9` or household key) **so that** no person receives duplicate letters.
- **Acceptance Criteria:**
  - **Given** records in the current run and prior active runs in the same `campaign_id`,
  - **When** the Deduplication step groups by the configured match key,
  - **Then** all duplicates beyond the single survivor are tagged with `DEDUPE_DUPLICATE` and linked to `survivor_record_id`.

### MF-402: Configurable Survivorship Rule
- **Story Points:** 5 | **Priority:** High
- **As a** Data Operations user, **I want** a documented, configurable survivorship rule (e.g., most recent `received_date`, then most complete non-null fields) **so that** the best record is kept.
- **Acceptance Criteria:**
  - **Given** a duplicate group of 2+ records,
  - **When** survivorship is evaluated,
  - **Then** exactly 1 record is marked `SURVIVOR` and the losing records record the survivorship rule applied in lineage.

---

## MF-E5: Module 5 — Suppression & Regulatory Exclusions
**Goal:** Remove records that must not be mailed (lists + regulatory state/product exclusions) with full traceability.

### MF-501: Suppression List Management (UI & Pipeline)
- **Story Points:** 8 | **Priority:** Highest
- **As a** Data Operations user, **I want to** maintain suppression lists (`do_not_mail`, `deceased`, `existing_customer`, `prior_responder`) **so that** protected or ineligible people are never mailed.
- **Acceptance Criteria:**
  - **Given** suppression records uploaded via UI (subject to maker-checker approval),
  - **When** the Suppression step matches active records against suppression lists,
  - **Then** matched records are removed from the mailable stream and tagged with `SUPP_<LIST_TYPE>` and the exact `suppression_list_id`.

### MF-502: Configurable State & Product Exclusions
- **Story Points:** 5 | **Priority:** Highest
- **As an** Analyst/Admin, **I want to** configure state and product exclusions (e.g., Product X not approved in NY/CA) **so that** regulatory compliance is enforced automatically.
- **Acceptance Criteria:**
  - **Given** an exclusion rule `(campaign_product, excluded_states)` in active rules config,
  - **When** a record's `state` matches an excluded state for that campaign's product,
  - **Then** the record is suppressed with reason code `SUPP_REGULATORY_STATE_EXCLUSION` and rule ID.

---

## MF-E6: Module 6 — Error-Rate Tolerances, Run Control & Reporting
**Goal:** Enforce configurable `warn` and `stop` tolerances per step, pause breached runs for human review, and produce waterfall reports + downloadable mail/reject files.

### MF-601: Step Metrics & Configurable Warn/Stop Tolerances
- **Story Points:** 8 | **Priority:** Highest
- **As a** System, **I want** every step to publish `in`, `passed`, `changed`, `rejected` counts and evaluate `warn_pct` / `stop_pct` tolerances from config **so that** dirty files are caught before mailing.
- **Acceptance Criteria:**
  - **Given** a tolerance rule (e.g., `step=postal_cass`, `metric=not_deliverable_pct`, `warn_pct=5.0`, `stop_pct=8.0`),
  - **When** a step finishes,
  - **Then** if `rate >= warn_pct` and `< stop_pct`, a `WARNING` breach is logged and the run continues;
  - **And** if `rate >= stop_pct`, a `STOP` breach is logged, the run pauses immediately with status `NEEDS_REVIEW`, and notifications are sent.

### MF-602: Needs-Review Pause, Approve (Maker-Checker) or Reject Back to Partner
- **Story Points:** 5 | **Priority:** Highest
- **As a** Data Operations / Analyst user, **I want to** review a paused run (`NEEDS_REVIEW`) and either approve it to resume or reject it back to the partner with a comment **so that** bad data never slips into a mail drop.
- **Acceptance Criteria:**
  - **Given** a run is in `NEEDS_REVIEW`,
  - **When** a user clicks **Reject to Partner** with a mandatory comment, the run transitions to `REJECTED_BY_REVIEW` and logs the comment;
  - **And** when a user requests **Approve to Continue**, a second user (maker-checker) must approve it before the run resumes from the paused step.

### MF-603: Waterfall Run Report & File Downloads
- **Story Points:** 8 | **Priority:** Highest
- **As an** Analyst, **I want to** view a waterfall of record counts (per step and per reason code) and download the Final Mail File and Rejects File **so that** I can answer all 4 run questions in minutes.
- **Acceptance Criteria:**
  - **Given** a completed run (`COMPLETED`),
  - **When** I open the Run Detail screen,
  - **Then** I see the step-by-step waterfall (`Intake -> Validation -> Standardisation/CASS -> NCOA -> Dedupe -> Suppression -> Selection`), reason-code breakdown, tolerance badges,
  - **And** I can download `final_mail_file.csv` (with key codes) and `rejects_with_reasons.csv` (respecting role-based PII masking).

---

## MF-E7: Module 7 — Selection & Scoring (DBM)
**Goal:** Segment mailable records, compute propensity scores, assign deciles and key codes, and cap mail quantity.

### MF-701: Segmentation Rules & Propensity Scoring
- **Story Points:** 8 | **Priority:** Medium
- **As an** Analyst, **I want to** apply configurable segmentation rules (age band, state, partner) and a rule-based/statistical propensity score **so that** we mail the highest-value prospects.
- **Acceptance Criteria:**
  - **Given** mailable records after Suppression,
  - **When** the Selection & Scoring step runs using active scoring weights in config,
  - **Then** each record receives a numeric `propensity_score`, a `decile` (1–10), a `segment_code`, and a `key_code` (`{campaign}_{partner}_{segment}`).

### MF-702: Mail Quantity Cap & Optional Control Holdout
- **Story Points:** 5 | **Priority:** Medium
- **As an** Analyst, **I want to** cap the mail quantity (e.g., top 50,000 records) and optionally hold out a control percentage **so that** campaigns stay within budget.
- **Acceptance Criteria:**
  - **Given** a campaign drop with `max_mail_quantity` (and optional `control_holdout_pct`),
  - **When** selection completes,
  - **Then** the top-scoring records up to `max_mail_quantity` are included in the final mail file, and excluded/holdout records are tagged (`SEL_OVER_CAP` / `SEL_CONTROL_GROUP`).

---

## MF-E8: Module 8 — Dashboard & History
**Goal:** Provide a home screen of all runs and partner error-rate trends over time.

### MF-801: Runs Overview Dashboard
- **Story Points:** 5 | **Priority:** High
- **As an** Analyst, **I want to** see all runs with status, partner, campaign, record counts, and tolerance breaches on the home screen **so that** I have immediate operational visibility.
- **Acceptance Criteria:**
  - **Given** I open the Dashboard,
  - **When** the page loads,
  - **Then** I see filterable runs (by partner, status, date range) scoped to my partner permissions, with live status badges (`QUEUED`, `RUNNING`, `NEEDS_REVIEW`, `COMPLETED`, `FAILED`, `REJECTED`).

### MF-802: Partner Error-Rate Trend Charts
- **Story Points:** 5 | **Priority:** High
- **As an** Analyst, **I want to** view error-rate trends per partner over time **so that** consistently dirty partners stand out.
- **Acceptance Criteria:**
  - **Given** historical run metrics across partners,
  - **When** I view the Partner Trends panel,
  - **Then** a time-series chart displays rejection/error rates per partner across runs and highlights partners frequently breaching `warn`/`stop` thresholds.

---

## MF-E9: Module 9 — Security, RBAC, Encryption & Maker-Checker
**Goal:** Build enterprise security in from day one: RBAC, maker-checker approvals, PII encryption at rest/transit, role-based masking, and partner isolation.

### MF-901: JWT Authentication & 4-Role RBAC
- **Story Points:** 5 | **Priority:** Highest
- **As an** Admin, **I want** role-based access control (`Admin`, `Data Operations`, `Analyst`, `Read-only`) **so that** every API endpoint and UI action enforces least privilege.
- **Acceptance Criteria:**
  - **Given** a user authenticates with email/password,
  - **When** they call any API endpoint,
  - **Then** RBAC middleware verifies their role permissions and returns `403 Forbidden` for unauthorized actions.

### MF-902: Partner-Level Data Isolation
- **Story Points:** 5 | **Priority:** Highest
- **As a** Security Officer, **I want** users scoped to specific partners to never see another partner's runs, files, or records **so that** partner data is strictly isolated.
- **Acceptance Criteria:**
  - **Given** User U is assigned `partner_ids = [Partner A]`,
  - **When** User U queries runs, record lineage, or downloads for Partner B,
  - **Then** Partner B records are filtered out of lists and direct ID requests return `403 Forbidden`.

### MF-903: PII Encryption at Rest & Role-Based Masking
- **Story Points:** 6 | **Priority:** Highest
- **As a** Security Officer, **I want** personal fields encrypted at rest (Fernet/AES-GCM) and masked in screens/exports for roles that don't need raw PII **so that** millions of prospect records are protected.
- **Acceptance Criteria:**
  - **Given** PII fields (`first_name`, `last_name`, `address_line_1`, `dob`) stored encrypted in PostgreSQL,
  - **When** a `Read-only` or masked-tier user views Record Lineage or exports rejects,
  - **Then** PII fields are masked (e.g., `J*** S****`, `*** MAIN ST`, `****-**-15`), while `Data Operations`/`Admin` with PII privilege see unmasked values where authorized.

### MF-904: Maker-Checker Workflow for Sensitive Actions
- **Story Points:** 5 | **Priority:** Highest
- **As a** Compliance Officer, **I want** rule/tolerance changes, suppression list uploads, and stopped-run approvals to require a second person's approval **so that** no single user can bypass controls.
- **Acceptance Criteria:**
  - **Given** User A submits a rule change, tolerance edit, suppression upload, or stopped-run approval request,
  - **When** User A tries to approve their own request,
  - **Then** the system blocks self-approval (`400/403`),
  - **And** only a different authorized user (User B) can approve/reject it in the Approvals Queue, after which the change takes effect and is audited.

---

## MF-E10: Module 10 — Automated Ingestion & Orchestration
**Goal:** Automate file retrieval from S3/SFTP landing zones, scheduled/event-driven runs, resumable step retries, and Email/Teams notifications.

### MF-1001: Automated S3/SFTP Landing Intake & Duplicate-File Guard
- **Story Points:** 8 | **Priority:** High
- **As a** System, **I want to** detect new files in partner S3 prefixes (MinIO locally, S3 in AWS) or SFTP folders, verify SHA-256 checksums, and block duplicate files **so that** weekly files run without manual uploads.
- **Acceptance Criteria:**
  - **Given** a file arrives in `partners/{partner_code}/inbox/`,
  - **When** the S3/SQS event or scheduled poller detects it,
  - **Then** SHA-256 is computed; if already ingested, it is logged as `DUPLICATE_FILE_SKIPPED`; otherwise a run is automatically created and queued.

### MF-1002: Run Calendar & Scheduled Campaign Drops
- **Story Points:** 5 | **Priority:** High
- **As a** Data Operations user, **I want** a run calendar per partner/campaign (cron/schedule) **so that** scheduled drops execute automatically.
- **Acceptance Criteria:**
  - **Given** a campaign drop schedule in `run_schedules`,
  - **When** Celery Beat reaches the scheduled time,
  - **Then** it triggers intake/pipeline execution for all pending files in that drop.

### MF-1003: Asynchronous, Resumable Step-Level Processing
- **Story Points:** 5 | **Priority:** Highest
- **As a** Data Operations user, **I want** failed pipeline steps to be retried from the failed step without re-running completed steps **so that** large 1M+ runs recover quickly.
- **Acceptance Criteria:**
  - **Given** a run fails at step 4 (`NCOA`) due to a transient error,
  - **When** an operator clicks **Retry Failed Step**,
  - **Then** steps 1–3 are not re-executed; execution resumes from step 4 using persisted step checkpoints.

### MF-1004: Email & Teams Notifications
- **Story Points:** 3 | **Priority:** Medium
- **As an** Analyst, **I want** notifications (MailHog/SES email & Teams webhook) when a run completes, breaches a tolerance, or fails **so that** I don't have to poll the UI.
- **Acceptance Criteria:**
  - **Given** a run transitions to `COMPLETED`, `NEEDS_REVIEW`, or `FAILED`,
  - **When** the notification adapter fires,
  - **Then** an email/webhook payload with run ID, partner, counts, and action link is dispatched.

---

## MF-E11: Module 11 — Audit, Observability & Operations
**Goal:** Immutable audit logs, record-level lineage, structured logs/metrics/health checks, and audited data retention/purge.

### MF-1101: Immutable Audit Log
- **Story Points:** 5 | **Priority:** Highest
- **As an** Auditor, **I want** every user action and config change recorded in an append-only audit log (`who, what, when, old_value, new_value`) **so that** all decisions are traceable.
- **Acceptance Criteria:**
  - **Given** any login, upload, rule edit, approval, rejection, or purge action,
  - **When** it occurs,
  - **Then** an immutable row is written to `audit_logs` (no UPDATE/DELETE endpoints exist) and is queryable in the UI.

### MF-1102: Record-Level Lineage Explorer
- **Story Points:** 5 | **Priority:** Highest
- **As an** Analyst/Auditor, **I want to** trace any single record from raw input row to final status across every step **so that** "why was this person not mailed?" is always answerable.
- **Acceptance Criteria:**
  - **Given** a record ID, file ID, run ID, or partner,
  - **When** I search in Record Lineage Explorer,
  - **Then** I see the step-by-step table (`Intake -> Validation -> CASS -> NCOA -> Dedupe -> Suppression -> Selection`) with before/after values and reason codes.

### MF-1103: Health Checks, Structured Logs & Monitoring Metrics
- **Story Points:** 4 | **Priority:** High
- **As an** Operator, **I want** `/health` (DB, Redis, Storage), structured JSON logs, and run duration/throughput metrics **so that** slow or failed runs are detected immediately.
- **Acceptance Criteria:**
  - **Given** the API and Celery worker are running,
  - **When** `/health` and `/metrics` are queried,
  - **Then** dependency health and run SLA metrics are returned and displayed on the Operations view.

### MF-1104: Configurable Data Retention & Audited Purge
- **Story Points:** 4 | **Priority:** High
- **As a** Compliance Officer, **I want** raw files and PII purged after a configurable retention period (e.g., 90 days) with the purge itself audited **so that** we don't retain PII indefinitely.
- **Acceptance Criteria:**
  - **Given** a retention policy `retention_days` in config,
  - **When** the scheduled purge job runs (or is triggered by Admin),
  - **Then** expired raw S3 objects and PII fields are deleted/anonymised, aggregate run metrics remain intact, and an `AUDIT_PURGE_EXECUTED` event is logged.

---

## MF-E12: Module 12 — Administration, Versioning & Rules Sandbox
**Goal:** UI partner onboarding, versioned rules with effective dates, reference data management, and a rules sandbox.

### MF-1201: Partner Onboarding UI
- **Story Points:** 5 | **Priority:** High
- **As an** Admin, **I want to** onboard partners via UI (profile, contacts, layouts, S3/SFTP prefix, delivery schedule, partner-specific tolerances) **so that** new banks can be added without code changes.
- **Acceptance Criteria:**
  - **Given** I am an `Admin`,
  - **When** I create a partner with profile, layout, schedule, and tolerances,
  - **Then** the partner is active and ready for both UI upload and automated S3 intake.

### MF-1202: Versioned Business Rules with Effective Dates
- **Story Points:** 5 | **Priority:** Highest
- **As an** Analyst/Auditor, **I want** business rules and tolerances versioned with `effective_from` / `effective_to` dates **so that** any historical run can be explained by the exact rule set active on that day.
- **Acceptance Criteria:**
  - **Given** Rule Set v1 was active on Monday and Rule Set v2 (approved via maker-checker) became active on Wednesday,
  - **When** I inspect Monday's run,
  - **Then** it references Rule Set v1 and its exact thresholds.

### MF-1203: Reference Data Management (CASS / NCOA / Suppression)
- **Story Points:** 3 | **Priority:** High
- **As a** Data Operations user, **I want to** upload, validate, and version address, movers, and suppression reference tables in the UI **so that** reference data stays current.
- **Acceptance Criteria:**
  - **Given** a CSV of address or movers reference records,
  - **When** uploaded via Reference Data Management,
  - **Then** schema validation runs, a new active version is stored, and old versions are retained for lineage.

### MF-1204: Rules Sandbox (What-If Testing)
- **Story Points:** 5 | **Priority:** High
- **As an** Analyst, **I want to** test a draft rule or tolerance against a past run's raw file and compare before/after waterfall counts **so that** I know the impact before submitting for approval.
- **Acceptance Criteria:**
  - **Given** a past run and a draft rule/tolerance change,
  - **When** I run the Rules Sandbox,
  - **Then** it executes in dry-run mode (without modifying production run outputs or triggering mail files) and renders a side-by-side comparison of step counts and tolerance outcomes.

---

## MF-E13: Platform Foundation, Docker & AWS Terraform IaC
**Goal:** Package the modular monolith with Docker Compose (free local equivalents) and provide complete Terraform IaC for `dev`, `qa`, and `prod` on AWS.

### MF-1301: Docker Compose Local Environment (Dev/QA Parity)
- **Story Points:** 5 | **Priority:** Highest
- **Acceptance Criteria:** Single `docker-compose up` starts PostgreSQL, Redis, MinIO (S3), `atmoz/sftp`, MailHog (SMTP), FastAPI API, Celery Worker, Celery Beat, and React frontend with environment-driven config.

### MF-1302: AWS Terraform IaC (`dev`, `qa`, `prod`)
- **Story Points:** 13 | **Priority:** Highest
- **Acceptance Criteria:**
  - Terraform modules in `infra/terraform/` provision: VPC/Subnets/Security Groups, RDS PostgreSQL, ElastiCache Redis, S3 buckets (landing, raw, outputs, reference), SQS queue for S3 intake events, ECS Fargate services (frontend, API, Celery worker, Celery beat), ALB, and Secrets Manager/SSM parameters.
  - Separate `dev.tfvars`, `qa.tfvars`, `prod.tfvars` keep environments isolated.

---

## MF-E14: Synthetic Data (1M+ Records), Planted-Error Manifest & E2E QA
**Goal:** Generate 1M+ synthetic prospect records across 5+ partners, reference tables, and a documented planted-error manifest proving the pipeline catches every issue.

### MF-1401: Synthetic Data Generator (`Faker` + `Polars`)
- **Story Points:** 8 | **Priority:** High
- **Acceptance Criteria:**
  - Generates **>= 1,000,000** prospect records across **>= 5 partners** with distinct CSV/Excel layouts.
  - Generates Address Reference Table, Movers (NCOA) Reference Table, and Suppression lists.
  - Deliberately plants: bad ZIPs, invalid states, out-of-range ages/DOBs, junk tokens (`TEST`/`N/A`), missing units, undeliverable addresses, movers, intra-file & cross-file duplicates, deceased/DNM/existing customers, and state-excluded records—tuned so Partner A/B pass, Partner C triggers `WARN`, and Partner D triggers `STOP` (`NEEDS_REVIEW`).

### MF-1402: Planted-Error Manifest & Automated Verification (`pytest`)
- **Story Points:** 5 | **Priority:** High
- **Acceptance Criteria:**
  - `docs/qa/PLANTED_ERRORS_MANIFEST.md` documents exact counts planted per partner and error type.
  - Automated `pytest` suite verifies unit rules, RBAC/maker-checker, S3 auto-intake, and 1M-row pipeline accuracy against the planted manifest.

---

## MF-E15: Visual 7-Stage Pipeline Studio, 100% Node-by-Node Execution & Custom Widgets
**Goal:** Deliver a full interactive flowchart pipeline designer with 100% top-to-bottom node-by-node execution order, custom Python/SQL widget sandboxing, and version archive governance.

### MF-97: Add `7. Universe Assembly` Cross-Sell Widget & Inspector Explanation Card
- **Branch / Commit:** `feat/MF-97-universe-assembly-cross-sell-and-widget-card` (`6bc5ba5`, PR #126) | **Story Points:** 5 | **Priority:** High | **Status:** DONE
- **Summary:** As a Campaign Manager, I want to optionally merge non-product CRM customers into a prospect run for cross-sell campaigns and see an inline explanation card in the Pipeline Designer inspector.
- **In Scope:** `universe_assembly` canonical widget (`include_non_product_clients`, `max_crm_append`), CRM query (`product_code != run.product_code`), and inspector explanation card.
- **Out of Scope:** External third-party CRM API webhooks outside `crm_customer_feed`.
- **Acceptance Criteria:**
  - **Given** `7. Universe Assembly` is enabled with `include_non_product_clients = true`,
  - **When** the pipeline executes,
  - **Then** eligible `crm_customer_feed` rows not holding `run.product_code` are appended (up to `max_crm_append`) without duplicating existing CSV records.

### MF-98: Complete Backend Wiring for File Upload, Date Format, Control Holdout, Seed Injection & Fulfillment QC
- **Branch / Commit:** `feat/MF-98-backend-completeness-and-widget-wiring` (`93c4deb`, PR #128) | **Story Points:** 8 | **Priority:** Highest | **Status:** DONE
- **Summary:** As a Data Engineer, I want every canonical widget (`file_upload`, `date_format`, `control_holdout`, `sd_file_build`, `fulfillment_qc`) wired with real backend execution logic.
- **In Scope:** End-to-end execution of all 18 canonical widgets in `run_service.py` and `widget_service.py`.
- **Out of Scope:** Legacy Java execution mode (removed).
- **Acceptance Criteria:**
  - **Given** any canonical widget is toggled or configured on a pipeline,
  - **When** a run executes,
  - **Then** its settings directly drive backend transformations, holdouts, seed injection, and QC checks.

### MF-107: Enhance Widget Registry Card Grid, Fix UploadPage Warning Flash & Optimize Jobs Overview
- **Branch / Commit:** `feat/MF-107-widget-registry-ui-job-flash-overview-speed` (`c9dd761`, PR #146) | **Story Points:** 5 | **Priority:** Medium | **Status:** DONE
- **Summary:** As an Operator, I want a clean card-grid Widget Registry, zero spurious warning flashes on `/upload`, and fast Jobs Overview loading.
- **In Scope:** `WidgetsPage.tsx` grid UI, `UploadPage.tsx` warning state fix, `RunsPage` query optimization.
- **Out of Scope:** Widget billing/marketplace metering.
- **Acceptance Criteria:**
  - **Given** `/widgets`, `/upload`, and `/` load in the browser,
  - **When** navigating between partner banks,
  - **Then** `/upload` shows no false warning banner and `/` renders within sub-second API latency.

### MF-108: Dynamic Pipeline Execution Map Cards per Job Run (`RunDetailPage.tsx`)
- **Branch / Commit:** `feat/MF-108-dynamic-pipeline-cards-per-run` (`199c525`, PR #150) | **Story Points:** 5 | **Priority:** High | **Status:** DONE
- **Summary:** As an Analyst, I want `/runs/:id` to dynamically render the exact pipeline execution map for the pipeline that executed that job.
- **In Scope:** `RunResponse.pipeline_id` / `pipeline_name` resolution and dynamic execution cards in `RunDetailPage.tsx`.
- **Out of Scope:** Editing historical pipeline snapshots from `/runs/:id`.
- **Acceptance Criteria:**
  - **Given** a run executed on a custom partner pipeline,
  - **When** opening `/runs/:id`,
  - **Then** the Pipeline Execution Map displays the exact active nodes and step metrics for that run's pipeline.

### MF-110 & MF-112: 100% Node-by-Node Visual Flowchart Execution Order
- **Branch / Commit:** `feat/MF-110-visual-order-pipeline-execution` (`4986821`, PR #154) → `feat/MF-112-100pct-node-by-node-visual-execution` (`88285d3`, PR #158) | **Story Points:** 13 | **Priority:** Highest | **Status:** DONE
- **Summary:** As a Pipeline Designer, I want dragging/reordering any widget (CASS, NCOA, State Filter, Deduplication, Suppression, Custom Python/SQL) to execute in the exact top-to-bottom visual order shown on the canvas.
- **In Scope:** Refactoring `execute_pipeline_for_run` in `run_service.py` to iterate `sorted(nodes_json, key=order)` dynamically across Steps 2–6.
- **Out of Scope:** Reordering locked Stage 1 `File Upload` and `File Standardisation` gates.
- **Acceptance Criteria:**
  - **Given** `NCOA` is placed above `CASS` (or `Deduplication` above `Suppression`) in `PartnerPipeline.nodes_json`,
  - **When** a job runs on that pipeline,
  - **Then** `run_step_metrics` and `/runs/:id` Pipeline Execution Map execute and record in that exact visual order.

### MF-111 & MF-113: Compact Inspector, Locked Stage 1 Intake Gates & Custom Widget Archive/Delete
- **Branch / Commit:** `feat/MF-111-clean-inspector-and-partner-context` (`340cf1f`, PR #156) → `feat/MF-113-custom-widget-archive-delete-and-lock-intake` (`174e827`, PR #160) | **Story Points:** 5 | **Priority:** High | **Status:** DONE
- **Summary:** As an Admin, I want `1. File Upload` and `2. File Standardisation` locked as required Stage 1 gates with S3 landing folder context, and the ability to archive/permanently delete custom widgets (while protecting canonical widgets).
- **In Scope:** `PipelineDesignerPage.tsx` locked Stage 1 UI, `WidgetsPage.tsx` & `VersionsArchivePage.tsx` archive/delete endpoints (`widgets.py`, `versions.py`).
- **Out of Scope:** Deleting built-in canonical widgets (`1..18`).
- **Acceptance Criteria:**
  - **Given** a custom Python/SQL widget is created and archived,
  - **When** an Admin views `/versions`,
  - **Then** it can be inspected (`ⓘ Details`) and permanently deleted, while canonical widgets return a guard error if deletion is attempted.

### MF-118: Initialize Baseline `std_*` / `zip5` Columns for Arbitrary Visual Node Orders
- **Branch / Commit:** `fix/MF-118-init-std-columns-for-any-visual-order` (`8984564`, PR #170) | **Story Points:** 3 | **Priority:** Highest | **Status:** DONE
- **Summary:** As a Pipeline Engine, I want baseline `std_first_name`, `std_last_name`, `std_address_line_1`, `std_city`, `std_state`, `zip5`, `zip4`, `dpv_status`, and `ncoa_updated` columns initialized right after Intake so placing `NCOA`, `Deduplication`, or `Suppression` before `CASS` never raises `ColumnNotFoundError`.
- **In Scope:** Pre-loop column initialization in `run_service.py`.
- **Out of Scope:** Changing CASS standardization output values when `CASS` runs later.
- **Acceptance Criteria:**
  - **Given** a pipeline where `NCOA` runs before `CASS`,
  - **When** a CSV is processed,
  - **Then** the run completes without `ColumnNotFoundError` and `RunDetailPage` displays the reordered execution map.

---

## MF-E16: Partner Bank Default Pipelines, S3 Auto-Run & Partner-Scoped Intake/Job UX
**Goal:** Give every partner bank a live RDS-backed default pipeline for both direct runs and S3 auto-intake, and streamline File Intake → New Job without duplicate or confusing UI controls.

### MF-99, MF-100, MF-102, MF-104: Bank Active Pipelines Hub & RDS Default Pipeline Routing
- **Branch / Commit:** `feat/MF-99` (`7a31c2c`) → `feat/MF-100` (`b33dd8e`) → `feat/MF-102` (`810dd77`) → `fix/MF-104` (`bf66bd8`) | **Story Points:** 8 | **Priority:** Highest | **Status:** DONE
- **Summary:** As a Data Ops Engineer, I want a dedicated `/bank-pipelines` page mapping each Partner Bank to its active default pipeline in RDS (`partners.default_pipeline_id`) for both Direct Runs and 60s SQS S3 Auto-Intake.
- **In Scope:** `BankPipelinesPage.tsx`, `/api/v1/pipelines` default-selection endpoints, S3 auto-intake pipeline resolution, readable Version Details modal.
- **Out of Scope:** Cross-bank shared pipeline editing without bank selection.
- **Acceptance Criteria:**
  - **Given** an Admin switches a bank's active default pipeline on `/bank-pipelines`,
  - **When** a direct run or S3 `inbox/` drop arrives for that bank without an explicit `pipeline_id`,
  - **Then** the run executes using that bank's selected RDS default pipeline.

### MF-109, MF-114, MF-115, MF-116, MF-117: Clean Partner-Scoped Campaigns & New Job / Intake Simplification
- **Branch / Commit:** `feat/MF-109` (`e92dac7`) → `feat/MF-114` (`cc34f01`) → `feat/MF-115` (`f7120d0`) → `fix/MF-116` (`5139fba`) → `feat/MF-117` (`7bb28a5`) | **Story Points:** 8 | **Priority:** High | **Status:** DONE
- **Summary:** As an Operator, I want Campaign dropdowns on both `/intake` and `/upload` filtered strictly by the selected Partner Bank, and `/upload` cleanly focused on single-job launch without confusing Parallel Batch toggles.
- **In Scope:** `IntakePage.tsx` & `UploadPage.tsx` partner-scoped campaign filtering, React hook cleanup (`MF-116`), Parallel Batch UI removal (`MF-117`).
- **Out of Scope:** Multi-file batch UI on `/upload` (removed per UX review).
- **Acceptance Criteria:**
  - **Given** a Partner Bank is selected on `/intake` or `/upload`,
  - **When** opening the Target/Managed Campaign dropdown,
  - **Then** only campaigns belonging to that Partner Bank appear and `/upload` renders cleanly without errors.

---

## MF-E17: AI / ML Intelligence (IsolationForest, TF-IDF Fuzzy CASS, US-State Propensity)
**Goal:** Embed trained, reproducible scikit-learn ML models into the pipeline and DBM reporting portal, and continuously improve accuracy on expanded datasets.

### MF-106 & MF-119: Train & Bombard All 3 AI/ML Models (`IsolationForest`, `TF-IDF CASS`, `HistGradientBoosting`)
- **Branch / Commit:** `feat/MF-106-beta-ai-anomaly-and-fuzzy-cass` (`0601223`, PR #144) → `feat/MF-119-retrain-ml-models-bombarded-data` (`429b858`) | **Story Points:** 13 | **Priority:** High | **Status:** DONE
- **Summary:** As an ML Engineer, I want standalone training scripts in `backend/ml_training/` bombarding all 3 models with high-volume data so pre-print fraud detection, fuzzy address repair, and state propensity scoring achieve high accuracy.
- **In Scope:**
  - `file_anomaly_iforest.joblib` (`5,000` normal + `1,000` anomaly profiles → `Precision=0.9091`, `Recall=1.0000`, `F1=0.9524`).
  - `fuzzy_cass_tfidf.joblib` (`691` unique USPS CASS rows, `char_wb (2,5)` → `92.5%` typo recovery `185/200`).
  - `us_state_propensity_model.joblib` (`400,000` US 50-state + DC records → `ROC-AUC=0.8443`, `Accuracy=0.7817`).
- **Out of Scope:** Real-time per-row LLM API calls (replaced by local `joblib` inference for sub-second 1M+ throughput).
- **Acceptance Criteria:**
  - **Given** the training scripts in `backend/ml_training/` run and export `.joblib` artifacts,
  - **When** `ai_beta_service.py` and `ai_propensity_service.py` score runs,
  - **Then** AI Risk Score, fuzzy CASS repairs, and 50-state ML probabilities execute locally with passing `pytest` coverage.

---

## MF-E18: Seed & Decoy QA, Hygiene Diff, 50-State Heatmap & Compliance Reporting
**Goal:** Provide client-verifiable mail-house QA PDFs, address hygiene diff visibility, and outcome-calibrated DBM reports.

### MF-101 & MF-105: Conditional Seed & Decoy QA PDF + SES Email + Approvals Polish
- **Branch / Commit:** `feat/MF-101-seed-decoy-qa-pdf-and-email` (`8a0b3b8`, PR #134) → `feat/MF-105-ui-polish-seed-qa-pipeline-id-approvals` (`1a7b85c`, PR #142) | **Story Points:** 8 | **Priority:** High | **Status:** DONE
- **Summary:** As a DBM / QA Lead, I want `seed_decoy_qa_report.pdf` generated, attached to SES emails, and surfaced as a download button on `/runs/:id` only when `14. Seed / Decoy QA` is enabled in the pipeline.
- **In Scope:** `certificate_service.py`, `notification_service.py`, `RunDetailPage.tsx` conditional PDF button, `ApprovalsPage.tsx` one-click Approve & Publish.
- **Out of Scope:** Generating Seed QA PDFs for runs where `sd_file_build` is disabled.
- **Acceptance Criteria:**
  - **Given** a run executes with `14. Seed / Decoy QA` enabled,
  - **When** the run completes,
  - **Then** `has_seed_decoy_qa = true`, `/runs/:id` shows **Download Seed & Decoy QA PDF**, and the PDF is attached to the notification email.

---

## MF-E19: Dual-RDS + S3 Reference & Seed/Decoy Data Lake Compatibility
**Goal:** Enable S3 data lake buckets (`marketflow-dev-reference` and `marketflow-dev-seed-decoy`) to work dynamically alongside PostgreSQL RDS without breaking existing RDS-backed workflows.

### MF-121: Wire `s3_bucket_reference` (`cass/` & `ncoa/`) Dynamic Overlay with RDS
- **Branch / Commit:** `feat/MF-121-wire-s3-reference-overlay` (`5dfa526`, merged `b110d00`) | **Story Points:** 5 | **Priority:** High | **Status:** DONE
- **Summary:** As a Data Ops Engineer, I want `.csv` and `.parquet` files uploaded under `cass/` or `ncoa/` in `marketflow-dev-reference` to merge dynamically with RDS `address_reference` and `movers_reference` at runtime.
- **In Scope:** `_load_s3_reference_overlay` in `run_service.py`, `test_s3_reference_overlay.py`.
- **Out of Scope:** Modifying existing RDS tables when S3 reference bucket is empty.
- **Acceptance Criteria:**
  - **Given** a CSV or Parquet reference file is placed in `s3://marketflow-dev-reference/cass/` or `ncoa/`,
  - **When** a pipeline run loads CASS/NCOA reference data,
  - **Then** S3 records merge cleanly with RDS records (`keep="last"` deduplication).

### MF-122 & MF-123: Create `marketflow-dev-seed-decoy` S3 Bucket & Randomly Sample RDS + S3 FMG Seeds into `final_mail_file.csv`
- **Branch / Commit:** `feat/MF-122-seed-decoy-s3-bucket` (`f7d539a`, merged `5ca0ff3`) → `MF-123` (`834d829`) | **Story Points:** 8 | **Priority:** High | **Status:** DONE
- **Summary:** As a QA Engineer, I want a dedicated `marketflow-dev-seed-decoy` S3 bucket compatible with `seed_decoy_addresses` in RDS so FMG postal seed addresses from both sources are randomly sampled and injected into `final_mail_file.csv`.
- **In Scope:** AWS S3 bucket `marketflow-dev-seed-decoy`, `infra/terraform/main.tf` (`S3_BUCKET_SEED_DECOY`), `config.py`, `_load_seed_decoy_addresses` (`random.sample`), E2E CSV test.
- **Out of Scope:** Hardcoding seed addresses in application code.
- **Acceptance Criteria:**
  - **Given** FMG postal seed records exist in RDS and/or `s3://marketflow-dev-seed-decoy/`,
  - **When** `14. Seed / Decoy QA` runs with `seed_count > 0`,
  - **Then** seeds are randomly sampled across RDS + S3 and written into `final_mail_file.csv` with `SEED-*` IDs and `seed_decoy_qa_report.pdf`.

---

## MF-E20: 300-Test Playwright E2E Suite, Security Sandboxes & Live Demo Readiness
**Goal:** Achieve full automated E2E coverage (300 tests across all roles, workflows, and security boundaries), harden AST/SQL sandboxes, and document 1M-record SLA proof.

### MF-120: 1,050,000-Record 30-Minute SLA Architecture, Test Code & Benchmark Proof
- **Branch / Commit:** `docs(MF-120)` (`618f6ea`) | **Story Points:** 3 | **Priority:** High | **Status:** DONE
- **Summary:** As a Solutions Architect, I want verified documentation proving how MarketFlow processes 1M+ records well inside a 30-minute SLA (`17.70s` Polars benchmark; `~0.5–1.5 min` single 1M job).
- **In Scope:** `docs/qa/POC_1M_30MIN_ARCHITECTURE_AND_RESULTS.md`, fresh `test_synthetic_1m_benchmark.py` execution.
- **Out of Scope:** Multi-node Spark/EMR cluster provisioning.
- **Acceptance Criteria:**
  - **Given** `test_synthetic_1m_benchmark.py` runs with `1,050,000` records,
  - **When** `POC_1M_30MIN_ARCHITECTURE_AND_RESULTS.md` is reviewed,
  - **Then** it includes the architecture budget, full test source code, and verbatim observed `1 passed in 17.91s` output.

### MF-124: 300-Test Playwright E2E Suite & Python AST Import/Call Sandbox Hardening
- **Branch / Commit:** `fix(MF-124)` (`12329e0`) | **Story Points:** 8 | **Priority:** Highest | **Status:** DONE
- **Summary:** As a QA Lead, I want 300 Playwright E2E tests covering all 4 RBAC roles, 50 custom pipelines, negative intake, zero-trust `401` guards, and SQL/Python sandbox security—plus strict Python AST import/call validation in `/api/v1/widgets/validate-code`.
- **In Scope:** `MARKETFLOW_E2E/tests/01..08` (300 tests including `Flows 16–50`), AST allowlist (`datetime`, `math`, `polars`, `re`) and dangerous-call blocklist (`eval`, `exec`, `open`, `__import__`, `compile`) in `widgets.py`.
- **Out of Scope:** Third-party penetration testing outside MarketFlow API/UI.
- **Acceptance Criteria:**
  - **Given** `import os` or `import subprocess` is submitted to `POST /api/v1/widgets/validate-code`,
  - **When** the AST validator inspects the code,
  - **Then** it returns `valid = false` with a clear disallowed-import message, while valid Polars `transform(df, settings)` returns `valid = true`.
