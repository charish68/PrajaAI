
import { useEffect, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import './App.css';

const API_BASE = 'http://127.0.0.1:8000/api';

const SAMPLE_PROMPTS = [
  {
    lang: 'en',
    label: 'EN: Income Certificate',
    text: 'I need an income certificate for college admission. I am 21 years old, a permanent resident, and our annual family income is 180000.',
  },
  {
    lang: 'te',
    label: 'TE: వృద్ధాప్య పెన్షన్',
    text: 'నా వయస్సు 66 సంవత్సరాలు, నేను ఈ రాష్ట్ర శాశ్వత నివాసిని, మా వార్షిక ఆదాయం 150000 రూపాయలు. నాకు వృద్ధాప్య పెన్షన్ కావాలి.',
  },
  {
    lang: 'hi',
    label: 'HI: छात्रवृत्ति (Scholarship)',
    text: 'मैं कॉलेज का छात्र हूं, मेरी पिछली परीक्षा में 74% अंक आए हैं और परिवार की वार्षिक आय 190000 है। मुझे छात्रवृत्ति चाहिए।',
  },
];

export default function App() {
  const [step, setStep] = useState(1);
  const [language, setLanguage] = useState('en');
  const [services, setServices] = useState([]);
  const [query, setQuery] = useState('');
  const [triageResult, setTriageResult] = useState(null);
  const [selectedServiceId, setSelectedServiceId] = useState('');
  const [serviceDetail, setServiceDetail] = useState(null);
  const [answers, setAnswers] = useState({ applicant_name: '' });
  const [uploadedDocs, setUploadedDocs] = useState({});
  const [uploadingDocId, setUploadingDocId] = useState('');
  const [readinessReport, setReadinessReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    fetch(`${API_BASE}/services`)
      .then((res) => {
        if (!res.ok) throw new Error('Failed to load service catalog.');
        return res.json();
      })
      .then((data) => setServices(data.services || []))
      .catch(() =>
        setError(
          'Cannot connect to PrajaAI backend on port 8000. Make sure FastAPI is running.'
        )
      );
  }, []);

  const loadServiceDetails = async (serviceId, prefill = {}) => {
    if (!serviceId || serviceId === 'unsupported') return;

    setLoading(true);
    setError('');

    try {
      const res = await fetch(`${API_BASE}/services/${serviceId}`);

      if (!res.ok) {
        throw new Error('Service details not found.');
      }

      const detail = await res.json();

      setSelectedServiceId(serviceId);
      setServiceDetail(detail);

      setAnswers((prev) => ({
        applicant_name: prev.applicant_name || '',
        ...prefill,
      }));

      setUploadedDocs({});
      setReadinessReport(null);
    } catch (err) {
      setError(err.message || 'Failed to load service details.');
    } finally {
      setLoading(false);
    }
  };

  const handleTriage = async () => {
    if (!query.trim()) return;

    setLoading(true);
    setError('');

    try {
      const res = await fetch(`${API_BASE}/triage`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query,
          preferred_language: language,
        }),
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(
          data.detail || `Service analysis failed (HTTP ${res.status}).`
        );
      }

      if (data.error) {
        throw new Error(data.error);
      }

      setTriageResult(data);

      if (['en', 'te', 'hi'].includes(data.detected_language)) {
        setLanguage(data.detected_language);
      }

      if (
        data.matched_service_id &&
        data.matched_service_id !== 'unsupported'
      ) {
        await loadServiceDetails(
          data.matched_service_id,
          data.extracted_answers || {}
        );
      }
    } catch (err) {
      setError(
        err.message || 'Failed to analyze request. Check backend connection.'
      );
    } finally {
      setLoading(false);
    }
  };

  const handleDocUpload = async (docId, docLabel, file) => {
    if (!file) return;

    setUploadingDocId(docId);

    setUploadedDocs((prev) => {
      const next = { ...prev };
      delete next[docId];
      return next;
    });

    setError('');

    try {
      const formData = new FormData();
      formData.append('doc_id', docId);
      formData.append('doc_label', docLabel);
      formData.append('file', file);

      const res = await fetch(`${API_BASE}/process-document`, {
        method: 'POST',
        body: formData,
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(
          data.detail || `Upload failed (HTTP ${res.status}).`
        );
      }

      if (data.error) {
        throw new Error(data.error);
      }

      setUploadedDocs((prev) => ({
        ...prev,
        [docId]: data,
      }));
    } catch (err) {
      setError(err.message || `OCR failed for ${docLabel}.`);
    } finally {
      setUploadingDocId('');
    }
  };

  const handleGenerateReport = async () => {
    setLoading(true);
    setError('');

    try {
      const res = await fetch(`${API_BASE}/readiness-report`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          service_id: selectedServiceId,
          answers,
          uploaded_docs: Object.values(uploadedDocs),
          language,
        }),
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(
          data.detail || `Report generation failed (HTTP ${res.status}).`
        );
      }

      if (data.error) {
        throw new Error(data.error);
      }

      setReadinessReport(data);
      setStep(4);
    } catch (err) {
      setError(err.message || 'Failed to generate readiness report.');
    } finally {
      setLoading(false);
    }
  };

  const handleNewCheck = () => {
    setStep(1);
    setQuery('');
    setTriageResult(null);
    setSelectedServiceId('');
    setServiceDetail(null);
    setAnswers({ applicant_name: '' });
    setUploadedDocs({});
    setReadinessReport(null);
    setUploadingDocId('');
    setError('');
  };

  return (
    <div className="app-container">
      <header className="header">
        <div>
          <h1>PrajaAI — AI Government Office Assistant</h1>
          <p>
            Transparent eligibility checks, document OCR pre-verification
            &amp; citizen guidance
          </p>
        </div>

        <div className="lang-switcher">
          {[
            { code: 'en', label: 'English' },
            { code: 'te', label: 'తెలుగు' },
            { code: 'hi', label: 'हिन्दी' },
          ].map((l) => (
            <button
              key={l.code}
              className={`lang-btn ${language === l.code ? 'active' : ''}`}
              onClick={() => setLanguage(l.code)}
            >
              {l.label}
            </button>
          ))}
        </div>
      </header>

      <div className="disclaimer-banner">
        <strong>Prototype Notice:</strong> PrajaAI performs preliminary
        eligibility &amp; document readiness checks based on published rules.
        It does <strong>not</strong> officially approve applications, verify
        government IDs, or issue certificates.
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="stepper">
        {[
          { num: 1, label: '1. Find Service' },
          { num: 2, label: '2. Check Eligibility' },
          { num: 3, label: '3. Verify Documents' },
          { num: 4, label: '4. Readiness Report' },
        ].map((s) => (
          <div
            key={s.num}
            className={`step-pill ${
              step === s.num ? 'active' : step > s.num ? 'done' : ''
            }`}
            onClick={() => {
              if (s.num === 1 || serviceDetail) setStep(s.num);
            }}
          >
            {s.label}
          </div>
        ))}
      </div>

      {step === 1 && (
        <div className="card">
          <h2>Step 1: Describe What Government Service You Need</h2>

          <p style={{ color: '#475569', fontSize: '0.92rem' }}>
            Ask in English, Telugu, or Hindi — or click a sample scenario below:
          </p>

          <div className="sample-chips">
            {SAMPLE_PROMPTS.map((sp, i) => (
              <button
                key={i}
                className="chip"
                onClick={() => {
                  setQuery(sp.text);
                  setLanguage(sp.lang);
                }}
              >
                {sp.label}
              </button>
            ))}
          </div>

          <textarea
            rows={3}
            placeholder="Example: I am 65 years old and need an old age pension..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />

          <button
            className="btn"
            onClick={handleTriage}
            disabled={loading || !query.trim()}
          >
            {loading ? 'Analyzing Request...' : 'Identify Service with AI'}
          </button>

          {triageResult && (
            <div
              style={{
                marginTop: 18,
                padding: 14,
                background: '#f1f5f9',
                borderRadius: 10,
              }}
            >
              <div>
                <strong>Detected Language:</strong>{' '}
                {triageResult.detected_language.toUpperCase()} &nbsp;|&nbsp;
                <strong>Matched Service:</strong>{' '}
                <span
                  className={`badge ${
                    triageResult.matched_service_id === 'unsupported'
                      ? 'badge-warn'
                      : 'badge-pass'
                  }`}
                >
                  {triageResult.matched_service_id}
                </span>
              </div>

              <p style={{ marginBottom: 8 }}>
                {triageResult.citizen_friendly_summary}
              </p>

              {serviceDetail && (
                <button className="btn" onClick={() => setStep(2)}>
                  Continue to {serviceDetail.name} →
                </button>
              )}
            </div>
          )}

          <hr style={{ margin: '22px 0', borderColor: '#e2e8f0' }} />

          <h3 style={{ fontSize: '1.05rem', marginBottom: 8 }}>
            Or Select Directly from Verified Catalog:
          </h3>

          <div className="service-grid">
            {services.map((svc) => (
              <div
                key={svc.service_id}
                className={`service-card ${
                  selectedServiceId === svc.service_id ? 'selected' : ''
                }`}
                onClick={async () => {
                  await loadServiceDetails(svc.service_id);
                  setStep(2);
                }}
              >
                <div
                  style={{
                    fontSize: '0.78rem',
                    color: '#0f766e',
                    fontWeight: 700,
                  }}
                >
                  {svc.category}
                </div>

                <div style={{ fontWeight: 700, margin: '4px 0' }}>
                  {svc.name}
                </div>

                <div style={{ fontSize: '0.85rem', color: '#475569' }}>
                  {svc.description}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {step === 2 && serviceDetail && (
        <div className="card">
          <h2>Step 2: Eligibility Questions — {serviceDetail.name}</h2>

          <p style={{ fontSize: '0.88rem', color: '#475569' }}>
            Source:{' '}
            <a
              href={serviceDetail.source_url}
              target="_blank"
              rel="noreferrer"
            >
              {serviceDetail.source_url}
            </a>{' '}
            (Verified: {serviceDetail.accessed_date})
          </p>

          <label>
            <strong>Applicant Full Name (as printed on documents)</strong>
            <input
              type="text"
              placeholder="e.g., Ramesh Kumar"
              value={answers.applicant_name || ''}
              onChange={(e) =>
                setAnswers({
                  ...answers,
                  applicant_name: e.target.value,
                })
              }
            />
          </label>

          {serviceDetail.questions.map((q) => (
            <label key={q.field}>
              <strong>{q.label}</strong>

              {q.type === 'boolean' ? (
                <select
                  value={
                    answers[q.field] === undefined
                      ? ''
                      : String(answers[q.field])
                  }
                  onChange={(e) =>
                    setAnswers({
                      ...answers,
                      [q.field]:
                        e.target.value === ''
                          ? undefined
                          : e.target.value === 'true',
                    })
                  }
                >
                  <option value="">-- Select Yes or No --</option>
                  <option value="true">Yes</option>
                  <option value="false">No</option>
                </select>
              ) : (
                <input
                  type="number"
                  value={answers[q.field] ?? ''}
                  onChange={(e) =>
                    setAnswers({
                      ...answers,
                      [q.field]:
                        e.target.value === ''
                          ? undefined
                          : Number(e.target.value),
                    })
                  }
                />
              )}
            </label>
          ))}

          <div style={{ marginTop: 12 }}>
            <button
              className="btn btn-secondary"
              onClick={() => setStep(1)}
            >
              ← Back
            </button>

            <button className="btn" onClick={() => setStep(3)}>
              Next: Document Checklist &amp; OCR →
            </button>
          </div>
        </div>
      )}

      {step === 3 && serviceDetail && (
        <div className="card">
          <h2>Step 3: Required Document Checklist &amp; AI OCR Pre-Check</h2>

          <p style={{ fontSize: '0.9rem', color: '#475569' }}>
            Upload PNG or JPEG document images. Files are processed in memory
            only and never stored on disk.
          </p>

          {serviceDetail.required_documents.map((doc) => {
            const processed = uploadedDocs[doc.doc_id];

            return (
              <div key={doc.doc_id} className="doc-item">
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    flexWrap: 'wrap',
                    gap: 8,
                  }}
                >
                  <strong>{doc.name}</strong>

                  {processed ? (
                    <span
                      className={`badge ${
                        processed.is_legible ? 'badge-pass' : 'badge-warn'
                      }`}
                    >
                      {processed.is_legible
                        ? `OCR Extracted (${Math.round(
                            processed.confidence * 100
                          )}%)`
                        : 'Unclear Scan — Review Needed'}
                    </span>
                  ) : (
                    <span className="badge badge-fail">
                      Not Uploaded Yet
                    </span>
                  )}
                </div>

                <p
                  style={{
                    fontSize: '0.86rem',
                    color: '#475569',
                    margin: '6px 0 10px',
                  }}
                >
                  <em>Why required:</em> {doc.reason}
                </p>

                <input
                  type="file"
                  accept=".png,.jpg,.jpeg,image/png,image/jpeg"
                  onChange={(e) =>
                    handleDocUpload(
                      doc.doc_id,
                      doc.name,
                      e.target.files?.[0]
                    )
                  }
                />

                {uploadingDocId === doc.doc_id && (
                  <p style={{ fontSize: '0.85rem' }}>
                    Running local RapidOCR &amp; AI field extraction...
                  </p>
                )}

                {processed && (
                  <div
                    style={{
                      marginTop: 8,
                      fontSize: '0.85rem',
                      background: 'white',
                      padding: 10,
                      borderRadius: 8,
                      border: '1px solid #e2e8f0',
                    }}
                  >
                    <strong>Extracted Fields:</strong>{' '}
                    {Object.keys(processed.extracted_fields || {}).length > 0
                      ? JSON.stringify(processed.extracted_fields)
                      : 'No structured fields detected (document may be blurry or blank).'}
                  </div>
                )}
              </div>
            );
          })}

          <div style={{ marginTop: 14 }}>
            <button
              className="btn btn-secondary"
              onClick={() => setStep(2)}
            >
              ← Back
            </button>

            <button
              className="btn"
              onClick={handleGenerateReport}
              disabled={loading || Boolean(uploadingDocId)}
            >
              {loading
                ? 'Generating Readiness Report...'
                : 'Run Final Pre-Verification Report →'}
            </button>
          </div>
        </div>
      )}

      {step === 4 && readinessReport && (
        <div className="card">
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: 10,
            }}
          >
            <h2 style={{ margin: 0 }}>Preliminary Readiness Report</h2>

            <span
              className={`badge ${
                readinessReport.ready_for_official_review
                  ? 'badge-pass'
                  : 'badge-warn'
              }`}
            >
              {readinessReport.overall_status}
            </span>
          </div>

          <h3 style={{ marginTop: 18, fontSize: '1.05rem' }}>
            1. Deterministic Rule Audit ({readinessReport.service_name})
          </h3>

          <table className="rule-table">
            <thead>
              <tr>
                <th>Rule ID</th>
                <th>Criteria</th>
                <th>Expected</th>
                <th>Your Input</th>
                <th>Result</th>
              </tr>
            </thead>

            <tbody>
              {(readinessReport.eligibility?.rule_results || []).map((r) => (
                <tr key={r.rule_id}>
                  <td>
                    <strong>{r.rule_id}</strong>
                  </td>
                  <td>{r.description}</td>
                  <td>{r.expected}</td>
                  <td>
                    {r.actual === null ? 'Missing' : String(r.actual)}
                  </td>
                  <td>
                    <span
                      className={`badge ${
                        r.status === 'PASS' ? 'badge-pass' : 'badge-fail'
                      }`}
                    >
                      {r.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {readinessReport.mismatches?.length > 0 && (
            <div style={{ marginTop: 16 }}>
              <h3 style={{ fontSize: '1.05rem', color: '#b91c1c' }}>
                2. Document vs. Application Mismatches Detected
              </h3>

              {readinessReport.mismatches.map((m, idx) => (
                <div key={idx} className="error-box">
                  <strong>
                    {m.document} ({m.field}):
                  </strong>{' '}
                  {m.issue} (Form: <code>{String(m.form_value)}</code> vs.
                  Document: <code>{String(m.document_value)}</code>)
                </div>
              ))}
            </div>
          )}

          {readinessReport.missing_documents?.length > 0 && (
            <div style={{ marginTop: 16 }}>
              <h3 style={{ fontSize: '1.05rem', color: '#b45309' }}>
                Missing Documents
              </h3>

              <ul>
                {readinessReport.missing_documents.map((docName, idx) => (
                  <li key={idx}>{docName}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="guidance-box" style={{ marginTop: 16 }}>
            <p>
              <strong>Ready for Official Review:</strong>{' '}
              {readinessReport.ready_for_official_review ? 'Yes' : 'No'}
            </p>

            <p>
              <strong>Government Submission:</strong> Not performed by PrajaAI.
              Use the official government process.
            </p>

            <p>
              <strong>Official Approval:</strong> Not granted.
            </p>
          </div>

          <h3 style={{ marginTop: 18, fontSize: '1.05rem' }}>
            Citizen Guidance &amp; Next Steps
          </h3>

          <div className="guidance-box">
            <ReactMarkdown>
              {readinessReport.citizen_guidance || ''}
            </ReactMarkdown>
          </div>

          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: 12,
              marginTop: 24,
              paddingTop: 18,
              borderTop: '1px solid #e2e8f0',
            }}
          >
            <button
              className="btn btn-secondary"
              onClick={() => setStep(3)}
            >
              ← Edit Documents
            </button>

            <button className="btn" onClick={handleNewCheck}>
              Start New Check →
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
