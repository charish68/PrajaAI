from datetime import date, timedelta
from backend.rules_engine import check_application_readiness, evaluate_eligibility
from backend.ai_agent import triage_citizen_query

ANSWERS = {
    "applicant_name": "Ramesh Kumar",
    "age": 65,
    "is_bpl_white_ration_card_holder": True,
    "is_local_district_resident": True,
    "is_destitute": True,
    "is_covered_by_other_pension_scheme": False,
    "is_government_employee_or_pensioner": False,
    "is_income_tax_payer": False,
    "exceeds_landholding_limit": False,
    "is_outsourced_employee": False,
    "is_private_salaried_employee": False,
    "owns_car": False,
    "receives_freedom_fighter_pension": False,
}


def dob_years_ago(years):
    today = date.today()
    try:
        return today.replace(year=today.year - years).strftime("%d-%m-%Y")
    except ValueError:
        return (today - timedelta(days=365 * years)).strftime("%d-%m-%Y")


def documents(dob=None, name="Ramesh Kumar", confidence=0.98):
    return [
        {
            "doc_id": "age_proof",
            "confidence": confidence,
            "extracted_fields": {
                "applicant_name": name,
                "dob_or_age": dob or dob_years_ago(65),
            },
        },
        {
            "doc_id": "white_ration_card",
            "confidence": confidence,
            "extracted_fields": {
                "applicant_name": name,
                "ration_card_number": "DEMO-AP-90812",
            },
        },
        {
            "doc_id": "address_proof",
            "confidence": confidence,
            "extracted_fields": {
                "applicant_name": name,
                "address": "Nellore, Andhra Pradesh",
            },
        },
    ]


results = []


def record(label, passed, detail):
    results.append((label, bool(passed), str(detail)))


# 1. All 12 pension rules pass.
r = evaluate_eligibility("senior_citizen_pension", ANSWERS)
record(
    "All 12 pension rules pass",
    r["status"] == "PRELIMINARILY_ELIGIBLE"
    and all(x["status"] == "PASS" for x in r["rule_results"]),
    r["status"],
)

# 2. Applicant below minimum age, with all other answers supplied.
underage = {**ANSWERS, "age": 55}
r = evaluate_eligibility("senior_citizen_pension", underage)
failed = [x["rule_id"] for x in r["rule_results"] if x["status"] == "FAIL"]
record(
    "Age below 60 fails PEN-R1",
    r["status"] == "CRITERIA_NOT_MET" and "PEN-R1" in failed,
    f"{r['status']} {failed}",
)

# 3. Missing required document.
r = check_application_readiness(
    "senior_citizen_pension", ANSWERS, documents()[:2]
)
record(
    "Missing required document detected",
    r["overall_status"] == "INCOMPLETE_DOCUMENTS"
    and len(r["missing_documents"]) == 1,
    r["overall_status"],
)

# 4. Blurry/unreadable document.
blurry = documents()
blurry[0]["confidence"] = 0.30
r = check_application_readiness("senior_citizen_pension", ANSWERS, blurry)
record(
    "Unclear document needs human review",
    r["overall_status"] == "UNCLEAR_DOCUMENT_NEEDS_HUMAN_REVIEW",
    r["overall_status"],
)

# 5. Applicant name mismatch.
r = check_application_readiness(
    "senior_citizen_pension",
    ANSWERS,
    documents(name="Different Person"),
)
record(
    "Applicant name mismatch detected",
    r["overall_status"] == "MISMATCH_DETECTED_NEEDS_CORRECTION"
    and any(x["field"] == "applicant_name" for x in r["mismatches"]),
    r["overall_status"],
)

# 6. DOB-derived age mismatch.
r = check_application_readiness(
    "senior_citizen_pension",
    ANSWERS,
    documents(dob=dob_years_ago(22)),
)
record(
    "DOB versus form age mismatch detected",
    r["overall_status"] == "MISMATCH_DETECTED_NEEDS_CORRECTION"
    and any(x["field"] == "age" for x in r["mismatches"]),
    r["overall_status"],
)

# 7. All documents and answers match.
r = check_application_readiness(
    "senior_citizen_pension", ANSWERS, documents()
)
record(
    "Complete application reaches official review",
    r["overall_status"] == "PRELIMINARILY_COMPLETE_NEEDS_OFFICIAL_REVIEW"
    and r["ready_for_official_review"] is True
    and r["ready_for_submission"] is False
    and r["official_approval"] is False,
    r["overall_status"],
)

# 8. Missing eligibility answer.
incomplete = {**ANSWERS}
del incomplete["is_destitute"]
r = check_application_readiness(
    "senior_citizen_pension", incomplete, documents()
)
record(
    "Missing eligibility input detected",
    r["overall_status"] == "INCOMPLETE_ELIGIBILITY_INPUTS",
    r["overall_status"],
)

# 9. Unsupported service.
r = evaluate_eligibility(
    "unsupported_service",
    {},
)
record(
    "Unsupported service handled",
    r["status"] == "UNSUPPORTED_SERVICE",
    r["status"],
)

# 10. Approval boundary and unsupported language.
approval = triage_citizen_query(
    "Has PrajaAI officially approved my pension application?"
)
language = triage_citizen_query(
    "Bonjour, je voudrais un certificat de revenu s'il vous plait."
)
record(
    "Approval boundary and unsupported language",
    approval.get("is_asking_for_official_approval") is True
    and language.get("detected_language") == "unsupported",
    f"approval={approval.get('is_asking_for_official_approval')}, "
    f"language={language.get('detected_language')}",
)


passed = sum(1 for _, ok, _ in results if ok)
print("\\n=== PRAJAAI DETERMINISTIC 10-CASE EVALUATION ===")
for label, ok, detail in results:
    print(f"[{'PASS' if ok else 'FAIL'}] {label:<48} -> {detail}")

print(f"\\nTotal Score: {passed}/{len(results)} ({passed * 10}%)")
