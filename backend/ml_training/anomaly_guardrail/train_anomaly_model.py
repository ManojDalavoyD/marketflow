"""Train IsolationForest AI File Anomaly & Fraud Guardrail model in a standalone workspace."""

from pathlib import Path
import sys

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.metrics import f1_score, precision_score, recall_score
from sklearn.preprocessing import StandardScaler

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db.session import SessionLocal  # noqa: E402
from app.models.run import Run  # noqa: E402

FEATURE_NAMES = [
    "missing_required_pct",
    "junk_token_pct",
    "invalid_zip_pct",
    "duplicate_addr_pct",
]


def train_and_export() -> Path:
    rng = np.random.default_rng(42)

    # 1. Normal bank file profiles (augmented with historical DB run counts if available)
    db = SessionLocal()
    try:
        runs = db.query(Run).filter(Run.total_in > 0).all()
        hist_rows = []
        for r in runs:
            rej_pct = min(15.0, (r.total_rejected / max(1, r.total_in)) * 100.0)
            hist_rows.append([
                rej_pct * 0.25,
                rej_pct * 0.15,
                rej_pct * 0.20,
                rng.uniform(0.0, 6.0),
            ])
    finally:
        db.close()

    n_normal = 5000
    normal_x = np.column_stack([
        np.clip(rng.normal(0.4, 0.7, n_normal), 0.0, 3.8),   # missing_required_pct
        np.clip(rng.normal(0.3, 0.5, n_normal), 0.0, 2.8),   # junk_token_pct
        np.clip(rng.normal(0.4, 0.7, n_normal), 0.0, 3.8),   # invalid_zip_pct
        np.clip(rng.normal(1.5, 1.8, n_normal), 0.0, 9.5),   # duplicate_addr_pct
    ])
    if hist_rows:
        normal_x = np.vstack([normal_x, np.array(hist_rows)])

    # 2. Held-out corrupt / bot-scraped / abnormal drops for evaluation (diverse attack vectors)
    n_anom = 1000
    anom_x = np.column_stack([
        rng.uniform(12.0, 80.0, n_anom),
        rng.uniform(8.0, 55.0, n_anom),
        rng.uniform(12.0, 85.0, n_anom),
        rng.uniform(30.0, 98.0, n_anom),
    ])

    scaler = StandardScaler()
    normal_scaled = scaler.fit_transform(normal_x)
    clf = IsolationForest(
        n_estimators=300,
        max_samples=512,
        contamination=0.02,
        random_state=42,
    )
    clf.fit(normal_scaled)

    # Calibrate raw decision_function scores to 0..100 AI Risk Score
    norm_scores = clf.decision_function(normal_scaled)
    anom_scores = clf.decision_function(scaler.transform(anom_x))
    score_min = float(np.percentile(anom_scores, 5))
    score_max = float(np.percentile(norm_scores, 95))

    y_true = np.array([0] * len(normal_x) + [1] * len(anom_x))
    all_raw = np.concatenate([norm_scores, anom_scores])
    y_pred = (all_raw < 0.0).astype(int)
    print(
        f"Anomaly Guardrail trained on {len(normal_x)} normal profiles & {len(anom_x)} anomalies | "
        f"Precision={precision_score(y_true, y_pred):.4f}, Recall={recall_score(y_true, y_pred):.4f}, "
        f"F1={f1_score(y_true, y_pred):.4f}"
    )

    out_path = BACKEND_ROOT / "app" / "ml" / "file_anomaly_iforest.joblib"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "scaler": scaler,
            "model": clf,
            "feature_names": FEATURE_NAMES,
            "score_min": score_min,
            "score_max": score_max,
        },
        out_path,
    )
    print(f"Saved model -> {out_path}")
    return out_path


if __name__ == "__main__":
    train_and_export()
