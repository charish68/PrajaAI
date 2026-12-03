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

MODEL_CANDIDATES = ["gemini-3.5-flash-lite"]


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
    return any(re.search(rf"\b{re.escape(m)}\b", q) for m in non_supported_markers)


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
    if any(k in ql for k in ["pension", "old age", "senior citizen"]) or any(k in q for k in ["à°ªà±†à°¨à±à°·à°¨à±", "à°µà±ƒà°¦à±à°§à°¾à°ªà±à°¯", "à¤ªà¥‡à¤‚à¤¶à¤¨", "à¤µà¥ƒà¤¦à¥à¤§à¤¾à¤µà¤¸à¥à¤¥à¤¾"]):
        service_id = "senior_citizen_pension"
    elif any(k in ql for k in ["scholarship", "student", "post-matric"]) or any(k in q for k in ["à°‰à°ªà°•à°¾à°° à°µà±‡à°¤à°¨à°‚", "à°¸à±à°•à°¾à°²à°°à±â€Œà°·à°¿à°ªà±", "à¤›à¤¾à¤¤à¥à¤°à¤µà¥ƒà¤¤à¥à¤¤à¤¿"]):
        service_id = "post_matric_scholarship"
    elif any(k in ql for k in ["income certificate", "income"]) or any(k in q for k in ["à°†à°¦à°¾à°¯", "à¤†à¤¯ à¤ªà¥à¤°à¤®à¤¾à¤£", "à¤†à¤¯"]):
        service_id = "income_certificate"

    # Extract numbers
    extracted: Dict[str, Any] = {}
    age_m = re.search(r"(?:age\s*(?:is)?|à°µà°¯à°¸à±à°¸à±|à¤‰à¤®à¥à¤°)\s*[:\-]?\s*(\d{1,3})|(\d{1,3})\s*(?:years old|à°¸à°‚à°µà°¤à±à°¸à°°à°¾à°²à±|à¤¸à¤¾à¤²)", q, re.IGNORECASE)
    if age_m:
        extracted["age"] = int(age_m.group(1) or age_m.group(2))

    inc_m = re.search(r"(?:income|à°†à°¦à°¾à°¯à°‚|à¤†à¤¯)[^\d]{0,15}(\d[\d,]{3,8})", q, re.IGNORECASE)
    if inc_m:
        extracted["annual_family_income"] = float(inc_m.group(1).replace(",", ""))

    pct_m = re.search(r"(\d{2,3}(?:\.\d+)?)\s*%", q)
    if pct_m:
        extracted["previous_exam_percentage"] = float(pct_m.group(1))

    if any(k in ql for k in ["permanent resident", "resident"]) or any(k in q for k in ["à°¶à°¾à°¶à±à°µà°¤ à°¨à°¿à°µà°¾à°¸à°¿", "à¤¨à¤¿à¤µà¤¾à¤¸à¥€"]):
        extracted["is_resident"] = True
    if any(k in ql for k in ["college student", "enrolled", "studying"]) or any(k in q for k in ["à¤›à¤¾à¤¤à¥à¤°", "à°µà°¿à°¦à±à°¯à°¾à°°à±à°¥à°¿"]):
        extracted["is_enrolled"] = True

    summaries = {
        "te": "à°®à±€ à°…à°­à±à°¯à°°à±à°¥à°¨ à°†à°§à°¾à°°à°‚à°—à°¾ à°¸à°‚à°¬à°‚à°§à°¿à°¤ à°ªà±à°°à°­à±à°¤à±à°µ à°¸à±‡à°µ à°—à±à°°à±à°¤à°¿à°‚à°šà°¬à°¡à°¿à°‚à°¦à°¿ à°®à°°à°¿à°¯à± à°®à±€ à°µà°¿à°µà°°à°¾à°² à°¨à°®à±‹à°¦à± à°ªà±‚à°°à±à°¤à°¯à°¿à°‚à°¦à°¿.",
        "hi": "à¤†à¤ªà¤•à¥‡ à¤…à¤¨à¥à¤°à¥‹à¤§ à¤•à¥‡ à¤†à¤§à¤¾à¤° à¤ªà¤° à¤¸à¤‚à¤¬à¤‚à¤§à¤¿à¤¤ à¤¸à¤°à¤•à¤¾à¤°à¥€ à¤¸à¥‡à¤µà¤¾ à¤•à¥€ à¤ªà¤¹à¤šà¤¾à¤¨ à¤•à¤° à¤²à¥€ à¤—à¤ˆ à¤¹à¥ˆ à¤”à¤° à¤µà¤¿à¤µà¤°à¤£ à¤­à¤° à¤¦à¤¿à¤ à¤—à¤ à¤¹à¥ˆà¤‚à¥¤",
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
        "CRITICAL LANGUAGE RULE: First identify the actual language of the user's message. English must always be classified as 'en', Telugu as 'te', and Hindi as 'hi'. Only classify as 'unsupported' when the message is genuinely written in another language. Do not classify English as unsupported because of technical words, scheme names, Indian place names, or mixed English terminology.\n"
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


def _local_guidance_fallback(
    readiness_report: Dict[str, Any],
    rule_ids: list[str],
    language: str = "en",
) -> str:
    status = readiness_report.get("overall_status", "PRELIMINARY_CHECK")
    missing = readiness_report.get("missing_documents", [])
    mismatches = readiness_report.get("mismatches", [])
    unclear = readiness_report.get("unclear_documents", [])
    doc_checks = readiness_report.get("document_checks", [])

    status_labels = {
        "te": {
            "PRELIMINARILY_COMPLETE_NEEDS_OFFICIAL_REVIEW": "ప్రాథమిక తనిఖీలు పూర్తయ్యాయి — అధికారిక పరిశీలన అవసరం",
            "MISMATCH_DETECTED_NEEDS_CORRECTION": "పత్రాల్లో తేడా గుర్తించబడింది — సరిచేయాలి",
            "INCOMPLETE_DOCUMENTS": "అవసరమైన పత్రాలు లేవు",
            "UNCLEAR_DOCUMENT_NEEDS_HUMAN_REVIEW": "పత్రానికి మానవ పరిశీలన అవసరం",
            "INCOMPLETE_ELIGIBILITY_INPUTS": "అర్హత సమాచారం అసంపూర్ణంగా ఉంది",
            "CRITERIA_NOT_MET_BASED_ON_ANSWERS": "కొన్ని అర్హత ప్రమాణాలు నెరవేరలేదు",
            "GUIDANCE_AND_DOCUMENT_REVIEW": "మార్గదర్శకం మరియు పత్రాల పరిశీలన అవసరం",
        },
        "hi": {
            "PRELIMINARILY_COMPLETE_NEEDS_OFFICIAL_REVIEW": "प्रारंभिक जाँच पूरी — आधिकारिक समीक्षा आवश्यक",
            "MISMATCH_DETECTED_NEEDS_CORRECTION": "दस्तावेज़ों में अंतर मिला — सुधार आवश्यक",
            "INCOMPLETE_DOCUMENTS": "आवश्यक दस्तावेज़ उपलब्ध नहीं हैं",
            "UNCLEAR_DOCUMENT_NEEDS_HUMAN_REVIEW": "दस्तावेज़ की मानवीय समीक्षा आवश्यक",
            "INCOMPLETE_ELIGIBILITY_INPUTS": "पात्रता की जानकारी अधूरी है",
            "CRITERIA_NOT_MET_BASED_ON_ANSWERS": "कुछ पात्रता मानदंड पूरे नहीं हुए",
            "GUIDANCE_AND_DOCUMENT_REVIEW": "मार्गदर्शन और दस्तावेज़ समीक्षा आवश्यक",
        },
    }
    display_status = status_labels.get(language, {}).get(status, status)

    extracted = [
        doc.get("name", "Document")
        for doc in doc_checks
        if doc.get("status") == "OCR_EXTRACTED_NEEDS_REVIEW"
    ]

    translations = {
        "en": {
            "title": "Preliminary Citizen Guidance",
            "status": "Readiness Status",
            "rules": "Verified Rules Evaluated",
            "action": "Action Required - Resolve Document Mismatches",
            "missing": "Missing Supporting Documents",
            "extraction": "Document Extraction Results",
            "ocr_note": "OCR extracted information from these documents. This does not authenticate them or confirm their official validity:",
            "extracted_note": "Extraction completed; official verification required.",
            "human": "Documents Requiring Human Review",
            "complete": "All preliminary checks are complete. The application may proceed to official review. This is not official approval or submission.",
            "notice": "Important Notice",
            "disclaimer": "PrajaAI provides preliminary readiness guidance only. OCR extraction does not authenticate documents. It does not officially approve applications, submit applications, or issue certificates. Final verification rests with the competent government authority.",
            "form": "Form",
            "document": "Document",
            "vs": "vs",
            "review": "Please review this mismatch.",
        },
        "te": {
            "title": "పౌరులకు ప్రాథమిక మార్గదర్శకం",
            "status": "సిద్ధత స్థితి",
            "rules": "పరిశీలించిన నియమాలు",
            "action": "చర్య అవసరం - పత్రాల్లోని తేడాలను సరిచేయండి",
            "missing": "లేని అవసరమైన పత్రాలు",
            "extraction": "పత్రాల నుండి సమాచార సేకరణ ఫలితాలు",
            "ocr_note": "ఈ పత్రాల నుండి OCR సమాచారం సేకరించింది. ఇది పత్రాల ప్రామాణికతను లేదా అధికారిక చెల్లుబాటును నిర్ధారించదు:",
            "extracted_note": "సమాచార సేకరణ పూర్తయింది; అధికారిక ధృవీకరణ అవసరం.",
            "human": "మానవ పరిశీలన అవసరమైన పత్రాలు",
            "complete": "అన్ని ప్రాథమిక తనిఖీలు పూర్తయ్యాయి. దరఖాస్తును అధికారిక పరిశీలనకు పంపవచ్చు. ఇది అధికారిక ఆమోదం లేదా సమర్పణ కాదు.",
            "notice": "ముఖ్యమైన గమనిక",
            "disclaimer": "PrajaAI ప్రాథమిక సిద్ధత మార్గదర్శకత్వాన్ని మాత్రమే అందిస్తుంది. OCR ద్వారా సమాచార సేకరణ పత్రాల ప్రామాణికతను నిర్ధారించదు. ఇది దరఖాస్తులను అధికారికంగా ఆమోదించదు, సమర్పించదు లేదా ధృవపత్రాలను జారీ చేయదు. తుది ధృవీకరణ సంబంధిత ప్రభుత్వ అధికార సంస్థ పరిధిలో ఉంటుంది.",
            "form": "ఫారమ్‌లోని విలువ",
            "document": "పత్రంలోని విలువ",
            "vs": "మరియు",
            "review": "ఈ వ్యత్యాసాన్ని పరిశీలించండి.",
        },
        "hi": {
            "title": "नागरिकों के लिए प्रारंभिक मार्गदर्शन",
            "status": "तैयारी की स्थिति",
            "rules": "जाँचे गए नियम",
            "action": "कार्रवाई आवश्यक - दस्तावेज़ों की विसंगतियाँ ठीक करें",
            "missing": "गुम आवश्यक दस्तावेज़",
            "extraction": "दस्तावेज़ से जानकारी निकालने के परिणाम",
            "ocr_note": "OCR ने इन दस्तावेज़ों से जानकारी निकाली है। इससे दस्तावेज़ों की प्रामाणिकता या आधिकारिक वैधता प्रमाणित नहीं होती:",
            "extracted_note": "जानकारी निकालने की प्रक्रिया पूरी हुई; आधिकारिक सत्यापन आवश्यक है।",
            "human": "मानवीय समीक्षा आवश्यक दस्तावेज़",
            "complete": "सभी प्रारंभिक जाँच पूरी हो गई हैं। आवेदन आधिकारिक समीक्षा के लिए आगे बढ़ सकता है। यह आधिकारिक स्वीकृति या आवेदन जमा करना नहीं है।",
            "notice": "महत्वपूर्ण सूचना",
            "disclaimer": "PrajaAI केवल प्रारंभिक तैयारी संबंधी मार्गदर्शन प्रदान करता है। OCR द्वारा जानकारी निकालना दस्तावेज़ों को प्रमाणित नहीं करता। यह आवेदनों को आधिकारिक रूप से स्वीकृत या जमा नहीं करता और प्रमाणपत्र जारी नहीं करता। अंतिम सत्यापन सक्षम सरकारी प्राधिकरण द्वारा किया जाएगा।",
            "form": "फ़ॉर्म का मान",
            "document": "दस्तावेज़ का मान",
            "vs": "बनाम",
            "review": "कृपया इस विसंगति की जाँच करें।",
        },
    }

    t = translations.get(language, translations["en"])

    field_labels = {
        "te": {
            "applicant_name": "దరఖాస్తుదారుని పేరు",
            "annual_family_income": "కుటుంబ వార్షిక ఆదాయం",
            "age": "వయస్సు",
        },
        "hi": {
            "applicant_name": "आवेदक का नाम",
            "annual_family_income": "परिवार की वार्षिक आय",
            "age": "आयु",
        },
    }

    issue_labels = {
        "te": {
            "Applicant name on form does not match uploaded document.": "ఫారమ్‌లోని దరఖాస్తుదారుని పేరు అప్‌లోడ్ చేసిన పత్రంలోని పేరుతో సరిపోలడం లేదు.",
            "Declared annual income conflicts with document income figure.": "ప్రకటించిన వార్షిక ఆదాయం పత్రంలోని ఆదాయ వివరాలతో సరిపోలడం లేదు.",
            "Applicant age entered in the form does not match the age calculated from the date of birth on the document.": "ఫారమ్‌లో పేర్కొన్న వయస్సు పత్రంలోని పుట్టిన తేదీ ఆధారంగా లెక్కించిన వయస్సుతో సరిపోలడం లేదు.",
        },
        "hi": {
            "Applicant name on form does not match uploaded document.": "फ़ॉर्म में दिया गया आवेदक का नाम अपलोड किए गए दस्तावेज़ के नाम से मेल नहीं खाता।",
            "Declared annual income conflicts with document income figure.": "घोषित वार्षिक आय दस्तावेज़ में दी गई आय से मेल नहीं खाती।",
            "Applicant age entered in the form does not match the age calculated from the date of birth on the document.": "फ़ॉर्म में दी गई आयु दस्तावेज़ की जन्मतिथि से गणना की गई आयु से मेल नहीं खाती।",
        },
    }

    document_labels = {
        "te": {
            "Government Photo Identity Proof": "ప్రభుత్వ ఫోటో గుర్తింపు పత్రం",
            "Proof of Residence (Utility Bill / Ration Card / Voter ID)": "నివాస రుజువు (విద్యుత్ బిల్లు / రేషన్ కార్డు / ఓటరు ID)",
            "Local Residence Proof": "స్థానిక నివాస రుజువు",
            "Salary Slip / Employer Certificate / Self-Declaration Affidavit": "జీతపు స్లిప్ / యజమాని ధృవీకరణ / స్వీయ ప్రకటన అఫిడవిట్",
            "Age Proof Document": "వయస్సు ధృవీకరణ పత్రం",
            "White Ration Card / BPL Household Proof": "తెల్ల రేషన్ కార్డు / BPL కుటుంబ రుజువు",
            "Institution Bonafide / Enrollment Certificate": "విద్యాసంస్థ బోనఫైడ్ / ప్రవేశ ధృవీకరణ పత్రం",
            "Previous Qualifying Examination Marksheet": "గత అర్హత పరీక్ష మార్కుల జాబితా",
            "Valid Family Income Certificate": "చెల్లుబాటు అయ్యే కుటుంబ ఆదాయ ధృవీకరణ పత్రం",
        },
        "hi": {
            "Government Photo Identity Proof": "सरकारी फोटो पहचान प्रमाण",
            "Proof of Residence (Utility Bill / Ration Card / Voter ID)": "निवास प्रमाण (बिजली बिल / राशन कार्ड / मतदाता पहचान-पत्र)",
            "Local Residence Proof": "स्थानीय निवास प्रमाण",
            "Salary Slip / Employer Certificate / Self-Declaration Affidavit": "वेतन पर्ची / नियोक्ता प्रमाणपत्र / स्व-घोषणा शपथपत्र",
            "Age Proof Document": "आयु प्रमाण दस्तावेज़",
            "White Ration Card / BPL Household Proof": "सफेद राशन कार्ड / BPL परिवार प्रमाण",
            "Institution Bonafide / Enrollment Certificate": "संस्थान का बोनाफाइड / नामांकन प्रमाणपत्र",
            "Previous Qualifying Examination Marksheet": "पिछली अर्हक परीक्षा की अंकतालिका",
            "Valid Family Income Certificate": "वैध पारिवारिक आय प्रमाणपत्र",
        },
    }

    def localize_document(name):
        return document_labels.get(language, {}).get(name, name)

    lines = [
        f"## {t['title']}",
        "",
        f"**{t['status']}:** {display_status}",
        "",
        f"**{t['rules']}:** {', '.join(rule_ids) if rule_ids else 'Catalog Rules'}",
        "",
    ]

    if mismatches:
        lines.extend([f"### {t['action']}", ""])
        for mismatch in mismatches:
            document = localize_document(mismatch.get("document", "Document"))
            raw_field = mismatch.get("field", "field")
            field = field_labels.get(language, {}).get(raw_field, raw_field)
            raw_issue = mismatch.get("issue", t["review"])
            issue = issue_labels.get(language, {}).get(raw_issue, raw_issue)
            form_value = mismatch.get("form_value")
            document_value = mismatch.get("document_value")
            lines.append(
                f"- **{document} ({field}):** {issue} "
                f"({t['form']}: {form_value} {t['vs']} {t['document']}: {document_value})"
            )
        lines.append("")

    if missing:
        lines.extend([f"### {t['missing']}", ""])
        lines.extend(f"- {localize_document(document)}" for document in missing)
        lines.append("")

    if extracted:
        lines.extend([f"### {t['extraction']}", "", t["ocr_note"], ""])
        lines.extend(f"- {localize_document(document)} - {t['extracted_note']}" for document in extracted)
        lines.append("")

    if unclear:
        lines.extend([f"### {t['human']}", ""])
        lines.extend(f"- {localize_document(document)}" for document in unclear)
        lines.append("")

    if not mismatches and not missing and not unclear and status == "PRELIMINARILY_COMPLETE_NEEDS_OFFICIAL_REVIEW":
        lines.extend([t["complete"], ""])

    lines.extend([f"### {t['notice']}", "", t["disclaimer"]])
    return "\n".join(lines)

def generate_citizen_guidance(readiness_report: Dict[str, Any], language: str = "en") -> str:
    lang_map = {"en": "English", "te": "Telugu", "hi": "Hindi"}
    target_lang = lang_map.get(language, "English")
    rules = readiness_report.get("rule_results") or readiness_report.get("eligibility", {}).get("rule_results", [])
    rule_ids = [r["rule_id"] for r in rules if "rule_id" in r]
    if language in ("te", "hi"):
        return _local_guidance_fallback(readiness_report, rule_ids, language)
    client = _get_client()

    if not client:
        return _local_guidance_fallback(readiness_report, rule_ids, language)

    prompt = (
        f"Write a clear, helpful citizen guidance summary in {target_lang} using Markdown. "
        f"Use only the information in this readiness report:\\n"
        f"{json.dumps(readiness_report, indent=2)}\\n\\n"
        "Use this structure: "
        "## Preliminary Citizen Guidance; "
        "### Readiness Status; "
        "### Verified Rule Checks; "
        "### Action Required (if applicable); "
        "### Missing Documents (if applicable); "
        "### Document Extraction Results (if applicable); "
        "### Documents Requiring Human Review (if applicable); "
        "### Important Notice. "
        "Use bullet points for issues and actions. Separate sections with blank lines.\\n\\n"
        "Strict rules:\\n"
        "1. Do NOT invent rules, amounts, documents, facts, or verification results.\\n"
        "2. Cite exact rule IDs from the report when discussing rule results.\\n"
        "3. Clearly list every missing document, mismatch, and unclear document.\\n"
        "4. Never conclude that the applicant is eligible, approved, or officially verified. "
        "Passing preliminary rules does not establish official eligibility.\\n"
        "5. Never say the application is ready for submission. "
        "PrajaAI does not submit applications.\\n"
        "6. Describe ready_for_official_review accurately. If it is false, explicitly say "
        "the application is not ready for official review.\\n"
        "7. If mismatches exist, explain that they need correction and do not describe "
        "the application as review-ready.\\n"
        "8. End by stating that PrajaAI provides preliminary guidance only; the competent "
        "government authority makes the final decision and verifies documents.\n"
        "9. List documents with status OCR_EXTRACTED_NEEDS_REVIEW under Document "
        "Extraction Results, not Documents Requiring Human Review. Only list "
        "documents in unclear_documents or with status UNCLEAR_NEEDS_REVIEW under "
        "Documents Requiring Human Review. OCR extraction does not authenticate "
        "a document or establish its official validity.\\n"
        "10. Preserve normal spaces between every word and sentence. Never concatenate "
        "words such as 'the applicant' into 'theapplicant'.\\n"
        "11. Render Boolean values as readable words such as 'Yes' or 'No'; never "
        "display raw expressions such as '==False' or '==True'.\\n"
        "12. Use complete sentences with proper spaces after punctuation. Do not merge "
        "separate words or sentences. Do not output programming expressions.\\n"
        "13. Never instruct citizens to submit or send applications through PrajaAI. "
        "PrajaAI has no application-submission capability.\\n"
        "14. When documents are missing, say 'Upload the missing documents to PrajaAI "
        "to complete the preliminary document-readiness check.' Do not say 'submit "
        "documents' or imply that PrajaAI forwards documents to the government."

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
        return _local_guidance_fallback(readiness_report, rule_ids, language)
