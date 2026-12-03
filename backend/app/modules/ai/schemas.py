"""AI module Pydantic schemas."""
from pydantic import BaseModel, Field


class VisionRecognizeRequest(BaseModel):
    model_key: str = Field(default="number", pattern=r"^(number|shape|letter|object)$")
    image: str = Field(..., min_length=16, description="Base64 encoded image (with or without data URL prefix)")


class EvaluateReadingRequest(BaseModel):
    reference_text: str = Field(..., min_length=1)
    spoken_text: str = Field(default="")


class DocumentSummaryRequest(BaseModel):
    text: str = Field(default="")
    ratio: float = Field(default=0.35, ge=0.1, le=0.9)
    max_sentences: int = Field(default=5, ge=1, le=20)
