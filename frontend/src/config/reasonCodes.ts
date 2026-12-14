const REASON_EXPLANATIONS: Record<string, string> = {
  VAL_MISSING_REQUIRED:
    'Missing one or more mandatory fields (first name, last name, street address, city, state, or ZIP).',
  VAL_JUNK_VALUE: 'Contains placeholder or test data (e.g., TEST, N/A, UNKNOWN, DUMMY, NONE, XXX).',
  VAL_INVALID_ZIP: 'Invalid US ZIP code format (must be a valid 5-digit ZIP, not all zeros).',
  VAL_INVALID_STATE: 'Unrecognized US state abbreviation (must be a valid 2-letter US state or DC).',
  VAL_FUTURE_DOB: 'Date of birth is in the future.',
  VAL_AGE_OUT_OF_RANGE: 'Customer age is outside the configured campaign age range (default 18–85).',
  CASS_NOT_DELIVERABLE: 'Address could not be confirmed as USPS deliverable in CASS/DPV reference data.',
  CASS_MISSING_UNIT: 'Multi-unit building address is missing an apartment or suite number (APT/STE).',
  NCOA_MOVED: 'Customer moved within the NCOALink lookback window; address updated to current forwarding address.',
  DEDUPE_DUPLICATE: 'Exact duplicate of another record in this file or a prior wave of the same campaign.',
  DEDUPE_HOUSEHOLD_MERGED:
    'Merged into a single household mailer (1 mail per roof) because another resident at this address had higher priority.',
  SUPP_REGULATORY_STATE_EXCLUSION: 'Blocked by a state/product regulatory exclusion rule for this state and product.',
  SUPP_DO_NOT_MAIL: 'Matched the global Do-Not-Mail (DNC) compliance suppression list.',
  SUPP_DECEASED: 'Matched the global Deceased compliance suppression list.',
  SUPP_EXISTING_CUSTOMER: 'Suppressed because customer already holds this product in LBG CRM / job suppression.',
  SUPP_PRIOR_RESPONDER: 'Suppressed because customer recently responded to a prior campaign for this product.',
  SEL_OVER_CAP: 'Valid record held back because the campaign/job max mail quantity cap was reached by higher-scoring records.',
  SEL_LOW_PROPENSITY: 'Held back because the record propensity score is below the configured minimum propensity threshold.',
}

export function explainReasonCode(code: string | null | undefined): string {
  if (!code) return ''
  const norm = code.trim().toUpperCase()
  if (REASON_EXPLANATIONS[norm]) return REASON_EXPLANATIONS[norm]
  if (norm.startsWith('SUPP_')) {
    return `Suppressed by active ${norm.slice(5).replace(/_/g, ' ').toLowerCase()} list.`
  }
  if (norm.startsWith('VAL_')) return 'Failed data validation rules.'
  if (norm.startsWith('CASS_')) return 'Failed USPS CASS/DPV address deliverability check.'
  if (norm.startsWith('DEDUPE_')) return 'Removed during deduplication / household merge.'
  return `Filtered at pipeline stage (${norm}).`
}
