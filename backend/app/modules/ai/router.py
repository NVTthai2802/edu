import os
import tempfile

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.core.rbac import CurrentUserContext, get_current_user
from app.modules.ai.documents.extractor import compute_sha256, process_document
from app.modules.ai.documents.summarizer import summarize_text
from app.modules.ai.schemas import (
    DocumentSummaryRequest,
    EvaluateReadingRequest,
    VisionRecognizeRequest,
)
from app.modules.ai.speech.reading_evaluator import evaluate_reading
from app.modules.ai.vision.onnx_recognizer import get_models_status, recognize_from_image

router = APIRouter(prefix="/api/v1/ai", tags=["AI Lai Engine"])


@router.get("/models/status")
async def models_status():
    return {"models": get_models_status()}


@router.post("/vision/recognize")
async def recognize_vision(
    payload: VisionRecognizeRequest,
    _: CurrentUserContext = Depends(get_current_user),
):
    return recognize_from_image(payload.model_key, payload.image)


@router.post("/speech/evaluate-reading")
async def evaluate_reading_endpoint(
    payload: EvaluateReadingRequest,
    _: CurrentUserContext = Depends(get_current_user),
):
    return evaluate_reading(payload.reference_text, payload.spoken_text)


@router.post("/documents/extract")
async def extract_document_endpoint(
    file: UploadFile = File(...),
    _: CurrentUserContext = Depends(get_current_user),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Thiếu tên tệp tải lên.")

    raw_bytes = await file.read()
    file_sha256 = compute_sha256(raw_bytes)
    suffix = os.path.splitext(file.filename)[1].lower()

    fd, temp_path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw_bytes)
        result = process_document(temp_path, file.filename)
        result["file_sha256"] = file_sha256
        result["filename"] = file.filename
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@router.post("/documents/summarize")
async def summarize_document_endpoint(
    payload: DocumentSummaryRequest,
    _: CurrentUserContext = Depends(get_current_user),
):
    return summarize_text(
        payload.text,
        ratio=payload.ratio,
        max_sentences=payload.max_sentences,
    )
