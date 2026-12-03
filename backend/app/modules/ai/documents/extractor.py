"""Upgraded Document Extractor (PDF/DOCX/PPTX + Image/Scanned PDF Vision flag) from Do-an-co-so."""
import hashlib
from pathlib import Path
from typing import Any

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".webp"}
DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".doc", ".pptx", ".ppt"}


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_text_from_pdf(file_path: str) -> dict[str, Any]:
    import pdfplumber

    pages: list[dict[str, Any]] = []
    scanned_pages: list[int] = []
    with pdfplumber.open(file_path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = (page.extract_text() or "").strip()
            pages.append({"page": i + 1, "text": text})
            if not text:
                scanned_pages.append(i + 1)

    full_text = "\n\n".join(p["text"] for p in pages if p["text"])
    needs_vision_ocr = len(pages) > 0 and (len(scanned_pages) == len(pages) or not full_text.strip())
    return {
        "text": full_text,
        "pages": len(pages),
        "scanned_pages": scanned_pages,
        "file_type": "pdf",
        "needs_vision_ocr": needs_vision_ocr,
    }


def extract_text_from_docx(file_path: str) -> dict[str, Any]:
    from docx import Document

    doc = Document(file_path)
    paragraphs: list[str] = []
    for para in doc.paragraphs:
        if para.text.strip():
            paragraphs.append(para.text.strip())

    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                paragraphs.append(row_text)

    return {
        "text": "\n".join(paragraphs),
        "pages": 1,
        "scanned_pages": [],
        "file_type": "docx",
        "needs_vision_ocr": False,
    }


def extract_text_from_pptx(file_path: str) -> dict[str, Any]:
    from pptx import Presentation

    prs = Presentation(file_path)
    slides_text: list[str] = []
    for i, slide in enumerate(prs.slides):
        texts: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for paragraph in shape.text_frame.paragraphs:
                    text = paragraph.text.strip()
                    if text:
                        texts.append(text)
        if texts:
            slides_text.append(f"--- Slide {i + 1} ---\n" + "\n".join(texts))

    return {
        "text": "\n\n".join(slides_text),
        "pages": len(prs.slides),
        "scanned_pages": [],
        "file_type": "pptx",
        "needs_vision_ocr": False,
    }


def process_document(file_path: str, filename: str) -> dict[str, Any]:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    if ext in (".docx", ".doc"):
        return extract_text_from_docx(file_path)
    if ext in (".pptx", ".ppt"):
        return extract_text_from_pptx(file_path)
    if ext in IMAGE_EXTENSIONS:
        return {
            "text": "",
            "pages": 1,
            "scanned_pages": [1],
            "file_type": "image",
            "needs_vision_ocr": True,
        }
    raise ValueError(f"Định dạng tệp chưa được hỗ trợ: {ext}")
