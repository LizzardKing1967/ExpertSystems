from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .knowledge_client import KnowledgeServiceUnavailable, analyze, product_report
from .ml_client import predict
from .models import ReviewInput
from .repository import initialize, list_by_product, save
from .dataset import analyze_dataset


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize()
    yield


app = FastAPI(title="Review Expert System API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/api/reviews/analyze")
async def analyze_review(review: ReviewInput) -> dict:
    ml_prediction = await predict(review.text)
    try:
        analysis = await analyze(review, ml_prediction)
    except KnowledgeServiceUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    analysis_id = save(review, analysis)
    return {"analysis_id": analysis_id, "review": review, "analysis": analysis, "ml_available": ml_prediction is not None}


@app.post("/api/datasets/analyze")
async def analyze_csv_dataset(
    file: UploadFile = File(...),
    category: str = Form("Электроника"),
) -> dict:
    if category not in {"Одежда", "Электроника", "Товары для дома"}:
        raise HTTPException(status_code=422, detail="Неизвестная категория по умолчанию")
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Загрузите CSV-файл")
    return await analyze_dataset(await file.read(), category)


@app.get("/api/products/{product_id}/report")
async def get_product_report(product_id: str) -> dict:
    reviews = list_by_product(product_id)
    if not reviews:
        raise HTTPException(status_code=404, detail="Для товара ещё нет проанализированных отзывов")
    try:
        return await product_report(product_id, reviews)
    except KnowledgeServiceUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

