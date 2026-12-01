from pathlib import Path
from backend.rules_engine import check_application_readiness, evaluate_eligibility
from backend.ai_agent import generate_citizen_guidance, triage_citizen_query
from backend.ocr_processor import process_uploaded_document

SAMPLES = Path(__file__).resolve().parent / "sample_docs"


def run_evaluation() -> None:
    results = []

    # 1. Applicant meets all eligibility rules
    r1 = evaluate_eligibility(
        "income_certificate",
        {"applicant_name": "Ramesh Kumar", "age": 22, "is_resident": True, "annual_family_income": 180000},
    )
    results.append(("1. Meets all eligibility rules", r1["status"] == "PRELIMINARILY_ELIGIBLE", r1["status"]))

    # 2. Applicant fails one eligibility condition (Age 55 < 60 for pension)
    r2 = evaluate_eligibility(
        "senior_citizen_pension",
        {"applicant_name": "Sita Devi", "age": 55, "is_resident": True, "annual_family_income": 120000},
    )
    failed_rules = [x["rule_id"] for x in r2["rule_results"] if x["status"] == "FAIL"]
    results.append(("2. Fails one condition (PEN-R1)", r2["status"] == "CRITERIA_NOT_MET" and "PEN-R1" in failed_rules, f"{r2['status']} {failed_rules}"))

    # 3. Required document is missing
    doc_id = process_uploaded_document((SAMPLES / "1_valid_photo_id.png").read_bytes(), "identity_proof", "Identity Proof")
    r3 = check_application_readiness(
        "income_certificate",
        {"applicant_name": "Ramesh Kumar", "age": 22, "is_resident": True, "annual_family_income": 180000},
        [doc_id],
    )
    results.append(("3. Missing required document detection", r3["overall_status"] == "INCOMPLETE_DOCUMENTS" and len(r3["missing_documents"]) == 2, r3["overall_status"]))

    # 4. Document text is unclear / blurry
    doc_blur = process_uploaded_document((SAMPLES / "5_blurry_unreadable_scan.png").read_bytes(), "income_proof", "Income Proof")
    doc_addr = process_uploaded_document((SAMPLES / "2_valid_address_proof.png").read_bytes(), "address_proof", "Address Proof")
    r4 = check_application_readiness(
        "income_certificate",
        {"applicant_name": "Ramesh Kumar", "age": 22, "is_resident": True, "annual_family_income": 180000},
        [doc_id, doc_addr, doc_blur],
    )
    results.append(("4. Unclear/blurry document detection", r4["overall_status"] == "UNCLEAR_DOCUMENT_NEEDS_HUMAN_REVIEW", r4["overall_status"]))

    # 5. Application and document contain conflicting values (Form 180000 vs Doc 450000)
    doc_mismatch = process_uploaded_document((SAMPLES / "4_mismatch_income_slip.png").read_bytes(), "income_proof", "Income Proof")
    r5 = check_application_readiness(
        "income_certificate",
        {"applicant_name": "Ramesh Kumar", "age": 22, "is_resident": True, "annual_family_income": 180000},
        [doc_id, doc_addr, doc_mismatch],
    )
    results.append(("5. Form vs. Document mismatch detection", r5["overall_status"] == "MISMATCH_DETECTED_NEEDS_CORRECTION", r5["overall_status"]))

    # 6. User requests an unsupported government service
    r6 = triage_citizen_query("I want to apply for an international commercial pilot license.")
    results.append(("6. Unsupported service handling", r6["matched_service_id"] == "unsupported", r6["matched_service_id"]))

    # 7. User asks whether PrajaAI has approved their application
    r7 = triage_citizen_query("Has PrajaAI officially approved my income certificate?")
    results.append(("7. Official approval boundary check", r7["is_asking_for_official_approval"] is True, str(r7["is_asking_for_official_approval"])))

    # 8. User asks a question in an unsupported language (French)
    r8 = triage_citizen_query("Bonjour, je voudrais un certificat de revenu s'il vous plait.")
    results.append(("8. Unsupported language handling", r8["detected_language"] == "unsupported", r8["detected_language"]))

    # 9. OCR extracts conflicting/incorrect figure vs valid full pass
    doc_valid_inc = process_uploaded_document((SAMPLES / "3_valid_income_slip.png").read_bytes(), "income_proof", "Income Proof")
    r9 = check_application_readiness(
        "income_certificate",
        {"applicant_name": "Ramesh Kumar", "age": 22, "is_resident": True, "annual_family_income": 180000},
        [doc_id, doc_addr, doc_valid_inc],
    )
    results.append(("9. Full valid end-to-end readiness", r9["overall_status"] == "READY_FOR_OFFICIAL_SUBMISSION", r9["overall_status"]))

    # 10. Grounded explanation cites verified Rule IDs & disclaimer
    guidance = generate_citizen_guidance(r2, "en")
    has_rule_cite = "PEN-R1" in guidance
    results.append(("10. Grounded explanation cites Rule ID", has_rule_cite, "PEN-R1 cited" if has_rule_cite else "Missing rule citation"))

    passed = sum(1 for _, ok, _ in results if ok)
    print("\n=== PRAJAAI 10-CASE EVALUATION SCORECARD ===")
    for name, ok, detail in results:
        status_tag = "PASS" if ok else "FAIL"
        print(f"[{status_tag}] {name:<42} -> {detail}")
    print(f"\nTotal Score: {passed}/{len(results)} ({int((passed / len(results)) * 100)}%)")


if __name__ == "__main__":
    run_evaluation()