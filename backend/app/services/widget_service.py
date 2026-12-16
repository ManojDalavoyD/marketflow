"""Widget Registry, Partner Flowchart Pipeline, CSI Flags, and Intake Pre-Check service."""

import csv
import hashlib
import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ingestion import IngestedFile
from app.models.partner import Partner
from app.models.user import User
from app.models.widgets import (
    IntakeCheck,
    IntakeCheckStatusEnum,
    MediaOfferLink,
    PartnerCsiFlag,
    PartnerPipeline,
    SeedDecoyAddress,
    WidgetDefinition,
    WidgetExecutionModeEnum,
    WidgetStatusEnum,
)
from app.services.storage import get_storage_backend

CANONICAL_WIDGETS: list[dict[str, Any]] = [
    # Stage 1: Intake
    {
        "key": "file_upload",
        "name": "1. File Upload",
        "stage_number": 1,
        "stage_name": "Intake",
        "description": "Receives partner file via UI/SFTP/S3 and verifies filename pattern, size, encoding, and column count before entering the pipeline.",
        "inputs_summary": "Raw CSV/XLSX file + partner intake expectations",
        "outputs_summary": "Verified intake file or REJECTED_AT_INTAKE error",
        "data_owner": "Partner Bank / S3 Landing",
        "default_settings_json": {
            "file_name_pattern": ".*\\.(csv|xlsx)$",
            "delimiter": ",",
            "encoding": "utf-8",
            "max_size_mb": 250,
            "expected_column_count": 0,
        },
        "settings_schema_json": [
            {"key": "file_name_pattern", "label": "Filename Regex Pattern", "field_type": "text"},
            {"key": "delimiter", "label": "Delimiter", "field_type": "select", "options": [",", "|", "\t", ";"]},
            {"key": "encoding", "label": "Character Encoding", "field_type": "select", "options": ["utf-8", "latin-1"]},
            {"key": "max_size_mb", "label": "Max File Size (MB)", "field_type": "number"},
            {"key": "expected_column_count", "label": "Expected Columns (0 = auto)", "field_type": "number"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    {
        "key": "file_standardisation",
        "name": "2. File Standardisation",
        "stage_number": 1,
        "stage_name": "Intake",
        "description": "Maps partner column names to MarketFlow canonical layout and supports AI column-mapping suggestions with confidence gating.",
        "inputs_summary": "Partner raw columns + Layout Map + AI aliases",
        "outputs_summary": "Canonical DataFrame (first_name, last_name, address_line_1, city, state, zip, dob)",
        "data_owner": "DBM / Partner Template",
        "default_settings_json": {
            "ai_mapping_enabled": True,
            "ai_confidence_threshold": 0.85,
            "date_format": "%Y-%m-%d",
        },
        "settings_schema_json": [
            {"key": "ai_mapping_enabled", "label": "Enable AI Column Mapping", "field_type": "boolean"},
            {"key": "ai_confidence_threshold", "label": "AI Confidence Threshold (0-1)", "field_type": "number"},
            {"key": "date_format", "label": "Input Date Format", "field_type": "text"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    # Stage 2: Rules and hygiene
    {
        "key": "client_rules",
        "name": "3. Client Rules",
        "stage_number": 2,
        "stage_name": "Rules and hygiene",
        "description": "Applies configurable client data-quality rules (mandatory fields, junk tokens, US state, ZIP, future DOB, age bounds) and validation stop threshold.",
        "inputs_summary": "Canonical rows + Published RuleSet + CSI flags",
        "outputs_summary": "Validated rows + VAL_* rejection reasons + tolerance status",
        "data_owner": "DBM / Partner RuleSet",
        "default_settings_json": {
            "min_age": 18,
            "max_age": 85,
            "reject_missing_required": True,
            "reject_junk_values": True,
            "junk_tokens": ["TEST", "N/A", "UNKNOWN"],
            "validate_zip_format": True,
            "validate_us_state": True,
            "reject_future_dob": True,
            "validation_stop_pct": 7.0,
        },
        "settings_schema_json": [
            {"key": "min_age", "label": "Minimum Age", "field_type": "number"},
            {"key": "max_age", "label": "Maximum Age", "field_type": "number"},
            {"key": "reject_missing_required", "label": "Reject Missing Name / Address", "field_type": "boolean"},
            {"key": "reject_junk_values", "label": "Reject Junk / Test Tokens", "field_type": "boolean"},
            {"key": "junk_tokens", "label": "Junk Tokens (comma-separated)", "field_type": "list"},
            {"key": "validate_zip_format", "label": "Validate 5/9-Digit US ZIP", "field_type": "boolean"},
            {"key": "validate_us_state", "label": "Validate 2-Letter US State", "field_type": "boolean"},
            {"key": "reject_future_dob", "label": "Reject Future Date of Birth", "field_type": "boolean"},
            {"key": "validation_stop_pct", "label": "Validation Stop Threshold (%)", "field_type": "number"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    {
        "key": "address_hygiene",
        "name": "4. Address Hygiene (CASS)",
        "stage_number": 2,
        "stage_name": "Rules and hygiene",
        "description": "Standardizes addresses using USPS Publication 28 CASS/DPV reference data, appends ZIP+4 codes, and enforces DPV rules.",
        "inputs_summary": "Validated rows + Acxiom/USPS AddressReference",
        "outputs_summary": "CASS standardized addresses + ZIP+4 + undeliverable flags",
        "data_owner": "Acxiom / USPS CASS",
        "default_settings_json": {
            "require_dpv_confirmed": True,
            "reject_missing_unit": False,
            "cass_stop_pct": 8.0,
        },
        "settings_schema_json": [
            {"key": "require_dpv_confirmed", "label": "Reject Unconfirmed Addresses (DPV)", "field_type": "boolean"},
            {"key": "reject_missing_unit", "label": "Reject Missing Apt/Suite (DPV)", "field_type": "boolean"},
            {"key": "cass_stop_pct", "label": "CASS Stop Threshold (%)", "field_type": "number"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    {
        "key": "post_hygiene_audit",
        "name": "5. Post-Hygiene Audit (NCOA)",
        "stage_number": 2,
        "stage_name": "Rules and hygiene",
        "description": "Checks post-hygiene quality and updates addresses for movers using NCOALink within the configured lookback window.",
        "inputs_summary": "CASS-cleaned rows + NCOALink MoversReference",
        "outputs_summary": "Updated mover addresses + NCOA_MOVED audit count",
        "data_owner": "Acxiom / USPS NCOALink",
        "default_settings_json": {"ncoa_window_months": "48", "apply_family_moves": True},
        "settings_schema_json": [
            {"key": "ncoa_window_months", "label": "NCOA Lookback Window (Months)", "field_type": "select", "options": ["12", "18", "24", "36", "48"]},
            {"key": "apply_family_moves", "label": "Apply Family/Household Moves", "field_type": "boolean"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    # Stage 3: Linking and universe
    {
        "key": "media_link",
        "name": "6. Media Link",
        "stage_number": 3,
        "stage_name": "Linking and universe",
        "description": "Tags each record with campaign media code, mailing package, and offer code for letter-shop personalization.",
        "inputs_summary": "Cleaned records + Campaign Media & Offer table",
        "outputs_summary": "Records tagged with media_code & offer_code",
        "data_owner": "DBM Campaign Team",
        "default_settings_json": {"campaign_code": "CAMP2026_Q4", "offer_code": "OFFER_STD"},
        "settings_schema_json": [
            {"key": "campaign_code", "label": "Default Media/Campaign Code", "field_type": "text"},
            {"key": "offer_code", "label": "Default Offer Code", "field_type": "text"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    {
        "key": "universe_assembly",
        "name": "7. Universe Assembly",
        "stage_number": 3,
        "stage_name": "Linking and universe",
        "description": "Combines uploaded prospects with LBG CRM clients who do NOT hold the current campaign's product for cross-sell.",
        "inputs_summary": "Cleaned prospects + LBG CRM (crm_customer_feed)",
        "outputs_summary": "Combined candidate universe (prospects + eligible cross-sell clients)",
        "data_owner": "LBG Data Warehouse",
        "default_settings_json": {"include_non_product_clients": False, "max_crm_append": 100},
        "settings_schema_json": [
            {"key": "include_non_product_clients", "label": "Merge Non-Product CRM Clients (Cross-Sell)", "field_type": "boolean"},
            {"key": "max_crm_append", "label": "Max CRM Clients to Merge", "field_type": "number"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    # Stage 4: Match and split
    {
        "key": "member_match",
        "name": "8. Member Match",
        "stage_number": 4,
        "stage_name": "Match and split",
        "description": "Matches incoming records against existing LBG policyholders in crm_customer_feed using configurable match keys.",
        "inputs_summary": "Candidate universe + LBG CRM (crm_customer_feed)",
        "outputs_summary": "Records tagged is_existing_member = true/false",
        "data_owner": "LBG CRM / Warehouse",
        "default_settings_json": {"match_mode": "NAME_ADDR_ZIP5"},
        "settings_schema_json": [
            {"key": "match_mode", "label": "Member Match Key", "field_type": "select", "options": ["NAME_ADDR_ZIP5", "NAME_ONLY_ZIP5", "ADDR_ZIP5"]},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    {
        "key": "prospect_member_split",
        "name": "9. Prospect / Member Split",
        "stage_number": 4,
        "stage_name": "Match and split",
        "description": "Routes Member and Prospect streams: suppress members holding this product, prospects-only, or keep both streams.",
        "inputs_summary": "Member-matched universe + Product Code",
        "outputs_summary": "Tagged customer_stream (MEMBER / PROSPECT) + split suppression",
        "data_owner": "MarketFlow Pipeline",
        "default_settings_json": {"split_strategy": "SUPPRESS_MEMBERS_BY_PRODUCT"},
        "settings_schema_json": [
            {
                "key": "split_strategy",
                "label": "Split Handling",
                "field_type": "select",
                "options": ["SUPPRESS_MEMBERS_BY_PRODUCT", "PROSPECTS_ONLY", "KEEP_BOTH_STREAMS"],
            },
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    # Stage 5: Suppression
    {
        "key": "global_drops",
        "name": "10. Global Drops",
        "stage_number": 5,
        "stage_name": "Suppression",
        "description": "Applies global compliance drops across all clients: Deceased (SSA DMF) and Do-Not-Mail (DMA) backed by Acxiom Global Compliance RDS.",
        "inputs_summary": "Candidate records + Acxiom Global Suppression Feed",
        "outputs_summary": "Compliant records + SUPP_DECEASED / SUPP_DO_NOT_MAIL drops",
        "data_owner": "Acxiom Global Compliance RDS",
        "default_settings_json": {"drop_deceased": True, "drop_do_not_mail": True},
        "settings_schema_json": [
            {"key": "drop_deceased", "label": "Drop Deceased (SSA DMF)", "field_type": "boolean"},
            {"key": "drop_do_not_mail", "label": "Drop Do-Not-Mail (DMA)", "field_type": "boolean"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    {
        "key": "state_filter",
        "name": "11. State Filter",
        "stage_number": 5,
        "stage_name": "Suppression",
        "description": "Keeps or removes records by US state based on client licensing CSI flags (STATE_FILTER_ENABLED, STATE_FILTER_STATES) and regulatory exclusions.",
        "inputs_summary": "Records + CSI STATE_FILTER_STATES + StateProductExclusion",
        "outputs_summary": "State-eligible records + SUPP_REGULATORY_STATE_EXCLUSION drops",
        "data_owner": "Partner CSI Flags & Compliance",
        "default_settings_json": {"mode": "EXCLUDE", "states": []},
        "settings_schema_json": [
            {"key": "mode", "label": "Filter Mode", "field_type": "select", "options": ["EXCLUDE", "INCLUDE_ONLY"]},
            {"key": "states", "label": "States (comma-separated, e.g. TX,FL,CA)", "field_type": "list"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    {
        "key": "deduplication",
        "name": "12. Deduplication",
        "stage_number": 5,
        "stage_name": "Suppression",
        "description": "Removes exact duplicates and merges household residents ('1 mail per roof') using configurable match keys and survivorship rules.",
        "inputs_summary": "Cleaned records + Match Key Preset + Survivorship rule",
        "outputs_summary": "Deduplicated records + DEDUPE_HOUSEHOLD_MERGED reasons",
        "data_owner": "MarketFlow Pipeline",
        "default_settings_json": {
            "match_key_preset": "strict",
            "dedupe_level": "household",
            "survivorship": "most_recent_then_most_complete",
            "dedupe_stop_pct": 15.0,
        },
        "settings_schema_json": [
            {"key": "match_key_preset", "label": "Match Key Preset", "field_type": "select", "options": ["strict", "standard", "relaxed"]},
            {"key": "dedupe_level", "label": "Deduplication Level (Household vs Individual)", "field_type": "select", "options": ["household", "individual"]},
            {"key": "survivorship", "label": "Winner Rule", "field_type": "select", "options": ["most_recent_then_most_complete", "most_complete", "highest_propensity"]},
            {"key": "dedupe_stop_pct", "label": "Dedupe Stop Threshold (%)", "field_type": "number"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    {
        "key": "client_suppression",
        "name": "13. Client Suppression (JIT & CRM)",
        "stage_number": 5,
        "stage_name": "Suppression",
        "description": "Applies client-specific opt-outs, product-scoped Existing Customer / Prior Responder lists, and Just-In-Time (JIT) per-run suppressions.",
        "inputs_summary": "Records + LBG CRM + Job-Only JIT Suppression lists",
        "outputs_summary": "Net mailable records + SUPP_EXISTING_CUSTOMER / SUPP_PRIOR_RESPONDER",
        "data_owner": "Partner Client / LBG CRM",
        "default_settings_json": {
            "suppress_existing_customers": True,
            "suppress_prior_responders": True,
            "jit_enabled": True,
            "suppression_stop_pct": 25.0,
        },
        "settings_schema_json": [
            {"key": "suppress_existing_customers", "label": "Suppress Existing Customers", "field_type": "boolean"},
            {"key": "suppress_prior_responders", "label": "Suppress Prior Responders", "field_type": "boolean"},
            {"key": "jit_enabled", "label": "Allow Job-Only JIT Suppressions", "field_type": "boolean"},
            {"key": "suppression_stop_pct", "label": "Suppression Stop Threshold (%)", "field_type": "number"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    # Stage 6: Selection and build
    {
        "key": "sd_file_build",
        "name": "14. Seed / Decoy QA",
        "stage_number": 6,
        "stage_name": "Selection and build",
        "description": "Inserts controlled seed/decoy test addresses into the mailing to verify physical delivery and fulfilment quality.",
        "inputs_summary": "Mailable records + LBG Seed/Decoy address list",
        "outputs_summary": "Mailable list with inserted seed records",
        "data_owner": "DBM / Fulfilment QA",
        "default_settings_json": {"seed_count": 0, "seed_prefix": "SEED"},
        "settings_schema_json": [
            {"key": "seed_count", "label": "Seed Records to Insert", "field_type": "number"},
            {"key": "seed_prefix", "label": "Seed Key Prefix", "field_type": "text"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": False,
    },
    {
        "key": "selection",
        "name": "15. Selection & AI Propensity",
        "stage_number": 6,
        "stage_name": "Selection and build",
        "description": "Applies AI conversion propensity ranking, minimum score cutoff, nth-record sampling, and target mail quantity caps.",
        "inputs_summary": "Net mailable records + Max quantity cap + AI scoring weights",
        "outputs_summary": "Top-ranked selected records + SEL_OVER_CAP / SEL_LOW_PROPENSITY holds",
        "data_owner": "MarketFlow AI / DBM",
        "default_settings_json": {
            "selection_method": "HIGHEST_PROPENSITY",
            "min_propensity_score": 0,
            "max_mail_quantity": None,
            "w_dpv": 40,
            "w_age": 30,
            "w_ncoa": 20,
        },
        "settings_schema_json": [
            {"key": "selection_method", "label": "Selection Method", "field_type": "select", "options": ["HIGHEST_PROPENSITY", "NTH_RECORD", "ALL_ELIGIBLE"]},
            {"key": "min_propensity_score", "label": "Min Propensity Score Cutoff (0-100)", "field_type": "number"},
            {"key": "max_mail_quantity", "label": "Max Mail Quantity Cap (blank = no cap)", "field_type": "number"},
            {"key": "w_dpv", "label": "Weight: DPV Confirmed (pts)", "field_type": "number"},
            {"key": "w_age", "label": "Weight: Prime Age 30-65 (pts)", "field_type": "number"},
            {"key": "w_ncoa", "label": "Weight: Non-Mover Stability (pts)", "field_type": "number"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    {
        "key": "spoken_key",
        "name": "16. Tracking Key",
        "stage_number": 6,
        "stage_name": "Selection and build",
        "description": "Generates a unique tracking ID / barcode key (e.g. MF-000123) per selected record for print personalization and response attribution.",
        "inputs_summary": "Selected mailable records + Partner prefix",
        "outputs_summary": "Records enriched with spoken_key tracking ID",
        "data_owner": "MarketFlow Pipeline",
        "default_settings_json": {"key_prefix": "MF", "zero_pad": 6},
        "settings_schema_json": [
            {"key": "key_prefix", "label": "Spoken Key Prefix", "field_type": "text"},
            {"key": "zero_pad", "label": "Zero-Pad Digits", "field_type": "number"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    # Stage 7: Output
    {
        "key": "fulfilment_qc",
        "name": "17. Fulfilment QC",
        "stage_number": 7,
        "stage_name": "Output",
        "description": "Performs final record-count reconciliation, ZIP+4 completeness check, and compliance certificate generation.",
        "inputs_summary": "Final selected stream + Stage metrics",
        "outputs_summary": "QC-verified counts + Compliance Certificate PDF",
        "data_owner": "DBM Fulfilment QA",
        "default_settings_json": {"generate_certificate_pdf": True},
        "settings_schema_json": [
            {"key": "generate_certificate_pdf", "label": "Generate Compliance Certificate PDF", "field_type": "boolean"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    {
        "key": "letter_shop_output",
        "name": "18. Mail-Ready Output",
        "stage_number": 7,
        "stage_name": "Output",
        "description": "Formats and exports the final mail-ready CSV, rejects-with-reasons audit CSV, and mid-layer hygiene diff report.",
        "inputs_summary": "QC-verified stream",
        "outputs_summary": "final_mail_file.csv, rejects_with_reasons.csv, mid_layer_report.csv",
        "data_owner": "Fulfilment / S3 Outputs",
        "default_settings_json": {"output_format": "CSV", "include_spoken_key": True},
        "settings_schema_json": [
            {"key": "output_format", "label": "Output Format", "field_type": "select", "options": ["CSV", "PIPE_DELIMITED"]},
            {"key": "include_spoken_key", "label": "Include Spoken Key Column", "field_type": "boolean"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": True,
    },
    # Beta AI / ML Widgets (Opt-in per partner pipeline)
    {
        "key": "ai_anomaly_guardrail",
        "name": "19. [BETA] AI File Anomaly Guardrail",
        "stage_number": 1,
        "stage_name": "Intake",
        "description": "Beta IsolationForest ML model that scores incoming partner drops (0-100 AI Risk Score) for corrupt, bot-scraped, or abnormal null/junk/ZIP patterns before postage is spent.",
        "inputs_summary": "Mapped DataFrame + IsolationForest model (file_anomaly_iforest.joblib)",
        "outputs_summary": "AI Risk Score (0-100) + optional NEEDS_REVIEW guardrail pause",
        "data_owner": "MarketFlow AI Lab (Beta)",
        "default_settings_json": {"risk_stop_threshold": 75, "pause_on_high_risk": True},
        "settings_schema_json": [
            {"key": "risk_stop_threshold", "label": "AI Risk Stop Threshold (0-100)", "field_type": "number"},
            {"key": "pause_on_high_risk", "label": "Pause Run on High Risk (NEEDS_REVIEW)", "field_type": "boolean"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": False,
    },
    {
        "key": "ai_fuzzy_address_repair",
        "name": "20. [BETA] AI Fuzzy Address Repair",
        "stage_number": 2,
        "stage_name": "Rules and hygiene",
        "description": "Beta TF-IDF Nearest-Neighbor matcher over USPS Pub 28 CASS rows that auto-repairs near-miss street/city typos (e.g. 100 MAIN STRET, AUSTN) prior to CASS DPV lookup.",
        "inputs_summary": "Active rows + TF-IDF CASS index (fuzzy_cass_tfidf.joblib)",
        "outputs_summary": "Auto-repaired street/city/state prior to CASS DPV",
        "data_owner": "MarketFlow AI Lab (Beta)",
        "default_settings_json": {"min_similarity": 0.80, "repair_city_also": True},
        "settings_schema_json": [
            {"key": "min_similarity", "label": "Min Cosine Similarity (0.70-0.98)", "field_type": "number"},
            {"key": "repair_city_also", "label": "Also Repair City/State Typos", "field_type": "boolean"},
        ],
        "status": WidgetStatusEnum.PUBLISHED,
        "is_active_default": False,
    },
]


def seed_widgets_and_pipelines(db: Session) -> None:
    """Idempotently seed the 19 canonical widgets and default partner pipelines/CSI flags."""
    if db.query(WidgetDefinition).count() == 0:
        for w in CANONICAL_WIDGETS:
            db.add(
                WidgetDefinition(
                    key=w["key"],
                    name=w["name"],
                    stage_number=w["stage_number"],
                    stage_name=w["stage_name"],
                    description=w["description"],
                    inputs_summary=w["inputs_summary"],
                    outputs_summary=w["outputs_summary"],
                    data_owner=w["data_owner"],
                    execution_mode=WidgetExecutionModeEnum.BUILTIN,
                    settings_schema_json=w["settings_schema_json"],
                    default_settings_json=w["default_settings_json"],
                    version=1,
                    status=w["status"],
                    is_active_default=w["is_active_default"],
                )
            )
        db.flush()
    else:
        gd = db.query(WidgetDefinition).filter(WidgetDefinition.key == "global_drops").first()
        if gd and isinstance(gd.default_settings_json, dict) and "drop_prison_nursing" in gd.default_settings_json:
            gd_spec = next(w for w in CANONICAL_WIDGETS if w["key"] == "global_drops")
            gd.description = gd_spec["description"]
            gd.default_settings_json = gd_spec["default_settings_json"]
            gd.settings_schema_json = gd_spec["settings_schema_json"]
            db.flush()
        cr = db.query(WidgetDefinition).filter(WidgetDefinition.key == "client_rules").first()
        if cr and isinstance(cr.default_settings_json, dict) and "reject_missing_required" not in cr.default_settings_json:
            cr_spec = next(w for w in CANONICAL_WIDGETS if w["key"] == "client_rules")
            cr.description = cr_spec["description"]
            cr.default_settings_json = cr_spec["default_settings_json"]
            cr.settings_schema_json = cr_spec["settings_schema_json"]
            db.flush()
        # Sync all 17 canonical widget names/schemas & upsert Member Match / Prospect Split on existing DBs
        for spec in CANONICAL_WIDGETS:
            w_obj = db.query(WidgetDefinition).filter(WidgetDefinition.key == spec["key"]).first()
            if w_obj:
                w_obj.name = spec["name"]
                w_obj.stage_number = spec["stage_number"]
                w_obj.stage_name = spec["stage_name"]
                w_obj.description = spec["description"]
                w_obj.inputs_summary = spec["inputs_summary"]
                w_obj.outputs_summary = spec["outputs_summary"]
                w_obj.default_settings_json = spec["default_settings_json"]
                w_obj.settings_schema_json = spec["settings_schema_json"]
            else:
                db.add(
                    WidgetDefinition(
                        key=spec["key"],
                        name=spec["name"],
                        stage_number=spec["stage_number"],
                        stage_name=spec["stage_name"],
                        description=spec["description"],
                        inputs_summary=spec["inputs_summary"],
                        outputs_summary=spec["outputs_summary"],
                        data_owner=spec["data_owner"],
                        execution_mode=WidgetExecutionModeEnum.BUILTIN,
                        settings_schema_json=spec["settings_schema_json"],
                        default_settings_json=spec["default_settings_json"],
                        version=1,
                        status=spec["status"],
                        is_active_default=spec["is_active_default"],
                    )
                )
        dead_keys = {"merge_streams"}
        db.query(WidgetDefinition).filter(WidgetDefinition.key.in_(list(dead_keys))).delete(synchronize_session=False)
        ua_spec = next(w for w in CANONICAL_WIDGETS if w["key"] == "universe_assembly")
        mm_spec = next(w for w in CANONICAL_WIDGETS if w["key"] == "member_match")
        pm_spec = next(w for w in CANONICAL_WIDGETS if w["key"] == "prospect_member_split")
        for pipe in db.query(PartnerPipeline).all():
            if not isinstance(pipe.nodes_json, list):
                continue
            changed = any(n.get("widget_key") in dead_keys for n in pipe.nodes_json)
            cleaned = [dict(n) for n in pipe.nodes_json if n.get("widget_key") not in dead_keys]
            existing_keys = {n.get("widget_key") for n in cleaned}
            to_insert: list[dict[str, Any]] = []
            if "universe_assembly" not in existing_keys:
                to_insert.append(
                    {
                        "node_id": "node_universe_assembly",
                        "widget_key": "universe_assembly",
                        "stage_number": 3,
                        "enabled": True,
                        "order": 7,
                        "settings_override": dict(ua_spec["default_settings_json"]),
                    }
                )
            if "member_match" not in existing_keys:
                to_insert.append(
                    {
                        "node_id": "node_member_match",
                        "widget_key": "member_match",
                        "stage_number": 4,
                        "enabled": True,
                        "order": 8,
                        "settings_override": dict(mm_spec["default_settings_json"]),
                    }
                )
            if "prospect_member_split" not in existing_keys:
                to_insert.append(
                    {
                        "node_id": "node_prospect_member_split",
                        "widget_key": "prospect_member_split",
                        "stage_number": 4,
                        "enabled": True,
                        "order": 9,
                        "settings_override": dict(pm_spec["default_settings_json"]),
                    }
                )
            if to_insert:
                changed = True
                ml_idx = next((i for i, n in enumerate(cleaned) if n.get("widget_key") == "media_link"), None)
                insert_at = (ml_idx + 1) if ml_idx is not None else min(6, len(cleaned))
                cleaned = cleaned[:insert_at] + to_insert + cleaned[insert_at:]
            if changed:
                for idx, n in enumerate(cleaned):
                    n["order"] = idx + 1
                pipe.nodes_json = cleaned
        db.flush()

    active_defaults = [w for w in CANONICAL_WIDGETS if w["is_active_default"]]
    default_nodes = [
        {
            "node_id": f"node_{idx + 1}",
            "widget_key": w["key"],
            "enabled": True,
            "order": idx + 1,
            "settings_override": dict(w["default_settings_json"]),
        }
        for idx, w in enumerate(active_defaults)
    ]

    partners = db.query(Partner).all()
    for p in partners:
        has_pipe = db.query(PartnerPipeline).filter(PartnerPipeline.partner_id == p.id).first()
        if not has_pipe:
            has_pipe = PartnerPipeline(
                partner_id=p.id,
                name=f"{p.code} Standard 7-Stage Pipeline",
                version=1,
                status=WidgetStatusEnum.PUBLISHED,
                nodes_json=default_nodes,
                published_at=datetime.now(timezone.utc),
            )
            db.add(has_pipe)
            db.flush()
        if getattr(p, "default_pipeline_id", None) is None and has_pipe is not None:
            p.default_pipeline_id = has_pipe.id
        has_csi = db.query(PartnerCsiFlag).filter(PartnerCsiFlag.partner_id == p.id).first()
        if not has_csi:
            defaults = [
                ("STATE_FILTER_ENABLED", False, "Enable partner-level state allow/exclude filter"),
                ("STATE_FILTER_MODE", "EXCLUDE", "EXCLUDE or INCLUDE_ONLY"),
                ("STATE_FILTER_STATES", [], "List of 2-letter US state codes for State Filter"),
                ("NCOA_WINDOW_MONTHS", 48, "NCOALink forwarding lookback window in months (18/24/36/48)"),
                ("FILE_NAME_PATTERN", ".*\\.(csv|xlsx)$", "Expected partner intake filename regex"),
                ("JIT_SUPPRESSION_ENABLED", True, "Allow Just-In-Time per-job suppression uploads"),
            ]
            for fk, fv, desc in defaults:
                db.add(
                    PartnerCsiFlag(
                        partner_id=p.id,
                        flag_key=fk,
                        flag_value=fv,
                        description=desc,
                        version=1,
                    )
                )
        if db.query(MediaOfferLink).filter(MediaOfferLink.partner_id == p.id).count() == 0:
            db.add(
                MediaOfferLink(
                    partner_id=p.id,
                    campaign_code="CAMP2026_Q4",
                    media_code=f"{p.code}_Q4_MAIL",
                    offer_code="OFFER_TERM_250K",
                    package_name="Standard Acquisition Letter Package",
                )
            )
    if db.query(SeedDecoyAddress).count() == 0:
        db.add_all(
            [
                SeedDecoyAddress(
                    partner_id=None,
                    first_name="QA",
                    last_name="MONITOR",
                    address_line_1="600 CONGRESS AVE",
                    city="AUSTIN",
                    state="TX",
                    zip5="78701",
                    seed_tag="SEED_TX_01",
                ),
                SeedDecoyAddress(
                    partner_id=None,
                    first_name="QA",
                    last_name="AUDIT",
                    address_line_1="200 PEACHTREE ST NW",
                    city="ATLANTA",
                    state="GA",
                    zip5="30303",
                    seed_tag="SEED_GA_02",
                ),
            ]
        )
    db.commit()


def get_effective_pipeline_for_partner(db: Session, partner_id: int) -> PartnerPipeline | None:
    """Return the bank's explicitly selected default PUBLISHED pipeline, or latest PUBLISHED pipeline."""
    partner = db.query(Partner).filter(Partner.id == partner_id).first()
    if partner is not None and getattr(partner, "default_pipeline_id", None):
        preferred = (
            db.query(PartnerPipeline)
            .filter(
                PartnerPipeline.id == partner.default_pipeline_id,
                PartnerPipeline.status == WidgetStatusEnum.PUBLISHED,
                (PartnerPipeline.partner_id == partner_id) | (PartnerPipeline.partner_id.is_(None)),
            )
            .first()
        )
        if preferred is not None:
            return preferred
    partner_pipe = (
        db.query(PartnerPipeline)
        .filter(
            PartnerPipeline.partner_id == partner_id,
            PartnerPipeline.status == WidgetStatusEnum.PUBLISHED,
        )
        .order_by(PartnerPipeline.version.desc(), PartnerPipeline.id.desc())
        .first()
    )
    if partner_pipe is not None:
        return partner_pipe
    return (
        db.query(PartnerPipeline)
        .filter(
            PartnerPipeline.partner_id.is_(None),
            PartnerPipeline.status == WidgetStatusEnum.PUBLISHED,
        )
        .order_by(PartnerPipeline.version.desc(), PartnerPipeline.id.desc())
        .first()
    )


def get_partner_csi_map(db: Session, partner_id: int) -> dict[str, Any]:
    """Return {flag_key: flag_value} for a partner."""
    rows = db.query(PartnerCsiFlag).filter(PartnerCsiFlag.partner_id == partner_id).all()
    return {r.flag_key: r.flag_value for r in rows}


def is_layout_mapping_complete(
    db: Session,
    partner_id: int,
    detected_headers: list[str] | None,
) -> tuple[bool, list[str]]:
    """Verify the partner's active PartnerLayout maps all required canonical fields present in the file."""
    from app.models.partner import PartnerLayout

    layout = (
        db.query(PartnerLayout)
        .filter(PartnerLayout.partner_id == partner_id, PartnerLayout.is_active.is_(True))
        .order_by(PartnerLayout.version.desc(), PartnerLayout.id.desc())
        .first()
    )
    if not layout or not layout.column_map:
        return False, ["No active Partner Layout configured"]

    required_canonical = {"first_name", "last_name", "address_line_1", "city", "state", "zip"}
    header_set = {str(h).strip().lower() for h in (detected_headers or []) if str(h).strip()}
    mapped_canonical: set[str] = set()
    for src_col, target_field in layout.column_map.items():
        if not target_field:
            continue
        if not header_set or str(src_col).strip().lower() in header_set:
            mapped_canonical.add(str(target_field).strip())
    missing = sorted(required_canonical - mapped_canonical)
    return len(missing) == 0, missing


def recheck_incomplete_intakes_for_partner(db: Session, partner_id: int) -> int:
    """Auto-promote INCOMPLETE staged files to READY once an active PartnerLayout covers their headers."""
    pending = (
        db.query(IntakeCheck)
        .filter(
            IntakeCheck.partner_id == partner_id,
            IntakeCheck.status == IntakeCheckStatusEnum.READY_FOR_INTAKE,
            IntakeCheck.is_configured_ready.is_(False),
        )
        .all()
    )
    promoted = 0
    for rec in pending:
        ok, _ = is_layout_mapping_complete(db, partner_id, rec.detected_headers)
        if ok:
            rec.is_configured_ready = True
            rec.message = f"File validated & mapped ({rec.row_count_preview:,} rows, {rec.column_count} columns) — Ready for New Job."
            promoted += 1
    return promoted


def run_intake_precheck(
    db: Session,
    *,
    partner_id: int,
    file_name: str,
    raw_bytes: bytes,
    campaign_code: str | None = None,
    received_date: str | None = None,
    valid_hours: int | None = 48,
    expected_pattern: str | None = None,
    delimiter: str | None = None,
    encoding: str | None = None,
    expected_column_count: int = 0,
    max_size_mb: int = 250,
    actor: User | None = None,
) -> IntakeCheck:
    """Validate an uploaded file before pipeline execution and stage it when READY_FOR_INTAKE."""
    settings = get_settings()
    csi = get_partner_csi_map(db, partner_id)
    pattern = expected_pattern or str(csi.get("FILE_NAME_PATTERN") or r".*\.(csv|xlsx)$")
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    size_bytes = len(raw_bytes)
    used_encoding = encoding or "utf-8"
    used_delimiter = delimiter or ","

    checks: list[dict[str, Any]] = []
    passed_all = True

    # 1. File format check (.csv / .xlsx)
    try:
        name_ok = bool(re.match(pattern, file_name, re.IGNORECASE))
    except re.error:
        name_ok = file_name.lower().endswith((".csv", ".xlsx"))
    checks.append(
        {
            "check": "File Format",
            "passed": name_ok,
            "detail": f"Valid prospect file '{file_name}'" if name_ok else f"Unsupported file '{file_name}' (requires .csv or .xlsx)",
        }
    )
    if not name_ok:
        passed_all = False

    # 2. File size check
    max_bytes = max_size_mb * 1024 * 1024
    size_ok = 0 < size_bytes <= max_bytes
    checks.append(
        {
            "check": "File Size",
            "passed": size_ok,
            "detail": f"{size_bytes:,} bytes (limit {max_size_mb} MB)" if size_ok else "File is empty or exceeds max size",
        }
    )
    if not size_ok:
        passed_all = False

    # 3. Auto-detect encoding & structure (fast header-only parse + byte-level row count)
    headers: list[str] = []
    row_preview = 0
    is_xlsx = file_name.lower().endswith(".xlsx")
    if not is_xlsx and size_bytes > 0:
        sample_bytes = raw_bytes[:65536]
        decoded_sample: str | None = None
        for enc_try in ([encoding] if encoding else ["utf-8", "latin-1"]):
            try:
                decoded_sample = sample_bytes.decode(enc_try, errors="strict")
                used_encoding = enc_try
                break
            except UnicodeDecodeError:
                try:
                    # Handle multi-byte UTF-8 boundary at the 64KB slice edge
                    decoded_sample = sample_bytes[:-4].decode(enc_try, errors="strict")
                    used_encoding = enc_try
                    break
                except Exception:
                    continue
            except Exception:
                continue

        if decoded_sample is None:
            checks.append({"check": "File Structure", "passed": False, "detail": "Unreadable character encoding"})
            passed_all = False
        else:
            nl_idx = decoded_sample.find("\n")
            first_line = (decoded_sample[:nl_idx] if nl_idx != -1 else decoded_sample).rstrip("\r")
            if not delimiter:
                for cand in [",", "|", "\t", ";"]:
                    if cand in first_line:
                        used_delimiter = cand
                        break
            parsed_hdr = next(csv.reader([first_line], delimiter=used_delimiter), [])
            headers = [h.strip() for h in parsed_hdr]
            total_lines = raw_bytes.count(b"\n")
            if not raw_bytes.endswith(b"\n") and size_bytes > 0:
                total_lines += 1
            row_preview = max(0, total_lines - 1) if headers else 0
            checks.append(
                {
                    "check": "File Structure",
                    "passed": row_preview > 0,
                    "detail": f"Readable {used_encoding.upper()} ({row_preview:,} data rows)" if row_preview > 0 else "Header has 0 data rows",
                }
            )
            if row_preview == 0:
                passed_all = False
    elif is_xlsx and size_bytes > 0:
        checks.append({"check": "File Structure", "passed": True, "detail": "Excel (.xlsx) binary container"})
    else:
        checks.append({"check": "File Structure", "passed": False, "detail": "No readable content"})
        passed_all = False

    # 4. Column count check
    col_count = len(headers)
    if expected_column_count > 0 and not is_xlsx:
        col_ok = col_count == expected_column_count
        checks.append(
            {
                "check": "Column Count",
                "passed": col_ok,
                "detail": f"{col_count} columns (expected {expected_column_count})",
            }
        )
        if not col_ok:
            passed_all = False
    else:
        checks.append(
            {
                "check": "Columns Detected",
                "passed": col_count > 0 or is_xlsx,
                "detail": f"Detected {col_count} columns" if col_count else "Excel columns detected at mapping",
            }
        )

    # 5. SHA-256 duplicate guard
    dup = (
        db.query(IngestedFile)
        .filter(IngestedFile.partner_id == partner_id, IngestedFile.sha256_checksum == sha256)
        .first()
    )
    dup_ok = dup is None
    checks.append(
        {
            "check": "Duplicate Guard (SHA-256)",
            "passed": dup_ok,
            "detail": "Unique file checksum" if dup_ok else f"Duplicate of previously ingested '{dup.file_name}'",
        }
    )
    if not dup_ok:
        passed_all = False

    from datetime import datetime, timedelta, timezone

    mapping_ok, missing_fields = is_layout_mapping_complete(db, partner_id, headers)
    checks.append(
        {
            "check": "Column Layout Mapping",
            "passed": mapping_ok,
            "detail": (
                "All required canonical fields mapped by active Partner Layout"
                if mapping_ok
                else f"Incomplete mapping — missing: {', '.join(missing_fields)}"
            ),
        }
    )

    status_val = IntakeCheckStatusEnum.READY_FOR_INTAKE if passed_all else IntakeCheckStatusEnum.REJECTED
    ready_flag = bool(passed_all and mapping_ok)
    if not passed_all:
        msg = "File rejected at intake: " + "; ".join(c["detail"] for c in checks if not c["passed"])
    elif ready_flag:
        msg = f"File ready for intake ({row_preview:,} rows, {col_count} columns) — mapped & Ready for New Job."
    else:
        msg = f"File validated ({row_preview:,} rows, {col_count} cols) — INCOMPLETE: map required columns below to mark Ready."

    staged_key: str | None = None
    if passed_all:
        store = get_storage_backend()
        safe_name = file_name.replace("/", "_").replace("\\", "_")
        staged_key = f"intake_staged/partner_{partner_id}/{sha256[:12]}_{safe_name}"
        store.put_bytes(settings.s3_bucket_landing, staged_key, raw_bytes)

    partner_obj = db.query(Partner).filter(Partner.id == partner_id).first()
    bank_tag = (partner_obj.code if partner_obj else f"PARTNER_{partner_id}").upper().strip()
    camp_tag = campaign_code.upper().strip() if campaign_code and campaign_code.strip() else "GENERAL"
    date_tag = (
        received_date.strip()
        if received_date and received_date.strip()
        else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    )
    std_name = f"{date_tag}_{bank_tag}_{camp_tag}"[:128]
    ttl_hours = 48 if valid_hours is None else int(valid_hours)
    expires_dt = datetime.now(timezone.utc) + timedelta(hours=ttl_hours) if ttl_hours > 0 else None

    # Idempotency guard: if this exact file (partner_id + staged_storage_key) was already staged READY_FOR_INTAKE,
    # reuse & refresh the existing record instead of creating duplicate staged rows on retries.
    if passed_all and staged_key:
        existing_check = (
            db.query(IntakeCheck)
            .filter(
                IntakeCheck.partner_id == partner_id,
                IntakeCheck.staged_storage_key == staged_key,
                IntakeCheck.status == IntakeCheckStatusEnum.READY_FOR_INTAKE,
            )
            .order_by(IntakeCheck.id.desc())
            .first()
        )
        if existing_check is not None:
            existing_check.campaign_code = campaign_code
            existing_check.configured_name = std_name
            existing_check.expires_at = expires_dt
            existing_check.is_configured_ready = bool(existing_check.is_configured_ready or ready_flag)
            existing_check.message = msg
            db.commit()
            db.refresh(existing_check)
            return existing_check

    rec = IntakeCheck(
        partner_id=partner_id,
        campaign_code=campaign_code.upper().strip() if campaign_code and campaign_code.strip() else None,
        file_name=file_name,
        configured_name=std_name,
        expires_at=expires_dt,
        is_configured_ready=ready_flag,
        file_size_bytes=size_bytes,
        encoding=used_encoding,
        delimiter=used_delimiter,
        column_count=col_count,
        row_count_preview=row_preview,
        detected_headers=headers,
        sha256_hash=sha256,
        staged_storage_key=staged_key,
        status=status_val,
        message=msg,
        checks_json=checks,
        created_by_user_id=actor.id if actor else None,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec
