import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.rules_engine import (
    check_application_readiness,
    evaluate_eligibility,
    get_service_by_id,
    list_services_summary,
    load_catalog,
)
from backend.ai_agent import generate_citizen_guidance, triage_citizen_query
from backend.ocr_processor import process_uploaded_document

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "audit.db"

MAX_UPLOAD_BYTES = 5 * 1024 * 1024


def init_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            service_id TEXT NOT NULL,
            overall_status TEXT NOT NULL,
            ready_for_submission INTEGER NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def log_audit_event(service_id: str, overall_status: str, ready: bool) -> None:
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "INSERT INTO audit_logs (timestamp, service_id, overall_status, ready_for_submission) VALUES (?, ?, ?, ?)",
            (datetime.now(timezone.utc).isoformat(), service_id, overall_status, int(ready)),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


init_db()

app = FastAPI(
    title="PrajaAI â€” AI Government Office Assistant",
    description="Preliminary citizen eligibility, document OCR verification, and readiness assistant.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TriageRequest(BaseModel):
    query: str
    preferred_language: Optional[str] = None


class EligibilityRequest(BaseModel):
    service_id: str
    answers: Dict[str, Any]


class ReadinessRequest(BaseModel):
    service_id: str
    answers: Dict[str, Any]
    uploaded_docs: List[Dict[str, Any]] = []
    language: str = "en"


@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    return {"status": "ok", "service": "PrajaAI Backend"}


@app.get("/api/services")
def get_services() -> Dict[str, Any]:
    catalog = load_catalog()
    return {
        "metadata": catalog.get("catalog_metadata", {}),
        "services": list_services_summary(),
    }


@app.get("/api/services/{service_id}")
def get_service_detail(service_id: str) -> Dict[str, Any]:
    service = get_service_by_id(service_id)
    if not service:
        raise HTTPException(status_code=404, detail=f"Service '{service_id}' not found.")
    return service


@app.post("/api/triage")
def run_triage(req: TriageRequest) -> Dict[str, Any]:
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
    return triage_citizen_query(req.query, req.preferred_language)


@app.post("/api/check-eligibility")
def run_eligibility(req: EligibilityRequest) -> Dict[str, Any]:
    return evaluate_eligibility(req.service_id, req.answers)


@app.post("/api/process-document")
async def upload_and_process_doc(
    doc_id: str = Form(...),
    doc_label: str = Form(...),
    file: UploadFile = File(...),
) -> Dict[str, Any]:
    filename = file.filename or ""
    extension = Path(filename).suffix.lower()

    allowed_extensions = {".png", ".jpg", ".jpeg"}

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Upload PNG, JPG, or JPEG images only.",
        )

    file_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()

    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="File is too large. Maximum upload size is 5 MB.",
        )

    is_png = file_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    is_jpeg = file_bytes.startswith(b"\xff\xd8\xff")

    if extension == ".png" and not is_png:
        raise HTTPException(
            status_code=415,
            detail="File content does not match the PNG extension.",
        )

    if extension in {".jpg", ".jpeg"} and not is_jpeg:
        raise HTTPException(
            status_code=415,
            detail="File content does not match the JPEG extension.",
        )

    result = process_uploaded_document(file_bytes, doc_id, doc_label)

    if result.get("error"):
        if "25-megapixel limit" in result["error"]:
            raise HTTPException(
                status_code=413,
                detail="Image dimensions exceed the 25-megapixel limit.",
            )
        raise HTTPException(
            status_code=415,
            detail="Invalid or unreadable image file.",
        )

    return result


@app.post("/api/readiness-report")
def create_readiness_report(req: ReadinessRequest) -> Dict[str, Any]:
    report = check_application_readiness(req.service_id, req.answers, req.uploaded_docs)
    (Path(__file__).resolve().parent.parent / "debug_language.txt").write_text(req.language, encoding="utf-8")
    guidance = generate_citizen_guidance(report, req.language)
    report["citizen_guidance"] = guidance
    log_audit_event(
        req.service_id,
        report.get("overall_status", "UNKNOWN"),
        bool(report.get("ready_for_submission", False)),
    )
    return report

