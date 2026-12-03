"""AI module Pydantic schemas (Wave 0 + Wave 1 Hybrid AI)."""
from datetime import date
import uuid

from pydantic import BaseModel, Field


class VisionRecognizeRequest(BaseModel):
    model_key: str = Field(default="number", pattern=r"^(number|shape|letter|object)$")
    image: str = Field(..., min_length=16, description="Base64 encoded image")


class GradeNotebookRequest(BaseModel):
    student_id: uuid.UUID | None = None
    activity_id: uuid.UUID | None = None
    image: str = Field(..., min_length=16, description="Base64 encoded notebook snapshot")
    expected_expression: str | None = None


class GenerateLessonPlanJobRequest(BaseModel):
    lesson_id: uuid.UUID | None = None
    title: str | None = None
    source_text: str = Field(default="")
    file_sha256: str | None = None


class GenerateActivitiesJobRequest(BaseModel):
    kc_id: uuid.UUID
    lesson_id: uuid.UUID | None = None
    template_type: str = "multiple_choice"
    source_text: str = Field(default="")
    file_sha256: str | None = None


class GenerateClassPlansRequest(BaseModel):
    class_id: uuid.UUID
    week_start_date: date | None = None


class EvaluateReadingRequest(BaseModel):
    reference_text: str = Field(..., min_length=1)
    spoken_text: str = Field(default="")


class DocumentSummaryRequest(BaseModel):
    text: str = Field(default="")
    ratio: float = Field(default=0.35, ge=0.1, le=0.9)
    max_sentences: int = Field(default=5, ge=1, le=20)
