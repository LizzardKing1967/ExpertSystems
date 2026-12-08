from pydantic import BaseModel, Field


class PredictionRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class PredictionResponse(BaseModel):
    predicted_rating: float = Field(ge=1, le=5)
    rating_class: str
    confidence: float = Field(ge=0, le=1)
    model_name: str
    model_version: str


class BatchPredictionRequest(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=500)
