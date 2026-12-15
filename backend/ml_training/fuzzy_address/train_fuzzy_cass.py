"""Train TF-IDF Nearest-Neighbor Fuzzy Address Repair model over USPS Pub 28 CASS rows."""

from pathlib import Path
import random
import sys

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db.session import SessionLocal  # noqa: E402
from app.models.reference import AddressReference  # noqa: E402


def _make_typo(text: str, rng: random.Random) -> str:
    if len(text) < 6:
        return text
    idx = rng.randint(1, len(text) - 2)
    return text[:idx] + text[idx + 1:]


def train_and_export() -> Path:
    db = SessionLocal()
    try:
        rows = db.query(AddressReference).all()
    finally:
        db.close()

    if not rows:
        raise RuntimeError("No AddressReference rows found in DB; run seed_bulk_us_data_500plus.py first.")

    corpus: list[str] = []
    records: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for r in rows:
        key = (r.std_address_line_1, r.zip5)
        if key in seen:
            continue
        seen.add(key)
        corpus.append(f"{r.std_address_line_1} {r.std_city} {r.zip5}".upper())
        records.append(
            {
                "std_address_line_1": r.std_address_line_1,
                "std_city": r.std_city,
                "std_state": r.std_state,
                "zip5": r.zip5,
                "zip4": r.zip4 or "",
            }
        )

    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, lowercase=False)
    matrix = vectorizer.fit_transform(corpus)
    nn = NearestNeighbors(n_neighbors=1, metric="cosine")
    nn.fit(matrix)

    # Benchmark typo recovery on 200 sample rows (missing char + adjacent swap)
    rng = random.Random(42)
    sample_idx = rng.sample(range(len(records)), min(200, len(records)))
    hits = 0
    for i in sample_idx:
        rec = records[i]
        noisy = f"{_make_typo(rec['std_address_line_1'], rng)} {_make_typo(rec['std_city'], rng)} {rec['zip5']}"
        vec = vectorizer.transform([noisy])
        dist, ind = nn.kneighbors(vec)
        if int(ind[0][0]) == i and (1.0 - float(dist[0][0])) >= 0.65:
            hits += 1
    print(
        f"Fuzzy CASS TF-IDF trained on {len(records)} unique USPS CASS addresses | "
        f"Typo recovery benchmark: {hits}/{len(sample_idx)} ({hits / max(1, len(sample_idx)) * 100:.1f}%)"
    )

    out_path = BACKEND_ROOT / "app" / "ml" / "fuzzy_cass_tfidf.joblib"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "vectorizer": vectorizer,
            "nn": nn,
            "records": records,
        },
        out_path,
    )
    print(f"Saved model -> {out_path}")
    return out_path


if __name__ == "__main__":
    train_and_export()
