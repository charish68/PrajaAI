\# PrajaAI — AI Government Office Assistant



\*\*Built for Homingo Hackathon Edition 01 | Problem Statement B2: AI for the Government Office\*\*



\---



\## 1. Project Name

\*\*PrajaAI\*\* — AI Government Office Assistant



\## 2. Problem Statement

\*\*B2 — AI for the Government Office:\*\*

Government offices process high volumes of citizen applications across certificates, permits, licences, benefits, and public records. Citizens frequently struggle to understand which service they need, whether they meet published eligibility criteria, which documents are mandatory, and why incomplete applications get rejected—leading to confusion, repeated counter visits, and administrative bottlenecks.



\## 3. Problem Description

1\. \*\*Information Asymmetry:\*\* Public service rules and income/age thresholds are scattered across portals in dense bureaucratic language.

2\. \*\*Preventable Rejections:\*\* Citizens visit government offices without required supporting documents or with mismatched details between their application form and certificates.

3\. \*\*Language Barriers:\*\* Ordinary citizens often prefer asking questions in regional languages (such as Telugu or Hindi) rather than navigating English-only forms.

4\. \*\*AI Hallucination Risk:\*\* Standard chatbots frequently invent eligibility criteria or falsely tell users they are "approved," which is unsafe for public-service guidance.



\## 4. Proposed Solution

\*\*PrajaAI\*\* is a transparent, rule-grounded AI Government Office Assistant that guides citizens from their first natural-language question to a verified \*\*Preliminary Readiness Report\*\*:

\- \*\*Multilingual Intake \& Triage:\*\* Understands citizen queries in \*\*English, Telugu, and Hindi\*\* and maps them to verified public services.

\- \*\*Deterministic Rules Engine:\*\* Evaluates eligibility strictly via auditable Python rules (`INC-R1`, `PEN-R1`, `SCH-R1`, etc.) rather than letting an LLM guess thresholds.

\- \*\*In-Memory Document OCR \& Cross-Verification:\*\* Extracts fields from uploaded supporting documents using local \*\*RapidOCR\*\* and programmatically detects missing documents, blurry scans, or mismatches between form inputs and document fields.

\- \*\*Explainable Guidance:\*\* Translates the deterministic rule audit into clear, polite next steps citing exact Rule IDs and official disclaimers.



\## 5. Features

1\. \*\*AI Government Service Finder:\*\* Natural-language service identification in English, Telugu, and Hindi with automatic extraction of stated applicant details.

2\. \*\*Deterministic Eligibility Checker:\*\* Rule-by-rule evaluation (`PASS` / `FAIL` / `MISSING\_INPUT`) traceable to published rule IDs and thresholds.

3\. \*\*Dynamic Document Checklist Generator:\*\* Displays required documents for the selected service and explains \*why\* each document is needed.

4\. \*\*AI Document OCR Processing:\*\* Extracts structured fields (`applicant\_name`, `annual\_income`, `address`, `dob\_or\_age`, `exam\_percentage`, `institution\_name`) in memory without storing uploaded files on disk.

5\. \*\*Application Pre-Verification:\*\* Cross-checks form answers against OCR-extracted document values to flag conflicts or blurry scans before submission.

6\. \*\*Multilingual Citizen Guidance:\*\* Generates clear explanations and next steps in English, Telugu, or Hindi.

7\. \*\*Responsible AI Guardrails:\*\* Explicitly refuses unsupported languages/services, flags low-confidence OCR for human review, and clarifies that PrajaAI does not grant official government approval.



\## 6. Technology Stack

| Layer | Technology | Purpose |

| :--- | :--- | :--- |

| \*\*Frontend\*\* | React (Vite) + CSS3 | Responsive 4-step citizen portal with language switcher and interactive readiness report |

| \*\*Backend API\*\* | Python 3.11 + FastAPI + Uvicorn | Async REST API endpoints (`/api/triage`, `/api/check-eligibility`, `/api/process-document`, `/api/readiness-report`) |

| \*\*AI \& Triage\*\* | Google Gemini API (`google-genai`, `gemini-2.5-flash`) | Structured JSON triage (Pydantic schema), multilingual understanding, and explainable citizen guidance |

| \*\*Document OCR\*\* | RapidOCR (`rapidocr-onnxruntime`) + Pillow | Local CPU-based OCR extraction with confidence scoring and deterministic key-value parsing |

| \*\*Rules \& Validation\*\* | Python + Pydantic | Deterministic threshold evaluation and cross-document consistency verification |

| \*\*Storage \& Audit\*\* | JSON Service Catalog + SQLite (`audit.db`) | Structured rule catalog with source URLs/dates and anonymized readiness audit logging |



\## 7. System Architecture



+-------------------------------------------------------------------+

|               Citizen Frontend (React - EN / TE / HI)             |

|  \[1. Service Finder] -> \[2. Eligibility] -> \[3. OCR] -> \[4. Report] |

+---------------------------------+---------------------------------+

| REST JSON / Multipart Upload

v

+-------------------------------------------------------------------+

|                     FastAPI Backend Gateway                       |

+---------------------------------+---------------------------------+

|                          |                          |

v                          v                          v

+--------------+        +-------------------+       +-----------------+

| Gemini AI    |        | Deterministic     |       | RapidOCR +      |

| Triage Agent |        | Rules Engine      |       | Field Extractor |

| (EN/TE/HI)   |        | (Python + JSON)   |       | (In-Memory)     |

+--------------+        +-------------------+       +-----------------+

|                          |                          |

+--------------------------+--------------------------+

|

v

+-------------------------------------------------------------------+

|         Pre-Verification \& Explainable Readiness Engine           |

|  - Rule Audit Table (Rule IDs)  - Missing Docs \& Conflict Alerts  |

|  - Grounded Multilingual Guidance + Non-Approval Disclaimer       |

+-------------------------------------------------------------------+


\## 8. Installation Instructions



\### Prerequisites

\- Python 3.11+

\- Node.js 20+ and npm

\- A Google Gemini API key from \[Google AI Studio](https://aistudio.google.com/apikey)



\### Backend Setup

```bash

git clone \[https://github.com/charish68/PrajaAI.git](https://github.com/charish68/PrajaAI.git)

cd PrajaAI



\# Create and activate virtual environment (Windows PowerShell)

python -m venv backend\\venv

.\\backend\\venv\\Scripts\\Activate.ps1



\# Install Python dependencies

pip install -r backend\\requirements.txt



\# Configure environment variable

echo GEMINI\_API\_KEY=your\_gemini\_api\_key\_here > backend\\.env

