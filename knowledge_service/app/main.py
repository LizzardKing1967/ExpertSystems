from contextlib import asynccontextmanager
from sqlite3 import IntegrityError

from fastapi import FastAPI, HTTPException

from .engine import analyze, build_product_report
from .knowledge_base import DEFAULT_ONTOLOGY
from .models import BatchAnalyzeInput, ProductReportInput, ReviewInput, RuleCreate, RuleUpdate
from .repository import create_rule, get_rule, initialize, list_rules, update_rule


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize()
    yield


app = FastAPI(title="Knowledge Base and Rules Service", version="0.1.0", lifespan=lifespan)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/ontology")
async def ontology() -> dict:
    return DEFAULT_ONTOLOGY


@app.get("/rules")
async def rules() -> list[dict]:
    return list_rules()


@app.post("/rules", status_code=201)
async def add_rule(rule: RuleCreate) -> dict:
    try:
        return create_rule(rule.model_dump())
    except IntegrityError as error:
        raise HTTPException(status_code=409, detail="Правило с таким ID уже существует") from error


@app.patch("/rules/{rule_id}")
async def edit_rule(rule_id: str, changes: RuleUpdate) -> dict:
    result = update_rule(rule_id, changes.model_dump(exclude_unset=True))
    if not result:
        raise HTTPException(status_code=404, detail="Правило не найдено")
    return result


@app.post("/analyze")
async def analyze_review(review: ReviewInput) -> dict:
    return analyze(review.model_dump(), list_rules(enabled_only=True))


@app.post("/analyze/batch")
async def analyze_batch(payload: BatchAnalyzeInput) -> list[dict]:
    rules = list_rules(enabled_only=True)
    return [analyze(review.model_dump(), rules) for review in payload.reviews]


@app.post("/reports/product")
async def product_report(payload: ProductReportInput) -> dict:
    return build_product_report(payload.product_id, payload.reviews)

