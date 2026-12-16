# MarketFlow — Machine Learning Models & AI Engine

MarketFlow combines **deterministic postal hygiene** with **4 ML / AI models** spanning Stage 1 anomaly/fraud detection, Stage 2 fuzzy address repair, Stage 6 conversion propensity scoring, and 50-state insurance propensity forecasting.

---

## 1. End-to-End AI / ML Pipeline Integration

```mermaid
flowchart LR
    Intake["Stage 1: Intake Mapped DataFrame"] --> IF["1. IsolationForest: AI File Anomaly Guardrail (file_anomaly_iforest.joblib)"]
    IF -->|"Risk >= Threshold -> NEEDS_REVIEW"| Pause["Maker-Checker Pause"]
    IF -->|"Risk < Threshold -> Continue"| Fuzzy["2. TF-IDF + NearestNeighbors: AI Fuzzy Address Repair (fuzzy_cass_tfidf.joblib)"]
    Fuzzy -->|"Cosine Sim >= 0.80 & Same ZIP5"| CASS["USPS CASS / DPV & NCOA"]
    CASS -->|"MAILABLE Records"| Logit["3. Logistic Propensity Scorer (marketflow-propensity-v1)"]
    CASS -->|"MAILABLE Records"| HGB["4. HistGradientBoosting US-State ML (us_state_propensity_model.joblib)"]
    Logit --> DBM["DBM Reports & 50-State Heatmap"]
    HGB --> DBM
    DBM -->|"Real Campaign Outcomes"| Calib["Outcome Calibration: POST /api/v1/dbm/reports/{id}/outcomes"]
```

---

## 2. Retraining & Data-Bombardment Workflow (`backend/ml_training/`)

```mermaid
flowchart TD
    DB["Company RDS (address_reference + runs)"] --> T1["train_anomaly_model.py: 5,000 Normal + 1,000 Anomaly Profiles"]
    DB --> T2["train_fuzzy_cass.py: 691+ Unique USPS CASS Rows"]
    Synth["Bombarded 400,000 US 50-State + DC Insurance Dataset"] --> T3["train_us_state_propensity.py: 320k Train / 80k Eval Split"]

    T1 -->|"Precision=0.9091, Recall=1.0000, F1=0.9524"| J1["file_anomaly_iforest.joblib"]
    T2 -->|"Typo Recovery=185/200 (92.5%)"| J2["fuzzy_cass_tfidf.joblib"]
    T3 -->|"ROC-AUC=0.8443, Accuracy=0.7817"| J3["us_state_propensity_model.joblib"]
```

---

## 3. Model-by-Model Technical Specification

### Model 1 — AI File Anomaly & Fraud Guardrail (`file_anomaly_iforest.joblib`)
- **Trainer:** `backend/ml_training/anomaly_guardrail/train_anomaly_model.py`
- **Service:** `backend/app/services/ai_beta_service.py`
- **Algorithm:** `StandardScaler` + `IsolationForest` (`n_estimators=300`, `max_samples=512`, `contamination=0.02`, `random_state=42`).
- **Training Data:** **5,000** normal bank file profiles (augmented with historical RDS `Run` rejection rates) + **1,000** held-out corrupt/bot-scraped anomaly profiles.
- **Verified Metrics:** **Precision = `0.9091` | Recall = `1.0000` | F1 = `0.9524`**.
- **Features:** `missing_required_pct`, `junk_token_pct`, `invalid_zip_pct`, `duplicate_addr_pct`.
- **Output:** Calibrated **AI Risk Score (`0–100`)**. If `Risk Score >= stop_threshold`, pauses the run at `NEEDS_REVIEW` (`AI_ANOMALY_RISK_HIGH`) before any printing/postage spend.

---

### Model 2 — AI Fuzzy Address Repair (`fuzzy_cass_tfidf.joblib`)
- **Trainer:** `backend/ml_training/fuzzy_address/train_fuzzy_cass.py`
- **Service:** `backend/app/services/ai_beta_service.py`
- **Algorithm:** `TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, lowercase=False)` + `NearestNeighbors(n_neighbors=1, metric="cosine")`.
- **Training Data:** **691** unique USPS Pub 28 CASS rows from `address_reference`.
- **Verified Metrics:** **Typo recovery benchmark = `185/200` (`92.5%`)**.
- **How It Works:** Before rejecting an address as `CASS_NOT_DELIVERABLE`, computes cosine similarity within the same `zip5`. If similarity passes the threshold (`>= 0.80`), auto-repairs typos (e.g., `100 MAIN STRET, AUSTN TX` → `100 MAIN ST, AUSTIN TX`) and logs the repair in `RecordLineage`.

---

### Model 3 — US-State Insurance Propensity ML (`us_state_propensity_model.joblib`)
- **Trainer:** `backend/ml_training/propensity/train_us_state_propensity.py`
- **Service:** `backend/app/services/ai_propensity_service.py` (`evaluate_experimental_us_state_ml`)
- **Algorithm:** `scikit-learn` `Pipeline`:
  - `prep` (`ColumnTransformer`): `OneHotEncoder(handle_unknown="ignore")` on `state` + passthrough `age`, `previously_insured`.
  - `clf` (`HistGradientBoostingClassifier`): `max_iter=300`, `learning_rate=0.06`, `max_leaf_nodes=63`, `min_samples_leaf=30`.
- **Training Data:** **400,000** US 50-state + DC records (`320,000` train / `80,000` held-out eval).
- **Verified Metrics:** **ROC-AUC = `0.8443` | Accuracy = `0.7817`**.
- **Outputs & Heatmap:** Computes per-record `ml_probability` and aggregates state-level conversion tiers to render the **50-State + DC Compliance & ML Propensity Heatmap** on `/dbm-reports` (Green = High Propensity, Amber = Low Propensity, Red = Regulatory Excluded like `NY`, `FL`, `MA`).

---

### Model 4 — MarketFlow Logistic Propensity Scorer (`marketflow-propensity-v1`)
- **Service:** `backend/app/services/ai_propensity_service.py` (`predict_record_conversion`)
- **Technology:** Deterministic Logistic Regression scorer combining `dpv_status` (`+1.15` confirmed / `+0.25` missing_unit), address stability (`+0.55` non-mover / `+0.15` mover), Stage 6 `propensity_score` (`0.022 * score`), and demographic segment (`SEG_35_54` `+0.45`, `SEG_55_PLUS` `+0.25`, `SEG_18_34` `+0.05`) via $P = \frac{1}{1 + e^{-z}}$.
- **Outputs:** `conversion_probability`, `likely_to_convert` ($P \ge 0.55$), `conversion_tier` (`HIGH` / `MEDIUM` / `LOW` / `EXCLUDED`), and `ai_rationale`.
