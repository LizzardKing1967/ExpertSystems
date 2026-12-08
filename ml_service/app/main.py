from fastapi import FastAPI, HTTPException

from .models import PredictionRequest, PredictionResponse
from .predictor import model_info, predict_rating

app = FastAPI(title="Review Rating ML Service", version="0.1.0")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", **model_info()}


@app.get("/model")
async def model() -> dict:
    return model_info()


@app.post("/predict", response_model=PredictionResponse)
async def predict(payload: PredictionRequest) -> dict:
    try:
        return predict_rating(payload.text)
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
