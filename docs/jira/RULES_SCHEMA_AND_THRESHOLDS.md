# MarketFlow — Standard Schema, Business Rules & Tolerance Thresholds

All rules and thresholds below live in **database configuration (`rule_sets` & `tolerance_rules`)**, versioned with `effective_from` / `effective_to` dates and subject to **maker-checker** approval—never hard-coded in Python.

---

## 1. Canonical Standard Row Schema (Post-Intake Mapping)

Every partner's CSV or Excel layout maps into this canonical Polars schema:

| Standard Field | Type | Required? | Notes / Format |
|---|---|---|---|
| `source_row_id` | `Int64` | Auto | 1-based row number from raw file |
| `external_customer_id` | `Utf8` | Optional | Partner's customer/prospect ID |
| `first_name` | `Utf8` | **Mandatory** | Non-empty, non-junk |
| `middle_name` | `Utf8` | Optional | Normalised if present |
| `last_name` | `Utf8` | **Mandatory** | Non-empty, non-junk |
| `name_prefix` | `Utf8` | Optional | e.g., `MR`, `MRS`, `DR` |
| `name_suffix` | `Utf8` | Optional | e.g., `JR`, `SR`, `III` |
| `address_line_1` | `Utf8` | **Mandatory** | Street number + street name (+ unit if combined) |
| `address_line_2` | `Utf8` | Optional | Apt / Suite / Unit |
| `city` | `Utf8` | **Mandatory** | City name |
| `state` | `Utf8` | **Mandatory** | 2-letter US state/DC code |
| `zip` | `Utf8` | **Mandatory** | String (preserves leading zeros): 5-digit `12345` or 9-digit `12345-6789` |
| `dob` | `Date` | Optional* | ISO `YYYY-MM-DD` (parsed from partner format); must be past date |
| `age` | `Int16` | Optional* | Computed from `dob` if missing; checked against `[min_age, max_age]` |
| `email` | `Utf8` | Optional | Kept for suppression/audit if provided |
| `phone` | `Utf8` | Optional | Kept for suppression/audit if provided |
| `partner_record_date` | `Date` | Optional | Used for deduplication survivorship (`most_recent`) |

*\*If `dob` is present, `age` is derived; if both are present, `dob` is validated as a real past date and `age` must fall within the configured range.*

---

## 2. Pipeline Rules & Reason Codes (Step by Step)

### Step 1: Intake & Layout Mapping
- **File checks:** Reject entire file if `0 bytes`, unreadable/corrupt, or missing any mandatory mapped column (`INTAKE_EMPTY_FILE`, `INTAKE_CORRUPT_FILE`, `INTAKE_MISSING_COLUMN`).
- **Duplicate file guard (automated S3/SFTP):** Reject/skip if SHA-256 checksum matches an already-ingested file (`INTAKE_DUPLICATE_FILE`).

### Step 2: Record Validation
- **Required fields:** `first_name`, `last_name`, `address_line_1`, `city`, `state`, `zip` must be non-null and non-blank (`VAL_MISSING_REQUIRED`).
- **Junk tokens (configurable):** Reject if name/address equals tokens like `TEST`, `N/A`, `UNKNOWN`, `DUMMY`, `NONE`, `XXX` (`VAL_JUNK_VALUE`).
- **ZIP format:** Must match `^\d{5}(-\d{4})?$` (`VAL_INVALID_ZIP`).
- **State format:** Must be in valid 50 US states + `DC` (`VAL_INVALID_STATE`).
- **DOB & Age range (configurable):** `dob < today` (`VAL_FUTURE_DOB` / `VAL_INVALID_DOB`), and `min_age <= age <= max_age` (default: `18` to `85`, `VAL_AGE_OUT_OF_RANGE`).

### Step 3: Standardisation & Simulated Postal Processing (CASS + NCOA)
- **Normalisation:** Collapse extra whitespace, uppercase postal fields, standardise prefixes/suffixes, street suffixes (`STREET -> ST`, `AVENUE -> AVE`, `ROAD -> RD`, `BOULEVARD -> BLVD`), directionals (`NORTH -> N`, `SOUTH -> S`, etc.), and unit designators (`APARTMENT -> APT`, `# -> APT`, `SUITE -> STE`).
- **Simulated CASS & DPV:**
  - Match `(std_address_line_1, std_city, std_state, zip5)` against `address_reference`.
  - Assign `zip4` and `dpv_status`:
    - `confirmed`: Exact match (and valid unit if multi-unit building).
    - `missing_unit`: Multi-unit building matched, but unit missing/unmatched (`CASS_MISSING_UNIT`).
    - `not_deliverable`: Address not found in reference table (`CASS_NOT_DELIVERABLE`).
- **Simulated NCOA (Current Address Check):**
  - Match `(std_first_name, std_last_name, std_address_line_1, zip5)` against `movers_reference` within configurable Move Update window (default: `48` months).
  - If matched: replace address with `new_address_line_1`, `new_city`, `new_state`, `new_zip5`, `new_zip4`, set `ncoa_updated = true`, and store old address in `record_lineage` (`NCOA_MOVED`).

### Step 4: Deduplication (Merge/Purge)
- **Match Key (configurable):** Default individual key = `UPPER(std_last_name) + "|" + UPPER(std_first_name) + "|" + UPPER(std_address_line_1) + "|" + zip9` (or household key without `first_name`).
- **Scope:** Within current file **and** across active files in the same `campaign_id`.
- **Survivorship Rule (configurable):**
  1. Most recent `partner_record_date` (or `received_date`).
  2. Tie-breaker: highest count of non-null fields (most complete).
  3. Tie-breaker: lowest `source_row_id` (deterministic).
  - Losing records tagged `DEDUPE_DUPLICATE` with `survivor_record_id`.

### Step 5: Suppression & Regulatory Exclusions
- **Suppression Lists:** Match against active `do_not_mail`, `deceased`, `existing_customer`, `prior_responder` tables (`SUPP_DO_NOT_MAIL`, `SUPP_DECEASED`, `SUPP_EXISTING_CUSTOMER`, `SUPP_PRIOR_RESPONDER`).
- **State & Product Exclusions:** Configurable map `{ product_code -> [excluded_states] }` (e.g., `TERM_LIFE_A` excluded in `NY, CA`) (`SUPP_REGULATORY_STATE_EXCLUSION`).

### Step 7: Selection & Scoring (DBM)
- **Segmentation:** Configurable age bands (`18-34`, `35-54`, `55-64`, `65-85`), state tiers, and partner code.
- **Propensity Score:** Configurable rule-based weighted score (e.g., age band weight + DPV confirmed bonus + partner tier + NCOA stability) -> ranked into **deciles (1–10)**.
- **Key Code:** Assigned as `{CAMPAIGN_CODE}-{PARTNER_CODE}-{SEGMENT_CODE}`.
- **Quantity Cap & Control Group:** Top-scoring records up to `max_mail_quantity` (over-cap tagged `SEL_OVER_CAP`; optional random control holdout % tagged `SEL_CONTROL_GROUP`).

---

## 3. Default Error-Rate Tolerance Thresholds (Configurable per Step & Partner)

Each tolerance rule defines a `warn_pct` (logs warning, run continues) and a `stop_pct` (pauses run as `NEEDS_REVIEW`, alerts team, requires maker-checker approval to resume or comment to reject).

| Pipeline Step | Metric Evaluated | Default `warn_pct` | Default `stop_pct` | Action on `stop_pct` Breach |
|---|---|---|---|---|
| **Validation** | `rejected_pct` (missing/bad format/junk) | `3.0%` | `7.0%` | Pause run (`NEEDS_REVIEW`) |
| **Postal Sim (CASS)** | `not_deliverable_pct` (`CASS_NOT_DELIVERABLE`) | `5.0%` | `8.0%` | Pause run (`NEEDS_REVIEW`) |
| **Postal Sim (CASS)** | `missing_unit_pct` (`CASS_MISSING_UNIT`) | `4.0%` | `10.0%` | Pause run (`NEEDS_REVIEW`) |
| **Postal Sim (NCOA)** | `ncoa_moved_pct` (unusually stale list) | `12.0%` | `25.0%` | Pause run (`NEEDS_REVIEW`) |
| **Deduplication** | `duplicate_pct` (`DEDUPE_DUPLICATE`) | `5.0%` | `15.0%` | Pause run (`NEEDS_REVIEW`) |
| **Suppression** | `suppressed_pct` (lists + regulatory) | `20.0%` | `40.0%` | Pause run (`NEEDS_REVIEW`) |

> **Partner Overrides:** Any partner can have stricter or looser thresholds configured in `tolerance_rules` (e.g., Partner D using a stricter `5.0%` stop limit) without touching code.
