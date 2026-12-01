\## PrajaAI — AI Government Office Assistant



\*\*Homingo Hackathon Edition 01 | Problem Statement B2: AI for the Government Office\*\*



PrajaAI is a multilingual citizen-assistance prototype that helps people understand Andhra Pradesh public services, review preliminary eligibility criteria, extract information from supporting documents, and identify missing information before approaching a government office.



> \*\*Important:\*\* PrajaAI provides preliminary guidance only. It does not approve applications, authenticate government documents, submit applications, or issue certificates. Final verification and decisions belong to the competent government authority.



\---



\## 1. Problem Statement



Government offices process large volumes of applications for certificates, pensions, scholarships, permits, and other public services.



Citizens may struggle to:

\- Identify the correct government service.

\- Understand eligibility requirements written in complex language.

\- Know which supporting documents are required.

\- Identify mismatches between application details and documents.

\- Access public-service information in their preferred language.



These difficulties can lead to incomplete applications, repeated office visits, and avoidable administrative delays.



\## 2. Proposed Solution



PrajaAI provides a guided, four-step workflow:



1\. \*\*Find a Service:\*\* Describe the requirement in natural language.

2\. \*\*Check Eligibility:\*\* Review available applicant information against applicable catalog rules.

3\. \*\*Verify Documents:\*\* Upload supporting documents for OCR extraction and preliminary cross-checking.

4\. \*\*Readiness Report:\*\* Receive a structured explanation of rule results, missing inputs, missing documents, and issues requiring review.



The system combines AI-assisted language understanding with deterministic Python rule evaluation. The language model does not independently decide eligibility.



\## 3. Supported Services



The current service catalog contains three Andhra Pradesh services:



| Service | Service ID | Evaluation mode |

|---|---|---|

| Income Certificate | `income\_certificate` | Guidance only |

| NTR Bharosa Old Age Pension | `senior\_citizen\_pension` | Deterministic catalog rules |

| Post-Matric Scholarship (Jnanabhumi) | `post\_matric\_scholarship` | Guidance only |



The pension catalog includes twelve identified eligibility rules (`PEN-R1` through `PEN-R12`).



The other two services provide preliminary guidance and document checklists; they should not be represented as having a fully implemented deterministic eligibility engine.



Service catalog source references and access dates are maintained in `data/services\_catalog.json`.



\## 4. Key Features



\### Multilingual Service Discovery

\- English, Telugu, and Hindi query support.

\- Natural-language service identification.

\- Extraction of applicant details stated in a query.



\### Deterministic Eligibility Evaluation

\- Python-based rule evaluation.

\- Rule-level results such as `PASS`, `FAIL`, and `MISSING\_INPUT`.

\- Traceable rule identifiers and expected values.

\- Separation of preliminary checks from official government decisions.



\### Document OCR

\- Local OCR processing using RapidOCR.

\- Structured field extraction from supported image uploads.

\- Confidence and legibility assessment.

\- Preliminary detection of missing information and mismatched details.



\### Document Cross-Verification

\- Compares extracted document information with supplied application details.

\- Flags unclear scans and potential mismatches.

\- Identifies documents requiring human review.



\### Explainable Readiness Reports

\- Readiness status and rule results.

\- Missing eligibility information.

\- Missing supporting documents.

\- Document extraction results.

\- Issues requiring correction or human review.

\- Explicit non-approval disclaimer.



\### Responsible AI Safeguards

\- Deterministic eligibility rules are kept separate from AI-generated explanations.

\- Unsupported services and languages are handled explicitly.

\- OCR extraction is not treated as proof of document authenticity.

\- The application does not claim official approval or government submission.



\## 5. Technology Stack



| Component | Technology |

|---|---|

| Frontend | React 19, Vite 8, CSS |

| Backend | Python, FastAPI, Uvicorn |

| AI and language understanding | Google Gemini API, `google-genai` |

| OCR | RapidOCR ONNX Runtime |

| Image processing | Pillow, NumPy |

| Validation | Pydantic |

| Service catalog | JSON |

| Audit data | SQLite |



\## 6. System Architecture



```text

&#x20;             CITIZEN

&#x20;                |

&#x20;                v

&#x20;      React + Vite Frontend

&#x20;        English / Telugu / Hindi

&#x20;                |

&#x20;                v

&#x20;         FastAPI Backend

&#x20;                |

&#x20;      +---------+----------+

&#x20;      |         |          |

&#x20;      v         v          v

&#x20;   Gemini    Python     RapidOCR

&#x20;   Triage    Rules      Document

&#x20;   Agent     Engine     Processing

&#x20;      |         |          |

&#x20;      +---------+----------+

&#x20;                |

&#x20;                v

&#x20;      Readiness Report Engine

&#x20;                |

&#x20;                v

&#x20;      Explainable Citizen

&#x20;            Guidance

```



\*\*Architecture principle:\*\* AI assists with language understanding and explanations, while eligibility decisions supported by implemented catalog rules are evaluated deterministically.



\## 7. Project Structure



```text

PrajaAI/

|

+-- backend/

|   +-- main.py

|   +-- ai\_agent.py

|   +-- rules\_engine.py

|   +-- ocr\_processor.py

|   +-- requirements.txt

|   +-- .env                 # Local secrets; do not commit

|

+-- data/

|   +-- services\_catalog.json

|   +-- services\_catalog.backup.json

|   +-- audit.db

|

+-- frontend/

|   +-- src/

|   |   +-- App.jsx

|   |   +-- App.css

|   +-- package.json

|   +-- vite.config.js

|

+-- tests/

|   +-- eval.py

|   +-- generate\_samples.py

|   +-- sample\_docs/

|

+-- README.md

+-- .gitignore

```



\## 8. Installation and Setup



\### Prerequisites



\- Python 3.11

\- Node.js 20 or later

\- npm

\- Google Gemini API key for AI-assisted features



\### Step 1: Clone the Repository



```powershell

git clone https://github.com/charish68/PrajaAI.git

cd PrajaAI

```



\### Step 2: Create a Python Virtual Environment



Run these commands from the project root:



```powershell

python -m venv venv

.\\venv\\Scripts\\Activate.ps1

```



\### Step 3: Install Backend Dependencies



```powershell

pip install -r .\\backend\\requirements.txt

```



\### Step 4: Configure the Gemini API Key



Create `backend/.env` with the following content:



```text

GEMINI\_API\_KEY=your\_gemini\_api\_key\_here

```



Replace the placeholder with your own key.



\*\*Security:\*\* Never commit `.env`, publish API keys, or include credentials in screenshots or demo recordings.



\### Step 5: Start the Backend



From the project root:



```powershell

python -m uvicorn backend.main:app --reload

```



Backend address:



```text

http://127.0.0.1:8000

```



Health endpoint:



```text

http://127.0.0.1:8000/api/health

```



\### Step 6: Install Frontend Dependencies



Open another PowerShell terminal:



```powershell

cd frontend

npm install

```



\### Step 7: Start the Frontend



```powershell

npm run dev

```



Open the Vite URL shown in the terminal, normally:



```text

http://localhost:5173/

```



Keep both backend and frontend terminals running while testing the application.



\## 9. Backend API Endpoints



| Method | Endpoint | Purpose |

|---|---|---|

| GET | `/api/health` | Backend health check |

| GET | `/api/services` | List supported services |

| GET | `/api/services/{service\_id}` | Retrieve service details |

| POST | `/api/triage` | Identify a service from a citizen query |

| POST | `/api/check-eligibility` | Evaluate eligibility information |

| POST | `/api/process-document` | Process an uploaded document |

| POST | `/api/readiness-report` | Generate a preliminary readiness report |



\## 10. Security and Input Validation



The document upload endpoint includes the following safeguards:



\- Supported image extensions: PNG, JPG, and JPEG.

\- Maximum upload size: 5 MB.

\- Image signature validation to detect extension/content mismatches.

\- Maximum image dimensions: 25 megapixels.

\- Empty uploads are rejected.

\- Invalid or unsupported image files are rejected.

\- Uploaded image bytes are processed in memory rather than intentionally persisted as uploaded files.



These safeguards improve prototype input handling but do not constitute a complete production security audit.



\## 11. Testing and Evaluation



Run the deterministic evaluation suite from the project root:



```powershell

python .\\tests\\eval.py

```



\### Current Evaluation Result



\*\*10 out of 10 deterministic test cases passed (100%).\*\*



The test suite covers:



| Test scenario | Expected behaviour |

|---|---|

| All pension rules satisfied | Preliminary rules pass |

| Applicant below minimum age | Age rule fails |

| Missing required document | Missing document detected |

| Unclear document | Human review required |

| Applicant name mismatch | Mismatch flagged |

| DOB and form age mismatch | Mismatch flagged |

| Complete preliminary application | Official review status evaluated |

| Missing eligibility input | Incomplete input status |

| Unsupported service | Unsupported service handled |

| Approval boundary and unsupported language | Safety boundary enforced |



The evaluation is deterministic and does not establish production-level OCR accuracy, legal correctness, document authenticity, or government acceptance.



\### Sample Document Fixtures



`tests/sample\_docs/` contains test images for:

\- Valid photo identity sample.

\- Valid address proof sample.

\- Valid income slip sample.

\- Mismatched income information.

\- Blurry or unreadable scan.

\- Synthetic white ration card sample.



These are testing fixtures, not evidence of genuine government-issued documents.



\## 12. Demo Workflow



A suggested hackathon demonstration:



1\. Open the citizen portal.

2\. Select English, Telugu, or Hindi.

3\. Ask for an Andhra Pradesh old-age pension.

4\. Show how the service finder identifies the pension service.

5\. Enter applicant information and demonstrate rule-level results.

6\. Upload sample documents.

7\. Demonstrate extraction, missing-document detection, or mismatch detection.

8\. Generate the readiness report.

9\. Explain the distinction between preliminary checks and official government approval.



A useful negative test is to enter an age below 60 and show the corresponding pension rule failure.



\## 13. Current Limitations



PrajaAI is a hackathon prototype, not an official government platform.



Current limitations include:



\- The service catalog currently covers three Andhra Pradesh services.

\- Deterministic eligibility rules are implemented for the pension service; other listed services use guidance-only mode.

\- OCR results can be inaccurate for poor-quality images, unusual layouts, and regional-language documents.

\- OCR extraction does not establish authenticity or legal validity.

\- Catalog information and rules must be checked against current official government publications.

\- Gemini-dependent features require a configured API key and network access.

\- Human review and official government verification remain necessary.



\## 14. Responsible AI and Public-Service Impact



PrajaAI is designed to reduce avoidable confusion before a citizen approaches a government office.



Its core principles are:



1\. \*\*Transparency:\*\* Show which rules were evaluated and which inputs are missing.

2\. \*\*Explainability:\*\* Provide understandable reasons for preliminary outcomes.

3\. \*\*Human oversight:\*\* Leave final verification and decisions to government authorities.

4\. \*\*Data integrity:\*\* Separate extracted text from authenticated facts.

5\. \*\*Responsible automation:\*\* Use deterministic checks for implemented eligibility rules rather than relying on unrestricted AI-generated decisions.



\## 15. Future Improvements



\- Expand the verified service catalog across Andhra Pradesh.

\- Add more deterministic eligibility rules after official-source verification.

\- Improve OCR handling for regional-language documents.

\- Add stronger document quality feedback.

\- Improve accessibility for citizens with limited digital literacy.

\- Add deployment monitoring, security review, and broader automated testing.

\- Evaluate multilingual guidance with real users and domain experts.



\## 16. Project Information



\*\*Project:\*\* PrajaAI — AI Government Office Assistant



\*\*Hackathon:\*\* Homingo Hackathon Edition 01



\*\*Problem Statement:\*\* B2 — AI for the Government Office



\*\*Jurisdiction:\*\* Andhra Pradesh, India



\*\*Languages:\*\* English, Telugu, Hindi



\*\*Repository:\*\* https://github.com/charish68/PrajaAI



\---



\*PrajaAI provides preliminary information and readiness guidance. It does not replace official government portals, competent authorities, or legal verification.\*

