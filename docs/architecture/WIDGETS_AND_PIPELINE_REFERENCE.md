# MarketFlow — Widgets & 7-Stage Pipeline Reference

MarketFlow executes every direct-mail job through a **configurable, partner-specific 7-stage pipeline** composed of **20 canonical & Beta AI widgets** plus **user-authored custom `PYTHON` and `SQL` widgets**.

---

## 1. Execution Modes

| Mode | Where It Runs | Use Case |
|---|---|---|
| **`BUILTIN`** | Vectorized **Polars** / Rust Arrow engine (`run_service.py` + `engine.py`) | Core 18 production widgets + 2 Beta AI ML widgets (`ai_anomaly_guardrail`, `ai_fuzzy_address_repair`) |
| **`PYTHON`** | Sandboxed `transform(df, settings, csi_flags)` Polars script | Custom partner-specific transformations, scoring, or filtering at any Stage `1–7` |
| **`SQL`** | Read-only `SELECT` / `WITH` query against Company RDS (`:partner_id`, `:product_code`, `:campaign_code`) | Custom suppression (`CUSTOM_SQL_SUPPRESSION`) or record tagging (`sql_matched_<key>`) at any Stage `1–7` |

> **Stage-Aware Custom Execution:** Custom `PYTHON` and `SQL` widgets execute at their configured `stage_number` (`1–7`) in the exact visual order of the partner's Pipeline Designer flowchart, updating `run_step_metrics`, `total_mailable`, and `total_rejected` immediately.

---

## 2. Complete Catalog of 20 Canonical & Beta AI Widgets

### Stage 1 — Intake
| # | Key | Widget Name | Owner | Inputs → Outputs | Configurable Settings |
|---|---|---|---|---|---|
| **1** | `file_upload` | **1. File Upload** | Partner Bank / S3 Landing | Raw CSV/XLSX + intake rules → Verified file or `REJECTED_AT_INTAKE` | `file_name_pattern`, `delimiter` (`,`, `\|`, `\t`, `;`), `encoding` (`utf-8`, `latin-1`), `max_size_mb` (`250`), `expected_column_count` |
| **2** | `file_standardisation` | **2. File Standardisation** | DBM / Partner Template | Raw partner columns + Layout Map → Canonical Polars DataFrame | `ai_mapping_enabled` (`true`), `ai_confidence_threshold` (`0.85`), `date_format` (`%Y-%m-%d`) |
| **19** | `ai_anomaly_guardrail` | **19. [BETA] AI File Anomaly Guardrail** | MarketFlow AI Lab (Beta) | Mapped DataFrame + `file_anomaly_iforest.joblib` → `0–100` AI Risk Score + optional `NEEDS_REVIEW` pause | `risk_stop_threshold` (`75`), `pause_on_high_risk` (`true`) |

### Stage 2 — Rules & Hygiene
| # | Key | Widget Name | Owner | Inputs → Outputs | Configurable Settings |
|---|---|---|---|---|---|
| **3** | `client_rules` | **3. Client Rules** | DBM / Partner RuleSet | Canonical rows + RuleSet + CSI flags → Validated rows + `VAL_*` rejections | `min_age` (`18`), `max_age` (`85`), `reject_missing_required`, `reject_junk_values`, `junk_tokens`, `validate_zip_format`, `validate_us_state`, `reject_future_dob`, `validation_stop_pct` (`7.0`) |
| **20** | `ai_fuzzy_address_repair` | **20. [BETA] AI Fuzzy Address Repair** | MarketFlow AI Lab (Beta) | Active rows + `fuzzy_cass_tfidf.joblib` → Auto-repaired street/city/state prior to CASS | `min_similarity` (`0.80`), `repair_city_also` (`true`) |
| **4** | `address_hygiene` | **4. Address Hygiene (CASS)** | Acxiom / USPS CASS | Validated rows + `address_reference` → Standardized USPS Pub 28 address + `ZIP+4` + DPV flags | `require_dpv_confirmed` (`true`), `reject_missing_unit` (`false`), `cass_stop_pct` (`8.0`) |
| **5** | `post_hygiene_audit` | **5. Post-Hygiene Audit (NCOA)** | Acxiom / USPS NCOALink | CASS-cleaned rows + `movers_reference` → Updated mover addresses + `NCOA_MOVED` audit | `ncoa_window_months` (`12/18/24/36/48`), `apply_family_moves` (`true`) |

### Stage 3 — Linking & Universe
| # | Key | Widget Name | Owner | Inputs → Outputs | Configurable Settings |
|---|---|---|---|---|---|
| **6** | `media_link` | **6. Media Link** | DBM Campaign Team | Cleaned records + `media_offer_links` → Tagged `media_code` & `offer_code` | `campaign_code`, `offer_code` |
| **7** | `universe_assembly` | **7. Universe Assembly** | LBG Data Warehouse | Cleaned prospects + `crm_customer_feed` → Combined candidate universe (prospects + cross-sell CRM clients) | `include_non_product_clients` (`false`), `max_crm_append` (`100`) |

### Stage 4 — Match & Split
| # | Key | Widget Name | Owner | Inputs → Outputs | Configurable Settings |
|---|---|---|---|---|---|
| **8** | `member_match` | **8. Member Match** | LBG CRM / Warehouse | Candidate universe + `crm_customer_feed` → Tagged `is_existing_member` (`true`/`false`) | `match_mode` (`NAME_ADDR_ZIP5`, `NAME_ONLY_ZIP5`, `ADDR_ZIP5`) |
| **9** | `prospect_member_split` | **9. Prospect / Member Split** | MarketFlow Pipeline | Member-matched universe + `product_code` → `customer_stream` (`MEMBER`/`PROSPECT`) + split suppression | `split_strategy` (`SUPPRESS_MEMBERS_BY_PRODUCT`, `PROSPECTS_ONLY`, `KEEP_BOTH_STREAMS`) |

### Stage 5 — Suppression
| # | Key | Widget Name | Owner | Inputs → Outputs | Configurable Settings |
|---|---|---|---|---|---|
| **10** | `global_drops` | **10. Global Drops** | Acxiom Global Compliance RDS | Candidate records + `acxiom_suppression_feed` → Compliant records + `SUPP_DECEASED` / `SUPP_DO_NOT_MAIL` | `drop_deceased` (`true`), `drop_do_not_mail` (`true`) |
| **11** | `state_filter` | **11. State Filter** | Partner CSI Flags & Compliance | Records + `STATE_FILTER_STATES` + `state_product_exclusions` → State-eligible records | `mode` (`EXCLUDE`, `INCLUDE_ONLY`), `states` |
| **12** | `deduplication` | **12. Deduplication** | MarketFlow Pipeline | Cleaned records + Match Key + Winner rule → Deduplicated records (`DEDUPE_HOUSEHOLD_MERGED`) | `match_key_preset` (`strict`, `standard`, `relaxed`), `dedupe_level` (`household`, `individual`), `survivorship` (`most_recent_then_most_complete`, `most_complete`, `highest_propensity`), `dedupe_stop_pct` (`15.0`) |
| **13** | `client_suppression` | **13. Client Suppression (JIT & CRM)** | Partner Client / LBG CRM | Records + LBG CRM + Job-Only JIT Suppression → Net mailable + `SUPP_EXISTING_CUSTOMER` / `SUPP_PRIOR_RESPONDER` | `suppress_existing_customers`, `suppress_prior_responders`, `jit_enabled`, `suppression_stop_pct` (`25.0`) |

### Stage 6 — Selection & Build
| # | Key | Widget Name | Owner | Inputs → Outputs | Configurable Settings |
|---|---|---|---|---|---|
| **14** | `sd_file_build` | **14. Seed / Decoy QA** | DBM / Fulfilment QA | Mailable records + `seed_decoy_addresses` → Inserted seed records + downloadable **Seed & Decoy QA PDF** | `seed_count` (`0`), `seed_prefix` (`SEED`) |
| **15** | `selection` | **15. Selection & AI Propensity** | MarketFlow AI / DBM | Net mailable records + caps + weights → Top-ranked selected records (`SEL_OVER_CAP`, `SEL_LOW_PROPENSITY`) | `selection_method` (`HIGHEST_PROPENSITY`, `NTH_RECORD`, `ALL_ELIGIBLE`), `min_propensity_score`, `max_mail_quantity`, `w_dpv`, `w_age`, `w_ncoa` |
| **16** | `spoken_key` | **16. Tracking Key** | MarketFlow Pipeline | Selected mailable records + prefix → Unique `spoken_key` (e.g. `MF-000123`) for response attribution | `key_prefix` (`MF`), `zero_pad` (`6`) |

### Stage 7 — Output
| # | Key | Widget Name | Owner | Inputs → Outputs | Configurable Settings |
|---|---|---|---|---|---|
| **17** | `fulfilment_qc` | **17. Fulfilment QC** | DBM Fulfilment QA | Final selected stream + stage metrics → QC counts + **Compliance Certificate PDF** | `generate_certificate_pdf` (`true`) |
| **18** | `letter_shop_output` | **18. Mail-Ready Output** | Fulfilment / S3 Outputs | QC-verified stream → `final_mail_file.csv`, `rejects_with_reasons.csv`, `mid_layer_report.csv` | `output_format` (`CSV`, `PIPE_DELIMITED`), `include_spoken_key` (`true`) |

---

## 3. Pipeline Governance & Automation

- **Bank Active Default Pipelines (`/bank-pipelines`):** Each partner bank stores its active default pipeline (`partners.default_pipeline_id` in RDS). Both **Direct Jobs** (when no custom pipeline is overridden) and **S3 Auto-Intake** (`SQS` + 60s Celery `beat`) automatically resolve and run that bank's active default pipeline.
- **Versions & Archive (`/versions`):** Tracks `ACTIVE`, `DRAFT`, and `ARCHIVED` versions for Pipelines, RuleSets, and Suppression Lists, with RDS audit snapshots in `archived_version_records` and human-readable configuration inspection.
- **Partner CSI Flags:** Per-partner runtime flags (`STATE_FILTER_ENABLED`, `STATE_FILTER_STATES`, `NCOA_WINDOW_MONTHS`, etc.) passed into both built-in widgets and custom `PYTHON` (`transform(df, settings, csi_flags)`) widgets.
