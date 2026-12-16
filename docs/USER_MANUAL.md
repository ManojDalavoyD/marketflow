# MarketFlow — Enterprise User Manual

**Author:** Manoj Dalavoy (`ManojDalavoyD`)  
**Platform:** MarketFlow — LBG Enterprise Direct-Mail Data Quality & Cost Optimization Platform  
**Live Web UI:** http://marketflow-dev-alb-1217732477.ap-southeast-2.elb.amazonaws.com/

---

## 1. End-to-End Operator Workflow

```mermaid
flowchart LR
    P1["1. Bank Pipelines (/bank-pipelines): Set Default Pipeline per Bank"] --> P2["2. Pipeline Designer (/pipeline-designer): Visual Node Order & Rules"]
    P2 --> P3["3. File Intake (/intake): Upload CSV, 5-Gate Pre-Check & AI Map"]
    P3 --> P4["4. New Job (/upload): Select Staged File & Launch (Celery + Redis)"]
    P4 -->|"NEEDS_REVIEW"| P5["5. Approvals (/approvals): Maker-Checker Approve or Reject"]
    P4 -->|"COMPLETED"| P6["6. Run Detail (/runs/:id): Hygiene Diff, CSVs & PDFs"]
    P5 -->|"Retry from Parquet Checkpoint"| P6
    P6 --> P7["7. DBM Reports (/dbm-reports): 50-State Heatmap & Outcome Calibration"]
```

---

## 2. Roles & Access Matrix (RBAC)

MarketFlow enforces **4-role Role-Based Access Control (RBAC)** and **partner-level isolation**:

| Role | Allowed Pages & Actions | PII Visibility |
|---|---|---|
| **Admin** (`ADMIN`) | All pages including `/admin`: onboard partners (auto-creates S3 inbox), manage users, custom widgets, rules, approvals, override thresholds, run jobs | Unmasked |
| **Data Operations** (`DATA_OPS`) | `/intake`, `/upload`, `/pipeline-designer`, `/bank-pipelines`, `/widgets`, `/campaigns`, `/dbm-reports`, `/approvals`, `/suppression`, `/rules`, `/versions`, `/partners` (blocked from `/admin`) | Unmasked |
| **Analyst** (`ANALYST`) | Partner-scoped: `/`, `/intake`, `/pipeline-designer`, `/bank-pipelines`, `/widgets`, `/campaigns`, `/dbm-reports`, `/approvals`, `/rules`, `/versions`, `/partners` (blocked from `/upload` & `/suppression`) | Unmasked (Assigned Banks Only) |
| **Read-Only** (`READ_ONLY`) | View-only audit across Jobs, Stage Cards, Campaigns, and DBM Reports; cannot launch jobs or mutate rules/widgets | **Masked** (`J***`, `***`) |

### Seeded Demo Accounts (Password: `StrongPass123!`)
- `admin@lbg.com` (`ADMIN` — All 10 Banks)
- `ops@lbg.com` (`DATA_OPS` — All 10 Banks)
- `analyst@lbg.com` (`ANALYST` — Assigned Partner Scope)
- `readonly@lbg.com` (`READ_ONLY` — PII Masked)

---

## 3. Screen-by-Screen Operational Guide

### 3.1 File Intake & Staging (`/intake`)
1. Select **Partner Bank** and **Target Campaign** (filtered strictly by the selected bank).
2. Choose a `.csv` or `.xlsx` file and click **Validate / Pre-Check**.
   - Runs 5 gates: File Format, File Size (up to 250 MB), O(1)-memory Encoding/Header/Row Count, Column Count, and SHA-256 Duplicate Guard.
   - Idempotent: re-validating the exact same file reuses the existing `READY_FOR_INTAKE` record instead of creating duplicate rows.
3. Review **AI Column Mapping** (confidence badges + `needs_review` flags) and click **Save & Mark Ready**.
4. Click **Use in New Job →** to jump directly to `/upload` with the staged file and campaign pre-selected.

### 3.2 Launching a Campaign Job (`/upload`)
1. Confirm the **Partner Bank**, **Staged Intake-Ready File**, and **Managed Campaign** (filtered by bank).
2. By default, the job inherits the bank's active pipeline and rules. Check **Override rules & suppression for this run?** only if you want run-specific overrides.
3. Click **Launch Campaign Job**. `marketflow-dev-api` dispatches the run over **Redis** to `marketflow-dev-worker` (`2 vCPU / 4 GB RAM`) and redirects to `/runs/:id`.

### 3.3 Pipeline Designer (`/pipeline-designer`) & Bank Pipelines (`/bank-pipelines`)
- **Bank Pipelines (`/bank-pipelines`):** Assigns each bank's `partners.default_pipeline_id` in RDS used automatically by Direct Runs and 60s S3 Auto-Intake (`partners/<slug>/inbox/`).
- **Pipeline Designer (`/pipeline-designer`):**
  - `1. File Upload` & `2. File Standardisation` are **Locked · Required**.
  - Reorder, toggle, or configure any widget across Stages 2–6 (including `7. Universe Assembly`, `8. Member Match`, `9. Prospect / Member Split`, `11. Deduplication` [`household` vs `individual`, `strict`/`standard`/`relaxed`, `highest_propensity`], `14. Seed / Decoy QA`, and Custom Python/SQL widgets).
  - Click **Validate** → **Save Draft** → **Publish Pipeline**. Historical versions are viewable (`ⓘ Details`) and manageable in **Versions & Archive (`/versions`)**.

### 3.4 Widget Registry (`/widgets`)
- Browse all **18 Canonical Widgets**, **2 Beta AI Widgets**, and **Custom Python / SQL Widgets**.
- Use **Load Python Template** / **Load SQL Template** → **Validate Code** (enforces Python AST allowlist `polars`, `re`, `math`, `datetime` and read-only `SELECT`/`WITH` SQL) → **Save & Publish**.
- Archive and permanently delete custom widgets via `/widgets` and `/versions` (canonical widgets are protected).

### 3.5 Run Detail (`/runs/:id`) & Downloads
- **Pipeline Execution Map:** Displays per-widget counts and reason codes (each suppression widget isolates its own reason codes).
- **Hygiene Diff Filter Pill:** Click **`Show Standardized / NCOA Moved Only`** to isolate CASS-standardized and NCOA-updated addresses.
- **Downloads:**
  - `final_mail_file.csv` (or `PIPE_DELIMITED`) with `offer_code` (`OFR_*`) and `spoken_key` (`SPK_*`).
  - `rejects_file.csv` with exact `VAL_*`, `CASS_*`, `DEDUPE_*`, `SUPP_*`, and `SEL_*` reason codes.
  - **Compliance Certificate PDF** and **Seed & Decoy QA PDF** (when `14. Seed / Decoy QA` is enabled).

### 3.6 Approvals (`/approvals`), Rules Sandbox (`/rules`) & DBM Reports (`/dbm-reports`)
- **Approvals:** Second-person Maker-Checker approval/rejection for `NEEDS_REVIEW` tolerance pauses and pending RuleSets.
- **Rules Sandbox:** Select a historical **Baseline Job** and **Test Mail Cap** / draft rule thresholds to preview `mailable_delta` and `would_pause` without mutating production data.
- **DBM Reports:** View AI conversion forecasts, **50-State + DC Compliance & ML Propensity Heatmap** (Green/Amber/Red), and calibrate outcomes via `POST /api/v1/dbm/reports/{run_id}/outcomes`.
