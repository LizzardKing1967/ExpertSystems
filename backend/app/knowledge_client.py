import httpx

from .config import KNOWLEDGE_SERVICE_URL
from .models import ReviewInput


class KnowledgeServiceUnavailable(Exception):
    pass


async def analyze(review: ReviewInput, ml_prediction: dict | None = None) -> dict:
    payload = review.model_dump()
    if ml_prediction:
        payload["ml_prediction"] = ml_prediction
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(f"{KNOWLEDGE_SERVICE_URL}/analyze", json=payload)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as error:
        raise KnowledgeServiceUnavailable("Сервис базы знаний недоступен") from error


async def analyze_batch(reviews: list[ReviewInput], ml_predictions: list[dict] | None = None) -> list[dict]:
    payload_reviews = []
    for index, review in enumerate(reviews):
        payload = review.model_dump()
        if ml_predictions:
            payload["ml_prediction"] = ml_predictions[index]
        payload_reviews.append(payload)
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(f"{KNOWLEDGE_SERVICE_URL}/analyze/batch", json={"reviews": payload_reviews})
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as error:
        raise KnowledgeServiceUnavailable("Сервис базы знаний недоступен") from error


async def product_report(product_id: str, reviews: list[dict]) -> dict:
    payload = {"product_id": product_id, "reviews": reviews}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(f"{KNOWLEDGE_SERVICE_URL}/reports/product", json=payload)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as error:
        raise KnowledgeServiceUnavailable("Сервис базы знаний недоступен") from error

