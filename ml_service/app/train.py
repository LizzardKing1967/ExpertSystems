"""Обучение воспроизводимого baseline: только reviews.text -> reviews.rating."""
import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from app.predictor import DATA_DIR, METADATA_PATH, MODEL_PATH


def prepare_data(csv_path: Path) -> tuple[pd.Series, pd.Series]:
    dataframe = pd.read_csv(csv_path, low_memory=False)
    required = {"reviews.text", "reviews.rating"}
    missing = required - set(dataframe.columns)
    if missing:
        raise ValueError(f"В CSV отсутствуют обязательные поля: {', '.join(sorted(missing))}")
    result = dataframe[["reviews.text", "reviews.rating"]].copy()
    result["reviews.rating"] = pd.to_numeric(result["reviews.rating"], errors="coerce")
    result["reviews.text"] = result["reviews.text"].fillna("").astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    result = result[result["reviews.rating"].between(1, 5) & result["reviews.text"].ne("")]
    result = result.drop_duplicates(subset=["reviews.text", "reviews.rating"])
    return result["reviews.text"], result["reviews.rating"].astype(float)


def train(csv_path: Path) -> dict:
    texts, ratings = prepare_data(csv_path)
    text_train, text_test, rating_train, rating_test = train_test_split(
        texts, ratings, test_size=0.2, random_state=42,
    )
    model = Pipeline([
        ("tfidf", TfidfVectorizer(max_features=8000, min_df=3, max_df=0.95, ngram_range=(1, 2), sublinear_tf=True)),
        ("ridge", Ridge(alpha=2.0)),
    ])
    model.fit(text_train, rating_train)
    predicted = model.predict(text_test).clip(1, 5)
    metadata = {
        "model_name": "TF-IDF + Ridge",
        "model_version": "1.0-text-only",
        "trained_at": datetime.now(UTC).isoformat(),
        "source_rows": len(texts),
        "train_rows": len(text_train),
        "test_rows": len(text_test),
        "metrics": {
            "mae": round(float(mean_absolute_error(rating_test, predicted)), 4),
            "rmse": round(float(mean_squared_error(rating_test, predicted) ** 0.5), 4),
            "r2": round(float(r2_score(rating_test, predicted)), 4),
        },
        "features": ["reviews.text"],
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    METADATA_PATH.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Обучить TF-IDF + Ridge на CSV отзывов")
    parser.add_argument("csv_path", type=Path, help="Путь к CSV с reviews.text и reviews.rating")
    arguments = parser.parse_args()
    result = train(arguments.csv_path)
    print(json.dumps(result, ensure_ascii=False, indent=2))
