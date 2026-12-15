# MarketFlow — Dual-RDS Database Schema

MarketFlow separates **LBG Company / Prospect Processing Data** (`DATABASE_URL` → `/marketflow`) from **Acxiom Third-Party Compliance & Postal Reference Data** (`ACXIOM_DATABASE_URL` → `/acxiom_vendor`) across two logically isolated PostgreSQL 16 databases (hosted on `marketflow-dev-pg` in AWS dev, or separate RDS instances in production) to enforce strict data-governance boundaries.

---

## 1. Entity-Relationship Overview

```mermaid
erDiagram
    PARTNERS ||--o{ PARTNER_LAYOUTS : "has layouts"
    PARTNERS ||--o{ RULE_SETS : "owns overrides"
    PARTNERS ||--o{ CAMPAIGNS : "runs campaigns"
    PARTNERS ||--o{ RUNS : "submits jobs"
    PARTNERS ||--o{ INGESTED_FILES : "lands files"

    CAMPAIGNS ||--o{ RUNS : "groups waves"
    CAMPAIGNS ||--o{ CAMPAIGN_MAILED_POOL : "pools mailed keys"

    RULE_SETS ||--o{ TOLERANCE_RULES : "defines thresholds"
    RULE_SETS ||--o{ RUNS : "applied to"

    RUNS ||--o{ RUN_STEP_METRICS : "7-stage metrics"
    RUNS ||--o{ RECORD_LINEAGE : "per-row audit"
    RUNS ||--o{ APPROVAL_REQUESTS : "maker-checker"
    RUNS ||--o{ DBM_JOB_REPORTS : "propensity report"
    RUNS ||--o{ CAMPAIGN_MAILED_POOL : "contributes winners"

    SUPPRESSION_LISTS ||--o{ SUPPRESSION_ENTRIES : "contains match keys"
    USERS ||--o{ AUDIT_LOGS : "performs actions"

    REFERENCE_DATASETS ||--o{ ADDRESS_REFERENCE : "CASS / DPV"
    REFERENCE_DATASETS ||--o{ MOVERS_REFERENCE : "NCOALink"
```

---

## 2. Company / LBG RDS (`DATABASE_URL`)

| Table | Purpose | Key Columns |
|---|---|---|
| `users` | RBAC accounts (`ADMIN`, `DATA_OPS`, `ANALYST`, `READ_ONLY`), approval & suspension state | `id`, `email`, `role`, `partner_ids` (JSON), `is_active`, `is_approved` |
| `partners` | Onboarded partner banks (`JPMORGAN`, `BOFA`, `WELLSFARGO`, `CITIBANK`, `USBANK`, etc.) | `id`, `code`, `name`, `contact_email`, `s3_landing_prefix`, `delivery_schedule_cron`, `is_active` |
| `partner_layouts` | Versioned CSV/Excel source-to-canonical column mappings | `id`, `partner_id`, `version`, `column_map` (JSON), `mandatory_source_columns`, `is_active` |
| `campaigns` | Managed campaign caps, date windows, and state allow-lists | `id`, `campaign_code`, `partner_id`, `product_code`, `target_mail_volume`, `allowed_states` (JSON), `status` |
| `campaign_mailed_pool` | Cross-wave deduplication pool of `MAILABLE` records per campaign | `id`, `campaign_id`, `run_id`, `match_key`, `mailed_at` |
| `runs` | 1 CSV/Excel upload = 1 Job execution with S3 output pointers | `id`, `partner_id`, `campaign_id`, `campaign_code`, `product_code`, `rule_set_id`, `layout_id`, `status`, `raw_file_sha256`, `total_in`, `total_mailable`, `total_rejected`, `mail_output_key`, `rejects_output_key` |
| `run_step_metrics` | Stage-by-stage counts, tolerance status (`PASS`/`WARNING`/`STOP`), and reason breakdowns | `id`, `run_id`, `step_name`, `step_order`, `in_count`, `passed_count`, `changed_count`, `rejected_count`, `tolerance_status`, `reason_counts` (JSON) |
| `record_lineage` | Per-row outcome, encrypted PII (`*_enc`), propensity score, decile, and reason codes | `id`, `run_id`, `source_row_id`, `external_customer_id`, `first_name_enc`, `last_name_enc`, `address_enc`, `zip5`, `zip4`, `dpv_status`, `ncoa_updated`, `final_status`, `propensity_score`, `decile`, `reason_codes` |
| `rule_sets` | Effective-dated, versioned pipeline rules (`validation`, `postal`, `deduplication`, `selection`) | `id`, `version`, `name`, `partner_id`, `effective_from`, `status`, `config` (JSON) |
| `tolerance_rules` | Step-level `warn_pct` and `stop_pct` thresholds | `id`, `rule_set_id`, `step_name`, `metric_name`, `warn_pct`, `stop_pct` |
| `suppression_lists` | Versioned suppression headers (Global, Product-Scoped, or Job-Only) | `id`, `list_type` (`DO_NOT_MAIL`, `DECEASED`, `EXISTING_CUSTOMER`, `PRIOR_RESPONDER`), `version`, `product_code`, `source_system`, `job_only`, `status` |
| `suppression_entries` | Indexed match keys (`FIRST\|LAST\|ADDRESS\|ZIP5`) | `id`, `list_id`, `match_key`, `std_first_name`, `std_last_name`, `std_address_line_1`, `zip5`, `reason_detail` |
| `state_product_exclusions` | Regulatory state blocks per insurance/financial product | `id`, `product_code`, `excluded_state`, `reason`, `valid_until`, `is_active` |
| `crm_customer_feed` | LBG CRM current policyholders & 90-day prior responders | `id`, `list_type`, `product_code`, `std_first_name`, `std_last_name`, `std_address_line_1`, `zip5`, `reason_detail` |
| `approval_requests` | Maker-checker queue (`RULE_SET_PUBLISH`, `TOLERANCE_OVERRIDE`, `RUN_REJECT_PURGE`) | `id`, `approval_type`, `entity_type`, `entity_id`, `status`, `requested_by_user_id`, `reviewed_by_user_id`, `reason` |
| `dbm_job_reports` | Direct-Mail Marketing summary + AI Propensity & US-State ML forecast payloads | `id`, `run_id`, `partner_id`, `summary_json`, `ai_forecast_json`, `status` |
| `ingested_files` | SHA-256 duplicate guard for S3 / SFTP auto-intake | `id`, `partner_id`, `file_name`, `sha256_checksum`, `source_type`, `source_path`, `run_id` |
| `audit_logs` | Immutable security & operational event log | `id`, `actor_user_id`, `actor_role`, `action`, `entity_type`, `entity_id`, `partner_id`, `old_value`, `new_value`, `created_at` |
| `widget_definitions` | Canonical, Beta AI, and custom `PYTHON`/`SQL` widget registry | `id`, `key`, `name`, `stage_number`, `execution_mode`, `settings_schema_json`, `default_settings_json`, `status` |
| `partner_pipelines` | Versioned partner flowchart pipelines (`nodes_json`) | `id`, `partner_id`, `name`, `version`, `status`, `nodes_json`, `is_active` |
| `partner_csi_flags` | Per-partner runtime CSI flags (`STATE_FILTER_STATES`, `NCOA_WINDOW_MONTHS`, etc.) | `id`, `partner_id`, `flag_key`, `flag_value`, `description` |
| `intake_checks` | 5-gate File Intake pre-checks & staged S3/local file metadata | `id`, `partner_id`, `campaign_code`, `product_code`, `file_name`, `staged_key`, `status`, `column_map_json` |
| `archived_version_records` | Audit snapshots of archived/deleted Pipelines, RuleSets, and Suppression Lists | `id`, `entity_type`, `entity_id`, `name`, `version`, `snapshot_json`, `archived_by`, `archived_at` |
| `seed_decoy_addresses` | Controlled Seed/Decoy QA addresses for Stage 6 fulfilment verification | `id`, `partner_id`, `seed_key`, `first_name`, `last_name`, `address_line_1`, `city`, `state`, `zip5` |
| `media_offer_links` | Campaign-to-offer/media code mapping for Stage 3 Media Link | `id`, `campaign_code`, `media_code`, `offer_code`, `description` |

---

## 3. Acxiom Vendor RDS (`ACXIOM_DATABASE_URL`)

| Table | Purpose | Key Columns |
|---|---|---|
| `acxiom_suppression_feed` | Vendor compliance feeds (`DO_NOT_MAIL`, `DECEASED`) | `id`, `list_type`, `std_first_name`, `std_last_name`, `std_address_line_1`, `zip5`, `reason_detail` |
| `reference_datasets` | Versioned CASS & NCOALink reference dataset headers | `id`, `dataset_type` (`ADDRESS_CASS`, `MOVERS_NCOA`), `version`, `name`, `record_count`, `status` |
| `address_reference` | USPS CASS / DPV address validation & ZIP+4 lookup | `id`, `dataset_id`, `std_address_line_1`, `std_city`, `std_state`, `zip5`, `zip4`, `is_multi_unit`, `valid_units` |
| `movers_reference` | USPS NCOALink change-of-address feed | `id`, `dataset_id`, `std_first_name`, `std_last_name`, `old_std_address`, `old_zip5`, `new_address_line_1`, `new_city`, `new_state`, `new_zip5`, `new_zip4`, `move_date` |

---

## 4. Configurable RuleSet JSON Schema (`rule_sets.config`)

```json
{
  "validation": {
    "required_fields": ["first_name", "last_name", "address_line_1", "city", "state", "zip"],
    "min_age": 18,
    "max_age": 85,
    "junk_tokens": ["TEST", "N/A", "UNKNOWN", "DUMMY", "NONE", "XXX"]
  },
  "postal": {
    "ncoa_move_window_months": 48,
    "reject_missing_unit": false
  },
  "deduplication": {
    "level": "household",
    "match_key_preset": "strict",
    "match_key": ["std_last_name", "std_first_name", "std_address_line_1", "zip9"],
    "survivorship": "most_recent_then_most_complete"
  },
  "suppression": {
    "state_product_exclusions": {}
  },
    "selection": {
      "max_mail_quantity": null,
      "control_holdout_pct": 0.0,
      "scoring_weights": { "dpv_confirmed": 40, "age_prime": 30, "ncoa_stable": 20, "base": 10 }
    }
  }
```

---

## 5. Assumption Data Tables: CASS, NCOALink & Acxiom Vendor Separation

### A. Simulated USPS CASS / DPV Assumption Table (`address_reference` in Acxiom RDS)
MarketFlow's postal hygiene step (`step_standardise_and_cass`) validates standardized US addresses against `address_reference` (seeded with **191 US CASS addresses across all 50 states + DC** in `backend/scripts/reset_and_populate_rds.py`).

- **Key Assumptions:**
  - Street suffixes (`STREET` -> `ST`, `AVENUE` -> `AVE`, `ROAD` -> `RD`, etc.) and US state names (`TEXAS` -> `TX`) are normalized before lookup.
  - Missing `zip5`, `city`, or `state` on input rows can be enriched from `address_reference` when the remaining address components match unambiguously.
  - `dpv_status` outcomes: `confirmed` (matched + unit valid), `missing_unit` (`is_multi_unit=true` without `APT`/`STE` or `valid_units` mismatch), or `not_deliverable` (no match -> rejected as `CASS_NOT_DELIVERABLE`).

| `id` | `dataset_id` | `std_address_line_1` | `std_city` | `std_state` | `zip5` | `zip4` | `is_multi_unit` | `valid_units` (JSON) |
|---:|---:|---|---|---|---|---|:---:|---|
| 1 | 1 | `123 MAIN ST` | `AUSTIN` | `TX` | `78701` | `1001` | `false` | `[]` |
| 2 | 1 | `456 OAK AVE` | `DALLAS` | `TX` | `75201` | `2002` | `false` | `[]` |
| 3 | 1 | `100 CONGRESS AVE` | `AUSTIN` | `TX` | `78701` | `4012` | `true` | `["APT 101", "APT 102", "STE 200"]` |

### B. Simulated USPS NCOALink Assumption Table (`movers_reference` in Acxiom RDS)
MarketFlow's mover update step (`step_ncoa`) matches `(std_first_name, std_last_name, old_std_address, old_zip5)` against `movers_reference` (**35 seeded movers**).

- **Key Assumptions:**
  - Lookback window defaults to **`48` months** (`ncoa_move_window_months`, configurable to `18`/`24`/`36`/`48` months per RuleSet).
  - Matching records are updated in-place to `new_address_line_1`, `new_city`, `new_state`, `new_zip5`, `new_zip4`, flagged `ncoa_updated = true`, and the prior address is preserved in `old_address_line_1` for audit lineage before `step_deduplicate` runs.

| `id` | `dataset_id` | `std_first_name` | `std_last_name` | `old_std_address` | `old_zip5` | `new_address_line_1` | `new_city` | `new_state` | `new_zip5` | `new_zip4` | `move_date` |
|---:|---:|---|---|---|---|---|---|---|---|---|---|
| 1 | 2 | `MARIA` | `GARCIA` | `789 PINE RD` | `77002` | `999 CEDAR LN` | `AUSTIN` | `TX` | `78702` | `9999` | `2026-06-01` |
| 2 | 2 | `JAMES` | `WILSON` | `220 MARKET ST` | `94105` | `415 MISSION ST` | `SAN FRANCISCO` | `CA` | `94105` | `1204` | `2026-03-15` |

### C. Acxiom Vendor RDS (`acxiom_suppression_feed`) vs. LBG Company CRM RDS (`crm_customer_feed`)
To maintain strict third-party compliance boundaries, MarketFlow separates vendor-owned compliance feeds from LBG's internal customer/responder feeds:

**1. Acxiom Vendor RDS (`ACXIOM_DATABASE_URL` -> `acxiom_suppression_feed`, 600 seeded rows):**
- Holds **global** compliance suppressions (`DO_NOT_MAIL`, `DECEASED`) — never scoped to a single product.

| `id` | `list_type` | `std_first_name` | `std_last_name` | `std_address_line_1` | `zip5` | `reason_detail` |
|---:|---|---|---|---|---|---|
| 1 | `DO_NOT_MAIL` | `ROBERT` | `MILLER` | `742 EVERGREEN TER` | `62704` | `Acxiom DMA Mail Preference Service Opt-Out` |
| 2 | `DECEASED` | `EVELYN` | `CARTER` | `8800 SUNSET BLVD` | `90069` | `SSA Death Master File Match` |

**2. LBG Company / CRM RDS (`DATABASE_URL` -> `crm_customer_feed`, 600 seeded rows):**
- Holds **product-scoped** internal bank/insurance relationships (`EXISTING_CUSTOMER`, `PRIOR_RESPONDER`), allowing cross-sell to other products (e.g., suppress `AUTO` holders for `AUTO` campaigns while keeping them eligible for `HOME` or `LIFE`).

| `id` | `list_type` | `product_code` | `std_first_name` | `std_last_name` | `std_address_line_1` | `zip5` | `reason_detail` |
|---:|---|---|---|---|---|---|---|
| 1 | `EXISTING_CUSTOMER` | `AUTO` | `ALICE` | `JOHNSON` | `123 MAIN ST` | `78701` | `Active LBG Auto Policyholder` |
| 2 | `PRIOR_RESPONDER` | `HOME` | `DAVID` | `BROWN` | `321 ELM ST` | `80202` | `Responded to HOME mailer within 90 days` |

> **Full 100+ Row US-Standard Reference Datasets:** See [US_REFERENCE_DATASETS.md](./US_REFERENCE_DATASETS.md) for the complete 150-row USPS Publication 28 CASS table (`address_reference`), 120-row NCOALink movers table (`movers_reference`), and 120-row Acxiom global compliance feed (`acxiom_suppression_feed`), generated by `backend/scripts/seed_cass_ncoa_acxiom_100plus.py`.

