# MarketFlow — 10 Banks × 500-Row Demo Playbook (Campaign, Pipeline, Job & Verification)

**CSV Folder:** `C:\Users\manoj.d\Desktop\MARKETFLOW_10_BANKS_500_DEMO\`  
**Live App URL:** http://marketflow-dev-alb-1217732477.ap-southeast-2.elb.amazonaws.com  
**Login:** `admin@lbg.com` / `StrongPass123!` (for Maker-Checker approval demos, also use `ops@lbg.com` / `StrongPass123!`)

> [!IMPORTANT]
> **Schema Note:** Each CSV matches that bank's active Partner Layout in MarketFlow (`JPMORGAN`, `PNC`, `TRUIST`, `ALLY` use `first_name,last_name,address_line_1,city,state,postal_code,date_of_birth`; `WELLSFARGO`, `CITIBANK`, `USBANK`, `CAPITALONE`, `TDBANK`, `BOFA` use `ID,FNAME,LNAME,ADDR1,CITY,ST,ZIP,DOB`). For **Bank of America (`BOFA`)**, click **AI Auto-Map & Save Layout** once on `/intake` because its active layout currently holds a report header.

---

## Quick Matrix of All 10 Bank Scenarios

| # | Bank (`Code`, `ID`) | CSV File (`500` rows each) | Demo Scenario | Expected Mailable |
|---:|---|---|---|---:|
| 1 | **JPMorgan Chase & Co.** (`JPMORGAN`, `6`) | `01_jpmorgan_500_clean_cass.csv` | Clean Happy-Path + USPS CASS Standardization Diff | `500` (+ Seed QA) |
| 2 | **Bank of America** (`BOFA`, `7`) | `02_bofa_500_ai_automap_mixed.csv` | AI Auto-Map Columns + Mixed 80% Waterfall | `400` (+ Seed QA) |
| 3 | **Wells Fargo & Company** (`WELLSFARGO`, `8`) | `03_wellsfargo_500_validation_stop_threshold.csv` | `30%` Validation Stop Breach → `NEEDS_REVIEW` → Maker-Checker | Pauses (`0` until approved) |
| 4 | **Citibank N.A.** (`CITIBANK`, `9`) | `04_citibank_500_regulatory_state_exclusion.csv` | Regulatory State Exclusion (`NY`, `FL`, `MA`) | `350` (+ Seed QA) |
| 5 | **U.S. Bank** (`USBANK`, `10`) | `05_usbank_500_household_dedupe.csv` | Individual + Household (`1-Mail-Per-Roof`) Deduplication | `300` (+ Seed QA) |
| 6 | **Capital One** (`CAPITALONE`, `13`) | `06_capitalone_500_beta_ai_fuzzy_cass.csv` | `[BETA] AI Fuzzy Address Repair` (TF-IDF Cosine Similarity) | `~500` (+ Seed QA) |
| 7 | **PNC Financial Services** (`PNC`, `14`) | `07_pnc_500_beta_ai_anomaly_guardrail.csv` | `[BETA] AI File Anomaly Guardrail` (IsolationForest) | `420` (or Pauses if strict) |
| 8 | **Truist Financial Corp.** (`TRUIST`, `15`) | `08_truist_500_selection_cap_propensity.csv` | Selection Cap (`max_mail_qty=250`) + AI Propensity Ranking | `250` (+ Seed QA) |
| 9 | **TD Bank N.A.** (`TDBANK`, `16`) | `09_tdbank_500_custom_python_age_tier.csv` | 100% Node-by-Node Visual Order + Custom Python Age Filter | `400` (+ Seed QA) |
| 10 | **Ally Financial Inc.** (`ALLY`, `17`) | `10_ally_500_full_enterprise_waterfall.csv` | Full 18-Widget Waterfall + 10% Control Holdout + DBM + PDF | `360` + Seed QA |

---

## Detailed Bank-by-Bank Parameters & Step-by-Step Guide

### 1. JPMorgan Chase & Co. (`JPMORGAN`) — Clean Happy-Path + CASS Diff
- **CSV:** `01_jpmorgan_500_clean_cass.csv` (`500` rows)
- **Step 1 — Create Campaign (`/campaigns` → `+ New Campaign`):**
  - **Partner:** `JPMorgan Chase & Co. (JPMORGAN)`
  - **Campaign Code:** `JPM_DEMO_CASS_500` | **Name:** `JPMorgan Clean CASS Demo`
  - **Product Code:** `TERM_LIFE` | **Offer Code:** `OFR_JPM_500` | **Spoken Key:** `SPK_JPM_500`
  - **Start / End Date:** `2026-12-16` to `2027-06-30`
  - **Target Mail Volume:** `500` | **Budget ($):** `500.00` | **Cost/Piece ($):** `0.65` | **Control Holdout %:** `0`
  - **Allowed States:** `AK, AL, AR, AZ, CT, GA, IL, TX`
- **Step 2 — Configure & Publish Pipeline (`/pipeline-designer`):**
  - Select `JPMorgan Chase & Co.` → keep all **18 Core Builtin Widgets** enabled in default order (`1` → `18`).
  - `15. Selection & AI Propensity`: `max_mail_qty = 1000`.
  - Click **Validate** → **Publish Pipeline**.
- **Step 3 — Stage & Run Job (`/intake` → `/upload`):**
  - Upload `01_jpmorgan_500_clean_cass.csv` under `JPMORGAN` / `JPM_DEMO_CASS_500` → click **Run Pre-Check & Stage** → **Send to New Job**.
  - On `/upload`: **Suppress Existing Customers:** `Checked`, **Suppress Prior Responders:** `Checked`, **Pipeline:** published JPM pipeline → **Run Pipeline**.
- **Step 4 — Verify (`/runs/:id`):**
  - Open **Hygiene Diff Banner**: show lowercase streets (`1001 oak street` → `1001 OAK ST`, `1002 maple avenue` → `1002 MAPLE AVE`) + standardized USPS ZIP+4, Spoken Key (`MF-...`), Offer Code, and **~500 mailable** (+ Seed QA).

---

### 2. Bank of America (`BOFA`) — AI Auto-Map Columns + Mixed 80% Waterfall
- **CSV:** `02_bofa_500_ai_automap_mixed.csv` (`500` rows: `400` clean, `30` validation errors, `30` excluded states, `40` dupes)
- **Step 1 — Create Campaign (`/campaigns`):**
  - **Partner:** `Bank of America (BOFA)` | **Campaign Code:** `BOFA_DEMO_AUTOMAP_500` | **Name:** `BofA AI Auto-Map & 80% Waterfall`
  - **Product Code:** `WHOLE_LIFE` | **Offer Code:** `OFR_BOFA_500` | **Spoken Key:** `SPK_BOFA_500`
  - **Target Mail Volume:** `500` | **Budget ($):** `500.00` | **Cost/Piece ($):** `0.65` | **Control Holdout %:** `0`
  - **Allowed States:** `AK, AL, AR, AZ, CT, GA, IL, TX`
- **Step 2 — Pipeline (`/pipeline-designer`):**
  - Select `Bank of America` → enable standard 18 widgets; set `validation_stop_threshold = 15%`, `dedupe_stop_threshold = 15%`, `suppression_stop_threshold = 15%`, `max_mail_qty = 1000` → **Publish**.
- **Step 3 — Intake & AI Auto-Map (`/intake`):**
  - Upload `02_bofa_500_ai_automap_mixed.csv` under `BOFA` / `BOFA_DEMO_AUTOMAP_500`.
  - Click **AI Auto-Map & Save Layout** (maps `FNAME`, `LNAME`, `ADDR1`, `CITY`, `ST`, `ZIP`, `DOB`) → **Send to New Job** → **Run Pipeline**.
- **Step 4 — Verify (`/runs/:id`):**
  - `500` in → `30` validation drops → `30` regulatory state drops → `40` dedupe drops → **`400` clean mailable** (`80%` pass rate).

---

### 3. Wells Fargo & Company (`WELLSFARGO`) — Tolerance Breach (`NEEDS_REVIEW`) + Maker-Checker
- **CSV:** `03_wellsfargo_500_validation_stop_threshold.csv` (`500` rows: `350` clean, `150` validation errors = `30%`)
- **Step 1 — Create Campaign (`/campaigns`):**
  - **Partner:** `Wells Fargo & Company (WELLSFARGO)` | **Campaign Code:** `WF_DEMO_TOLERANCE_500` | **Name:** `Wells Fargo Tolerance Breach Demo`
  - **Product Code:** `HOME_INSURANCE` | **Offer Code:** `OFR_WF_500` | **Spoken Key:** `SPK_WF_500`
  - **Target Mail Volume:** `500` | **Budget ($):** `500.00` | **Cost/Piece ($):** `0.65` | **Control Holdout %:** `0`
  - **Allowed States:** `AK, AL, AR, AZ, CT, GA, IL, TX`
- **Step 2 — Pipeline (`/pipeline-designer`):**
  - Select `Wells Fargo & Company` → set `3. Client Rules` **`validation_stop_threshold = 15%`** (strict) → **Publish**.
- **Step 3 — Run Job (`/intake` → `/upload`):**
  - Upload `03_wellsfargo_500_validation_stop_threshold.csv` → **Run Pipeline**.
- **Step 4 — Verify Maker-Checker (`/runs/:id` → `/approvals`):**
  - Job pauses automatically at Stage 2 with status **`NEEDS_REVIEW`** (`30.0% >= 15.0%`).
  - As `ops@lbg.com`, click **Override Threshold & Continue** on `/runs/:id`.
  - Log in as `admin@lbg.com` → open `/approvals` → **Approve** (second-person Maker-Checker) → Job resumes and finishes with **`350` clean mailable**.

---

### 4. Citibank N.A. (`CITIBANK`) — Regulatory State Exclusion (`NY`, `FL`, `MA`)
- **CSV:** `04_citibank_500_regulatory_state_exclusion.csv` (`500` rows: `350` clean, `150` in `NY`/`FL`/`MA`)
- **Step 1 — Create Campaign (`/campaigns`):**
  - **Partner:** `Citibank N.A. (CITIBANK)` | **Campaign Code:** `CITI_DEMO_STATES_500` | **Name:** `Citibank State Exclusion Demo`
  - **Product Code:** `TERM_LIFE` | **Offer Code:** `OFR_CITI_500` | **Spoken Key:** `SPK_CITI_500`
  - **Target Mail Volume:** `500` | **Budget ($):** `500.00` | **Cost/Piece ($):** `0.65` | **Control Holdout %:** `0`
  - **Allowed States:** `AK, AL, AR, AZ, CT, GA, IL, TX` (leave `NY`, `FL`, `MA` unchecked)
- **Step 2 — Pipeline (`/pipeline-designer`):**
  - Ensure `11. State Filter` is enabled and `suppression_stop_threshold = 40%` (so `30%` state drops don't pause) → **Publish**.
- **Step 3 — Run Job (`/intake` → `/upload`):**
  - Upload `04_citibank_500_regulatory_state_exclusion.csv` → **Run Pipeline**.
- **Step 4 — Verify (`/runs/:id`):**
  - `11. State Filter` shows **In: `500` | Pass: `350` | Drop: `150`** (`SUPP_REGULATORY_STATE_EXCLUSION: 150`).

---

### 5. U.S. Bank (`USBANK`) — Individual & Household (`1-Mail-Per-Roof`) Deduplication
- **CSV:** `05_usbank_500_household_dedupe.csv` (`500` rows: `300` unique roofs, `100` exact dupes, `100` spouse/household pairs)
- **Step 1 — Create Campaign (`/campaigns`):**
  - **Partner:** `U.S. Bank National Association (USBANK)` | **Campaign Code:** `USB_DEMO_DEDUPE_500` | **Name:** `US Bank Household Dedupe Demo`
  - **Product Code:** `WHOLE_LIFE` | **Offer Code:** `OFR_USB_500` | **Spoken Key:** `SPK_USB_500`
  - **Target Mail Volume:** `500` | **Budget ($):** `500.00` | **Cost/Piece ($):** `0.65` | **Control Holdout %:** `0`
  - **Allowed States:** `AK, AL, AR, AZ, CT, GA, IL, TX`
- **Step 2 — Pipeline (`/pipeline-designer`):**
  - On `12. Deduplication`: set **Mode = `STRICT` (`1-Mail-Per-Roof`)**, `dedupe_stop_threshold = 50%` → **Publish**.
- **Step 3 — Run Job (`/intake` → `/upload`):**
  - Upload `05_usbank_500_household_dedupe.csv` → **Run Pipeline**.
- **Step 4 — Verify (`/runs/:id`):**
  - `12. Deduplication` shows **In: `500` | Pass: `300` | Drop: `200`** (`DEDUPE_DUPLICATE: 100`, `DEDUPE_HOUSEHOLD_MERGED: 100`).

---

### 6. Capital One Financial (`CAPITALONE`) — Beta AI Fuzzy Address Repair
- **CSV:** `06_capitalone_500_beta_ai_fuzzy_cass.csv` (`500` rows: `450` clean + `50` misspelled streets like `Pine Roda`, `Main Stret`, `Oak Avenu`)
- **Step 1 — Create Campaign (`/campaigns`):**
  - **Partner:** `Capital One Financial (CAPITALONE)` | **Campaign Code:** `CAP1_DEMO_FUZZY_500` | **Name:** `Capital One Beta AI Fuzzy CASS`
  - **Product Code:** `AUTO_INSURANCE` | **Offer Code:** `OFR_CAP1_500` | **Spoken Key:** `SPK_CAP1_500`
  - **Target Mail Volume:** `500` | **Budget ($):** `500.00` | **Cost/Piece ($):** `0.65` | **Control Holdout %:** `0`
  - **Allowed States:** `AK, AL, AR, AZ, CT, GA, IL, TX`
- **Step 2 — Pipeline (`/pipeline-designer`):**
  - Enable **`20. [BETA] AI Fuzzy Address Repair`** right after `4. Address Hygiene (CASS)` → **Publish**.
- **Step 3 — Run Job (`/intake` → `/upload`):**
  - Upload `06_capitalone_500_beta_ai_fuzzy_cass.csv` → **Run Pipeline**.
- **Step 4 — Verify (`/runs/:id`):**
  - Show `20. [BETA] AI Fuzzy Address Repair` in the **Pipeline Execution Map** + standardized/repaired addresses in **Customer Records → Standardized / Moved**.

---

### 7. PNC Financial Services (`PNC`) — Beta AI File Anomaly Guardrail
- **CSV:** `07_pnc_500_beta_ai_anomaly_guardrail.csv` (`500` rows: `420` clean + `80` bot/anomaly rows with `UNKNOWN`, `00000` ZIP, `1905` DOB)
- **Step 1 — Create Campaign (`/campaigns`):**
  - **Partner:** `PNC Financial Services (PNC)` | **Campaign Code:** `PNC_DEMO_ANOMALY_500` | **Name:** `PNC Beta AI Anomaly Guardrail`
  - **Product Code:** `HOME_INSURANCE` | **Offer Code:** `OFR_PNC_500` | **Spoken Key:** `SPK_PNC_500`
  - **Target Mail Volume:** `500` | **Budget ($):** `500.00` | **Cost/Piece ($):** `0.65` | **Control Holdout %:** `0`
  - **Allowed States:** `AK, AL, AR, AZ, CT, GA, IL, TX`
- **Step 2 — Pipeline (`/pipeline-designer`):**
  - Enable **`19. [BETA] AI File Anomaly Guardrail`** right after `2. File Standardisation` → **Publish**.
- **Step 3 — Run Job (`/intake` → `/upload`):**
  - Upload `07_pnc_500_beta_ai_anomaly_guardrail.csv` → **Run Pipeline**.
- **Step 4 — Verify (`/runs/:id`):**
  - Inspect `19. [BETA] AI File Anomaly Guardrail` card for `AI_ANOMALY_RISK_HIGH` IsolationForest detections on the `80` synthetic rows.

---

### 8. Truist Financial Corp. (`TRUIST`) — Selection Cap (`250`) + AI Propensity
- **CSV:** `08_truist_500_selection_cap_propensity.csv` (`500` clean rows across prime `35–54` vs `24` vs `78` age brackets)
- **Step 1 — Create Campaign (`/campaigns`):**
  - **Partner:** `Truist Financial Corp. (TRUIST)` | **Campaign Code:** `TRUIST_DEMO_CAP_250` | **Name:** `Truist Selection Cap 250 Demo`
  - **Product Code:** `TERM_LIFE` | **Offer Code:** `OFR_TRUIST_250` | **Spoken Key:** `SPK_TRUIST_250`
  - **Target Mail Volume:** `250` | **Budget ($):** `200.00` | **Cost/Piece ($):** `0.65` | **Control Holdout %:** `0`
  - **Allowed States:** `AK, AL, AR, AZ, CT, GA, IL, TX`
- **Step 2 — Pipeline (`/pipeline-designer`):**
  - On `15. Selection & AI Propensity`: set **Selection Method = `TOP_PROPENSITY`**, **`max_mail_qty = 250`** → **Publish**.
- **Step 3 — Run Job (`/intake` → `/upload`):**
  - Upload `08_truist_500_selection_cap_propensity.csv` → **Run Pipeline**.
- **Step 4 — Verify (`/runs/:id`):**
  - `15. Selection & AI Propensity` shows **In: `500` | Pass: `250` | Drop: `250`** (`SEL_OVER_CAP: 250`), selecting the top-scoring prime-age rows! Also check **AI Conversion Forecast** tab.

---

### 9. TD Bank N.A. (`TDBANK`) — 100% Visual Reordering + Custom Python Filter
- **CSV:** `09_tdbank_500_custom_python_age_tier.csv` (`500` rows: `400` ages `31–56` + `100` ages `23` and `74`)
- **Step 1 — Create Campaign (`/campaigns`):**
  - **Partner:** `TD Bank N.A. (TDBANK)` | **Campaign Code:** `TDB_DEMO_PYTHON_500` | **Name:** `TD Bank Custom Python Visual Order`
  - **Product Code:** `WHOLE_LIFE` | **Offer Code:** `OFR_TDB_500` | **Spoken Key:** `SPK_TDB_500`
  - **Target Mail Volume:** `500` | **Budget ($):** `500.00` | **Cost/Piece ($):** `0.65` | **Control Holdout %:** `0`
  - **Allowed States:** `AK, AL, AR, AZ, CT, GA, IL, TX`
- **Step 2 — Pipeline (`/pipeline-designer`):**
  - Drag `5. Post-Hygiene Audit (NCOA)` **above** `4. Address Hygiene (CASS)` AND place **`Custom Python Age & Tier Filter`** (or create a custom Python widget on `/widgets` filtering `age 30–60`) at Order `3` → **Publish**.
- **Step 3 — Run Job (`/intake` → `/upload`):**
  - Upload `09_tdbank_500_custom_python_age_tier.csv` → **Run Pipeline**.
- **Step 4 — Verify (`/runs/:id`):**
  - Show in **Pipeline Execution Map** that widgets executed in exact **100% top-to-bottom visual order** (`NCOA` before `CASS`, Custom Python dropping the `100` out-of-tier rows, leaving **`400` mailable**).

---

### 10. Ally Financial Inc. (`ALLY`) — Full Enterprise Waterfall + Control Holdout + DBM
- **CSV:** `10_ally_500_full_enterprise_waterfall.csv` (`500` rows: `400` clean + `30` val + `30` excluded states + `40` dupes)
- **Step 1 — Create Campaign (`/campaigns`):**
  - **Partner:** `Ally Financial Inc. (ALLY)` | **Campaign Code:** `ALLY_DEMO_FULL_500` | **Name:** `Ally Full Enterprise Waterfall & Holdout`
  - **Product Code:** `WHOLE_LIFE` | **Offer Code:** `OFR_ALLY_500` | **Spoken Key:** `SPK_ALLY_500`
  - **Target Mail Volume:** `500` | **Budget ($):** `500.00` | **Cost/Piece ($):** `0.65` | **Control Holdout %:** `10.0` (holds back 10% for A/B lift measurement)
  - **Allowed States:** `AK, AL, AR, AZ, CT, GA, IL, TX`
- **Step 2 — Pipeline (`/pipeline-designer`):**
  - Use `ALLY Production Cross-Sell & Seed QA (v3)` (all 18 widgets + Seed/Decoy QA enabled, `max_mail_qty = 1000`, stop thresholds `>= 15%`) → **Publish**.
- **Step 3 — Run Job (`/intake` → `/upload`):**
  - Upload `10_ally_500_full_enterprise_waterfall.csv` → **Run Pipeline**.
- **Step 4 — Verify (`/runs/:id`, `/dbm-reports`, `/campaigns`):**
  - `500` in → `30` validation → `30` state exclusion → `40` dedupe → `400` clean → `10%` control holdout (`~40` held out) → **`~360` + Seed/Decoy QA** in `final_mail_file.csv`.
  - Open **`/dbm-reports`** to show the automated DBM email report & AI Conversion summary, and download **Compliance Certificate PDF** + **Seed & Decoy QA PDF**.
