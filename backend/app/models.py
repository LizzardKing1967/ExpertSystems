from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class ReviewInput(BaseModel):
    product_id: str = Field(min_length=1, max_length=100)
    product_name: str = Field(min_length=1, max_length=200)
    category: Literal["Одежда", "Электроника", "Товары для дома"] = "Одежда"
    text: str = Field(min_length=3, max_length=5000)
    rating: int = Field(ge=1, le=5)
    verified_purchase: bool = True
    author_age_days: int | None = Field(default=None, ge=0)
    author_reviews_total: int | None = Field(default=None, ge=0)


class AnalysisRecord(BaseModel):
    id: int
    created_at: datetime
    review: ReviewInput
    analysis: dict

