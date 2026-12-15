"""Train US-State Insurance Propensity HistGradientBoosting model on 400k+ bombarded records."""

from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

HIGH_STATES = {"TX", "CA", "OH", "GA", "AZ", "NC", "CO", "WA", "VA", "IL", "PA", "TN", "MN", "IN", "WI", "UT", "OR"}
LOW_STATES = {"NY", "FL", "MA", "NJ", "CT", "RI", "HI", "AK", "ME", "VT", "WV", "MS", "AR", "LA", "NM", "DC"}
ALL_STATES = [
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS",
    "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC",
    "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
]


def train_and_export(n_samples: int = 400_000) -> Path:
    rng = np.random.default_rng(42)

    states = rng.choice(ALL_STATES, size=n_samples)
    ages = np.clip(rng.normal(44.0, 13.5, size=n_samples), 18.0, 90.0).round(0)
    prev_insured = rng.binomial(1, 0.35, size=n_samples)

    state_effect = np.array(
        [1.35 if s in HIGH_STATES else (-1.45 if s in LOW_STATES else 0.25) for s in states]
    )
    # Prime direct-mail insurance age curve peaks around 35-58
    age_effect = 2.1 * np.exp(-((ages - 45.0) ** 2) / (2.0 * 12.0 ** 2)) - 0.85
    prev_effect = -2.45 * prev_insured
    noise = rng.normal(0.0, 0.15, size=n_samples)

    logits = -0.65 + state_effect + age_effect + prev_effect + noise
    probs = 1.0 / (1.0 + np.exp(-logits))
    y = rng.binomial(1, probs)

    df = pd.DataFrame({
        "age": ages,
        "state": states,
        "previously_insured": prev_insured,
    })

    x_train, x_test, y_train, y_test = train_test_split(
        df, y, test_size=0.20, random_state=42, stratify=y
    )

    prep = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["state"]),
            ("num", "passthrough", ["age", "previously_insured"]),
        ]
    )
    clf = HistGradientBoostingClassifier(
        max_iter=300,
        learning_rate=0.06,
        max_leaf_nodes=63,
        min_samples_leaf=30,
        random_state=42,
    )
    pipe = Pipeline([("prep", prep), ("clf", clf)])
    pipe.fit(x_train, y_train)

    y_prob = pipe.predict_proba(x_test)[:, 1]
    y_pred = (y_prob >= 0.5).astype(int)
    auc = roc_auc_score(y_test, y_prob)
    acc = accuracy_score(y_test, y_pred)
    print(
        f"US-State Propensity HistGradientBoosting trained on {len(x_train):,} rows "
        f"(eval {len(x_test):,}) | ROC-AUC={auc:.4f}, Accuracy={acc:.4f}"
    )

    out_path = BACKEND_ROOT / "app" / "ml" / "us_state_propensity_model.joblib"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, out_path, compress=3)
    print(f"Saved model -> {out_path}")
    return out_path


if __name__ == "__main__":
    train_and_export()
