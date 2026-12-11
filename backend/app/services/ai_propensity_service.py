import math
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import pandas as pd


def predict_record_conversion(
    *,
    dpv_status: str | None,
    ncoa_updated: bool,
    propensity_score: float | None,
    decile: int | None,
    key_code: str | None,
    final_status: str | None,
) -> dict[str, Any]:
    """Predict conversion likelihood for a record using MarketFlow's logistic propensity scorer."""
    if final_status != "MAILABLE":
        return {
            "conversion_probability": 0.0,
            "likely_to_convert": False,
            "conversion_tier": "EXCLUDED",
            "ai_rationale": f"Excluded from mailing ({final_status or 'REJECTED'})",
        }

    z = -2.15
    drivers: list[str] = []

    if dpv_status == "confirmed":
        z += 1.15
        drivers.append("DPV confirmed (+1.15)")
    elif dpv_status == "missing_unit":
        z += 0.25
        drivers.append("Missing unit (+0.25)")

    if not ncoa_updated:
        z += 0.55
        drivers.append("Stable address (+0.55)")
    else:
        z += 0.15
        drivers.append("Recent NCOA mover (+0.15)")

    score = float(propensity_score or 0.0)
    z += 0.022 * score
    if score >= 80:
        drivers.append(f"High score {score:.0f} (+{0.022 * score:.2f})")

    kc = key_code or ""
    if "SEG_35_54" in kc:
        z += 0.45
        drivers.append("Prime segment 35-54 (+0.45)")
    elif "SEG_55_PLUS" in kc:
        z += 0.25
        drivers.append("Segment 55+ (+0.25)")
    elif "SEG_18_34" in kc:
        z += 0.05
        drivers.append("Segment 18-34 (+0.05)")

    prob = round(1.0 / (1.0 + math.exp(-z)), 4)
    likely = prob >= 0.55
    if prob >= 0.70:
        tier = "HIGH"
    elif prob >= 0.55:
        tier = "MEDIUM"
    else:
        tier = "LOW"

    return {
        "conversion_probability": prob,
        "likely_to_convert": likely,
        "conversion_tier": tier,
        "ai_rationale": "; ".join(drivers) if drivers else f"Decile {decile or '-'} baseline",
    }


def summarize_run_ai_propensity(predictions: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate record-level AI conversion predictions into a run-level forecast."""
    mailable = [p for p in predictions if p.get("conversion_tier") != "EXCLUDED"]
    total = len(mailable)
    likely_count = sum(1 for p in mailable if p.get("likely_to_convert"))
    unlikely_count = total - likely_count
    high_cnt = sum(1 for p in mailable if p.get("conversion_tier") == "HIGH")
    med_cnt = sum(1 for p in mailable if p.get("conversion_tier") == "MEDIUM")
    low_cnt = sum(1 for p in mailable if p.get("conversion_tier") == "LOW")
    avg_prob_pct = (
        round((sum(float(p["conversion_probability"]) for p in mailable) / total) * 100.0, 2)
        if total > 0
        else 0.0
    )
    return {
        "model_version": "marketflow-propensity-v1",
        "evaluated_mailable_count": total,
        "likely_converters": likely_count,
        "unlikely_converters": unlikely_count,
        "predicted_conversion_rate_pct": avg_prob_pct,
        "high_tier_count": high_cnt,
        "medium_tier_count": med_cnt,
        "low_tier_count": low_cnt,
    }


_ML_MODEL_PATH = Path(__file__).resolve().parent.parent / "ml" / "us_state_propensity_model.joblib"


@lru_cache
def _load_us_state_ml_model() -> Any | None:
    if not _ML_MODEL_PATH.is_file():
        return None
    try:
        return joblib.load(_ML_MODEL_PATH)
    except Exception:
        return None


def compute_age_from_dob(dob_str: str | None) -> int | None:
    """Parse YYYY-MM-DD DOB string into integer age."""
    if not dob_str:
        return None
    try:
        born = date.fromisoformat(str(dob_str).strip()[:10])
        today = date.today()
        return today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    except ValueError:
        return None


def evaluate_experimental_us_state_ml(
    records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run the separate experimental US-State HistGradientBoosting model on MarketFlow records."""
    model = _load_us_state_ml_model()
    status_note = (
        "Experimental Beta Model (HistGradientBoosting, ROC-AUC 0.8315 on 381k Insurance Cross-Sell records). "
        "Evaluates real MarketFlow Age & US State; kept separate until calibrated on LBG historical conversion outcomes."
    )
    if model is None:
        empty_preds = [
            {"ml_probability": None, "ml_likely": None, "ml_reason": "ML model artifact not loaded"}
            for _ in records
        ]
        return empty_preds, {
            "available": False,
            "model_name": "us_state_propensity_hgb_beta",
            "status_note": status_note,
            "state_breakdown": [],
        }

    mailable_indices: list[int] = []
    feature_rows: list[dict[str, Any]] = []
    known_states: set[str] = set()
    try:
        ohe = model.named_steps["prep"].named_transformers_["cat"]
        known_states = set(ohe.categories_[0])
    except Exception:
        known_states = set()

    for idx, rec in enumerate(records):
        if rec.get("final_status") == "MAILABLE":
            mailable_indices.append(idx)
            raw_age = rec.get("age")
            age_val = max(18.0, min(95.0, float(raw_age))) if raw_age is not None else 40.0
            state_val = (rec.get("state") or "OTHER").strip().upper()
            feature_rows.append(
                {
                    "age": age_val,
                    "state": state_val,
                    "previously_insured": 0,
                }
            )

    preds_out: list[dict[str, Any]] = [
        {
            "ml_probability": 0.0,
            "ml_likely": False,
            "ml_reason": f"Excluded before ML scoring ({rec.get('final_status') or 'REJECTED'})",
        }
        for rec in records
    ]

    state_stats: dict[str, dict[str, Any]] = {}
    if feature_rows:
        df_feat = pd.DataFrame(feature_rows)[["age", "state", "previously_insured"]]
        probs = model.predict_proba(df_feat)[:, 1]
        for pos, rec_idx in enumerate(mailable_indices):
            prob = round(float(probs[pos]), 4)
            likely = prob >= 0.25
            age_used = int(feature_rows[pos]["age"])
            st_used = str(feature_rows[pos]["state"])
            has_dob = records[rec_idx].get("age") is not None
            state_note = st_used if (not known_states or st_used in known_states) else f"{st_used} (fallback)"
            reason = (
                f"State={state_note}, Age={age_used}{' (DOB)' if has_dob else ' (default)'} "
                f"→ {'Likely (>=25%)' if likely else 'Unlikely (<25%)'} · pending LBG calibration"
            )
            preds_out[rec_idx] = {
                "ml_probability": prob,
                "ml_likely": likely,
                "ml_reason": reason,
            }
            bucket = state_stats.setdefault(
                st_used, {"state": st_used, "count": 0, "likely_count": 0, "prob_sum": 0.0}
            )
            bucket["count"] += 1
            bucket["likely_count"] += 1 if likely else 0
            bucket["prob_sum"] += prob

    state_breakdown = sorted(
        [
            {
                "state": s["state"],
                "count": s["count"],
                "likely_count": s["likely_count"],
                "avg_prob_pct": round((s["prob_sum"] / s["count"]) * 100.0, 1),
            }
            for s in state_stats.values()
        ],
        key=lambda x: x["avg_prob_pct"],
        reverse=True,
    )

    return preds_out, {
        "available": True,
        "model_name": "HistGradientBoosting (US-State Beta)",
        "threshold_pct": 25.0,
        "evaluated_count": len(feature_rows),
        "likely_count": sum(s["likely_count"] for s in state_stats.values()),
        "status_note": status_note,
        "state_breakdown": state_breakdown,
    }
