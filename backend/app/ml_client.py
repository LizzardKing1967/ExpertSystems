import httpx

from .config import ML_SERVICE_URL


async def predict(text: str) -> dict | None:
    """Возвращает ML-прогноз или None: экспертный анализ не зависит от доступности модели."""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(f"{ML_SERVICE_URL}/predict", json={"text": text})
            if response.status_code == 503:
                return None
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError:
        return None


async def predict_batch(texts: list[str]) -> list[dict] | None:
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(f"{ML_SERVICE_URL}/predict/batch", json={"texts": texts})
            if response.status_code == 503:
                return None
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError:
        return None
