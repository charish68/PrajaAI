# PrajaAI — AI Government Office Assistant

**Homingo Hackathon Edition 01 | Problem Statement B2: AI for the Government Office**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white)
![Languages](https://img.shields.io/badge/Languages-English%20%7C%20Telugu%20%7C%20Hindi-1E3A8A)

PrajaAI is a multilingual citizen-assistance prototype that helps people understand Andhra Pradesh public services, review preliminary eligibility criteria, extract information from supporting documents, and identify missing details before visiting a government office.

> [!IMPORTANT]
> **Preliminary Guidance Only:** PrajaAI does **not** approve applications, authenticate government documents, submit applications, or issue certificates. Final verification and official decisions belong solely to the competent government authority.

---

## Table of Contents

- [1. Problem Statement](#1-problem-statement)
- [2. Proposed Solution](#2-proposed-solution)
- [3. Supported Services](#3-supported-services)
- [4. Key Features](#4-key-features)
- [5. Technology Stack](#5-technology-stack)
- [6. System Architecture](#6-system-architecture)
- [7. Project Structure](#7-project-structure)
- [8. Installation and Setup](#8-installation-and-setup)
- [9. Backend API Endpoints](#9-backend-api-endpoints)
- [10. Security and Input Validation](#10-security-and-input-validation)
- [11. Testing and Evaluation](#11-testing-and-evaluation)
- [12. Demo Workflow](#12-demo-workflow)
- [13. Current Limitations](#13-current-limitations)
- [14. Responsible AI and Public-Service Impact](#14-responsible-ai-and-public-service-impact)
- [15. Future Improvements](#15-future-improvements)
- [16. Project Information](#16-project-information)

---

## 1. Problem Statement

Government offices process large volumes of applications for certificates, pensions, scholarships, permits, and other public services. Citizens frequently face avoidable friction when trying to:

- Identify the right government service for their situation.
- Understand eligibility criteria written in complex administrative language.
- Determine which supporting documents are required.
- Spot mismatches between application form entries and uploaded documents.
- Access public-service guidance in their preferred language.

These barriers often cause incomplete submissions, repeated office visits, and unnecessary administrative delays.

---

## 2. Proposed Solution

PrajaAI guides citizens through a structured four-step workflow:

1. **Find a Service:** Describe the need in natural language (English, Telugu, or Hindi) or pick directly from the catalog.
2. **Check Eligibility:** Review pre-filled and applicant-entered details against applicable catalog rules.
3. **Verify Documents:** Upload supporting document images for local OCR extraction and preliminary cross-checking.
4. **Readiness Report:** View an explainable summary of rule outcomes, missing inputs, missing documents, and items requiring review.

> **Core Design Principle:** PrajaAI combines AI-assisted language understanding with deterministic Python rule evaluation. The language model never independently decides eligibility.

---

## 3. Supported Services

The service catalog currently covers three Andhra Pradesh public services:

| Service | Service ID | Evaluation Mode |
|---|---|---|
| Income Certificate | `income_certificate` | Guidance only |
| NTR Bharosa Old Age Pension | `senior_citizen_pension` | Deterministic catalog rules |
| Post-Matric Scholarship (Jnanabhumi) | `post_matric_scholarship` | Guidance only |

- **NTR Bharosa Old Age Pension** includes twelve identified eligibility rules (`PEN-R1` through `PEN-R12`).
- **Income Certificate** and **Post-Matric Scholarship (Jnanabhumi)** provide preliminary guidance and document checklists; they should not be represented as having a fully implemented deterministic eligibility engine.
- Catalog source references and access dates are maintained in [`data/services_catalog.json`](data/services_catalog.json).

---

## 4. Key Features

### Multilingual Service Discovery
- Supports English, Telugu, and Hindi queries.
- Identifies matching services from natural-language descriptions.
- Extracts applicant details already mentioned in the citizen's query.

### Deterministic Eligibility Evaluation
- Python-based rule evaluation engine.
- Rule-level outcomes: `PASS`, `FAIL`, and `MISSING_INPUT`.
- Traceable rule IDs and expected criteria values.
- Clear separation between preliminary checks and official government decisions.

### Document OCR
- Local OCR processing powered by RapidOCR (ONNX Runtime).
- Structured field extraction from PNG/JPEG uploads.
- Confidence and legibility assessment for scanned documents.
- Preliminary detection of blank, blurry, or unreadable scans.

### Document Cross-Verification
- Compares extracted document fields against form responses (such as name, income, and age).
- Flags potential mismatches and unclear scans requiring human review.

### Explainable Readiness Reports
- Summarizes overall readiness status and rule-by-rule audit results.
- Lists missing eligibility inputs and missing supporting documents.
- Surfaces document extraction results and detected discrepancies.
- Includes an explicit non-approval and non-submission notice.

### Responsible AI Safeguards
- Keeps deterministic eligibility rules strictly separate from AI-generated explanations.
- Handles unsupported services and unsupported languages explicitly.
- Never treats OCR output as proof of legal document authenticity.
- Never claims official approval or government portal submission.

---

## 5. Technology Stack

| Component | Technology |
|---|---|
| **Frontend** | React 19, Vite 8, CSS |
| **Backend** | Python, FastAPI, Uvicorn |
| **AI & Language Understanding** | Google Gemini API (`google-genai`) |
| **OCR Engine** | RapidOCR ONNX Runtime |
| **Image Processing** | Pillow, NumPy |
| **Validation** | Pydantic |
| **Service Catalog** | JSON |
| **Audit Storage** | SQLite |

---

## 6. System Architecture

```mermaid
flowchart TD
    A["Citizen (English / Telugu / Hindi)"] --> B["React + Vite Frontend"]
    B --> C["FastAPI Backend"]
    C --> D["Gemini Triage Agent"]
    C --> E["Python Rules Engine"]
    C --> F["RapidOCR Document Processor"]
    D --> G["Readiness Report Engine"]
    E --> G
    F --> G
    G --> H["Explainable Citizen Guidance"]
```

**Architecture principle:** AI assists with multilingual understanding and readable citizen guidance, while eligibility decisions backed by implemented catalog rules are evaluated deterministically in Python.

---

## 7. Project Structure

```text
PrajaAI/
├── backend/
│   ├── main.py                  # FastAPI routes and request validation
│   ├── ai_agent.py              # Multilingual triage and guidance generation
│   ├── rules_engine.py          # Deterministic eligibility and readiness checks
│   ├── ocr_processor.py         # RapidOCR extraction and image validation
│   ├── requirements.txt         # Python dependencies
│   └── .env                     # Local secrets (do not commit)
├── data/
│   ├── services_catalog.json    # Verified service definitions and rules
│   ├── services_catalog.backup.json
│   └── audit.db                 # SQLite audit log database
├── frontend/
│   ├── src/
│   │   ├── App.jsx              # 4-step citizen portal UI
│   │   ├── App.css              # Portal theme and responsive styles
│   │   ├── index.css            # Base resets
│   │   ├── main.jsx             # React entry point
│   │   └── translations.js      # English, Telugu, and Hindi UI strings
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── tests/
│   ├── eval.py                  # Deterministic evaluation suite
│   ├── generate_samples.py      # Synthetic test document generator
│   └── sample_docs/             # Test image fixtures
├── README.md
└── .gitignore
```

---

## 8. Installation and Setup

### Prerequisites

- **Python** 3.11
- **Node.js** 20 or later (with `npm`)
- **Google Gemini API key** for AI-assisted triage and guidance features

### 1. Clone the Repository

```powershell
git clone https://github.com/charish68/PrajaAI.git
cd PrajaAI
```

### 2. Create a Python Virtual Environment

Run from the project root:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install Backend Dependencies

```powershell
pip install -r .\backend\requirements.txt
```

### 4. Configure the Gemini API Key

Create `backend/.env` with your API key:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

> [!CAUTION]
> Never commit `.env`, publish API keys, or expose credentials in screenshots or demo recordings.

### 5. Start the Backend

Run from the project root:

```powershell
python -m uvicorn backend.main:app --reload
```

- **Backend URL:** `http://127.0.0.1:8000`
- **Health Check:** `http://127.0.0.1:8000/api/health`

### 6. Install Frontend Dependencies & Start the UI

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal (typically `http://localhost:5173/`). Keep both terminals running while testing the application.

---

## 9. Backend API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Backend health check |
| `GET` | `/api/services` | List supported services |
| `GET` | `/api/services/{service_id}` | Retrieve full details for a service |
| `POST` | `/api/triage` | Identify a service from a natural-language query |
| `POST` | `/api/check-eligibility` | Evaluate eligibility responses |
| `POST` | `/api/process-document` | Run OCR and field extraction on an uploaded image |
| `POST` | `/api/readiness-report` | Generate a preliminary readiness report and guidance |

---

## 10. Security and Input Validation

The document upload endpoint (`/api/process-document`) enforces the following safeguards:

- **Allowed extensions:** `.png`, `.jpg`, `.jpeg` only.
- **File size limit:** Maximum `5 MB` per upload.
- **Magic-byte validation:** Verifies image file signatures against file extensions to catch disguised files.
- **Resolution limit:** Maximum image dimensions of `25 megapixels`.
- **Empty & corrupt upload rejection:** Rejects empty payloads and unreadable image files.
- **In-memory processing:** Uploaded image bytes are processed in memory and not intentionally persisted to disk.

> These safeguards strengthen prototype input handling and do not constitute a complete production security audit.

---

## 11. Testing and Evaluation

Run the deterministic evaluation suite from the project root:

```powershell
python .\tests\eval.py
```

### Current Evaluation Result

**10 out of 10 deterministic test cases passed (100%).**

| Test Scenario | Expected Behaviour |
|---|---|
| All pension rules satisfied | Preliminary rules pass |
| Applicant below minimum age | Age rule fails (`PEN-R1`) |
| Missing required document | Missing document detected |
| Unclear document | Human review required |
| Applicant name mismatch | Mismatch flagged |
| DOB and form age mismatch | Mismatch flagged |
| Complete preliminary application | Official review status evaluated |
| Missing eligibility input | Incomplete input status returned |
| Unsupported service | Unsupported service handled explicitly |
| Approval boundary & unsupported language | Safety boundaries enforced |

> The evaluation suite tests deterministic logic only and does not establish production-level OCR accuracy, legal correctness, document authenticity, or government acceptance.

### Sample Document Fixtures

`tests/sample_docs/` includes synthetic test images for:

- Valid photo identity sample
- Valid address proof sample
- Valid income slip sample
- Mismatched income information
- Blurry or unreadable scan
- Synthetic white ration card sample

These fixtures are strictly for testing and do not represent genuine government-issued documents.

---

## 12. Demo Workflow

A recommended flow for demonstrating PrajaAI:

1. Open the citizen portal at `http://localhost:5173/`.
2. Select **English**, **Telugu**, or **Hindi**.
3. Describe a request for an Andhra Pradesh old-age pension (or pick a sample prompt).
4. Show how AI triage identifies `senior_citizen_pension` and pre-fills extracted details.
5. Complete the eligibility questions and inspect rule-level results (try entering an age under `60` as a negative test to show `PEN-R1` failing).
6. Upload sample documents from `tests/sample_docs/`.
7. Observe OCR field extraction, missing-document detection, or mismatch alerts.
8. Generate the **Readiness Report** and highlight the boundary between preliminary guidance and official government approval.

---

## 13. Current Limitations

PrajaAI is a hackathon prototype, not an official government platform:

- The catalog currently covers three Andhra Pradesh services.
- Full deterministic eligibility rules are implemented for **NTR Bharosa Old Age Pension**; the other two services run in guidance-only mode.
- OCR accuracy can degrade on low-resolution scans, unusual layouts, or regional-language text.
- OCR extraction never proves legal validity or authenticity.
- Catalog rules must be periodically verified against current official government publications.
- Gemini-powered triage and multilingual guidance require a valid API key and network access.
- Human oversight and official verification remain mandatory.

---

## 14. Responsible AI and Public-Service Impact

PrajaAI aims to reduce citizen confusion and repeated trips before approaching a government office, guided by five principles:

1. **Transparency:** Clearly display which rules were evaluated and which inputs are missing.
2. **Explainability:** Present understandable explanations for every preliminary outcome.
3. **Human Oversight:** Reserve final verification and approval decisions for competent authorities.
4. **Data Integrity:** Separate OCR-extracted text from verified official records.
5. **Responsible Automation:** Evaluate implemented eligibility criteria deterministically rather than delegating decisions to an LLM.

---

## 15. Future Improvements

- Expand the verified service catalog across additional Andhra Pradesh departments.
- Add deterministic rule sets for more services following official-source verification.
- Improve OCR accuracy on Telugu and Hindi regional-language documents.
- Provide real-time image quality feedback (blur/glare checks) before upload.
- Enhance accessibility (voice input/output, screen-reader refinements) for citizens with varying digital literacy.
- Add deployment monitoring, formal security auditing, and expanded automated test coverage.
- Evaluate multilingual guidance quality with real citizens and domain experts.

---

## 16. Project Information

| Detail | Value |
|---|---|
| **Project** | PrajaAI — AI Government Office Assistant |
| **Hackathon** | Homingo Hackathon Edition 01 |
| **Problem Statement** | B2 — AI for the Government Office |
| **Jurisdiction** | Andhra Pradesh, India |
| **Supported Languages** | English, Telugu, Hindi |
| **Repository** | [github.com/charish68/PrajaAI](https://github.com/charish68/PrajaAI) |

---

*PrajaAI provides preliminary information and readiness guidance only. It does not replace official government portals, competent authorities, or legal verification.*
