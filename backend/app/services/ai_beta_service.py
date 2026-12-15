"""Beta AI inference helpers: IsolationForest File Anomaly Guardrail & TF-IDF Fuzzy CASS Repair."""

import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import polars as pl

_ML_DIR = Path(__file__).resolve().parent.parent / "ml"
_ANOMALY_PATH = _ML_DIR / "file_anomaly_iforest.joblib"
_FUZZY_CASS_PATH = _ML_DIR / "fuzzy_cass_tfidf.joblib"

_anomaly_bundle: dict[str, Any] | None = None
_fuzzy_bundle: dict[str, Any] | None = None


def _get_anomaly_bundle() -> dict[str, Any] | None:
    global _anomaly_bundle
    if _anomaly_bundle is None and _ANOMALY_PATH.exists():
        _anomaly_bundle = joblib.load(_ANOMALY_PATH)
    return _anomaly_bundle


def _get_fuzzy_bundle() -> dict[str, Any] | None:
    global _fuzzy_bundle
    if _fuzzy_bundle is None and _FUZZY_CASS_PATH.exists():
        _fuzzy_bundle = joblib.load(_FUZZY_CASS_PATH)
    return _fuzzy_bundle


def score_file_anomaly_risk(df: pl.DataFrame) -> dict[str, Any]:
    """Compute file-level quality features and score 0-100 AI Anomaly Risk via IsolationForest."""
    total = max(1, df.height)
    cols = set(df.columns)

    missing_expr = pl.lit(False)
    for req in ("first_name", "last_name", "address_line_1"):
        if req in cols:
            missing_expr = missing_expr | pl.col(req).is_null() | (pl.col(req).cast(pl.Utf8).str.strip_chars() == "")
    missing_pct = (df.filter(missing_expr).height / total) * 100.0

    junk_tokens = ["TEST", "N/A", "UNKNOWN", "DUMMY", "NONE", "XXX"]
    junk_expr = pl.lit(False)
    for col in ("first_name", "last_name", "address_line_1"):
        if col in cols:
            junk_expr = junk_expr | pl.col(col).cast(pl.Utf8).str.to_uppercase().str.strip_chars().is_in(junk_tokens)
    junk_pct = (df.filter(junk_expr).height / total) * 100.0

    if "zip" in cols:
        bad_zip_expr = pl.col("zip").is_null() | (~pl.col("zip").cast(pl.Utf8).str.strip_chars().str.contains(r"^\d{5}(-\d{4})?$"))
        invalid_zip_pct = (df.filter(bad_zip_expr).height / total) * 100.0
    else:
        invalid_zip_pct = 100.0

    if "address_line_1" in cols:
        uniq_addrs = df.select(pl.col("address_line_1").cast(pl.Utf8).str.to_uppercase().str.strip_chars()).n_unique()
        dup_addr_pct = max(0.0, ((total - uniq_addrs) / total) * 100.0)
    else:
        dup_addr_pct = 0.0

    features = {
        "missing_required_pct": round(missing_pct, 2),
        "junk_token_pct": round(junk_pct, 2),
        "invalid_zip_pct": round(invalid_zip_pct, 2),
        "duplicate_addr_pct": round(dup_addr_pct, 2),
        "row_count_log": round(math.log1p(total), 3),
    }

    bundle = _get_anomaly_bundle()
    if bundle is None:
        heuristic = min(100.0, missing_pct * 1.5 + junk_pct * 2.0 + invalid_zip_pct * 1.2)
        return {"risk_score": round(heuristic, 1), "is_anomalous": heuristic >= 75.0, "features": features}

    vec = np.array([[
        features["missing_required_pct"],
        features["junk_token_pct"],
        features["invalid_zip_pct"],
        features["duplicate_addr_pct"],
    ]])
    scaled = bundle["scaler"].transform(vec)
    raw_score = float(bundle["model"].decision_function(scaled)[0])
    s_min = float(bundle.get("score_min", -0.20))
    s_max = float(bundle.get("score_max", 0.20))
    span = max(1e-6, s_max - s_min)
    # Higher decision_function = more normal => lower risk_score
    norm_0_1 = max(0.0, min(1.0, (s_max - raw_score) / span))
    risk_score = round(norm_0_1 * 100.0, 1)
    return {
        "risk_score": risk_score,
        "is_anomalous": raw_score < 0.0 or risk_score >= 75.0,
        "features": features,
    }


def repair_addresses_fuzzy_cass(
    df: pl.DataFrame,
    *,
    min_similarity: float = 0.80,
    repair_city_also: bool = True,
) -> tuple[pl.DataFrame, int]:
    """Use TF-IDF NearestNeighbors over USPS CASS rows to auto-repair near-miss address typos."""
    bundle = _get_fuzzy_bundle()
    if bundle is None or df.height == 0:
        return df, 0
    required = {"address_line_1", "city", "zip", "_status"}
    if not required.issubset(set(df.columns)):
        return df, 0

    vectorizer = bundle["vectorizer"]
    nn = bundle["nn"]
    records: list[dict[str, str]] = bundle["records"]

    rows = df.to_dicts()
    queries: list[str] = []
    query_indices: list[int] = []
    for idx, row in enumerate(rows):
        if row.get("_status") != "ACTIVE":
            continue
        addr = str(row.get("address_line_1") or "").strip().upper()
        city = str(row.get("city") or "").strip().upper()
        zip5 = str(row.get("zip") or "").strip()[:5]
        if not addr:
            continue
        queries.append(f"{addr} {city} {zip5}")
        query_indices.append(idx)

    if not queries:
        return df, 0

    vecs = vectorizer.transform(queries)
    distances, indices = nn.kneighbors(vecs)

    repaired_count = 0
    for q_pos, row_idx in enumerate(query_indices):
        sim = 1.0 - float(distances[q_pos][0])
        if sim < min_similarity:
            continue
        cand = records[int(indices[q_pos][0])]
        row = rows[row_idx]
        orig_addr = str(row.get("address_line_1") or "").strip().upper()
        orig_zip = str(row.get("zip") or "").strip()[:5]
        # Guard against cross-ZIP false positives when ZIP5 is present
        if orig_zip and cand["zip5"] and orig_zip != cand["zip5"]:
            continue
        if orig_addr != cand["std_address_line_1"] or (
            repair_city_also and str(row.get("city") or "").strip().upper() != cand["std_city"]
        ):
            row["address_line_1"] = cand["std_address_line_1"]
            if repair_city_also:
                row["city"] = cand["std_city"]
                row["state"] = cand["std_state"]
            row["_changed"] = True
            repaired_count += 1

    if repaired_count == 0:
        return df, 0
    return pl.DataFrame(rows, schema=df.schema), repaired_count
