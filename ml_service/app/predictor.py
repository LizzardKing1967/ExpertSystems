import json
import os
from functools import lru_cache
from pathlib import Path

import joblib

DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
MODEL_PATH = DATA_DIR / "review_rating_ridge.joblib"
METADATA_PATH = DATA_DIR / "review_rating_ridge.metadata.json"


def rating_class(rating: float) -> str:
    if rating <= 2:
        return "низкий (1–2)"
    if rating < 4:
        return "средний (3)"
    return "высокий (4–5)"


@lru_cache(maxsize=1)
def load_artifacts() -> tuple[object, dict]:
    if not MODEL_PATH.exists() or not METADATA_PATH.exists():
        raise FileNotFoundError("Модель ещё не обучена. Выполните ml_service/app/train.py с путём к CSV.")
    return joblib.load(MODEL_PATH), json.loads(METADATA_PATH.read_text(encoding="utf-8"))


def model_info() -> dict:
    try:
        _, metadata = load_artifacts()
        return {"available": True, **metadata}
    except FileNotFoundError as error:
        return {"available": False, "detail": str(error)}


def predict_rating(text: str) -> dict:
    model, metadata = load_artifacts()
    return predict_ratings([text])[0]


def predict_ratings(texts: list[str]) -> list[dict]:
    model, metadata = load_artifacts()
    predicted_ratings = model.predict(texts)
    # Это оценка надёжности модели по тестовой MAE, а не вероятность конкретного ответа.
    confidence = min(1.0, max(0.0, 1 - float(metadata["metrics"]["mae"]) / 4))
    return [
        {
            "predicted_rating": round(min(5.0, max(1.0, float(predicted_rating))), 2),
            "rating_class": rating_class(float(predicted_rating)),
            "confidence": round(confidence, 2),
            "model_name": metadata["model_name"],
            "model_version": metadata["model_version"],
        }
        for predicted_rating in predicted_ratings
    ]
