
import json
import operator
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

OPS = {
    ">=": operator.ge,
    "<=": operator.le,
    "==": operator.eq,
    ">": operator.gt,
    "<": operator.lt,
    "!=": operator.ne,
}

CATALOG_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "services_catalog.json"
)


def load_catalog() -> Dict[str, Any]:
    with open(CATALOG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def get_service_by_id(service_id: str) -> Optional[Dict[str, Any]]:
    catalog = load_catalog()

    for service in catalog.get("services", []):
        if service["service_id"] == service_id:
            return service

    return None


def list_services_summary() -> List[Dict[str, str]]:
    catalog = load_catalog()

    return [
        {
            "service_id": s["service_id"],
            "name": s["name"],
            "category": s["category"],
            "description": s["description"],
        }
        for s in catalog.get("services", [])
    ]


def evaluate_eligibility(
    service_id: str,
    answers: Dict[str, Any],
) -> Dict[str, Any]:

    service = get_service_by_id(service_id)

    if not service:
        return {
            "status": "UNSUPPORTED_SERVICE",
            "eligible": False,
            "message": (
                f"Service '{service_id}' is not in the verified catalog."
            ),
            "rule_results": [],
        }

    # Guidance-only services do not receive an automatic eligibility decision.
    if service.get("eligibility_mode") == "guidance_only":
        return {
            "service_id": service["service_id"],
            "service_name": service["name"],
            "status": "GUIDANCE_ONLY",
            "eligible": None,
            "message": (
                "This service requires an official application review. "
                "PrajaAI provides preliminary guidance and does not "
                "determine eligibility."
            ),
            "rule_results": [],
            "source_url": service["source_url"],
            "accessed_date": service["accessed_date"],
        }

    rule_results = []
    all_passed = True
    missing_inputs = []

    for rule in service.get("eligibility_rules", []):
        field = rule["field"]
        op_str = rule["operator"]
        expected = rule["value"]
        actual = answers.get(field)

        if actual is None or actual == "":
            all_passed = False
            missing_inputs.append(field)

            rule_results.append({
                "rule_id": rule["rule_id"],
                "field": field,
                "status": "MISSING_INPUT",
                "expected": f"{op_str} {expected}",
                "actual": None,
                "description": rule["description"],
            })
            continue

        try:
            if isinstance(expected, bool):
                if isinstance(actual, str):
                    actual_val = (
                        actual.strip().lower() in ("true", "yes", "1")
                    )
                else:
                    actual_val = bool(actual)

            elif isinstance(expected, (int, float)):
                actual_val = float(actual)

            else:
                actual_val = str(actual).strip()

            passed = OPS[op_str](actual_val, expected)

        except (ValueError, TypeError, KeyError):
            passed = False
            actual_val = actual

        if not passed:
            all_passed = False

        rule_results.append({
            "rule_id": rule["rule_id"],
            "field": field,
            "status": "PASS" if passed else "FAIL",
            "expected": f"{op_str} {expected}",
            "actual": actual_val,
            "description": rule["description"],
        })

    if missing_inputs:
        status = "INCOMPLETE_INPUTS"
    elif all_passed:
        status = "PRELIMINARILY_ELIGIBLE"
    else:
        status = "CRITERIA_NOT_MET"

    return {
        "service_id": service["service_id"],
        "service_name": service["name"],
        "status": status,
        "eligible": all_passed,
        "rule_results": rule_results,
        "source_url": service["source_url"],
        "accessed_date": service["accessed_date"],
    }


def check_application_readiness(
    service_id: str,
    answers: Dict[str, Any],
    uploaded_docs: List[Dict[str, Any]],
) -> Dict[str, Any]:

    service = get_service_by_id(service_id)

    if not service:
        return {
            "status": "UNSUPPORTED_SERVICE",
            "ready": False,
        }

    eligibility = evaluate_eligibility(service_id, answers)

    uploaded_by_type = {
        d.get("doc_id"): d for d in uploaded_docs
    }

    doc_checks = []
    missing_docs = []
    mismatches = []
    unclear_docs = []

    for req_doc in service.get("required_documents", []):
        doc_id = req_doc["doc_id"]
        uploaded = uploaded_by_type.get(doc_id)

        if not uploaded:
            missing_docs.append(req_doc["name"])

            doc_checks.append({
                "doc_id": doc_id,
                "name": req_doc["name"],
                "reason": req_doc["reason"],
                "status": "MISSING",
                "extracted_fields": {},
            })
            continue

        confidence = float(uploaded.get("confidence", 0.0))
        extracted = uploaded.get("extracted_fields", {})

        if confidence < 0.55 or not extracted:
            unclear_docs.append(req_doc["name"])

            doc_checks.append({
                "doc_id": doc_id,
                "name": req_doc["name"],
                "reason": req_doc["reason"],
                "status": "UNCLEAR_NEEDS_REVIEW",
                "confidence": confidence,
                "extracted_fields": extracted,
            })
            continue

        form_name = str(
            answers.get("applicant_name", "")
        ).strip().lower()

        doc_name = str(
            extracted.get("applicant_name", "")
        ).strip().lower()

        if form_name and doc_name and form_name != doc_name:
            mismatches.append({
                "field": "applicant_name",
                "document": req_doc["name"],
                "form_value": answers.get("applicant_name"),
                "document_value": extracted.get("applicant_name"),
                "issue": (
                    "Applicant name on form does not match "
                    "uploaded document."
                ),
            })

        form_income = answers.get("annual_family_income")
        doc_income = extracted.get("annual_income")

        if form_income is not None and doc_income is not None:
            try:
                if abs(float(form_income) - float(doc_income)) > 1.0:
                    mismatches.append({
                        "field": "annual_family_income",
                        "document": req_doc["name"],
                        "form_value": float(form_income),
                        "document_value": float(doc_income),
                        "issue": (
                            "Declared annual income conflicts with "
                            "document income figure."
                        ),
                    })
            except (ValueError, TypeError):
                pass

        # Compare the age entered in the form with DOB extracted from age proof.
        if doc_id == "age_proof":
            form_age = answers.get("age")
            dob_text = str(extracted.get("dob_or_age") or "").strip()

            dob_match = re.search(
                r"\b(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{4}|\d{4}-\d{2}-\d{2})\b",
                dob_text,
            )

            if form_age is not None and dob_match:
                dob_string = dob_match.group(0)
                parsed_dob = None

                for date_format in (
                    "%d-%m-%Y",
                    "%d/%m/%Y",
                    "%d.%m.%Y",
                    "%Y-%m-%d",
                ):
                    try:
                        parsed_dob = datetime.strptime(
                            dob_string, date_format
                        ).date()
                        break
                    except ValueError:
                        continue

                today = date.today()

                if parsed_dob and parsed_dob <= today:
                    calculated_age = (
                        today.year
                        - parsed_dob.year
                        - ((today.month, today.day) < (parsed_dob.month, parsed_dob.day))
                    )

                    try:
                        if abs(float(form_age) - calculated_age) > 1:
                            mismatches.append({
                                "field": "age",
                                "document": req_doc["name"],
                                "form_value": float(form_age),
                                "document_value": calculated_age,
                                "issue": (
                                    "Applicant age entered in the form "
                                    "does not match the age calculated "
                                    "from the date of birth on the document."
                                ),
                            })
                    except (ValueError, TypeError):
                        pass
        # OCR extraction is not proof of document authenticity.
        doc_checks.append({
            "doc_id": doc_id,
            "name": req_doc["name"],
            "reason": req_doc["reason"],
            "status": "OCR_EXTRACTED_NEEDS_REVIEW",
            "confidence": confidence,
            "extracted_fields": extracted,
        })

    # Guidance-only services must never be marked eligible automatically.
    if eligibility["status"] == "GUIDANCE_ONLY":
        overall_status = "GUIDANCE_AND_DOCUMENT_REVIEW"
        ready = False

    elif eligibility["status"] == "INCOMPLETE_INPUTS":
        overall_status = "INCOMPLETE_ELIGIBILITY_INPUTS"
        ready = False

    elif not eligibility["eligible"]:
        overall_status = "CRITERIA_NOT_MET_BASED_ON_ANSWERS"
        ready = False

    elif mismatches:
        overall_status = "MISMATCH_DETECTED_NEEDS_CORRECTION"
        ready = False

    elif unclear_docs:
        overall_status = "UNCLEAR_DOCUMENT_NEEDS_HUMAN_REVIEW"
        ready = False

    elif missing_docs:
        overall_status = "INCOMPLETE_DOCUMENTS"
        ready = False

    else:
        overall_status = "PRELIMINARILY_COMPLETE_NEEDS_OFFICIAL_REVIEW"
        ready = True

    return {
        "service_id": service["service_id"],
        "service_name": service["name"],
        "overall_status": overall_status,
        "ready_for_official_review": ready,
        "ready_for_submission": False,
        "official_approval": False,
        "eligibility": eligibility,
        "document_checks": doc_checks,
        "missing_documents": missing_docs,
        "mismatches": mismatches,
        "unclear_documents": unclear_docs,
        "disclaimer": (
            "Preliminary readiness check only. OCR extraction does not "
            "authenticate documents. PrajaAI does not officially approve "
            "applications or issue certificates. Final verification and "
            "acceptance rest with the competent government authority."
        ),
    }
