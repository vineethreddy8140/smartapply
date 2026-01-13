from __future__ import annotations

import io
from typing import Optional

import fitz  # pymupdf
from docx import Document


def _pdf_to_text(data: bytes) -> str:
    doc = fitz.open(stream=data, filetype="pdf")
    parts = []
    for page in doc:
        parts.append(page.get_text("text") or "")
    doc.close()
    return "\n".join(parts).strip()


def _docx_to_text(data: bytes) -> str:
    f = io.BytesIO(data)
    d = Document(f)
    parts = []
    for p in d.paragraphs:
        if p.text:
            parts.append(p.text)
    return "\n".join(parts).strip()


def extract_resume_text(filename: str, data: bytes) -> str:
    name = (filename or "").lower()

    if name.endswith(".pdf"):
        return _pdf_to_text(data)

    if name.endswith(".docx"):
        return _docx_to_text(data)

    # fallback: try pdf anyway
    try:
        return _pdf_to_text(data)
    except Exception:
        raise ValueError("Unsupported file type. Upload PDF or DOCX.")
