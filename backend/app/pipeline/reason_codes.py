"""Canonical human-readable explanations for MarketFlow pipeline rejection & status codes."""

REASON_EXPLANATIONS: dict[str, str] = {
    "VAL_MISSING_REQUIRED": "Missing one or more mandatory fields (first name, last name, street address, city, state, or ZIP).",
    "VAL_JUNK_VALUE": "Contains placeholder or test data (e.g., TEST, N/A, UNKNOWN, DUMMY, NONE, XXX).",
    "VAL_INVALID_ZIP": "Invalid US ZIP code format (must be a valid 5-digit ZIP, not all zeros).",
    "VAL_INVALID_STATE": "Unrecognized US state abbreviation (must be a valid 2-letter US state or DC).",
    "VAL_FUTURE_DOB": "Date of birth is in the future.",
    "VAL_AGE_OUT_OF_RANGE": "Customer age is outside the configured campaign age range (default 18-85).",
    "CASS_NOT_DELIVERABLE": "Address could not be confirmed as USPS deliverable in CASS/DPV reference data.",
    "CASS_MISSING_UNIT": "Multi-unit building address is missing an apartment or suite number (APT/STE).",
    "NCOA_MOVED": "Customer moved within the NCOALink lookback window; address was updated to their current forwarding address.",
    "DEDUPE_DUPLICATE": "Exact duplicate of another record in this file or a prior wave of the same campaign.",
    "DEDUPE_HOUSEHOLD_MERGED": "Merged into a single household mailer (1 mail per roof) because another resident at this address had higher priority.",
    "SUPP_REGULATORY_STATE_EXCLUSION": "Blocked by a state/product regulatory exclusion rule for this state and product.",
    "SUPP_DO_NOT_MAIL": "Matched the global Do-Not-Mail (DNC) compliance suppression list.",
    "SUPP_DECEASED": "Matched the global Deceased compliance suppression list.",
    "SUPP_EXISTING_CUSTOMER": "Suppressed because customer already holds this product in LBG CRM / job suppression.",
    "SUPP_PRIOR_RESPONDER": "Suppressed because customer recently responded to a prior campaign for this product.",
    "SEL_OVER_CAP": "Valid record held back because the campaign/job max mail quantity cap was reached by higher-scoring records.",
    "SEL_LOW_PROPENSITY": "Held back because the record's propensity score is below the configured minimum propensity threshold.",
    "SEL_CONTROL_HOLDOUT": "Held back in the campaign control holdout group for A/B response lift measurement.",
    "INTAKE_FILE_TOO_LARGE": "Uploaded file exceeds the configured maximum file size limit.",
    "INTAKE_FILENAME_INVALID": "Uploaded filename does not match the partner's configured intake regex pattern.",
    "INTAKE_COLUMN_COUNT_MISMATCH": "Uploaded file column count does not match the configured expected column count.",
    "AI_ANOMALY_RISK_HIGH": "Beta AI File Anomaly Guardrail (IsolationForest) flagged this drop as high-risk / abnormal before printing.",
    "AI_FUZZY_REPAIRED": "Beta AI Fuzzy Address Repair (TF-IDF) auto-corrected near-miss street/city typos prior to CASS.",
}


def explain_reason_code(code: str | None) -> str | None:
    """Return a clear human-readable explanation for any pipeline reason code."""
    if not code:
        return None
    normalized = code.strip().upper()
    if normalized in REASON_EXPLANATIONS:
        return REASON_EXPLANATIONS[normalized]
    if normalized.startswith("SUPP_"):
        list_type = normalized.removeprefix("SUPP_").replace("_", " ").title()
        return f"Suppressed by active {list_type} suppression list."
    if normalized.startswith("VAL_"):
        return "Failed data validation rules."
    if normalized.startswith("CASS_"):
        return "Failed USPS CASS/DPV address deliverability check."
    if normalized.startswith("DEDUPE_"):
        return "Removed during deduplication / household merge."
    return f"Filtered at pipeline stage ({normalized})."
