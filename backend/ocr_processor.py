import io
from typing import Any, Dict
from PIL import Image
import numpy as np
from rapidocr_onnxruntime import RapidOCR

from backend.ai_agent import extract_fields_from_ocr

_ocr_engine = RapidOCR()


def process_uploaded_document(file_bytes: bytes, doc_id: str, doc_label: str) -> Dict[str, Any]:
    """
    Processes an uploaded document image entirely in memory (no disk storage):
    1. Converts bytes to RGB numpy array via Pillow.
    2. Runs RapidOCR to extract raw lines and confidence scores.
    3. Uses Gemini structured extraction to parse key fields without inventing values.
    """
    try:
        image = Image.open(io.BytesIO(file_bytes))
        if image.width * image.height > 25_000_000:
            raise ValueError("Image dimensions exceed the 25-megapixel limit.")
        image.load()
        image = image.convert("RGB")
        img_array = np.array(image)
    except Exception as e:
        return {
            "doc_id": doc_id,
            "doc_label": doc_label,
            "raw_text": "",
            "confidence": 0.0,
            "extracted_fields": {},
            "is_legible": False,
            "error": f"Invalid or unreadable image file: {str(e)}",
        }

    result, _ = _ocr_engine(img_array)

    if not result:
        return {
            "doc_id": doc_id,
            "doc_label": doc_label,
            "raw_text": "",
            "confidence": 0.0,
            "extracted_fields": {},
            "is_legible": False,
        }

    lines = []
    confidences = []
    for item in result:
        # item format: [box_coords, text, confidence_score]
        text_line = str(item[1]).strip()
        score = float(item[2])
        if text_line:
            lines.append(text_line)
            confidences.append(score)

    raw_text = "\n".join(lines)
    avg_confidence = round(sum(confidences) / len(confidences), 3) if confidences else 0.0

    parsed = extract_fields_from_ocr(raw_text, doc_label)
    is_legible = bool(parsed.get("is_document_legible", False)) and avg_confidence >= 0.55

    return {
        "doc_id": doc_id,
        "doc_label": doc_label,
        "raw_text": raw_text,
        "confidence": avg_confidence if is_legible else min(avg_confidence, 0.45),
        "extracted_fields": parsed.get("extracted_fields", {}),
        "is_legible": is_legible,
    }