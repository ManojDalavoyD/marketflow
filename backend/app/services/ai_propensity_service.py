import math
from typing import Any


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
