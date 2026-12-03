import { useEffect, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import './App.css';
import { translations } from './translations';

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

const RULE_BASED_SERVICES = new Set(['senior_citizen_pension']);

const translateReportStatus = (status, labels) =>
  labels.statuses?.[status] || status;

const translateRuleDescription = (rule, labels) =>
  labels.ruleDescriptions?.[rule.rule_id] || rule.description;

const translateReportField = (field, labels) =>
  labels.fields?.[field] || field.replace(/_/g, ' ');

const translateReportDocument = (name, t) => {
  const entry = Object.entries(translations.en.documents || {}).find(
    ([, englishName]) => englishName === name
  );
  if (entry) return t.documents?.[entry[0]] || name;
  if (name === 'Local Residence Proof') {
    return t.documents?.address_proof || name;
  }
  return name;
};

const translateMismatchIssue = (issue, labels) => {
  if (issue?.startsWith('Applicant name')) return labels.issues.name;
  if (issue?.startsWith('Declared annual income')) return labels.issues.income;
  if (issue?.startsWith('Applicant age')) return labels.issues.age;
  return issue;
};

const translateExpectedValue = (value, labels) => {
  if (value === '== True' || value === 'True') return labels.expectedTrue;
  if (value === '== False' || value === 'False') return labels.expectedFalse;
  if (value === '>= 60') return '60+';
  return value;
};

const translateActualValue = (value, t) => {
  if (value === true) return t.yes;
  if (value === false) return t.no;
  if (value === null || value === undefined) return t.missing;
  return String(value);
};

const formatExtractedValue = (value, t) => {
  if (value === true) return t.yes;
  if (value === false) return t.no;
  if (value === null || value === undefined || value === '') return '—';
  return String(value);
};

function CivicEmblemIcon() {
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M12 2L4 5.5V11.5C4 16.8 7.4 21.6 12 23C16.6 21.6 20 16.8 20 11.5V5.5L12 2Z"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <path
        d="M8.8 12.2L11 14.4L15.4 9.8"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function NoticeIcon() {
  return (
    <svg
      className="disclaimer-icon"
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="9.5" stroke="currentColor" strokeWidth="1.8" />
      <path d="M12 8V12.5" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
      <circle cx="12" cy="16" r="1.1" fill="currentColor" />
    </svg>
  );
}

function UploadIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M12 16V4M12 4L7.5 8.5M12 4L16.5 8.5"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M4 16.5V18.5C4 19.6 4.9 20.5 6 20.5H18C19.1 20.5 20 19.6 20 18.5V16.5"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
      />
    </svg>
  );
}

export default function App() {
  const [step, setStep] = useState(1);
  const [language, setLanguage] = useState('en');
  const t = translations[language] || translations.en;
  const reportLabels = t.reportLabels || translations.en.reportLabels;

  const [services, setServices] = useState([]);
  const [query, setQuery] = useState('');
  const [triageResult, setTriageResult] = useState(null);
  const [selectedServiceId, setSelectedServiceId] = useState('');
  const [serviceDetail, setServiceDetail] = useState(null);
  const [answers, setAnswers] = useState({ applicant_name: '' });
  const [uploadedDocs, setUploadedDocs] = useState({});
  const [uploadingDocId, setUploadingDocId] = useState('');
  const [dragOverDocId, setDragOverDocId] = useState('');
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
      .catch(() => setError(translations.en.errorBackend));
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

  const handleLanguageChange = async (newLanguage) => {
    setLanguage(newLanguage);

    if (step !== 4 || !readinessReport) return;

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
          language: newLanguage,
        }),
      });

      const data = await res.json();

      if (!res.ok || data.error) {
        throw new Error(data.detail || data.error || 'Guidance refresh failed.');
      }

      setReadinessReport(data);
    } catch (err) {
      setError(err.message || 'Failed to refresh citizen guidance.');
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
    setDragOverDocId('');
    setError('');
  };

  const getRuleStatusMeta = (status) => {
    if (status === 'PASS') {
      return { className: 'badge-pass', label: reportLabels.pass };
    }
    if (status === 'FAIL') {
      return { className: 'badge-fail', label: reportLabels.fail };
    }
    if (status === 'MISSING_INPUT') {
      return { className: 'badge-warn', label: reportLabels.missingInput };
    }
    return { className: 'badge-neutral', label: status };
  };

  const requiredDocs = serviceDetail?.required_documents || [];
  const uploadedDocCount = requiredDocs.filter(
    (doc) => Boolean(uploadedDocs[doc.doc_id])
  ).length;
  const activeServiceName =
    t.serviceNames[selectedServiceId] || serviceDetail?.name || '';
  const ruleResults = readinessReport?.eligibility?.rule_results || [];

  return (
    <div className="app-shell">
      <div className="app-container">
        <header className="header">
          <div className="brand-group">
            <div className="brand-emblem">
              <CivicEmblemIcon />
            </div>
            <div>
              <div className="brand-title-row">
                <h1>{t.appTitle || 'PrajaAI'}</h1>
                <span className="brand-pill">
                  {t.appSubtitleBadge || 'AI Government Office Assistant'}
                </span>
              </div>
              <p className="header-subtitle">{t.subtitle}</p>
            </div>
          </div>

          <div className="lang-switcher" role="group" aria-label="Language">
            {[
              { code: 'en', label: 'English' },
              { code: 'te', label: 'తెలుగు' },
              { code: 'hi', label: 'हिन्दी' },
            ].map((l) => (
              <button
                key={l.code}
                type="button"
                className={`lang-btn ${language === l.code ? 'active' : ''}`}
                onClick={() => handleLanguageChange(l.code)}
                aria-pressed={language === l.code}
              >
                {l.label}
              </button>
            ))}
          </div>
        </header>

        <div className="disclaimer-banner" role="note">
          <NoticeIcon />
          <div>
            <strong>{t.prototype}:</strong> {t.disclaimer}
          </div>
        </div>

        {error && (
          <div className="error-box" role="alert">
            <span>
              {error === translations.en.errorBackend ? t.errorBackend : error}
            </span>
            <button
              type="button"
              className="error-dismiss"
              onClick={() => setError('')}
              aria-label="Dismiss error"
            >
              ×
            </button>
          </div>
        )}

        <nav className="stepper" aria-label="Application steps">
          {[
            { num: 1, label: t.steps[0] },
            { num: 2, label: t.steps[1] },
            { num: 3, label: t.steps[2] },
            { num: 4, label: t.steps[3] },
          ].map((s) => {
            const isReachable =
              s.num === 1 ||
              (s.num < 4 && Boolean(serviceDetail)) ||
              (s.num === 4 && Boolean(readinessReport));
            const stateClass =
              step === s.num ? 'active' : step > s.num ? 'done' : '';

            return (
              <button
                key={s.num}
                type="button"
                disabled={!isReachable}
                className={`step-pill ${stateClass} ${
                  !isReachable ? 'disabled' : ''
                }`}
                onClick={() => {
                  if (isReachable) setStep(s.num);
                }}
              >
                <span className="step-num">
                  {step > s.num ? '✓' : s.num}
                </span>
                <span className="step-label">{s.label}</span>
              </button>
            );
          })}
        </nav>

        {step === 1 && (
          <section className="card">
            <div className="card-header">
              <h2>{t.step1}</h2>
            </div>

            <p className="section-subtitle">{t.askLanguage}</p>

            <div className="sample-chips">
              {SAMPLE_PROMPTS.map((sp, i) => (
                <button
                  key={i}
                  type="button"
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
              placeholder={t.placeholder}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />

            <div className="query-actions">
              <button
                type="button"
                className="btn"
                onClick={handleTriage}
                disabled={loading || !query.trim()}
              >
                {loading && <span className="spinner" aria-hidden="true" />}
                {loading ? t.analyzing : t.identify}
              </button>

              {query && (
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={() => {
                    setQuery('');
                    setTriageResult(null);
                  }}
                >
                  {t.clear || 'Clear'}
                </button>
              )}
            </div>

            {triageResult && (
              <div className="triage-result">
                <div className="triage-meta">
                  <span>
                    <strong>{t.detected}:</strong>{' '}
                    <span className="badge badge-neutral">
                      {triageResult.detected_language.toUpperCase()}
                    </span>
                  </span>
                  <span>
                    <strong>{t.matched}:</strong>{' '}
                    <span
                      className={`badge ${
                        triageResult.matched_service_id === 'unsupported'
                          ? 'badge-warn'
                          : 'badge-pass'
                      }`}
                    >
                      {triageResult.matched_service_id === 'unsupported'
                        ? t.unsupportedService || 'No matching service found'
                        : t.serviceNames[triageResult.matched_service_id] ||
                          triageResult.matched_service_id}
                    </span>
                  </span>
                </div>

                <p className="triage-summary">
                  {triageResult.citizen_friendly_summary}
                </p>

                {serviceDetail && (
                  <button
                    type="button"
                    className="btn btn-accent"
                    onClick={() => setStep(2)}
                  >
                    {t.continueTo || t.continue} {activeServiceName} →
                  </button>
                )}
              </div>
            )}

            <hr className="section-divider" />

            <h3 className="catalog-heading">{t.catalog}</h3>

            <div className="service-grid">
              {services.map((svc) => {
                const isRuleChecked = RULE_BASED_SERVICES.has(svc.service_id);
                return (
                  <button
                    key={svc.service_id}
                    type="button"
                    className={`service-card ${
                      selectedServiceId === svc.service_id ? 'selected' : ''
                    }`}
                    onClick={async () => {
                      await loadServiceDetails(svc.service_id);
                      setStep(2);
                    }}
                  >
                    <div>
                      <div className="service-category">
                        {t.categories?.[svc.category] || svc.category}
                      </div>

                      <div className="service-title">
                        {t.serviceNames[svc.service_id] || svc.name}
                      </div>

                      <div className="service-desc">
                        {t.serviceDescriptions?.[svc.service_id] ||
                          svc.description}
                      </div>
                    </div>

                    <div className="service-footer">
                      <span
                        className={`service-mode-tag ${
                          isRuleChecked ? 'rule-audit' : ''
                        }`}
                      >
                        {isRuleChecked
                          ? t.deterministicTag || 'Rule Audit'
                          : t.guidanceTag || 'Guidance & Docs'}
                      </span>
                      <span className="service-action-link">
                        {t.selectServicePrompt || 'Select'} →
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </section>
        )}

        {step === 2 && serviceDetail && (
          <section className="card">
            <div className="card-header">
              <h2>
                {t.step2} — {activeServiceName}
              </h2>
            </div>

            <div className="source-meta-bar">
              <span>
                <strong>{t.source}:</strong>{' '}
                <a
                  href={serviceDetail.source_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  {serviceDetail.source_url}
                </a>
              </span>
              <span className="badge badge-neutral">
                {t.verified}: {serviceDetail.accessed_date}
              </span>
            </div>

            <div className="info-hint">
              <NoticeIcon />
              <span>{t.prefilledHint}</span>
            </div>

            <div className="form-stack">
              <div className="field-card">
                <label className="field-label" htmlFor="applicant-name-input">
                  {t.applicant}
                </label>
                <input
                  id="applicant-name-input"
                  type="text"
                  placeholder={t.applicantPlaceholder}
                  value={answers.applicant_name || ''}
                  onChange={(e) =>
                    setAnswers({
                      ...answers,
                      applicant_name: e.target.value,
                    })
                  }
                />
              </div>

              {serviceDetail.questions.map((q) => (
                <div key={q.field} className="field-card">
                  <label className="field-label" htmlFor={`field-${q.field}`}>
                    {t.questions[q.field] || q.label}
                  </label>

                  {q.type === 'boolean' ? (
                    <div
                      className="bool-toggle-group"
                      role="group"
                      aria-label={t.questions[q.field] || q.label}
                    >
                      <button
                        type="button"
                        className={`bool-btn ${
                          answers[q.field] === true ? 'selected-yes' : ''
                        }`}
                        aria-pressed={answers[q.field] === true}
                        onClick={() =>
                          setAnswers({
                            ...answers,
                            [q.field]:
                              answers[q.field] === true ? undefined : true,
                          })
                        }
                      >
                        {t.yes}
                      </button>
                      <button
                        type="button"
                        className={`bool-btn ${
                          answers[q.field] === false ? 'selected-no' : ''
                        }`}
                        aria-pressed={answers[q.field] === false}
                        onClick={() =>
                          setAnswers({
                            ...answers,
                            [q.field]:
                              answers[q.field] === false ? undefined : false,
                          })
                        }
                      >
                        {t.no}
                      </button>
                    </div>
                  ) : (
                    <input
                      id={`field-${q.field}`}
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
                </div>
              ))}
            </div>

            <div className="card-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setStep(1)}
              >
                {t.back}
              </button>

              <button
                type="button"
                className="btn"
                onClick={() => setStep(3)}
              >
                {t.nextDocs}
              </button>
            </div>
          </section>
        )}

        {step === 3 && serviceDetail && (
          <section className="card">
            <div className="card-header">
              <h2>{t.step3}</h2>
              <span className="doc-progress-pill">
                {uploadedDocCount} / {requiredDocs.length}{' '}
                {t.uploadedCountLabel || 'uploaded'}
              </span>
            </div>

            <p className="section-subtitle">{t.uploadInfo}</p>

            {requiredDocs.map((doc) => {
              const processed = uploadedDocs[doc.doc_id];
              const docTitle = t.documents[doc.doc_id] || doc.name;
              const isUploading = uploadingDocId === doc.doc_id;
              const isDragging = dragOverDocId === doc.doc_id;

              return (
                <div
                  key={doc.doc_id}
                  className={`doc-item ${processed ? 'uploaded' : ''} ${
                    isDragging ? 'dragging' : ''
                  }`}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragOverDocId(doc.doc_id);
                  }}
                  onDragLeave={() => setDragOverDocId('')}
                  onDrop={(e) => {
                    e.preventDefault();
                    setDragOverDocId('');
                    const droppedFile = e.dataTransfer.files?.[0];
                    if (droppedFile) {
                      handleDocUpload(doc.doc_id, docTitle, droppedFile);
                    }
                  }}
                >
                  <div className="doc-item-header">
                    <span className="doc-title">{docTitle}</span>

                    {processed ? (
                      <span
                        className={`badge ${
                          processed.is_legible ? 'badge-pass' : 'badge-warn'
                        }`}
                      >
                        {processed.is_legible
                          ? `${t.ocrExtracted || 'OCR Extracted'} (${Math.round(
                              processed.confidence * 100
                            )}%)`
                          : t.unclear}
                      </span>
                    ) : (
                      <span className="badge badge-neutral">
                        {t.notUploaded}
                      </span>
                    )}
                  </div>

                  <p className="doc-reason">
                    <strong>{t.whyRequired}</strong> {doc.reason}
                  </p>

                  <div className="upload-zone">
                    <label className="upload-trigger">
                      <UploadIcon />
                      <span>
                        {processed
                          ? t.replaceFile || 'Replace File'
                          : t.chooseFile || 'Upload PNG / JPEG'}
                      </span>
                      <input
                        className="hidden-file-input"
                        type="file"
                        accept=".png,.jpg,.jpeg,image/png,image/jpeg"
                        onChange={(e) => {
                          handleDocUpload(
                            doc.doc_id,
                            docTitle,
                            e.target.files?.[0]
                          );
                          e.target.value = '';
                        }}
                      />
                    </label>
                    <span className="upload-hint">
                      {t.dragHint || 'or drag & drop image here (max 5 MB)'}
                    </span>
                  </div>

                  {isUploading && (
                    <div className="ocr-loading">
                      <span
                        className="spinner spinner-dark"
                        aria-hidden="true"
                      />
                      <span>{t.runningOCR}</span>
                    </div>
                  )}

                  {processed && (
                    <div className="extracted-box">
                      <div className="extracted-title">{t.extracted}</div>
                      {Object.keys(processed.extracted_fields || {}).length >
                      0 ? (
                        <div className="extracted-grid">
                          {Object.entries(processed.extracted_fields).map(
                            ([fieldKey, fieldValue]) => (
                              <div key={fieldKey} className="extracted-kv">
                                <span className="extracted-k">
                                  {translateReportField(fieldKey, reportLabels)}
                                </span>
                                <span className="extracted-v">
                                  {formatExtractedValue(fieldValue, t)}
                                </span>
                              </div>
                            )
                          )}
                        </div>
                      ) : (
                        <span style={{ fontSize: '0.86rem', color: '#475569' }}>
                          {t.noFields}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              );
            })}

            <div className="card-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setStep(2)}
              >
                {t.back}
              </button>

              <button
                type="button"
                className="btn btn-accent"
                onClick={handleGenerateReport}
                disabled={loading || Boolean(uploadingDocId)}
              >
                {loading && <span className="spinner" aria-hidden="true" />}
                {loading ? t.generating : t.runReport}
              </button>
            </div>
          </section>
        )}

        {step === 4 && readinessReport && (
          <section className="card">
            <div
              className={`report-status-banner ${
                readinessReport.ready_for_official_review
                  ? 'ready'
                  : 'attention'
              }`}
            >
              <div>
                <h2 style={{ margin: 0 }}>{t.report}</h2>
                <div
                  style={{
                    fontSize: '0.9rem',
                    color: '#475569',
                    marginTop: 4,
                  }}
                >
                  {t.serviceNames[selectedServiceId] ||
                    readinessReport.service_name}
                </div>
              </div>

              <span
                className={`badge ${
                  readinessReport.ready_for_official_review
                    ? 'badge-pass'
                    : 'badge-warn'
                }`}
              >
                {translateReportStatus(
                  readinessReport.overall_status,
                  reportLabels
                )}
              </span>
            </div>

            <div className="status-facts-grid">
              <div className="status-fact-card">
                <div className="status-fact-label">{t.ready}</div>
                <div className="status-fact-value">
                  <span
                    className={`badge ${
                      readinessReport.ready_for_official_review
                        ? 'badge-pass'
                        : 'badge-warn'
                    }`}
                  >
                    {readinessReport.ready_for_official_review ? t.yes : t.no}
                  </span>
                </div>
              </div>

              <div className="status-fact-card">
                <div className="status-fact-label">
                  {t.governmentSubmission}
                </div>
                <div className="status-fact-value">{t.notSubmitted}</div>
              </div>

              <div className="status-fact-card">
                <div className="status-fact-label">{t.officialApproval}</div>
                <div className="status-fact-value">{t.notGranted}</div>
              </div>
            </div>

            <h3 className="report-section-title">
              {t.ruleAudit} ({activeServiceName || readinessReport.service_name})
            </h3>

            {ruleResults.length > 0 ? (
              <div className="table-scroll">
                <table className="rule-table">
                  <thead>
                    <tr>
                      <th>{t.ruleId}</th>
                      <th>{t.criteria}</th>
                      <th>{t.expected}</th>
                      <th>{t.yourInput}</th>
                      <th>{t.result}</th>
                    </tr>
                  </thead>

                  <tbody>
                    {ruleResults.map((r) => {
                      const statusMeta = getRuleStatusMeta(r.status);
                      return (
                        <tr key={r.rule_id}>
                          <td>
                            <strong>{r.rule_id}</strong>
                          </td>
                          <td>{translateRuleDescription(r, reportLabels)}</td>
                          <td>
                            {translateExpectedValue(r.expected, reportLabels)}
                          </td>
                          <td>{translateActualValue(r.actual, t)}</td>
                          <td>
                            <span className={`badge ${statusMeta.className}`}>
                              {statusMeta.label}
                            </span>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="info-hint">
                <NoticeIcon />
                <span>{t.noRulesNotice}</span>
              </div>
            )}

            {readinessReport.mismatches?.length > 0 && (
              <div>
                <h3
                  className="report-section-title"
                  style={{ color: '#b91c1c' }}
                >
                  {t.mismatch}
                </h3>

                {readinessReport.mismatches.map((m, idx) => (
                  <div key={idx} className="mismatch-card">
                    <div>
                      <strong>
                        {translateReportDocument(m.document, t)} (
                        {translateReportField(m.field, reportLabels)}):
                      </strong>{' '}
                      {translateMismatchIssue(m.issue, reportLabels)}
                    </div>
                    <div className="mismatch-compare">
                      <span className="compare-pill">
                        {reportLabels.form}:{' '}
                        <code>{String(m.form_value)}</code>
                      </span>
                      <span className="compare-pill">
                        {reportLabels.document}:{' '}
                        <code>{String(m.document_value)}</code>
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {readinessReport.missing_documents?.length > 0 && (
              <div>
                <h3
                  className="report-section-title"
                  style={{ color: '#b45309' }}
                >
                  {t.missingDocs}
                </h3>

                <div className="missing-docs-box">
                  <ul>
                    {readinessReport.missing_documents.map((docName, idx) => (
                      <li key={idx}>{translateReportDocument(docName, t)}</li>
                    ))}
                  </ul>
                </div>
              </div>
            )}

            <h3 className="report-section-title">{t.guidance}</h3>

            <div className="guidance-box">
              <ReactMarkdown>
                {readinessReport.citizen_guidance || ''}
              </ReactMarkdown>
            </div>

            <div className="card-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setStep(3)}
              >
                {t.backToDocs}
              </button>

              <div className="card-actions-right">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => window.print()}
                >
                  {t.printReport || 'Print / Save Summary'}
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={handleNewCheck}
                >
                  {t.newCheck} →
                </button>
              </div>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
