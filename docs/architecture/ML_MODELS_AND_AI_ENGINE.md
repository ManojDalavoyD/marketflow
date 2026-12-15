# MarketFlow — Machine Learning Models & AI Engine

MarketFlow combines **deterministic postal hygiene** with **4 ML / AI models** spanning intake anomaly detection, fuzzy address repair, record-level conversion propensity scoring, and US-state experimental propensity forecasting.

---

## 1. Architecture Overview

```mermaid
flowchart LR
    Intake["Stage 1: Intake\nMapped DataFrame"] --> IF["1. IsolationForest\nAI File Anomaly Guardrail\n(file_anomaly_iforest.joblib)"]
    IF -->|"Risk >= 75 -> NEEDS_REVIEW"| Pause["Maker-Checker Pause"]
    IF -->|"Risk < 75 -> Continue"| Fuzzy["2. TF-IDF + NearestNeighbors\nAI Fuzzy Address Repair\n(fuzzy_cass_tfidf.joblib)"]
    Fuzzy -->|"Similarity >= 0.80 & Same ZIP5"| CASS["USPS CASS / DPV & NCOA"]
    CASS -->|"MAILABLE Records"| Logit["3. Logistic Propensity Scorer\n(marketflow-propensity-v1)"]
    CASS -->|"MAILABLE Records"| HGB["4. HistGradientBoosting\nUS-State ML Beta\n(us_state_propensity_model.joblib)"]
    Logit --> DBM["DBM Reports & 50-State Heatmap"]
    HGB --> DBM
    DBM -->|"Real Campaign Outcomes"| Calib["Outcome Calibration\nPOST /api/v1/dbm/reports/{id}/outcomes"]
```

---

## 2. Model-by-Model Specification

### Model 1 — MarketFlow Logistic Propensity Scorer (`marketflow-propensity-v1`)
- **Location:** `backend/app/services/ai_propensity_service.py` (`predict_record_conversion`, `summarize_run_ai_propensity`)
- **Technology:** Deterministic Logistic Regression scorer (`math.exp`, pure Python)
- **Inputs (per record):**
  - `final_status` (`MAILABLE` vs rejected/suppressed)
  - `dpv_status` (`confirmed`, `missing_unit`, `not_confirmed`)
  - `ncoa_updated` (boolean — whether address was updated via NCOALink)
  - `propensity_score` (0–100 Stage 6 selection score)
  - `key_code` (demographic segment tag, e.g. `SEG_35_54`, `SEG_55_PLUS`, `SEG_18_34`)
- **How It Reaches a Conclusion:**
  1. Non-`MAILABLE` records immediately receive `conversion_probability = 0.0`, `conversion_tier = "EXCLUDED"`.
  2. For `MAILABLE` records, it computes the log-odds score:
     $$z = -2.15 + w_{\text{dpv}} + w_{\text{ncoa}} + 0.022 \times \text{propensity\_score} + w_{\text{segment}}$$
     - `dpv_status == "confirmed"` → `+1.15`; `"missing_unit"` → `+0.25`
     - `not ncoa_updated` (stable address) → `+0.55`; `ncoa_updated` → `+0.15`
     - `SEG_35_54` → `+0.45`; `SEG_55_PLUS` → `+0.25`; `SEG_18_34` → `+0.05`
  3. Applies the sigmoid function $P = \frac{1}{1 + e^{-z}}$ (rounded to 4 decimals).
- **Outputs:**
  - `conversion_probability` (`0.0–1.0`)
  - `likely_to_convert` (`True` if $P \ge 0.55$)
  - `conversion_tier`: `HIGH` ($P \ge 0.70$), `MEDIUM` ($0.55 \le P < 0.70$), `LOW` ($P < 0.55$), or `EXCLUDED`
  - `ai_rationale` (human-readable driver breakdown)

---

### Model 2 — US-State Experimental Propensity ML (`us_state_propensity_model.joblib`)
- **Location:** `backend/app/services/ai_propensity_service.py` (`evaluate_experimental_us_state_ml`)
- **Artifact:** `backend/app/ml/us_state_propensity_model.joblib`
- **Technology:** `scikit-learn` `Pipeline`:
  - **`prep` (`ColumnTransformer`):**
    - `num`: `age`, `previously_insured`
    - `cat`: `OneHotEncoder` on `state` (**53** US state/territory categories)
  - **`clf` (`HistGradientBoostingClassifier`):** `max_iter=150`, `learning_rate=0.08`
- **Training Reference:** Trained on 381,000+ Insurance Cross-Sell records (`ROC-AUC 0.8315`); kept explicitly labeled **Experimental Beta** until calibrated on LBG historical campaign outcomes.
- **Inputs (per `MAILABLE` record):**
  - `age`: derived from `dob` via `compute_age_from_dob()`, clamped to `[18.0, 95.0]` (defaults to `40.0` if DOB missing)
  - `state`: uppercase 2-letter US state code (defaults to `'OTHER'`)
  - `previously_insured`: `0`
- **How It Reaches a Conclusion:**
  - Runs `model.predict_proba(df_feat)[:, 1]` in batch across all `MAILABLE` rows.
  - Flags `ml_likely = True` when `ml_probability >= 0.25` (25% threshold).
  - Aggregates state-level averages (`count`, `likely_count`, `avg_prob_pct`) into `state_breakdown` to power the **50-State + DC Compliance & ML Propensity Heatmap** on `/dbm-reports`.
- **Outputs:** `ml_probability`, `ml_likely`, `ml_reason`, and run-level `state_breakdown`.

---

### Model 3 — `[BETA]` AI File Anomaly & Fraud Guardrail (`file_anomaly_iforest.joblib`)
- **Widget:** `19. [BETA] AI File Anomaly Guardrail` (`ai_anomaly_guardrail`, Stage 1 Intake)
- **Training Script:** `backend/ml_training/anomaly_guardrail/train_anomaly_model.py`
- **Inference Helper:** `backend/app/services/ai_beta_service.py` (`score_file_anomaly_risk`)
- **Artifact:** `backend/app/ml/file_anomaly_iforest.joblib`
- **Technology:** `scikit-learn` `StandardScaler` + `IsolationForest(n_estimators=150, contamination=0.03, random_state=42)`
- **Training Data:** 500 synthetic normal bank file profiles augmented with historical `Run` rejection profiles from RDS, evaluated against 100 held-out corrupt/bot-scraped profiles.
- **Inputs (4 file-level features computed via Polars):**
  1. `missing_required_pct`: % of rows missing `first_name`, `last_name`, or `address_line_1`
  2. `junk_token_pct`: % of rows containing `TEST`, `N/A`, `UNKNOWN`, `DUMMY`, `NONE`, `XXX`
  3. `invalid_zip_pct`: % of rows failing `^\d{5}(-\d{4})?$`
  4. `duplicate_addr_pct`: % duplicate `address_line_1` concentration
- **How It Reaches a Conclusion:**
  1. Scales the 4-feature vector with `StandardScaler` and computes `raw_score = model.decision_function(scaled)[0]`.
  2. Normalizes `raw_score` between calibrated bounds (`score_min = -0.2074`, `score_max = 0.1747`) into a **`0–100` AI Risk Score**:
     $$\text{risk\_score} = \text{clip}\left(\frac{s_{\max} - \text{raw\_score}}{s_{\max} - s_{\min}}, 0, 1\right) \times 100$$
  3. Flags `is_anomalous = True` if `raw_score < 0.0` or `risk_score >= risk_stop_threshold` (default `75`).
- **Outputs:** `risk_score` (`0–100`), `is_anomalous`, `features` summary, and optional `NEEDS_REVIEW` guardrail pause before postage/downstream stages execute.

---

### Model 4 — `[BETA]` AI Fuzzy Address Repair (`fuzzy_cass_tfidf.joblib`)
- **Widget:** `20. [BETA] AI Fuzzy Address Repair` (`ai_fuzzy_address_repair`, Stage 2 Rules & Hygiene)
- **Training Script:** `backend/ml_training/fuzzy_address/train_fuzzy_cass.py`
- **Inference Helper:** `backend/app/services/ai_beta_service.py` (`repair_addresses_fuzzy_cass`)
- **Artifact:** `backend/app/ml/fuzzy_cass_tfidf.joblib`
- **Technology:** `scikit-learn` `TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), lowercase=False)` (**3,738** character n-gram vocabulary) + `NearestNeighbors(n_neighbors=1, metric="cosine")`
- **Training Data:** Indexed directly from **691** unique USPS Pub 28 CASS records in `address_reference` (`std_address_line_1 + std_city + zip5`).
- **Inputs (per `ACTIVE` row before CASS lookup):** `address_line_1`, `city`, `zip` (ZIP5).
- **How It Reaches a Conclusion:**
  1. Transforms `"<ADDR> <CITY> <ZIP5>"` into a character n-gram TF-IDF vector and queries the 1-nearest neighbor in cosine space.
  2. Computes `similarity = 1.0 - cosine_distance`.
  3. Applies two safety guards before modifying the row:
     - `similarity >= min_similarity` (default `0.80`)
     - **Cross-ZIP guard:** if `orig_zip` is present, it must match `cand["zip5"]` so an address in one ZIP code is never rewritten to a different ZIP code.
- **Outputs:** Auto-repaired `address_line_1` (and optionally `city`/`state` when `repair_city_also=True`) + count of repaired rows, allowing the subsequent `4. Address Hygiene (CASS)` widget to confirm DPV and append `ZIP+4`.

---

## 3. Retraining the Beta ML Models

```powershell
cd backend
..\.venv\Scripts\python.exe ml_training/anomaly_guardrail/train_anomaly_model.py
..\.venv\Scripts\python.exe ml_training/fuzzy_address/train_fuzzy_cass.py
```
Both scripts read live data from the configured database (`SessionLocal`), evaluate precision/recall or typo-recovery accuracy, and export updated `.joblib` bundles into `backend/app/ml/`.
