# MarketFlow — Enterprise User Manual

**Author:** Manoj Dalavoy (`ManojDalavoyD`)  
**Platform:** MarketFlow — LBG Enterprise Direct-Mail Data Quality & Cost Optimization Platform

---

## 1. Roles & Access Matrix (RBAC)

MarketFlow enforces strict **4-role Role-Based Access Control (RBAC)** and **partner-level isolation**:

| Role | Capabilities | PII Visibility |
|---|---|---|
| **Admin** (`Admin`) | Full platform access: onboard partners (auto-creates S3 inbox), approve/suspend users, manage global/partner rules, override thresholds, run jobs, view all banks | Unmasked |
| **Data Operations** (`Data Operations`) | Create/run jobs, configure partner layouts, manage Campaigns/Suppressions/Rules/Sandbox, approve/reject `NEEDS_REVIEW` jobs, poll S3 intake | Unmasked |
| **Analyst** (`Analyst`) | Scoped to assigned `partner_ids` only: upload jobs for assigned banks, inspect Before→After CASS diffs, download reports, view DBM & AI/ML forecasts | Unmasked (Partner-Scoped) |
| **Read-Only** (`Read-only`) | Scoped to assigned `partner_ids`: view Jobs, Stage Cards, Campaigns, and DBM Reports; **all PII is masked** in UI and CSV exports | **Masked** (`J***`, `***`) |

### Demo Accounts (Password: `StrongPass123!`)
| Email | Role | Assigned Bank Scope |
|---|---|---|
| `admin@lbg.com` | Admin | All Banks (Global) |
| `ops@lbg.com` / `ops.lead@lbg.com` | Data Operations | All Banks (Global) |
| `analyst.jpm@lbg.com` | Analyst | `JPMORGAN` |
| `analyst.bofa@lbg.com` | Analyst | `BOFA` |
| `analyst.west@lbg.com` | Analyst | `WELLSFARGO`, `CITIBANK` |
| `analyst.midwest@lbg.com` | Analyst | `USBANK`, `CAPITALONE`, `PNC` |
| `analyst.east@lbg.com` | Analyst | `TRUIST`, `TDBANK`, `ALLY` |
| `readonly@lbg.com` | Read-only | `JPMORGAN` (PII Masked) |
| `readonly.all@lbg.com` | Read-only | All 10 Banks (PII Masked) |

---

## 2. Step-by-Step Operational Workflows

### 2.1 Partner Onboarding (Admin Only — `/partners` & `/admin`)
1. Sign in as **Admin** and navigate to **Partners**.
2. Enter Partner Code (e.g., `CHASE_UK`), Name, Contact Email (used for SES threshold/rejection alerts), and optional Delivery Cron.
3. Clicking **Onboard Partner** saves the partner in RDS and **automatically creates its S3 landing inbox folder** (`partners/<code>/inbox/` in `marketflow-dev-landing`).

### 2.2 Creating a Campaign Job (`/upload`)
1. **Select Partner & Managed Campaign (Optional):**
   - Pick a Managed Campaign to auto-fill `Campaign Code` & `Product Code`, enforce `target_mail_volume` caps, and automatically pool `MAILABLE` winners into `CampaignMailedPool` for cross-wave deduplication.
2. **Partner Layout Map (Reusable) & Auto-Map Suggestions:**
   - When you select a `.csv` file, MarketFlow reads the header row in the browser and displays **Auto-Map Suggestions (`X/Y detected`)** *without* overwriting your existing JSON.
   - Click **`Auto-Map Suggested`** to apply suggested canonical fields (leaving extra unmapped columns ignored) or **`Manual Config`** to adjust mappings, then click **`Save New Layout Version`**.
3. **RuleSet & Tolerances (`Select existing` vs `Create new RuleSet for this job`):**
   - **Deduplication Mode:** `Household (1 per roof)` or `Individual only`.
   - **Match Key Preset:**
     - `Strict`: `Last + First + Address + ZIP9`
     - `Standard`: `Last + First + Address + ZIP5`
     - `Relaxed`: `Last + First Initial + Address + ZIP5` (catches `BOB` vs `B` / `ROBERT` at the same address)
   - **Household Winner (Survivorship):**
     - `Most Recent, then Complete` (default)
     - `Most Complete Record` (most non-empty `DOB`, `ZIP+4`, `ID`, `DPV confirmed`)
     - `Highest Propensity Score` (DPV confirmed + prime age `28–65` + non-mover)
   - **NCOA Lookback Window:** `18`, `24`, `36`, or `48` months.
   - **Reject Missing Apt / Suite (DPV Missing Unit):** Optional checkbox to reject multi-unit addresses missing `APT`/`STE`.
4. **Suppression Lists:**
   - **Global Compliance (`DO_NOT_MAIL` & `DECEASED`):** Always active.
   - **Product-Scoped (`EXISTING_CUSTOMER` & `PRIOR_RESPONDER`):** Toggle on/off or attach specific active lists.
   - **Job-Only Suppressions (`+ Add Suppression List`):** Add unlimited job-isolated lists from **LBG CRM DB**, **CSV Upload**, or **Manual Lines**.

### 2.3 Inspecting a Job Workspace (`/runs/:id`)
- **7-Stage Mapping Cards:** View `In`, `Pass`, `Drop`, `Standardized / Updated`, `Tolerance Status` (`PASS`/`WARNING`/`STOP`), and plain-English reason breakdowns for every stage.
- **Customer Records, Rejections & AI Forecast Table:**
  - **Row Column:** Displays **`Row #<id>`** and **`CSV Line <id + 1>`** (even when paused in `NEEDS_REVIEW`!).
  - **Address & Postal Column:** Displays **`Raw: <original input>`** above the **USPS CASS Standardized** address (`789 PINE RD, AUSTIN, TX 78701-3228`) with green **`CASS Standardized`** / **`CASS Confirmed`** and blue **`NCOA Moved`** pills.
  - **Tabs:** Switch between `All`, `Accepted`, `Rejected`, and `AI Conversion Forecast`.
- **Downloads:**
  - **`Mid-Layer Report`** (`job_<id>_mid_layer_report.csv` — available for both `COMPLETED` and `NEEDS_REVIEW` runs).
  - **`Download PDF Certificate`** (Direct-Mail Compliance & Audit Certificate).
  - **`Accepted Mail File`** (`final_mail_file.csv`) & **`Rejects With Reasons`** (`rejects_with_reasons.csv`).

### 2.4 Maker-Checker Approvals (`/approvals` & `NEEDS_REVIEW`)
- When a stage breaches `stop_pct`, the job pauses in **`NEEDS_REVIEW`** and emails the Partner/DBM team.
- Reviewers can either **Reject File & Email Partner** (returning the file with exact stage counts and reason) or **Override Threshold & Continue**, which queues a `STOPPED_RUN_OVERRIDE` approval requiring a **second person** (maker != checker) in **Approvals** to resume from the saved Parquet checkpoint.

### 2.5 DBM Reports & Experimental US-State ML (`/dbm-reports`)
- View `All / Likely / Unlikely / Excluded` conversion propensity forecasts per job.
- Inspect the separate **Experimental US-State ML Engine (Beta)** card (`HistGradientBoostingClassifier` evaluating decrypted `Age` + `US State` with state-by-state conversion breakdown).

### 2.6 Rules & Sandbox (`/rules`)
- Create versioned, effective-dated RuleSets (past `effective_from` dates disabled) and run **Dry-Run What-If Comparisons** against any baseline job without modifying production data.

### 2.7 Hands-Free S3 Auto-Intake
- Drop any `.csv` into `s3://marketflow-dev-landing/partners/<bank_code>/inbox/`.
- `marketflow-dev-beat` polls SQS every 60s, deduplicates by SHA-256, executes all 7 stages in `worker`, and dispatches styled HTML SES emails.
