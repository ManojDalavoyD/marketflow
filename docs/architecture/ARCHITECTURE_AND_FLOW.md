# MarketFlow — Architecture & End-to-End Flow

## 1. High-Level System Architecture (Modular Monolith + Async Worker)

```text
+-------------------------------------------------------------------+
|                        React Web App (Vite)                       |
|  10 Screens | Design System (#174EA6 / #142B4A / #DC3545 / Inter) |
+---------------------------------+---------------------------------+
                                  | HTTPS / REST + JWT
                                  v
+-------------------------------------------------------------------+
|                      FastAPI Backend (Modular)                    |
|  auth (RBAC/JWT) | intake | rules | runs | audit | admin | ops    |
+-------+-------------------------+-------------------------+-------+
        |                         |                         |
        v                         v                         v
+---------------+       +-------------------+      +----------------+
|  PostgreSQL   |       |   Redis Broker    |      | S3 / MinIO     |
| - users/roles |       | + Celery Beat     |      | - landing/     |
| - partners    |       |   (Run Calendar)  |      | - raw/         |
| - rule_sets   |       +---------+---------+      | - outputs/     |
| - runs/steps  |                 |                | - reference/   |
| - lineage     |                 v                +----------------+
| - audit_logs  |       +-------------------+               ^
+---------------+       |   Celery Worker   |---------------+
        ^               |  (Polars Engine)  |
        |               | 1. Intake & Map   |      +----------------+
        +---------------+ 2. Validate       |----->| Notifications  |
                        | 3. Std + CASS     |      | MailHog / SES  |
                        | 4. NCOA (Movers)  |      | Teams Webhook  |
                        | 5. Dedupe         |      +----------------+
                        | 6. Suppress       |
                        | 7. Tolerances     |
                        | 8. Score & Select |
                        +-------------------+
```

### Why This Architecture?
- **Polars over pandas:** Multithreaded Rust/Arrow execution handles 1M+ rows in seconds, prevents silent type coercion (e.g., preserves leading zeros in ZIP codes like `01234`), and uses `LazyFrame` query optimization to keep container memory predictable.
- **Modular Monolith:** FastAPI + Celery share one typed domain/ORM codebase with strict module boundaries (`auth`, `intake`, `pipeline`, `rules`, `audit`, `admin`), avoiding microservice network overhead while still scaling workers independently on ECS Fargate.
- **Adapter Pattern (Local Docker ↔ AWS):**
  - Storage: `StorageBackend` → **MinIO** locally ↔ **Amazon S3** in AWS.
  - SFTP/Landing: **atmoz/sftp** + MinIO locally ↔ **S3 + SQS event notifications** in AWS.
  - Notifications: **MailHog** + webhook logger locally ↔ **AWS SES + Teams webhook** in AWS.

---

## 2. Pipeline Execution & Tolerance Flow

```text
[File Upload / S3 Landing Arrival]
   |  (SHA-256 checksum + duplicate guard + layout map check)
   v
[1. Intake] --(empty/corrupt/missing col)--> [REJECTED_AT_INTAKE]
   | (raw file archived untouched)
   v
[2. Validation (Polars)] --> tags VAL_* reason codes
   v
[3. Standardisation + Simulated CASS & DPV] --> assigns ZIP+4 & confirmed/missing_unit/not_deliverable
   v
[4. Simulated NCOA (Movers)] --> updates to current address, preserves old address in lineage
   v
[5. Deduplication (Merge/Purge)] --> intra-file & cross-file campaign survivorship
   v
[6. Suppression & State/Product Exclusions] --> tags SUPP_* + rule/list ID
   v
[7. Error-Rate Tolerance Gate] (evaluated after each step from DB config)
   |-- Within limits ---------> Continue
   |-- >= warn_pct -----------> Log WARNING, continue
   |-- >= stop_pct -----------> PAUSE run as NEEDS_REVIEW + notify team
   |                              |-- Reject to partner (comment) --> REJECTED_BY_REVIEW
   |                              |-- Maker-checker Approve --------> Resume from paused step
   v
[8. Selection & Scoring (DBM)] --> propensity score, deciles (1-10), key codes, quantity cap
   v
[Outputs & Reporting]
   - final_mail_file.csv (S3)
   - rejects_with_reasons.csv (S3)
   - Step & reason-code waterfall + record-level lineage
```

---

## 3. Automated S3 Retrieval & Scheduled Orchestration Flow
1. Partner drops CSV/Excel into `s3://marketflow-landing/partners/{partner_code}/inbox/` (or SFTP `inbox/`).
2. **Event-driven** (S3 → SQS / MinIO webhook) or **Scheduled** (Celery Beat Run Calendar) triggers `intake_poller`.
3. System computes **SHA-256** checksum:
   - If duplicate checksum exists → logs `DUPLICATE_FILE_SKIPPED` and stops.
   - If new → resolves partner & active layout map, copies raw file to `raw/`, creates `runs` row, and enqueues the Celery pipeline task.
4. If any step fails due to transient error, **step-level checkpoints** allow retrying from the failed step without re-running completed steps.

---

## 4. Security, RBAC, PII & Maker-Checker Flow
- **4 Roles:** `Admin`, `Data Operations`, `Analyst`, `Read-only`.
- **Partner Isolation:** Partner-scoped users only query/download runs and lineage for their assigned `partner_ids`.
- **PII Protection:** Sensitive fields (`first_name`, `last_name`, `address_line_1`, `dob`) encrypted at rest with Fernet (`PII_ENCRYPTION_KEY`) and masked in UI/exports for restricted roles.
- **Maker-Checker:** Rule/tolerance edits, suppression list uploads, and `NEEDS_REVIEW` stopped-run approvals create an `approval_requests` item that **cannot be self-approved**—a second authorized user must approve before it takes effect.
- **Immutable Audit Log:** Every login, upload, config change, approval, rejection, and retention purge writes an append-only row (`who, what, when, old_value, new_value`).

---

## 5. Environments & AWS Terraform Hosting
- Separate configs for `dev`, `qa`, and `prod` (`infra/terraform/envs/*.tfvars`).
- Terraform provisions: VPC + Subnets + Security Groups, RDS PostgreSQL, ElastiCache Redis, S3 buckets (landing/raw/outputs/reference), SQS queue, ECS Fargate (Frontend, API, Celery Worker, Celery Beat), Application Load Balancer, and Secrets Manager.

---

## 6. Git & Jira PR Workflow
1. Pick Jira ticket (`MF-<id>`) → move to **`In Progress`**.
2. Create feature branch from `dev` (e.g., `feature/mf-e9-jwt-rbac`).
3. Implement, run `pytest` / `npm run build`, commit referencing `MF-<id>`, and push branch to `origin`.
4. **Raise Pull Request manually** on GitHub into `dev` → merge after review → transition Jira ticket to **`Done`**.
