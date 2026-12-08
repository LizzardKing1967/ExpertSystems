from typing import Any
from typing import Literal
from pydantic import BaseModel, Field


class MLPrediction(BaseModel):
    predicted_rating: float = Field(ge=1, le=5)
    rating_class: str
    confidence: float = Field(ge=0, le=1)
    model_name: str
    model_version: str


class ReviewInput(BaseModel):
    product_id: str
    product_name: str
    category: Literal["Одежда", "Электроника", "Товары для дома"] = "Одежда"
    text: str
    rating: int = Field(ge=1, le=5)
    verified_purchase: bool = True
    author_age_days: int | None = Field(default=None, ge=0)
    author_reviews_total: int | None = Field(default=None, ge=0)
    ml_prediction: MLPrediction | None = None


class RuleCreate(BaseModel):
    rule_id: str = Field(pattern=r"^[A-ZА-ЯЁ0-9-]+$")
    name: str
    group_name: str
    condition: dict[str, Any]
    conclusion: dict[str, Any]
    cf: float = Field(ge=0, le=1)
    priority: int = Field(default=100, ge=1)
    explanation: str
    enabled: bool = True


class RuleUpdate(BaseModel):
    name: str | None = None
    condition: dict[str, Any] | None = None
    conclusion: dict[str, Any] | None = None
    cf: float | None = Field(default=None, ge=0, le=1)
    priority: int | None = Field(default=None, ge=1)
    explanation: str | None = None
    enabled: bool | None = None


class ProductReportInput(BaseModel):
    product_id: str
    reviews: list[dict]


class BatchAnalyzeInput(BaseModel):
    reviews: list[ReviewInput] = Field(min_length=1, max_length=500)

