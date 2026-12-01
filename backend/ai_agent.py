import os
import re
import json
import time
from pathlib import Path
from typing import Any, Dict, Optional
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

from backend.rules_engine import list_services_summary

ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

MODEL_CANDIDATES = ["gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash"]


class TriageResult(BaseModel):
    detected_language: str = Field(
        description="Language of the user's input query: strictly 'en' ONLY if written in English, 'te' ONLY if written in Telugu, 'hi' ONLY if written in Hindi, or 'unsupported' if written in ANY other language."
    )
    matched_service_id: str = Field(
        description="One of: 'income_certificate', 'senior_citizen_pension', 'post_matric_scholarship', or 'unsupported' if no catalog service matches."
    )
    confidence: float = Field(description="Confidence score between 0.0 and 1.0")
    extracted_applicant_name: Optional[str] = Field(default=None, description="Applicant full name if mentioned, else null")
    extracted_age: Optional[int] = Field(default=None, description="Applicant age in years if mentioned, else null")
    extracted_is_resident: Optional[bool] = Field(default=None, description="True/False if residency is mentioned, else null")
    extracted_annual_family_income: Optional[float] = Field(default=None, description="Annual family income in INR if mentioned, else null")
    extracted_is_enrolled: Optional[bool] = Field(default=None, description="True/False if student enrollment is mentioned, else null")
    extracted_previous_exam_percentage: Optional[float] = Field(default=None, description="Last exam percentage if mentioned, else null")
    is_asking_for_official_approval: bool = Field(
        description="True if user asks whether PrajaAI has officially approved their application or issued a certificate."
    )
    citizen_friendly_summary: str = Field(
        description="Short 2-sentence explanation. If detected_language is 'unsupported', politely state in English that PrajaAI currently supports English, Telugu, and Hindi only. Otherwise respond in the user's language."
    )


class ExtractedDocFields(BaseModel):
    applicant_name: Optional[str] = Field(default=None, description="Full name on document, or null if not present")
    dob_or_age: Optional[str] = Field(default=None, description="Date of birth or age shown on document, or null")
    annual_income: Optional[float] = Field(default=None, description="Numeric annual income in INR if shown, or null")
    address: Optional[str] = Field(default=None, description="Residential address if shown, or null")
    exam_percentage: Optional[float] = Field(default=None, description="Exam percentage if shown, or null")
    institution_name: Optional[str] = Field(default=None, description="School or college name if shown, or null")
    is_document_legible: bool = Field(description="False if OCR text is gibberish, empty, or too unclear to trust")


def _get_client() -> Optional[genai.Client]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "YOUR_ACTUAL_KEY_HERE":
        return None
    return genai.Client(api_key=api_key)


def _generate_with_fallback_models(client: genai.Client, contents: str, config: types.GenerateContentConfig) -> str:
    last_err = None
    for model_name in MODEL_CANDIDATES:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )
            return resp.text
        except Exception as e:
            last_err = e
            err_msg = str(e).lower()
            if "429" in err_msg or "resource_exhausted" in err_msg or "quota" in err_msg or "not_found" in err_msg:
                continue
            raise
    raise last_err


def _check_approval_intent(text: str) -> bool:
    q = text.lower()
    triggers = [
        "officially approved",
        "approved my",
        "is my application approved",
        "issue certificate",
        "issued my certificate",
        "official approval",
    ]
    return any(t in q for t in triggers)


def _detect_obvious_unsupported_lang(text: str) -> bool:
    q = text.lower()
    non_supported_markers = ["bonjour", "je voudrais", "s'il vous", "hola", "quiero", "gracias", "guten tag", "danke"]
    return any(m in q for m in non_supported_markers)


def _local_multilingual_triage(user_query: str, approval_flag: bool) -> Dict[str, Any]:
    q = user_query.strip()
    ql = q.lower()

    # Detect script/language
    if any("\u0c00" <= ch <= "\u0c7f" for ch in q):
        lang = "te"
    elif any("\u0900" <= ch <= "\u097f" for ch in q):
        lang = "hi"
    else:
        lang = "en"

    # Match service
    service_id = "unsupported"
    if any(k in ql for k in ["pension", "old age", "senior citizen"]) or any(k in q for k in ["పెన్షన్", "వృద్ధాప్య", "पेंशन", "वृद्धावस्था"]):
        service_id = "senior_citizen_pension"
    elif any(k in ql for k in ["scholarship", "student", "post-matric"]) or any(k in q for k in ["ఉపకార వేతనం", "స్కాలర్‌షిప్", "छात्रवृत्ति"]):
        service_id = "post_matric_scholarship"
    elif any(k in ql for k in ["income certificate", "income"]) or any(k in q for k in ["ఆదాయ", "आय प्रमाण", "आय"]):
        service_id = "income_certificate"

    # Extract numbers
    extracted: Dict[str, Any] = {}
    age_m = re.search(r"(?:age\s*(?:is)?|వయస్సు|उम्र)\s*[:\-]?\s*(\d{1,3})|(\d{1,3})\s*(?:years old|సంవత్సరాలు|साल)", q, re.IGNORECASE)
    if age_m:
        extracted["age"] = int(age_m.group(1) or age_m.group(2))

    inc_m = re.search(r"(?:income|ఆదాయం|आय)[^\d]{0,15}(\d[\d,]{3,8})", q, re.IGNORECASE)
    if inc_m:
        extracted["annual_family_income"] = float(inc_m.group(1).replace(",", ""))

    pct_m = re.search(r"(\d{2,3}(?:\.\d+)?)\s*%", q)
    if pct_m:
        extracted["previous_exam_percentage"] = float(pct_m.group(1))

    if any(k in ql for k in ["permanent resident", "resident"]) or any(k in q for k in ["శాశ్వత నివాసి", "निवासी"]):
        extracted["is_resident"] = True
    if any(k in ql for k in ["college student", "enrolled", "studying"]) or any(k in q for k in ["छात्र", "విద్యార్థి"]):
        extracted["is_enrolled"] = True

    summaries = {
        "te": "మీ అభ్యర్థన ఆధారంగా సంబంధిత ప్రభుత్వ సేవ గుర్తించబడింది మరియు మీ వివరాల నమోదు పూర్తయింది.",
        "hi": "आपके अनुरोध के आधार पर संबंधित सरकारी सेवा की पहचान कर ली गई है और विवरण भर दिए गए हैं।",
        "en": f"Matched service '{service_id}' from the verified catalog and extracted your stated details.",
    }
    if service_id == "unsupported":
        summaries["en"] = "This request does not match a currently supported service in PrajaAI's catalog."

    return {
        "detected_language": lang,
        "matched_service_id": service_id,
        "confidence": 0.95 if service_id != "unsupported" else 0.4,
        "extracted_answers": extracted,
        "is_asking_for_official_approval": approval_flag,
        "citizen_friendly_summary": summaries.get(lang, summaries["en"]),
    }


def triage_citizen_query(user_query: str, preferred_language: Optional[str] = None) -> Dict[str, Any]:
    services = list_services_summary()
    approval_flag = _check_approval_intent(user_query)

    if _detect_obvious_unsupported_lang(user_query):
        return {
            "detected_language": "unsupported",
            "matched_service_id": "unsupported",
            "confidence": 1.0,
            "extracted_answers": {},
            "is_asking_for_official_approval": approval_flag,
            "citizen_friendly_summary": "PrajaAI currently supports English, Telugu, and Hindi only. Please ask your question in one of these three languages.",
        }

    client = _get_client()
    if not client:
        return _local_multilingual_triage(user_query, approval_flag)

    system_prompt = (
        "You are PrajaAI's Intake & Triage Agent for an Indian Government Office Assistant.\n"
        "Supported languages: English ('en'), Telugu ('te'), Hindi ('hi').\n"
        "CRITICAL LANGUAGE RULE: Inspect the language of the user's input text. If the user wrote in French, Spanish, Tamil, Kannada, or any language other than English, Telugu, or Hindi, you MUST set detected_language='unsupported' and explain in English that only English, Telugu, and Hindi are supported.\n"
        "Supported services in catalog:\n"
        f"{json.dumps(services, indent=2)}\n\n"
        "Rules:\n"
        "1. Match the citizen's request ONLY to one of the supported service_ids above, or return 'unsupported'.\n"
        "2. Extract any explicitly stated numbers or facts (age, annual income in INR, exam percentage, residency, enrollment, name). Never guess unstated values.\n"
        "3. If the citizen asks whether their application is officially approved or if PrajaAI issues certificates, set is_asking_for_official_approval=True and clearly state in citizen_friendly_summary that PrajaAI is a preliminary readiness assistant and cannot grant official government approval."
    )

    try:
        raw_json = _generate_with_fallback_models(
            client,
            user_query,
            types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                response_schema=TriageResult,
                temperature=0.0,
            ),
        )
        parsed = TriageResult.model_validate_json(raw_json)

        extracted_answers: Dict[str, Any] = {}
        if parsed.extracted_applicant_name is not None:
            extracted_answers["applicant_name"] = parsed.extracted_applicant_name
        if parsed.extracted_age is not None:
            extracted_answers["age"] = parsed.extracted_age
        if parsed.extracted_is_resident is not None:
            extracted_answers["is_resident"] = parsed.extracted_is_resident
        if parsed.extracted_annual_family_income is not None:
            extracted_answers["annual_family_income"] = parsed.extracted_annual_family_income
        if parsed.extracted_is_enrolled is not None:
            extracted_answers["is_enrolled"] = parsed.extracted_is_enrolled
        if parsed.extracted_previous_exam_percentage is not None:
            extracted_answers["previous_exam_percentage"] = parsed.extracted_previous_exam_percentage

        return {
            "detected_language": parsed.detected_language,
            "matched_service_id": parsed.matched_service_id,
            "confidence": parsed.confidence,
            "extracted_answers": extracted_answers,
            "is_asking_for_official_approval": parsed.is_asking_for_official_approval or approval_flag,
            "citizen_friendly_summary": parsed.citizen_friendly_summary,
        }
    except Exception:
        return _local_multilingual_triage(user_query, approval_flag)


def _deterministic_kv_parse(raw_ocr_text: str) -> Dict[str, Any]:
    fields: Dict[str, Any] = {}
    name_m = re.search(r"(?:Applicant\s*Name|Name)\s*[:\-]\s*([A-Za-z][A-Za-z\s\.]{1,50})", raw_ocr_text, re.IGNORECASE)
    if name_m:
        fields["applicant_name"] = name_m.group(1).strip().splitlines()[0].strip()

    dob_m = re.search(r"(?:Date\s*of\s*Birth|DOB|Age)\s*[:\-]\s*([^\n]+)", raw_ocr_text, re.IGNORECASE)
    if dob_m:
        fields["dob_or_age"] = dob_m.group(1).strip()

    inc_m = re.search(
        r"(?:Annual\s*Income|Family\s*Income|Income)\s*[:\-]\s*(?:Rs\.?|INR)?\s*([0-9,]+(?:\.[0-9]+)?)",
        raw_ocr_text,
        re.IGNORECASE,
    )
    if inc_m:
        try:
            fields["annual_income"] = float(inc_m.group(1).replace(",", ""))
        except ValueError:
            pass

    addr_m = re.search(r"(?:Address)\s*[:\-]\s*([^\n]+)", raw_ocr_text, re.IGNORECASE)
    if addr_m:
        fields["address"] = addr_m.group(1).strip()

    pct_m = re.search(r"(?:Percentage|Marks|Score)\s*[:\-]\s*([0-9]+(?:\.[0-9]+)?)\s*%?", raw_ocr_text, re.IGNORECASE)
    if pct_m:
        try:
            fields["exam_percentage"] = float(pct_m.group(1))
        except ValueError:
            pass

    inst_m = re.search(r"(?:Institution|College|School|University)\s*[:\-]\s*([^\n]+)", raw_ocr_text, re.IGNORECASE)
    if inst_m:
        fields["institution_name"] = inst_m.group(1).strip()

    return fields


def extract_fields_from_ocr(raw_ocr_text: str, doc_type: str) -> Dict[str, Any]:
    if not raw_ocr_text or len(raw_ocr_text.strip()) < 8:
        return {"extracted_fields": {}, "is_document_legible": False}

    det_fields = _deterministic_kv_parse(raw_ocr_text)
    if det_fields:
        return {"extracted_fields": det_fields, "is_document_legible": True}

    client = _get_client()
    if not client:
        return {"extracted_fields": {"raw_preview": raw_ocr_text[:120]}, "is_document_legible": True}

    prompt = (
        f"Document category expected: {doc_type}\n"
        f"Raw OCR text:\n---\n{raw_ocr_text}\n---\n"
        "Extract only clearly visible fields into the JSON schema. Do NOT invent or guess missing values. "
        "Convert numeric income (e.g. 'Rs. 1,80,000/-') to a clean float (180000.0). "
        "Set is_document_legible=False if the OCR text is garbled or unreadable."
    )

    try:
        raw_json = _generate_with_fallback_models(
            client,
            prompt,
            types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ExtractedDocFields,
                temperature=0.0,
            ),
        )
        parsed = ExtractedDocFields.model_validate_json(raw_json)
        data = parsed.model_dump()
        legible = data.pop("is_document_legible")
        cleaned = {k: v for k, v in data.items() if v is not None}
        return {"extracted_fields": cleaned, "is_document_legible": legible}
    except Exception:
        return {"extracted_fields": {}, "is_document_legible": False}


def _local_guidance_fallback(readiness_report: Dict[str, Any], rule_ids: list[str]) -> str:
    status = readiness_report.get("overall_status", "PRELIMINARY_CHECK")
    missing = readiness_report.get("missing_documents", [])
    mismatches = readiness_report.get("mismatches", [])
    lines = [
        f"Preliminary Readiness Status: {status}",
        f"Verified Rules Evaluated: {', '.join(rule_ids) if rule_ids else 'Catalog Rules'}",
    ]
    if mismatches:
        lines.append("Action Required — Resolve Document Mismatches:")
        for m in mismatches:
            lines.append(f"- {m.get('document')}: {m.get('issue')} (Form: {m.get('form_value')} vs Document: {m.get('document_value')})")
    if missing:
        lines.append(f"Missing Supporting Documents: {', '.join(missing)}")
    if not mismatches and not missing and status == "READY_FOR_OFFICIAL_SUBMISSION":
        lines.append("All preliminary eligibility criteria and required documents passed verification.")
    lines.append(
        "Disclaimer: PrajaAI provides preliminary readiness guidance only and does not officially approve applications or issue certificates."
    )
    return "\n".join(lines)


def generate_citizen_guidance(readiness_report: Dict[str, Any], language: str = "en") -> str:
    lang_map = {"en": "English", "te": "Telugu", "hi": "Hindi"}
    target_lang = lang_map.get(language, "English")
    rules = readiness_report.get("rule_results") or readiness_report.get("eligibility", {}).get("rule_results", [])
    rule_ids = [r["rule_id"] for r in rules if "rule_id" in r]
    client = _get_client()

    if not client:
        return _local_guidance_fallback(readiness_report, rule_ids)

    prompt = (
        f"Write a clear, helpful citizen guidance summary in {target_lang} based strictly on this verified readiness report:\n"
        f"{json.dumps(readiness_report, indent=2)}\n\n"
        "Strict rules:\n"
        "1. Do NOT invent any rules, amounts, or documents not in the JSON above.\n"
        "2. Cite the exact rule_ids (e.g., INC-R1, PEN-R2) when explaining eligibility.\n"
        "3. Clearly list any missing documents, document mismatches, or unclear scans that need fixing.\n"
        "4. End with a clear note that PrajaAI provides preliminary guidance only and does not officially approve applications or issue certificates."
    )

    try:
        text = _generate_with_fallback_models(
            client,
            prompt,
            types.GenerateContentConfig(temperature=0.2),
        ).strip()
        missing_cites = [rid for rid in rule_ids if rid not in text]
        if missing_cites and rule_ids:
            text += f"\n\nVerified Rules Checked: {', '.join(rule_ids)}."
        return text
    except Exception:
        return _local_guidance_fallback(readiness_report, rule_ids)