/* =========================================================================
   ShieldX v2 — Identity Intelligence & Document Verification Platform
   Enterprise Frontend (connected directly to live FastAPI backend)
   ========================================================================= */
(function () {
  'use strict';

  const ICONS = {
    logo: `<svg class="brand-glyph" viewBox="0 0 40 40" fill="none"><path d="M20 3 34 9v11c0 9.4-6 16.7-14 17-8-.3-14-7.6-14-17V9l14-6Z" fill="#0AA6A6"/><path d="M20 3 34 9v11c0 9.4-6 16.7-14 17V3Z" fill="#5EEAD4"/><path d="m14 20 4 4 8-8" stroke="#0B1524" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    dashboard: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/></svg>`,
    scan: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 7V4a1 1 0 0 1 1-1h3M17 3h3a1 1 0 0 1 1 1v3M21 17v3a1 1 0 0 1-1 1h-3M7 21H4a1 1 0 0 1-1-1v-3"/><line x1="3" y1="12" x2="21" y2="12"/></svg>`,
    cases: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 7a2 2 0 0 1 2-2h3l2 2h9a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z"/></svg>`,
    analytics: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>`,
    audit: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 3h6l1 3H8l1-3Z"/><rect x="4" y="6" width="16" height="15" rx="2"/><line x1="8" y1="11" x2="16" y2="11"/><line x1="8" y1="15" x2="13" y2="15"/></svg>`,
    ml: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><circle cx="19" cy="5" r="2"/><circle cx="5" cy="5" r="2"/><circle cx="19" cy="19" r="2"/><circle cx="5" cy="19" r="2"/><path d="M14.2 9.8 17.6 6.4M9.8 9.8 6.4 6.4M14.2 14.2l3.4 3.4M9.8 14.2l-3.4 3.4"/></svg>`,
    settings: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 0 1-4 0v-.1a1.7 1.7 0 0 0-1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 0 1 0-4h.1a1.7 1.7 0 0 0 1.5-1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 0 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9V9c.2.7.8 1.2 1.5 1.2H21a2 2 0 0 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"/></svg>`,
    search: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>`,
    bell: `<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/></svg>`,
    menu: `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>`,
    check: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6"><polyline points="20 6 9 17 4 12"/></svg>`,
    x: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>`,
    alert: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 9v4M12 17h.01M10.3 3.86 1.8 18a1.6 1.6 0 0 0 1.4 2.4h17.6a1.6 1.6 0 0 0 1.4-2.4L13.7 3.86a1.6 1.6 0 0 0-2.8 0Z"/></svg>`,
    download: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 3v12"/><polyline points="7 10 12 15 17 10"/><path d="M4 19h16"/></svg>`,
    lock: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>`,
    plus: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>`,
    shield: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 3 4 6v6c0 5 3.4 8.4 8 9 4.6-.6 8-4 8-9V6l-8-3Z"/><path d="m9 12 2 2 4-4"/></svg>`,
    doc: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/></svg>`,
    face: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><path d="M9 10h.01M15 10h.01M8 15c1.2 1.2 2.4 1.8 4 1.8s2.8-.6 4-1.8"/></svg>`,
    refresh: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>`,
    back: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><polyline points="15 18 9 12 15 6"/></svg>`,
    chev: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><polyline points="9 18 15 12 9 6"/></svg>`,
    logout: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>`,
    zoomIn: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="11" y1="8" x2="11" y2="14"/><line x1="8" y1="11" x2="14" y2="11"/></svg>`,
    rotate: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M21 2v6h-6"/><path d="M21 13a9 9 0 1 1-3-6.7L21 8"/></svg>`,
  };
  const icon = (n) => ICONS[n] || '';

  const DOC_TYPES = ['Aadhaar Card', 'PAN Card', 'Passport', 'Voter ID', 'Driver’s License', 'Visa', 'Residence Permit'];
  const OCR_LANGUAGES = [
    ['eng', 'English'],
    ['hin+eng', 'Hindi + English (हिन्दी)'],
    ['ben+eng', 'Bengali + English (বাংলা)'],
    ['tam+eng', 'Tamil + English (தமிழ்)'],
    ['tel+eng', 'Telugu + English (తెలుగు)'],
    ['mar+eng', 'Marathi + English (मराठी)'],
    ['guj+eng', 'Gujarati + English (ગુજરાતી)'],
    ['kan+eng', 'Kannada + English (ಕನ್ನಡ)'],
    ['mal+eng', 'Malayalam + English (മലയാളം)'],
    ['pan+eng', 'Punjabi + English (ਪੰਜਾਬੀ)'],
    ['ori+eng', 'Odia + English (ଓଡ଼ିଆ)'],
  ];

  // Dev/Demo quick-fill only surfaced when backend public-info reports non-production
  const NON_PROD_DEMO_ACCOUNTS = [
    { role: 'Administrator', u: 'admin', p: 'Admin1234!' },
    { role: 'Analyst', u: 'analyst', p: 'Analyst1234!' },
    { role: 'Reviewer', u: 'reviewer', p: 'Reviewer1234!' },
    { role: 'Auditor', u: 'auditor', p: 'Auditor1234!' },
  ];

  const state = {
    publicInfo: { environment: 'development', is_demo: false, version: '2.0.0' },
    healthStatus: 'ok',
    token: localStorage.getItem('shieldx_access_token') || null,
    user: null,
    permissions: {},
    roleMatrix: {},
    view: 'dashboard',
    sidebarOpen: false,
    userMenuOpen: false,
    notifOpen: false,
    notifications: { unread_count: 0, items: [] },
    charts: {},
    blobUrls: [],

    // Dashboard state
    dashRange: '30d',
    dashSource: 'all',
    dashData: null,

    // Case list state
    caseFilters: {
      q: '', classification: 'All', case_status: 'All', doc_type: 'All',
      priority: 'All', data_source: 'all', duplicate_only: false, assigned_to_me: false,
      sort_by: 'created_at', sort_dir: 'desc', page: 1, page_size: 15,
    },
    casesData: null,
    savedViews: [],
    reviewersList: [],

    // Case Review Workspace state
    activeCaseId: null,
    activeCase: null,
    caseTab: 'overview',
    selectedDocId: null,
    docZoom: 1,
    docRotate: 0,

    // Analytics state
    analyticsData: null,

    // Audit state
    auditFilters: { q: '', action: 'All', actor_role: 'All', result: 'All', page: 1, page_size: 25 },
    auditData: null,
    auditVerifyReport: null,
    auditBackups: [],

    // ML Governance state
    mlData: null,
    mlSamples: [],
    mlTab: 'models',

    // Settings state
    settingsTab: 'rbac',
    settingsData: null,
    usersList: [],
    sessionsList: [],
    integrationsData: null,
    capabilitiesData: null,

    // New Screening Wizard
    wizard: null,
  };

  function esc(s) {
    return (s == null ? '' : String(s)).replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[c]));
  }
  function fmtDate(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    return isNaN(d) ? esc(iso) : d.toLocaleDateString('en-IN', { year: 'numeric', month: 'short', day: 'numeric' });
  }
  function fmtDateTime(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    return isNaN(d) ? esc(iso) : d.toLocaleString('en-IN', { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  }
  function initials(name) {
    return (name || 'SX').split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase();
  }
  function humanize(s) {
    return (s || '—').replace(/_/g, ' ');
  }
  function clsBadge(cls) {
    if (cls === 'LOW_RISK') return `<span class="badge badge-safe">Low Risk</span>`;
    if (cls === 'HIGH_RISK') return `<span class="badge badge-danger">High Risk</span>`;
    if (cls === 'INSUFFICIENT_EVIDENCE') return `<span class="badge badge-purple">Insufficient Evidence</span>`;
    if (cls === 'REVIEW_REQUIRED') return `<span class="badge badge-warn">Review Required</span>`;
    return `<span class="badge badge-neutral">${esc(humanize(cls))}</span>`;
  }
  function statusBadge(st) {
    const map = {
      VERIFIED: 'badge-safe',
      PENDING_REVIEW: 'badge-brand',
      FURTHER_VERIFICATION_REQUIRED: 'badge-info',
      ESCALATED: 'badge-warn',
      REJECTED: 'badge-danger',
      UNABLE_TO_DETERMINE: 'badge-purple',
    };
    return `<span class="badge ${map[st] || 'badge-neutral'}">${esc(humanize(st))}</span>`;
  }
  function prioBadge(p) {
    const map = { URGENT: 'badge-danger', HIGH: 'badge-warn', NORMAL: 'badge-neutral', LOW: 'badge-safe' };
    return `<span class="badge ${map[p] || 'badge-neutral'}">${esc(p || 'NORMAL')}</span>`;
  }
  function factorStatusBadge(st) {
    const map = {
      CLEAR: 'badge-safe', MATCH: 'badge-safe', FUZZY_MATCH: 'badge-safe', SUCCESS: 'badge-safe',
      FLAGGED: 'badge-danger', CONTRADICTION: 'badge-danger', MISMATCH: 'badge-danger',
      CAUTION: 'badge-warn', UNCERTAIN: 'badge-warn', EXTRACTION_UNCERTAINTY: 'badge-warn',
      INSUFFICIENT_DATA: 'badge-purple', UNAVAILABLE: 'badge-neutral', NOT_CONFIGURED: 'badge-neutral',
      PLANNED: 'badge-info', HEURISTIC_ONLY: 'badge-warn', IMPLEMENTED: 'badge-safe', LIMITED: 'badge-warn',
    };
    return `<span class="badge ${map[st] || 'badge-neutral'}">${esc(humanize(st))}</span>`;
  }

  function renderRiskGauge(score, classification, size = 176) {
    const clamped = Math.max(0, Math.min(100, Number(score) || 0));
    const cx = size / 2, cy = size * 0.52, r = size * 0.39;
    const pt = (a, rad) => [cx + rad * Math.cos(a), cy - rad * Math.sin(a)];
    const arc = (a0, a1) => {
      const [x0, y0] = pt(a0, r), [x1, y1] = pt(a1, r);
      return `M ${x0.toFixed(1)} ${y0.toFixed(1)} A ${r.toFixed(1)} ${r.toFixed(1)} 0 0 0 ${x1.toFixed(1)} ${y1.toFixed(1)}`;
    };
    const isInsuff = classification === 'INSUFFICIENT_EVIDENCE';
    const segs = isInsuff
      ? `<path d="${arc(Math.PI, 0)}" stroke="#9B87CC" stroke-width="12" fill="none" stroke-linecap="round" stroke-dasharray="6 5" opacity="0.85"/>`
      : `<path d="${arc(Math.PI, Math.PI * 0.72)}" stroke="#168259" stroke-width="12" fill="none" stroke-linecap="round"/>
         <path d="${arc(Math.PI * 0.70, Math.PI * 0.35)}" stroke="#B06F0C" stroke-width="12" fill="none" stroke-linecap="round"/>
         <path d="${arc(Math.PI * 0.33, 0)}" stroke="#BE3838" stroke-width="12" fill="none" stroke-linecap="round"/>`;
    const ang = Math.PI - (clamped / 100) * Math.PI;
    const [nx, ny] = pt(ang, r * 0.8);
    const valColor = isInsuff ? 'var(--purple)' : classification === 'HIGH_RISK' ? 'var(--danger)' : classification === 'REVIEW_REQUIRED' ? 'var(--warn)' : 'var(--safe)';
    return `<div class="gauge-wrap">
      <svg viewBox="0 0 ${size} ${size * 0.62}" width="${size}" height="${Math.round(size * 0.62)}" aria-label="Risk score ${clamped} of 100">
        ${segs}
        <circle cx="${cx}" cy="${cy}" r="4.5" fill="#0B1524"/>
        <line x1="${cx}" y1="${cy}" x2="${nx.toFixed(1)}" y2="${ny.toFixed(1)}" stroke="#0B1524" stroke-width="2.6" stroke-linecap="round"/>
      </svg>
      <div class="gauge-score" style="color:${valColor}">${isInsuff ? '—' : clamped}</div>
      <div class="gauge-sub">${isInsuff ? 'Insufficient Evidence' : 'Risk Score / 100'}</div>
    </div>`;
  }

  function renderCoverageBar(pct) {
    const val = pct == null ? 0 : Math.max(0, Math.min(100, Number(pct)));
    return `<div style="width:100%;max-width:210px;">
      <div class="flex justify-between text-xs text-muted"><span>Evidence Coverage</span><strong>${pct != null ? val.toFixed(0) + '%' : 'N/A'}</strong></div>
      <div class="coverage-bar"><div class="coverage-fill ${val < 40 ? 'low' : ''}" style="width:${val}%"></div></div>
    </div>`;
  }

  function docNumberHint(docType, value) {
    const v = (value || '').trim().toUpperCase().replace(/[\s\-]/g, '');
    if (!v) return { cls: '', text: '' };
    if (docType === 'Aadhaar Card') {
      if (/^[2-9]\d{11}$/.test(v)) return { cls: 'ok', text: '✓ Valid 12-digit Aadhaar format (Verhoeff verified server-side).' };
      return { cls: 'warn', text: 'Tip: Aadhaar numbers are 12 digits starting with 2–9.' };
    }
    if (docType === 'PAN Card') {
      if (/^[A-Z]{5}[0-9]{4}[A-Z]$/.test(v)) return { cls: 'ok', text: '✓ Valid PAN format (AAAAA9999A).' };
      return { cls: 'warn', text: 'Tip: Standard PAN format is 5 letters, 4 digits, 1 letter (e.g. ABCPE1234F).' };
    }
    if (docType === 'Passport') {
      if (/^[A-Z][0-9]{7}$/.test(v)) return { cls: 'ok', text: '✓ Valid Indian Passport format.' };
      return { cls: 'warn', text: 'Tip: Indian Passport numbers typically have 1 letter + 7 digits.' };
    }
    if (docType === 'Voter ID') {
      if (/^[A-Z]{3}[0-9]{7}$/.test(v)) return { cls: 'ok', text: '✓ Valid EPIC format.' };
      return { cls: 'warn', text: 'Tip: EPIC numbers typically have 3 letters + 7 digits.' };
    }
    return { cls: '', text: '' };
  }

  function toast(msg, type = 'ok') {
    const host = document.getElementById('toastHost');
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.innerHTML = `${icon(type === 'err' ? 'x' : type === 'warn' ? 'alert' : 'check')}<span>${esc(msg)}</span>`;
    host.appendChild(el);
    setTimeout(() => { el.style.opacity = '0'; el.style.transition = '.25s'; setTimeout(() => el.remove(), 260); }, 3600);
  }

  function clearBlobUrls() {
    state.blobUrls.forEach((u) => { try { URL.revokeObjectURL(u); } catch (_) {} });
    state.blobUrls = [];
  }

  function destroyCharts() {
    Object.values(state.charts).forEach((c) => { try { c.destroy(); } catch (_) {} });
    state.charts = {};
  }

  async function apiFetch(url, options = {}) {
    const headers = new Headers(options.headers || {});
    if (state.token) headers.set('Authorization', `Bearer ${state.token}`);
    const resp = await fetch(url, { ...options, headers });
    if (resp.status === 401 && !url.includes('/auth/login')) {
      forceClearSession();
      toast('Your session expired or was revoked. Please sign in again.', 'warn');
      render();
      throw new Error('Authentication required');
    }
    return resp;
  }

  async function apiJson(url, options = {}) {
    const resp = await apiFetch(url, options);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.detail || `Request failed (${resp.status})`);
    }
    return data;
  }

  function forceClearSession() {
    state.token = null;
    state.user = null;
    state.permissions = {};
    localStorage.removeItem('shieldx_access_token');
    clearBlobUrls();
    destroyCharts();
  }

  async function downloadAuthenticatedFile(url, fallbackName) {
    try {
      const resp = await apiFetch(url);
      if (!resp.ok) {
        const d = await resp.json().catch(() => ({}));
        throw new Error(d.detail || 'Download failed.');
      }
      const blob = await resp.blob();
      const cd = resp.headers.get('Content-Disposition') || '';
      const m = cd.match(/filename="?([^"]+)"?/i);
      const fname = m ? m[1] : fallbackName;
      const objUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = objUrl;
      a.download = fname;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(objUrl), 2000);
      toast(`Downloaded ${fname}`, 'ok');
    } catch (err) {
      toast(err.message, 'err');
    }
  }

  function can(perm) {
    return !!state.permissions[perm];
  }

  function freshWizard() {
    return {
      step: 1,
      docType: 'Aadhaar Card',
      ocrLanguage: 'eng',
      consent: true,
      applicant: {
        name: '', dob: '', idNumber: '', country: 'India', address: '', gender: '',
        nationality: 'Indian', passportNumber: '', passportExpiry: '',
        visaNumber: '', visaType: '', visaEntryValidation: '', visaStayDuration: '', visaExpiry: '',
        aadhaarNumber: '', voterIdNumber: '', voterState: '', panNumber: '', panFatherName: '',
        dlNumber: '', dlState: '', dlIssueDate: '', dlValidTill: '', dlVehicleClass: '',
      },
      files: { idFront: null, idBack: null, selfie: null, supporting: null },
      result: null,
      submitting: false,
    };
  }

  // =========================================================================
  // NAVIGATION & DATA LOADERS
  // =========================================================================
  async function navigate(view, opts = {}) {
    if (view === 'new-screening' && !can('screen')) {
      toast('Your role is not authorized to initiate new screenings.', 'err');
      return;
    }
    if (view === 'audit' && !can('audit')) {
      toast('Your role is not authorized to access system-wide audit logs.', 'err');
      return;
    }
    if (view === 'ml' && !can('view_analytics')) {
      toast('Access denied.', 'err');
      return;
    }

    state.view = view;
    state.sidebarOpen = false;
    state.userMenuOpen = false;
    state.notifOpen = false;
    if (opts.caseFilters) {
      Object.assign(state.caseFilters, { page: 1 }, opts.caseFilters);
    }
    if (opts.caseId) {
      state.activeCaseId = opts.caseId;
      state.caseTab = opts.tab || 'overview';
      state.selectedDocId = null;
      state.docZoom = 1;
      state.docRotate = 0;
    }
    if (view === 'new-screening' && !state.wizard) state.wizard = freshWizard();
    destroyCharts();
    clearBlobUrls();
    window.scrollTo(0, 0);
    render();
    await loadViewData(view);
  }

  async function loadNotifications() {
    if (!state.token) return;
    try {
      state.notifications = await apiJson('/api/v1/notifications');
      const dot = document.getElementById('notifCountBadge');
      if (dot) {
        dot.textContent = state.notifications.unread_count;
        dot.classList.toggle('hidden', state.notifications.unread_count === 0);
      }
    } catch (_) {}
  }

  async function loadViewData(view) {
    if (!state.user) return;
    try {
      if (view === 'dashboard') {
        state.dashData = await apiJson(`/api/v1/dashboard/stats?range=${encodeURIComponent(state.dashRange)}&data_source=${encodeURIComponent(state.dashSource)}`);
        updateMainContent();
        renderDashboardCharts();
      } else if (view === 'cases') {
        await Promise.all([loadCasesOnly(), loadSavedViews()]);
      } else if (view === 'case-detail' && state.activeCaseId) {
        state.activeCase = await apiJson(`/api/v1/cases/${encodeURIComponent(state.activeCaseId)}`);
        if (!state.selectedDocId && state.activeCase.documents?.length) {
          state.selectedDocId = state.activeCase.documents[0].id;
        }
        if (!state.reviewersList.length) {
          state.reviewersList = await apiJson('/api/v1/users').catch(() => []);
        }
        updateMainContent();
        loadActiveDocPreview();
      } else if (view === 'analytics') {
        state.analyticsData = await apiJson(`/api/v1/analytics/operational?range=${encodeURIComponent(state.dashRange)}&data_source=${encodeURIComponent(state.dashSource)}`);
        updateMainContent();
        renderAnalyticsCharts();
      } else if (view === 'audit') {
        await Promise.all([loadAuditOnly(), loadAuditBackups()]);
      } else if (view === 'ml') {
        const [ov, samples] = await Promise.all([
          apiJson('/api/v1/training/overview'),
          apiJson('/api/v1/learning-samples?include_reviewed=true'),
        ]);
        state.mlData = ov;
        state.mlSamples = samples;
        updateMainContent();
      } else if (view === 'settings') {
        const tasks = [
          apiJson('/api/v1/settings').then((d) => { state.settingsData = d; }),
          apiJson('/api/v1/users').then((d) => { state.usersList = d; }).catch(() => {}),
          apiJson('/api/v1/auth/sessions').then((d) => { state.sessionsList = d; }).catch(() => {}),
          apiJson('/api/v1/integrations/status').then((d) => { state.integrationsData = d; }).catch(() => {}),
          apiJson('/api/v1/system/capabilities').then((d) => { state.capabilitiesData = d; }).catch(() => {}),
        ];
        await Promise.all(tasks);
        updateMainContent();
      }
      loadNotifications();
    } catch (err) {
      const area = document.getElementById('contentArea');
      if (area) {
        area.innerHTML = `<div class="card card-pad"><div class="banner banner-danger">${icon('alert')}<div><strong>Failed to load data from backend</strong><div>${esc(err.message)}</div></div></div><button class="btn btn-outline btn-sm" id="retryViewBtn">${icon('refresh')} Retry</button></div>`;
        document.getElementById('retryViewBtn')?.addEventListener('click', () => loadViewData(view));
      }
    }
  }

  async function loadCasesOnly() {
    const f = state.caseFilters;
    const params = new URLSearchParams();
    Object.entries(f).forEach(([k, v]) => {
      if (v !== '' && v !== null && v !== undefined && v !== 'All' && v !== false) {
        params.set(k, String(v));
      }
    });
    state.casesData = await apiJson(`/api/v1/cases?${params.toString()}`);
    const holder = document.getElementById('casesTableHost');
    if (holder) {
      holder.innerHTML = renderCasesTableHtml();
    } else {
      updateMainContent();
    }
  }

  async function loadSavedViews() {
    try { state.savedViews = await apiJson('/api/v1/saved-views'); } catch (_) { state.savedViews = []; }
    const host = document.getElementById('savedViewsHost');
    if (host) host.innerHTML = renderSavedViewsChips();
  }

  async function loadAuditOnly() {
    const f = state.auditFilters;
    const params = new URLSearchParams();
    Object.entries(f).forEach(([k, v]) => {
      if (v !== '' && v !== null && v !== 'All') params.set(k, String(v));
    });
    state.auditData = await apiJson(`/api/v1/audit/logs?${params.toString()}`);
    const holder = document.getElementById('auditTableHost');
    if (holder) holder.innerHTML = renderAuditTableHtml();
    else updateMainContent();
  }

  async function loadAuditBackups() {
    try {
      const d = await apiJson('/api/v1/audit/backups');
      state.auditBackups = d.backups || [];
    } catch (_) { state.auditBackups = []; }
  }

  async function loadActiveDocPreview() {
    const container = document.getElementById('docViewerStage');
    if (!container || !state.activeCase || !state.selectedDocId) return;
    const doc = (state.activeCase.documents || []).find((d) => d.id === state.selectedDocId);
    if (!doc) return;
    container.innerHTML = `<div class="loading-box" style="color:#CBD5E5"><span class="spinner"></span> Decrypting &amp; loading document…</div>`;
    try {
      const usePreview = doc.mime_type === 'application/pdf' && doc.has_preview;
      const url = `/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/documents/${doc.id}/content${usePreview ? '?preview=true' : ''}`;
      const resp = await apiFetch(url);
      if (!resp.ok) throw new Error(`Document unavailable (HTTP ${resp.status})`);
      const blob = await resp.blob();
      const objUrl = URL.createObjectURL(blob);
      state.blobUrls.push(objUrl);

      if (doc.mime_type === 'application/pdf' && !usePreview) {
        container.innerHTML = `<iframe src="${objUrl}" title="${esc(doc.original_filename)}"></iframe>`;
      } else if (blob.type.startsWith('image/') || usePreview) {
        container.innerHTML = `<img id="viewerImg" src="${objUrl}" alt="${esc(doc.original_filename)}" style="transform:scale(${state.docZoom}) rotate(${state.docRotate}deg);">`;
      } else {
        const text = await blob.text();
        container.innerHTML = `<pre class="code-box" style="width:100%;max-height:480px">${esc(text.slice(0, 8000))}</pre>`;
      }
    } catch (err) {
      container.innerHTML = `<div style="color:#FCA5A5;text-align:center;padding:30px;font-size:13px">${icon('alert')}<div class="mt-8">${esc(err.message)}</div></div>`;
    }
  }

  // =========================================================================
  // RENDER SHELL
  // =========================================================================
  function render() {
    const app = document.getElementById('app');
    if (!state.user) {
      app.innerHTML = renderLogin();
      return;
    }
    const envPill = `<span class="env-pill env-${esc(state.publicInfo.environment)}">${esc(state.publicInfo.environment)}</span>`;
    const pendingBadge = state.dashData?.pending_review || 0;

    const navGroups = [
      {
        label: 'Operations',
        items: [
          { id: 'dashboard', label: 'Dashboard', icon: 'dashboard', show: true },
          { id: 'new-screening', label: 'New Screening', icon: 'scan', show: can('screen') },
          { id: 'cases', label: 'Case Management', icon: 'cases', show: can('view_cases'), badge: pendingBadge > 0 ? pendingBadge : null },
          { id: 'analytics', label: 'Operational Analytics', icon: 'analytics', show: can('view_analytics') },
        ],
      },
      {
        label: 'Governance & Assurance',
        items: [
          { id: 'audit', label: 'Audit & Integrity', icon: 'audit', show: can('audit') },
          { id: 'ml', label: 'ML Governance', icon: 'ml', show: can('view_analytics') },
          { id: 'settings', label: 'Settings & Controls', icon: 'settings', show: true },
        ],
      },
    ];

    const titles = {
      dashboard: 'Dashboard',
      'new-screening': 'New Screening',
      cases: 'Case Management',
      'case-detail': 'Case Review Workspace',
      analytics: 'Operational Analytics',
      audit: 'Audit & Integrity Center',
      ml: 'ML Governance',
      settings: 'Settings & Controls',
    };

    app.innerHTML = `
      <div class="app-shell">
        <div class="sidebar-scrim ${state.sidebarOpen ? 'show' : ''}" id="sidebarScrim"></div>
        <aside class="sidebar ${state.sidebarOpen ? 'open' : ''}">
          <div class="sidebar-brand">
            <div class="flex items-center gap-10">${icon('logo')} <span>ShieldX</span></div>
          </div>
          <nav class="sidebar-nav">
            ${navGroups.map((g) => {
              const visible = g.items.filter((i) => i.show);
              if (!visible.length) return '';
              return `<div class="nav-group-label">${g.label}</div>` +
                visible.map((i) => `
                  <button class="nav-item ${state.view === i.id || (i.id === 'cases' && state.view === 'case-detail') ? 'active' : ''}" data-nav="${i.id}">
                    ${icon(i.icon)}<span>${i.label}</span>
                    ${i.badge ? `<span class="nav-badge">${i.badge}</span>` : ''}
                  </button>`).join('');
            }).join('')}
          </nav>
          <div class="sidebar-foot">
            <div class="flex items-center justify-between mb-8">
              <span class="flex items-center gap-6"><span class="health-dot ${state.healthStatus === 'ok' ? '' : 'degraded'}"></span> API ${state.healthStatus === 'ok' ? 'Healthy' : 'Degraded'}</span> ${envPill}
            </div>
            <div class="text-xs" style="color:#7C91AE;">v${esc(state.publicInfo.version)} · Decision-Support Platform</div>
          </div>
        </aside>

        <div class="main-col">
          <header class="topbar">
            <div class="topbar-left">
              <button class="hamburger" data-action="toggle-sidebar" aria-label="Menu">${icon('menu')}</button>
              <div class="topbar-title">${titles[state.view] || 'ShieldX'}</div>
            </div>
            <div class="global-search-wrap">
              ${icon('search')}
              <input id="globalSearchInput" placeholder="Search cases by ID, name, doc no…" value="${esc(state.caseFilters.q)}">
              <span class="kbd-hint">Ctrl+K</span>
            </div>
            <div class="topbar-right">
              <button class="btn btn-ghost btn-icon notif-btn" data-action="toggle-notif" title="Notifications">
                ${icon('bell')}
                <span class="notif-dot ${state.notifications.unread_count ? '' : 'hidden'}" id="notifCountBadge">${state.notifications.unread_count || 0}</span>
              </button>
              <div class="user-chip" data-action="toggle-user-menu">
                <div class="avatar">${initials(state.user.name)}</div>
                <div>
                  <div class="uname">${esc(state.user.name)}</div>
                  <div class="urole">${esc(state.user.role)}</div>
                </div>
              </div>
              ${state.notifOpen ? renderNotifPanel() : ''}
              ${state.userMenuOpen ? `
                <div class="dropdown-panel user-menu">
                  <button data-nav="settings">${icon('settings')} Account &amp; Settings</button>
                  <button data-action="logout">${icon('logout')} Sign out</button>
                </div>` : ''}
            </div>
          </header>

          ${state.publicInfo.is_demo ? `<div style="background:#FEF3C7;border-bottom:1px solid #F59E0B;color:#92400E;padding:6px 24px;font-size:12px;font-weight:600;">DEMONSTRATION ENVIRONMENT — Records tagged DEMO are synthetic evaluation data and must never be used for operational decisions.</div>` : ''}

          <main class="content" id="contentArea">
            ${renderCurrentView()}
          </main>
        </div>
      </div>`;
  }

  function updateMainContent() {
    const area = document.getElementById('contentArea');
    if (area) area.innerHTML = renderCurrentView();
  }

  function renderNotifPanel() {
    const items = state.notifications.items || [];
    return `
      <div class="dropdown-panel notif-panel" style="right:42px;">
        <div class="notif-head">
          <span>Notifications (${state.notifications.unread_count})</span>
          <button class="btn btn-ghost btn-xs" data-action="read-all-notifs">Mark all read</button>
        </div>
        <div class="notif-list">
          ${items.length ? items.map((n) => `
            <div class="notif-item ${n.is_read ? '' : 'unread'}" data-notif-id="${n.id}" data-notif-case="${esc(n.case_request_id || '')}">
              <div class="flex justify-between items-center gap-8">
                <strong style="font-size:12.4px;">${esc(n.title)}</strong>
                <span class="badge ${n.severity === 'high' ? 'badge-danger' : n.severity === 'warn' ? 'badge-warn' : 'badge-info'}">${esc(n.severity)}</span>
              </div>
              <div class="text-xs text-muted mt-4">${esc(n.message)}</div>
              <div class="text-xs text-faint mt-4">${fmtDateTime(n.created_at)}</div>
            </div>`).join('') : `<div style="padding:26px;text-align:center;" class="text-sm text-muted">No notifications.</div>`}
        </div>
      </div>`;
  }

  function renderCurrentView() {
    switch (state.view) {
      case 'dashboard': return renderDashboard();
      case 'new-screening': return renderNewScreening();
      case 'cases': return renderCases();
      case 'case-detail': return renderCaseDetail();
      case 'analytics': return renderAnalytics();
      case 'audit': return renderAudit();
      case 'ml': return renderMl();
      case 'settings': return renderSettings();
      default: return renderDashboard();
    }
  }

  // =========================================================================
  // LOGIN VIEW (honest env awareness + password recovery modal)
  // =========================================================================
  function renderLogin() {
    const isNonProd = state.publicInfo.environment !== 'production';
    return `
      <div class="login-wrap">
        <div class="login-aside">
          <div class="brand-mark">${icon('logo')} <span>ShieldX</span></div>
          <div>
            <h1 class="login-headline">Evidence-Based Identity Intelligence &amp; Document Verification</h1>
            <p class="login-copy">Multilingual document screening, cross-document discrepancy detection, explainable risk assessment, immutable case review, and SHA-256 hash-linked auditing — built for authorized human oversight.</p>
            <div class="login-pillars">
              <div class="login-pillar"><b>Explainable AI</b><span>Every factor shows severity, confidence, and evidence links</span></div>
              <div class="login-pillar"><b>Tamper-Evident</b><span>SHA-256 hash-chained audit logs with backup anchors</span></div>
              <div class="login-pillar"><b>Human Oversight</b><span>Immutable reviewer overrides &amp; explicit uncertainty states</span></div>
            </div>
          </div>
          <div class="flex items-center justify-between text-xs" style="color:#7C91AE;">
            <span>ShieldX v${esc(state.publicInfo.version)}</span>
            <span class="env-pill env-${esc(state.publicInfo.environment)}">${esc(state.publicInfo.environment)} mode</span>
          </div>
        </div>
        <div class="login-form-side">
          <div class="login-box">
            <div class="brand-mark mb-16" style="color:var(--ink-900);">${icon('logo')} <span>ShieldX</span></div>
            <h2>Authorized Sign In</h2>
            <p class="sub">Authenticate with your agency account to access the workspace.</p>
            <div id="loginError" class="banner banner-danger hidden"></div>
            <form id="loginForm">
              <div class="field">
                <label class="field-label" for="loginUser">Username</label>
                <input class="input" id="loginUser" autocomplete="username" placeholder="Enter username" required>
              </div>
              <div class="field">
                <label class="field-label" for="loginPass">Password</label>
                <input class="input" id="loginPass" type="password" autocomplete="current-password" placeholder="Enter password" required>
              </div>
              <button type="submit" class="btn btn-primary btn-block" id="loginSubmitBtn">${icon('lock')} Sign in securely</button>
            </form>
            <div class="text-right mt-8">
              <button type="button" class="btn btn-ghost btn-xs" data-action="open-pw-reset">Forgot password?</button>
            </div>
            ${isNonProd ? `
              <div style="border-top:1px solid var(--border);margin-top:18px;padding-top:14px;">
                <div class="text-xs text-muted"><strong>${esc(state.publicInfo.environment.toUpperCase())} quick-fill</strong> (hidden in production):</div>
                <div class="demo-creds">
                  ${NON_PROD_DEMO_ACCOUNTS.map((a) => `
                    <button type="button" class="demo-cred-btn" data-quick-user="${a.u}" data-quick-pass="${a.p}">
                      <strong>${a.role}</strong><span>${a.u}</span>
                    </button>`).join('')}
                </div>
              </div>` : ''}
          </div>
        </div>
      </div>`;
  }

  // =========================================================================
  // DASHBOARD VIEW
  // =========================================================================
  function renderDashboard() {
    const d = state.dashData;
    if (!d) return `<div class="loading-box"><span class="spinner"></span> Loading live dashboard statistics…</div>`;

    const kpis = [
      { label: 'Total Cases', axis: 'Selected window', val: d.total, delta: `${d.production_cases} real · ${d.demo_cases} demo`, color: 'var(--ink-900)', filter: { classification: 'All', case_status: 'All' } },
      { label: 'Verified Identities', axis: 'Human disposition', val: d.verified_identities, delta: d.total ? `${Math.round((d.verified_identities / d.total) * 100)}% approved` : 'No cases', color: 'var(--safe)', filter: { case_status: 'VERIFIED', classification: 'All' } },
      { label: 'Pending Review', axis: 'Overlaps AI risk buckets', val: d.pending_review, delta: `${d.escalated} escalated · ${d.further_verification_required} follow-up`, color: 'var(--brand-dark)', filter: { case_status: 'PENDING_REVIEW', classification: 'All' } },
      { label: 'Review Required', axis: 'AI assessment bucket', val: d.review_required, delta: d.total ? `${Math.round((d.review_required / d.total) * 100)}% of total` : 'No cases', color: 'var(--warn)', filter: { classification: 'REVIEW_REQUIRED', case_status: 'All' } },
      { label: 'High Risk', axis: 'AI assessment bucket', val: d.high_risk, delta: `${d.duplicate_flagged} duplicate flag(s)`, color: 'var(--danger)', filter: { classification: 'HIGH_RISK', case_status: 'All' } },
      { label: 'Insufficient Evidence', axis: 'AI — NOT fraud', val: d.insufficient_evidence, delta: 'Missing data / unavailable checks', color: 'var(--purple)', filter: { classification: 'INSUFFICIENT_EVIDENCE', case_status: 'All' } },
    ];

    const pending = d.pending_officer_actions || [];
    const srcCounts = d.authorized_source_outcomes || {};
    const srcEntries = Object.entries(srcCounts);

    return `
      <div class="page-head">
        <div>
          <h2>Welcome back, ${esc(state.user.name.split(' ')[0])}</h2>
          <p>Live metrics computed directly from database records. Click any KPI card to explore matching cases.</p>
        </div>
        <div class="flex gap-8 flex-wrap items-center">
          <select class="input" id="dashRangeSelect" style="width:auto;">
            ${[['7d', 'Last 7 days'], ['14d', 'Last 14 days'], ['30d', 'Last 30 days'], ['90d', 'Last 90 days'], ['all', 'All time']].map(([v, l]) => `<option value="${v}" ${state.dashRange === v ? 'selected' : ''}>${l}</option>`).join('')}
          </select>
          <select class="input" id="dashSourceSelect" style="width:auto;">
            <option value="all" ${state.dashSource === 'all' ? 'selected' : ''}>All Records</option>
            <option value="production" ${state.dashSource === 'production' ? 'selected' : ''}>Live / Production Only</option>
            <option value="demo" ${state.dashSource === 'demo' ? 'selected' : ''}>Demo Only</option>
          </select>
          ${can('screen') ? `<button class="btn btn-primary" data-nav="new-screening">${icon('plus')} New Screening</button>` : ''}
        </div>
      </div>

      <div class="stat-grid">
        ${kpis.map((k) => `
          <button class="stat-card" style="--accent-bar:${k.color}" data-jump-filter='${JSON.stringify(k.filter)}'>
            <div class="stat-label">${k.label}</div>
            <div class="stat-axis">${k.axis}</div>
            <div class="stat-val" style="color:${k.color}">${k.val}</div>
            <div class="stat-delta">${esc(k.delta)}</div>
          </button>`).join('')}
      </div>

      <div class="banner banner-info">
        ${icon('shield')}
        <div><strong>Metric clarity:</strong> <em>Low Risk / Review Required / High Risk / Insufficient Evidence</em> are mutually exclusive AI assessment buckets. <em>Verified / Pending Review / Escalated / Rejected</em> track human officer dispositions and intentionally overlap with AI buckets.</div>
      </div>

      <div class="dash-grid-2">
        <div class="card card-pad">
          <div class="section-title">Screening Trends</div>
          <div class="section-sub">Daily submissions broken down by AI risk assessment</div>
          ${d.total ? `<div class="chart-box"><canvas id="chartDashTrend"></canvas></div>` : `<div class="empty-state">${icon('analytics')}<div>No screenings recorded in this date range.</div></div>`}
        </div>
        <div class="card card-pad">
          <div class="section-title">Risk Assessment Distribution</div>
          <div class="section-sub">Includes explicit Insufficient Evidence category</div>
          ${d.total ? `<div class="chart-box"><canvas id="chartDashRisk"></canvas></div>` : `<div class="empty-state">${icon('shield')}<div>No assessment data available yet.</div></div>`}
        </div>
      </div>

      <div class="dash-grid-3">
        <div class="card card-pad">
          <div class="section-title">Document-Type Distribution</div>
          <div class="section-sub">Volume by submitted ID category</div>
          ${d.document_type_distribution.length ? `<div class="chart-box-sm"><canvas id="chartDashDocType"></canvas></div>` : `<div class="empty-state">No document submissions yet.</div>`}
        </div>
        <div class="card card-pad">
          <div class="section-title">Human Verification Outcomes</div>
          <div class="section-sub">Recorded officer dispositions</div>
          ${d.total ? `<div class="chart-box-sm"><canvas id="chartDashOutcomes"></canvas></div>` : `<div class="empty-state">No case dispositions yet.</div>`}
        </div>
        <div class="card card-pad">
          <div class="section-title">Authorized-Source Integration Outcomes</div>
          <div class="section-sub">Actual lookup responses (never simulated)</div>
          ${srcEntries.length ? srcEntries.map(([st, cnt]) => `
            <div class="flex justify-between items-center" style="padding:8px 0;border-bottom:1px solid var(--border-soft);">
              ${factorStatusBadge(st)}<strong>${cnt}</strong>
            </div>`).join('') : `<div class="empty-state">No external source checks recorded yet.</div>`}
          <div class="text-xs text-faint mt-8">Configure DigiLocker credentials in deployment env to enable live authenticated checks.</div>
        </div>
      </div>

      <div class="dash-grid-2">
        <div class="card card-pad">
          <div class="flex justify-between items-center mb-12">
            <div>
              <div class="section-title">Pending Officer Actions</div>
              <div class="section-sub" style="margin:0;">Cases awaiting review, follow-up, or escalation</div>
            </div>
            <button class="btn btn-outline btn-sm" data-jump-filter='{"case_status":"PENDING_REVIEW"}'>Open queue</button>
          </div>
          ${pending.length ? `
            <div class="scroll-x"><table class="data-table">
              <thead><tr><th>Case</th><th>Applicant</th><th>Document</th><th>AI Assessment</th><th>Priority</th><th>Submitted</th></tr></thead>
              <tbody>
                ${pending.map((c) => `
                  <tr class="clickable" data-open-case="${esc(c.request_id)}">
                    <td class="case-id">${esc(c.request_id.slice(0, 8))} ${c.is_demo ? '<span class="badge badge-warn">Demo</span>' : ''}</td>
                    <td><strong>${esc(c.applicant_name)}</strong></td>
                    <td>${esc(c.document_type)}</td>
                    <td>${clsBadge(c.classification)}</td>
                    <td>${prioBadge(c.priority)}</td>
                    <td class="text-xs text-muted">${fmtDate(c.created_at)}</td>
                  </tr>`).join('')}
              </tbody>
            </table></div>` : `<div class="empty-state">${icon('check')}<div>No pending officer actions in this window.</div></div>`}
        </div>

        <div class="card card-pad">
          <div class="section-title">Reviewer Activity</div>
          <div class="section-sub">Immutable human decisions recorded in selected window</div>
          ${d.reviewer_activity.length ? `
            <div class="scroll-x"><table class="data-table">
              <thead><tr><th>Officer</th><th>Total</th><th>Verified</th><th>Escalated</th><th>Rejected</th><th>Overrides</th></tr></thead>
              <tbody>
                ${d.reviewer_activity.map((r) => `
                  <tr>
                    <td><strong>${esc(r.reviewer)}</strong></td>
                    <td>${r.total}</td>
                    <td style="color:var(--safe);font-weight:600">${r.verified}</td>
                    <td style="color:var(--warn);font-weight:600">${r.escalated}</td>
                    <td style="color:var(--danger);font-weight:600">${r.rejected}</td>
                    <td>${r.overrides}</td>
                  </tr>`).join('')}
              </tbody>
            </table></div>` : `<div class="empty-state">No human review decisions recorded yet.</div>`}
        </div>
      </div>`;
  }

  function renderDashboardCharts() {
    if (typeof Chart === 'undefined' || !state.dashData) return;
    const d = state.dashData;
    const trendEl = document.getElementById('chartDashTrend');
    if (trendEl && d.total) {
      state.charts.trend = new Chart(trendEl, {
        type: 'bar',
        data: {
          labels: d.screening_trends.map((x) => x.label),
          datasets: [
            { label: 'Low Risk', data: d.screening_trends.map((x) => x.low_risk), backgroundColor: '#157F54', stack: 'a' },
            { label: 'Review Required', data: d.screening_trends.map((x) => x.review_required), backgroundColor: '#A86808', stack: 'a' },
            { label: 'High Risk', data: d.screening_trends.map((x) => x.high_risk), backgroundColor: '#B92E2E', stack: 'a' },
            { label: 'Insufficient Evidence', data: d.screening_trends.map((x) => x.insufficient), backgroundColor: '#5B3FA3', stack: 'a' },
          ],
        },
        options: {
          responsive: true, maintainAspectRatio: false,
          plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, font: { size: 11 } } } },
          scales: { y: { beginAtZero: true, stacked: true, ticks: { precision: 0 } }, x: { stacked: true, grid: { display: false } } },
        },
      });
    }
    const riskEl = document.getElementById('chartDashRisk');
    if (riskEl && d.total) {
      state.charts.risk = new Chart(riskEl, {
        type: 'doughnut',
        data: {
          labels: ['Low Risk', 'Review Required', 'High Risk', 'Insufficient Evidence'],
          datasets: [{ data: [d.low_risk, d.review_required, d.high_risk, d.insufficient_evidence], backgroundColor: ['#157F54', '#A86808', '#B92E2E', '#5B3FA3'], borderWidth: 1, borderColor: '#fff' }],
        },
        options: { responsive: true, maintainAspectRatio: false, cutout: '64%', plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, font: { size: 11 } } } } },
      });
    }
    const dtEl = document.getElementById('chartDashDocType');
    if (dtEl && d.document_type_distribution.length) {
      state.charts.docType = new Chart(dtEl, {
        type: 'bar',
        data: {
          labels: d.document_type_distribution.map((x) => x.type),
          datasets: [{ label: 'Cases', data: d.document_type_distribution.map((x) => x.count), backgroundColor: '#0AA6A6', borderRadius: 5 }],
        },
        options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { x: { beginAtZero: true, ticks: { precision: 0 } } } },
      });
    }
    const outEl = document.getElementById('chartDashOutcomes');
    if (outEl && d.total) {
      const o = d.verification_outcomes;
      state.charts.outcomes = new Chart(outEl, {
        type: 'bar',
        data: {
          labels: ['Verified', 'Pending', 'Follow-up', 'Escalated', 'Rejected', 'Undetermined'],
          datasets: [{ label: 'Cases', data: [o.VERIFIED, o.PENDING_REVIEW, o.FURTHER_VERIFICATION_REQUIRED, o.ESCALATED, o.REJECTED, o.UNABLE_TO_DETERMINE], backgroundColor: ['#157F54', '#0AA6A6', '#1E5A9E', '#A86808', '#B92E2E', '#5B3FA3'], borderRadius: 5 }],
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } }, x: { grid: { display: false }, ticks: { font: { size: 10 } } } } },
      });
    }
  }

  // =========================================================================
  // NEW SCREENING WIZARD
  // =========================================================================
  function renderNewScreening() {
    if (!state.wizard) state.wizard = freshWizard();
    const w = state.wizard;
    const stepLabels = ['Applicant & Documents', 'Screening Results'];
    const stepper = `
      <div class="stepper">
        ${stepLabels.map((l, i) => {
          const n = i + 1;
          const cls = n < w.step ? 'done' : n === w.step ? 'active' : '';
          return `<div class="step ${cls}"><div class="num">${n < w.step ? icon('check') : n}</div><span>${l}</span></div>${i < stepLabels.length - 1 ? `<div class="line ${n < w.step ? 'done' : ''}"></div>` : ''}`;
        }).join('')}
      </div>`;

    if (w.step === 2 && w.result) return stepper + renderWizardResults(w);

    const a = w.applicant;
    const upBox = (key, title, sub, ic) => {
      const f = w.files[key];
      return `
        <div class="upload-box ${f ? 'filled' : ''}" data-upload-key="${key}">
          <input type="file" accept="${key === 'selfie' ? 'image/*' : 'image/*,.pdf,application/pdf'}" data-wiz-file="${key}" class="hidden">
          ${f?.previewUrl ? `<img class="upload-thumb" src="${f.previewUrl}" alt="preview">` : `<div style="color:${f ? 'var(--safe)' : 'var(--text-faint)'}">${icon(f ? 'check' : ic)}</div>`}
          <strong style="font-size:13px">${f ? esc(f.name) : title}</strong>
          <span class="text-xs text-muted">${f ? esc(f.sizeLabel) : sub}</span>
          ${key === 'selfie' ? `<button type="button" class="btn btn-outline btn-xs mt-4" data-action="open-camera">Use Camera</button>` : ''}
        </div>`;
    };

    return `
      <div class="page-head">
        <div>
          <h2>New Identity Screening</h2>
          <p>Submit documents to execute preprocessing, multilingual OCR, quality checks, duplicate detection, and evidence-based risk assessment.</p>
        </div>
      </div>
      ${stepper}
      <div class="card card-pad mb-16">
        <div class="section-title">Applicant &amp; Document Details</div>
        <div class="section-sub">Provide accurate applicant details to enable cross-verification against extracted document fields.</div>
        <div class="field-row-3">
          <div class="field"><label class="field-label">Document Type</label><select class="input" id="wizDocType">${DOC_TYPES.map((d) => `<option ${w.docType === d ? 'selected' : ''}>${d}</option>`).join('')}</select></div>
          <div class="field"><label class="field-label">OCR Language / Indian Script</label><select class="input" id="wizOcrLang">${OCR_LANGUAGES.map(([v, l]) => `<option value="${v}" ${w.ocrLanguage === v ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
          <div class="field"><label class="field-label">Country / Region</label><input class="input" id="wizCountry" value="${esc(a.country)}" placeholder="India"></div>
        </div>
        <div class="field-row">
          <div class="field"><label class="field-label">Applicant Full Name</label><input class="input" id="wizName" value="${esc(a.name)}" placeholder="e.g. Aarav Sharma"></div>
          <div class="field"><label class="field-label">Date of Birth</label><input class="input" id="wizDob" type="date" value="${esc(a.dob)}" max="${new Date().toISOString().split('T')[0]}"></div>
        </div>
        <div class="field-row">
          <div class="field"><label class="field-label">Document Number</label><input class="input" id="wizIdNum" value="${esc(a.idNumber)}" placeholder="e.g. 12-digit Aadhaar / ABCPE1234F / A1234567"><div id="wizIdHint" class="format-hint"></div></div>
          <div class="field"><label class="field-label">Gender (optional)</label><select class="input" id="wizGender"><option value="">Not specified</option><option ${a.gender === 'Male' ? 'selected' : ''}>Male</option><option ${a.gender === 'Female' ? 'selected' : ''}>Female</option><option ${a.gender === 'Transgender' ? 'selected' : ''}>Transgender</option></select></div>
        </div>
        <div class="field"><label class="field-label">Address (optional)</label><input class="input" id="wizAddress" value="${esc(a.address)}" placeholder="Street, City, State, PIN"></div>
        ${w.docType === 'PAN Card' ? `<div class="field"><label class="field-label">Father's Name (optional)</label><input class="input" id="wizPanFather" value="${esc(a.panFatherName)}"></div>` : ''}
        ${w.docType === 'Driver’s License' ? `<div class="field-row"><div class="field"><label class="field-label">Issuing State</label><input class="input" id="wizDlState" value="${esc(a.dlState)}"></div><div class="field"><label class="field-label">Valid Till</label><input class="input" type="date" id="wizDlValid" value="${esc(a.dlValidTill)}"></div></div>` : ''}
      </div>

      <div class="card card-pad mb-16">
        <div class="section-title">Document &amp; Biometric Uploads</div>
        <div class="section-sub">Accepted: JPG, PNG, WebP, or PDF (max 10 MB each). Files are verified by magic bytes and encrypted at rest when configured.</div>
        <div class="upload-grid">
          ${upBox('idFront', 'Primary Document — Front *', 'JPG, PNG, WebP or PDF', 'doc')}
          ${upBox('idBack', 'Primary Document — Back (optional)', 'Address / reverse page', 'doc')}
          ${upBox('supporting', 'Supporting Document (optional)', 'For cross-document comparison', 'doc')}
          ${upBox('selfie', 'Selfie Photo (optional)', 'Clear front-facing portrait', 'face')}
        </div>
        <label class="flex items-center gap-8 mt-16 text-sm" style="cursor:pointer;">
          <input type="checkbox" id="wizConsent" ${w.consent ? 'checked' : ''}>
          <span>Applicant consent has been recorded for automated document screening and officer review.</span>
        </label>
      </div>

      <div class="flex justify-between items-center">
        <button class="btn btn-outline" data-nav="dashboard">Cancel</button>
        <button class="btn btn-primary" id="wizSubmitBtn" ${w.submitting ? 'disabled' : ''}>
          ${w.submitting ? '<span class="spinner"></span> Analyzing Document…' : `${icon('scan')} Run Screening Pipeline`}
        </button>
      </div>`;
  }

  function renderWizardResults(w) {
    const r = w.result;
    return `
      <div class="card card-pad mb-16">
        <div class="flex justify-between items-center flex-wrap gap-16">
          <div>
            <div class="flex items-center gap-10 flex-wrap">
              <h2 style="margin:0;">Screening Complete</h2>
              <span class="case-id">${esc(r.request_id)}</span>
              ${clsBadge(r.classification)}
              ${statusBadge(r.case_status)}
            </div>
            <p class="text-muted text-sm mt-4">Processed in ${r.processing_ms}ms · Evidence coverage: <strong>${r.evidence_coverage_pct}%</strong> · OCR engine: <strong>${esc(r.document?.ocr_engine || 'unavailable')}</strong></p>
          </div>
          <div class="flex gap-8 flex-wrap">
            <button class="btn btn-outline" data-action="reset-wizard">${icon('plus')} New Screening</button>
            <button class="btn btn-primary" data-open-case="${esc(r.request_id)}">${icon('cases')} Open Case Review Workspace</button>
          </div>
        </div>
      </div>

      ${r.classification === 'INSUFFICIENT_EVIDENCE' ? `<div class="banner banner-info">${icon('alert')}<div><strong>Insufficient Evidence (NOT fraud):</strong> Too many verification signals were missing or unavailable to reach a reliable assessment. Please collect clearer scans, supporting ID, or perform manual review.</div></div>` : ''}
      ${r.is_duplicate_flagged ? `<div class="banner banner-danger">${icon('alert')}<div><strong>Duplicate Document Flagged:</strong> Matched ${r.duplicate_matches.length} prior case(s) via SHA-256 or perceptual hash. Review in Case Workspace.</div></div>` : ''}

      <div class="dash-grid-2">
        <div class="card card-pad">
          <div class="section-title">Evidence-Based Risk Factors</div>
          <div class="section-sub">Each factor reports severity, confidence, and evidence reference.</div>
          ${(r.risk_assessment?.factors || []).map(renderFactorCard).join('')}
        </div>
        <div class="card card-pad">
          <div class="section-title">Extracted Fields &amp; Confidence</div>
          <div class="section-sub">Field-level OCR confidence from ${esc(r.document?.ocr_engine || 'unavailable')}</div>
          ${renderExtractedFieldsList(r.document?.extracted_fields, r.document?.field_confidences)}
          <div class="mt-16">
            <div class="section-title">Authorized Source Status</div>
            <div class="flex justify-between items-center mt-8" style="padding:10px;background:var(--bg);border-radius:8px;border:1px solid var(--border);">
              <div><strong>${esc(r.authorized_source?.provider || 'DigiLocker')}</strong><div class="text-xs text-muted">${esc(r.authorized_source?.message || '')}</div></div>
              ${factorStatusBadge(r.authorized_source?.status || 'NOT_CONFIGURED')}
            </div>
          </div>
          <div class="mt-16">
            <div class="section-title">Recommended Next Steps</div>
            <ul style="margin:6px 0 0;padding-left:18px;" class="text-sm text-muted">
              ${(r.risk_assessment?.recommended_next_steps || []).map((s) => `<li>${esc(s)}</li>`).join('')}
            </ul>
          </div>
        </div>
      </div>`;
  }

  function renderFactorCard(f) {
    return `
      <div class="factor-card st-${esc(f.status)}">
        <div class="flex justify-between items-center gap-8 flex-wrap">
          <strong style="font-size:13px">${esc(f.label)}</strong>
          <div class="flex items-center gap-6">
            ${factorStatusBadge(f.status)}
            ${f.contribution > 0 ? `<span class="badge badge-neutral">+${f.contribution} pts</span>` : ''}
          </div>
        </div>
        <div class="text-xs text-muted mt-4">${esc(f.explanation)}</div>
        <div class="flex gap-12 text-xs text-faint mt-4 flex-wrap">
          <span>Severity: <strong>${esc(f.severity)}</strong></span>
          <span>Confidence: <strong>${f.confidence != null ? Math.round(f.confidence * 100) + '%' : 'N/A'}</strong></span>
          ${f.evidence_refs?.length ? `<span>Ref: <code class="mono">${esc(f.evidence_refs[0])}</code></span>` : ''}
        </div>
      </div>`;
  }

  function renderExtractedFieldsList(fields, confMap) {
    const entries = Object.entries(fields || {}).filter(([k, v]) => v != null && k !== 'detected_document_type');
    if (!entries.length) {
      return `<div class="empty-state">No structured fields extracted (OCR unavailable or unreadable scan). Missing extraction is not treated as fraud.</div>`;
    }
    return `<div class="kv-list">` + entries.map(([k, v]) => {
      const m = (confMap || {})[k] || {};
      const pct = m.confidence_pct != null ? `${m.confidence_pct}%` : 'N/A';
      const lvl = m.level || 'UNKNOWN';
      const cls = lvl === 'HIGH' ? 'badge-safe' : lvl === 'MEDIUM' ? 'badge-warn' : lvl === 'LOW' ? 'badge-danger' : 'badge-neutral';
      return `<div class="kv-item"><span class="k">${esc(humanize(k))}</span><span class="v flex items-center gap-6 flex-wrap">${esc(v)} <span class="badge ${cls}">${pct}</span></span></div>`;
    }).join('') + `</div>`;
  }

  // =========================================================================
  // CASE MANAGEMENT (advanced filters, saved views, sorting, pagination, export)
  // =========================================================================
  function renderSavedViewsChips() {
    if (!state.savedViews.length) return '';
    return `<div class="flex items-center gap-6 flex-wrap mt-8"><span class="text-xs text-faint">Saved views:</span>` +
      state.savedViews.map((sv) => `
        <span class="saved-view-chip" data-apply-view="${sv.id}">
          ${esc(sv.name)}
          <button type="button" data-del-view="${sv.id}" title="Delete view">&times;</button>
        </span>`).join('') + `</div>`;
  }

  function renderCases() {
    const f = state.caseFilters;
    const docOpts = [...new Set([...DOC_TYPES, ...(state.casesData?.available_doc_types || [])])];
    return `
      <div class="page-head">
        <div>
          <h2>Case Management</h2>
          <p>Search, filter, prioritize, export, and open cases in the Review Workspace.</p>
        </div>
        <div class="flex gap-8 flex-wrap">
          ${can('export_reports') ? `
            <button class="btn btn-outline btn-sm" data-action="export-csv">${icon('download')} CSV</button>
            <button class="btn btn-outline btn-sm" data-action="export-json">${icon('download')} JSON</button>` : ''}
          ${can('screen') ? `<button class="btn btn-primary btn-sm" data-nav="new-screening">${icon('plus')} New Screening</button>` : ''}
        </div>
      </div>

      <div class="card card-pad mb-16">
        <div class="filter-bar">
          <div class="search-input-wrap">
            ${icon('search')}
            <input class="input" id="caseSearchInput" placeholder="Search by applicant name, case ID, masked ID, filename…" value="${esc(f.q)}">
          </div>
          <select class="input" id="cfClass">
            ${['All', 'LOW_RISK', 'REVIEW_REQUIRED', 'HIGH_RISK', 'INSUFFICIENT_EVIDENCE'].map((v) => `<option value="${v}" ${f.classification === v ? 'selected' : ''}>${v === 'All' ? 'All AI Assessments' : humanize(v)}</option>`).join('')}
          </select>
          <select class="input" id="cfStatus">
            ${['All', 'PENDING_REVIEW', 'VERIFIED', 'FURTHER_VERIFICATION_REQUIRED', 'ESCALATED', 'REJECTED', 'UNABLE_TO_DETERMINE'].map((v) => `<option value="${v}" ${f.case_status === v ? 'selected' : ''}>${v === 'All' ? 'All Dispositions' : humanize(v)}</option>`).join('')}
          </select>
          <select class="input" id="cfDoc">
            <option value="All">All Document Types</option>
            ${docOpts.map((v) => `<option value="${esc(v)}" ${f.doc_type === v ? 'selected' : ''}>${esc(v)}</option>`).join('')}
          </select>
          <select class="input" id="cfPrio">
            ${['All', 'URGENT', 'HIGH', 'NORMAL', 'LOW'].map((v) => `<option value="${v}" ${f.priority === v ? 'selected' : ''}>${v === 'All' ? 'All Priorities' : v}</option>`).join('')}
          </select>
          <select class="input" id="cfSource">
            <option value="all" ${f.data_source === 'all' ? 'selected' : ''}>All Sources</option>
            <option value="production" ${f.data_source === 'production' ? 'selected' : ''}>Live Only</option>
            <option value="demo" ${f.data_source === 'demo' ? 'selected' : ''}>Demo Only</option>
          </select>
          <label class="flex items-center gap-6 text-xs text-muted" style="cursor:pointer;"><input type="checkbox" id="cfDup" ${f.duplicate_only ? 'checked' : ''}> Duplicates</label>
          <label class="flex items-center gap-6 text-xs text-muted" style="cursor:pointer;"><input type="checkbox" id="cfMine" ${f.assigned_to_me ? 'checked' : ''}> Assigned to me</label>
          <button class="btn btn-outline btn-xs" data-action="save-view">Save View</button>
          <button class="btn btn-ghost btn-xs" data-action="clear-case-filters">Clear</button>
        </div>
        <div id="savedViewsHost">${renderSavedViewsChips()}</div>
      </div>

      <div class="card card-pad" id="casesTableHost">
        ${state.casesData ? renderCasesTableHtml() : `<div class="loading-box"><span class="spinner"></span> Loading cases…</div>`}
      </div>`;
  }

  function renderCasesTableHtml() {
    const d = state.casesData;
    if (!d || !d.items.length) {
      return `<div class="empty-state">${icon('cases')}<div><strong>No cases match your current filters.</strong><div class="mt-4">Try clearing filters or submit a new screening.</div></div></div>`;
    }
    const f = state.caseFilters;
    const arrow = (col) => f.sort_by === col ? (f.sort_dir === 'asc' ? ' ▲' : ' ▼') : '';
    return `
      <div class="scroll-x">
        <table class="data-table">
          <thead><tr>
            <th>Case ID</th>
            <th class="sortable" data-sort="applicant_name">Applicant${arrow('applicant_name')}</th>
            <th class="sortable" data-sort="document_type">Document${arrow('document_type')}</th>
            <th class="sortable" data-sort="risk_score">Score${arrow('risk_score')}</th>
            <th>AI Assessment</th>
            <th class="sortable" data-sort="case_status">Disposition${arrow('case_status')}</th>
            <th class="sortable" data-sort="priority">Priority${arrow('priority')}</th>
            <th>Reviewer</th>
            <th class="sortable" data-sort="created_at">Submitted${arrow('created_at')}</th>
          </tr></thead>
          <tbody>
            ${d.items.map((c) => `
              <tr class="clickable" data-open-case="${esc(c.request_id)}">
                <td class="case-id">${esc(c.request_id.slice(0, 8))} ${c.is_demo ? '<span class="badge badge-warn">Demo</span>' : ''} ${c.is_duplicate_flagged ? '<span class="badge badge-danger">Dup</span>' : ''}</td>
                <td><strong>${esc(c.applicant_name)}</strong><div class="text-xs text-faint mono">${esc(c.applicant_id_number_masked || '—')}</div></td>
                <td>${esc(c.document_type)}<div class="text-xs text-faint">${esc(c.quality_grade || '—')}</div></td>
                <td><strong>${c.risk_score}</strong><span class="text-xs text-faint">/100</span></td>
                <td>${clsBadge(c.classification)}</td>
                <td>${statusBadge(c.case_status)}</td>
                <td>${prioBadge(c.priority)}</td>
                <td class="text-xs">${esc(c.assigned_reviewer_name || 'Unassigned')}</td>
                <td class="text-xs text-muted">${fmtDate(c.created_at)}</td>
              </tr>`).join('')}
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <span>Showing ${d.items.length} of ${d.total} case(s) · Page ${d.page} of ${d.total_pages}</span>
        <div class="flex gap-8">
          <button class="btn btn-outline btn-xs" data-case-page="${d.page - 1}" ${d.page <= 1 ? 'disabled' : ''}>Previous</button>
          <button class="btn btn-outline btn-xs" data-case-page="${d.page + 1}" ${d.page >= d.total_pages ? 'disabled' : ''}>Next</button>
        </div>
      </div>`;
  }

  // =========================================================================
  // DEDICATED CASE REVIEW WORKSPACE
  // =========================================================================
  function renderCaseDetail() {
    const c = state.activeCase;
    if (!c) return `<div class="loading-box"><span class="spinner"></span> Opening Case Review Workspace…</div>`;

    const tabs = [
      ['overview', 'Review Workspace'],
      ['comparison', 'Cross-Document Comparison'],
      ['forensics', 'Quality, Biometrics & Sources'],
      ['history', `Decision History (${(c.decisions || []).length})`],
      ['audit', `Hash-Linked Audit (${(c.audit_trail || []).length})`],
    ];

    return `
      <div class="page-head">
        <div>
          <button class="btn btn-ghost btn-xs mb-8" data-nav="cases" style="padding-left:0;">${icon('back')} Back to Cases</button>
          <div class="flex items-center gap-10 flex-wrap">
            <h2>${esc(c.applicant_name)}</h2>
            <span class="case-id">${esc(c.request_id)}</span>
            <button class="copy-btn" data-copy-text="${esc(c.request_id)}" title="Copy Case ID">Copy ID</button>
            ${clsBadge(c.classification)}
            ${statusBadge(c.case_status)}
            ${prioBadge(c.priority)}
            ${c.is_demo ? '<span class="badge badge-warn">Demo Record</span>' : ''}
            ${c.pii_masked ? '<span class="badge badge-info">PII Masked</span>' : ''}
          </div>
          <p>${esc(c.document_type)} · Submitted ${fmtDateTime(c.created_at)} · Evidence coverage: <strong>${c.evidence_coverage_pct != null ? c.evidence_coverage_pct + '%' : 'N/A'}</strong></p>
        </div>
        <div class="flex gap-8 flex-wrap">
          ${can('export_reports') ? `<button class="btn btn-primary btn-sm" data-action="download-pdf">${icon('download')} Download PDF Report</button>` : ''}
          ${can('export_reports') ? `<button class="btn btn-outline btn-sm" data-action="preview-html-report">Print Preview</button>` : ''}
        </div>
      </div>

      ${c.classification === 'INSUFFICIENT_EVIDENCE' ? `<div class="banner banner-info">${icon('alert')}<div><strong>Insufficient Evidence:</strong> Missing documents, unreadable text, or unavailable external services are never scored as fraud. Gather additional documentation or record <em>Unable to Determine</em> / <em>Further Verification Required</em>.</div></div>` : ''}
      ${c.is_duplicate_flagged ? `<div class="banner banner-danger">${icon('alert')}<div><strong>Duplicate Document Detected:</strong> Matches ${(c.duplicate_matches || []).map((m) => `<a href="#" data-open-case="${esc(m.request_id)}">${esc(m.request_id.slice(0, 8))}</a> (${esc(m.match_type)})`).join(', ')}.</div></div>` : ''}

      <div class="tabs">
        ${tabs.map(([id, label]) => `<button class="tab-btn ${state.caseTab === id ? 'active' : ''}" data-case-tab="${id}">${label}</button>`).join('')}
      </div>

      ${state.caseTab === 'overview' ? renderWorkspaceOverview(c) : ''}
      ${state.caseTab === 'comparison' ? renderWorkspaceComparison(c) : ''}
      ${state.caseTab === 'forensics' ? renderWorkspaceForensics(c) : ''}
      ${state.caseTab === 'history' ? renderWorkspaceHistory(c) : ''}
      ${state.caseTab === 'audit' ? renderWorkspaceAudit(c) : ''}
    `;
  }

  function renderWorkspaceOverview(c) {
    const docs = c.documents || [];
    const activeDoc = docs.find((d) => d.id === state.selectedDocId) || docs[0];
    const ra = c.risk_assessment || {};

    return `
      <div class="workspace-split">
        <!-- LEFT: Original Document Viewer & Evidence Attachments -->
        <div class="flex-col gap-16">
          <div class="card card-pad">
            <div class="doc-viewer-toolbar">
              <div class="flex gap-6 flex-wrap">
                ${docs.map((d) => `<button class="btn ${activeDoc?.id === d.id ? 'btn-dark' : 'btn-outline'} btn-xs" data-select-doc="${d.id}">${esc(humanize(d.doc_role))}</button>`).join('') || `<span class="text-xs text-muted">No stored document files</span>`}
              </div>
              ${docs.length ? `
                <div class="flex gap-6">
                  <button class="btn btn-outline btn-xs" data-action="zoom-out" title="Zoom out">−</button>
                  <button class="btn btn-outline btn-xs" data-action="zoom-in" title="Zoom in">${icon('zoomIn')}</button>
                  <button class="btn btn-outline btn-xs" data-action="rotate-doc" title="Rotate">${icon('rotate')}</button>
                </div>` : ''}
            </div>
            <div class="doc-viewer" id="docViewerStage">
              ${docs.length ? `<div class="loading-box" style="color:#CBD5E5"><span class="spinner"></span> Loading document…</div>` : `<div style="color:#94A3B8;font-size:13px;">No stored image available (may be anonymized or purged).</div>`}
            </div>
            ${activeDoc ? `
              <div class="flex justify-between items-center text-xs text-muted mt-8 flex-wrap gap-6">
                <span>${esc(activeDoc.original_filename)} · ${(activeDoc.file_size_bytes / 1024).toFixed(1)} KB · ${activeDoc.is_encrypted ? '<strong style="color:var(--safe)">Encrypted (AES-256-GCM)</strong>' : 'Plaintext storage'}</span>
                <span class="flex items-center gap-6"><span class="mono">SHA-256: ${esc((activeDoc.sha256_hash || '').slice(0, 16))}…</span><button class="copy-btn" data-copy-text="${esc(activeDoc.sha256_hash || '')}">Copy</button></span>
              </div>` : ''}
          </div>

          <div class="card card-pad">
            <div class="section-title">Extracted OCR Information</div>
            <div class="section-sub">Engine: ${esc(c.ocr_engine || 'unavailable')} · Language: ${esc(c.ocr_language || 'eng')} · Avg confidence: ${c.ocr_confidence != null ? (c.ocr_confidence * 100).toFixed(1) + '%' : 'N/A'}</div>
            ${renderExtractedFieldsList(c.extracted_fields, c.field_confidences)}
          </div>

          ${can('upload_evidence') && state.user.role !== 'Auditor' ? `
            <div class="card card-pad">
              <div class="section-title">Attach Supporting Evidence</div>
              <div class="section-sub">Upload corroborating correspondence or verification records.</div>
              <div class="field"><input type="file" id="evidenceFileInput" class="input" accept=".jpg,.jpeg,.png,.pdf,.webp,.txt,.csv"></div>
              <div class="field"><input type="text" id="evidenceNoteInput" class="input" placeholder="Short description of evidence"></div>
              <button class="btn btn-outline btn-sm" data-action="upload-evidence">${icon('plus')} Upload Evidence</button>
            </div>` : ''}
        </div>

        <!-- RIGHT: Evidence Risk Assessment + Case Decision Recording -->
        <div class="flex-col gap-16">
          <div class="card card-pad">
            <div class="flex justify-between items-center mb-12 flex-wrap gap-16">
              <div style="flex:1;min-width:200px;">
                <div class="section-title">Evidence-Based Risk Assessment</div>
                <div class="section-sub" style="margin:0 0 10px;">Baseline AI assessment is preserved immutably even if overridden.</div>
                ${renderCoverageBar(c.evidence_coverage_pct)}
              </div>
              <div style="flex-shrink:0;">
                ${renderRiskGauge(c.risk_score, c.classification, 156)}
              </div>
            </div>
            ${(ra.factors || []).length ? ra.factors.map(renderFactorCard).join('') : `<div class="empty-state">No structured factor breakdown recorded.</div>`}
            ${(ra.recommended_next_steps || []).length ? `
              <div style="background:var(--bg);border-radius:8px;padding:10px 12px;border:1px solid var(--border);">
                <strong class="text-xs" style="text-transform:uppercase;color:var(--text-muted);">Recommended Next Steps</strong>
                <ul style="margin:6px 0 0;padding-left:18px;" class="text-xs text-muted">
                  ${ra.recommended_next_steps.map((s) => `<li>${esc(s)}</li>`).join('')}
                </ul>
              </div>` : ''}
          </div>

          <div class="card card-pad">
            <div class="section-title">Officer Review Decision</div>
            ${can('review') ? `
              <div class="section-sub">Record a traceable decision. Justification is required for Follow-Up, Escalation, Rejection, Unable to Determine, or AI overrides.</div>
              <div class="field">
                <label class="field-label" for="decisionJustInput">Documented Justification / Evidence Summary</label>
                <textarea class="input" id="decisionJustInput" rows="3" placeholder="Cite inspected fields, comparison results, or reason for overriding AI assessment…"></textarea>
              </div>
              <div class="flex gap-8 flex-wrap">
                <button class="btn btn-safe btn-sm" data-decision="VERIFIED">${icon('check')} Verified</button>
                <button class="btn btn-info btn-sm" data-decision="FURTHER_VERIFICATION_REQUIRED">Further Verification Required</button>
                <button class="btn btn-warn btn-sm" data-decision="ESCALATED">${icon('alert')} Escalated</button>
                <button class="btn btn-danger btn-sm" data-decision="REJECTED">${icon('x')} Rejected</button>
                <button class="btn btn-outline btn-sm" data-decision="UNABLE_TO_DETERMINE">Unable to Determine</button>
              </div>
            ` : `<div class="banner banner-info" style="margin:6px 0 0;">${icon('lock')}<span>Your role (<strong>${esc(state.user.role)}</strong>) has read-only access to review decisions.</span></div>`}

            ${can('assign_cases') || can('review') ? `
              <div style="border-top:1px solid var(--border);margin-top:16px;padding-top:14px;" class="field-row">
                ${can('review') ? `
                  <div class="field" style="margin:0;">
                    <label class="field-label">Case Priority</label>
                    <div class="flex gap-6">
                      <select class="input" id="casePrioritySel">
                        ${['LOW', 'NORMAL', 'HIGH', 'URGENT'].map((p) => `<option ${c.priority === p ? 'selected' : ''}>${p}</option>`).join('')}
                      </select>
                      <button class="btn btn-outline btn-sm" data-action="save-priority">Set</button>
                    </div>
                  </div>` : ''}
                ${can('assign_cases') ? `
                  <div class="field" style="margin:0;">
                    <label class="field-label">Assign Reviewer</label>
                    <div class="flex gap-6">
                      <select class="input" id="caseAssignSel">
                        <option value="">Unassigned</option>
                        ${state.reviewersList.filter((u) => u.role === 'Reviewer' || u.role === 'Administrator').map((u) => `<option value="${u.id}" ${c.assigned_reviewer_id === u.id ? 'selected' : ''}>${esc(u.name)} (${u.role})</option>`).join('')}
                      </select>
                      <button class="btn btn-outline btn-sm" data-action="save-assign">Assign</button>
                    </div>
                  </div>` : ''}
              </div>` : ''}
          </div>
        </div>
      </div>`;
  }

  function renderWorkspaceComparison(c) {
    const cd = c.cross_document || {};
    const rows = cd.comparisons || [];
    const sum = cd.summary || {};
    return `
      <div class="card card-pad mb-16">
        <div class="flex justify-between items-center flex-wrap gap-12">
          <div>
            <div class="section-title">Intelligent Cross-Document &amp; Applicant Comparison</div>
            <div class="section-sub" style="margin:0;">Explicitly separates genuine contradictions (high OCR confidence) from extraction uncertainty and missing fields.</div>
          </div>
          <div class="flex gap-8 flex-wrap">
            <span class="badge badge-safe">Matches: ${sum.matches || 0}</span>
            <span class="badge badge-warn">Uncertainty: ${sum.extraction_uncertainties || 0}</span>
            <span class="badge badge-danger">Contradictions: ${sum.contradictions || 0}</span>
            <span class="badge badge-neutral">Unavailable: ${sum.unavailable || 0}</span>
          </div>
        </div>
      </div>
      <div class="card card-pad">
        ${rows.length ? `
          <div class="comp-row head"><div>Attribute &amp; Scope</div><div>Source A</div><div>Source B</div><div>Finding</div></div>
          ${rows.map((r) => `
            <div class="comp-row ${r.is_contradiction ? 'is-contradiction' : r.is_uncertainty ? 'is-uncertainty' : ''}">
              <div><strong>${esc(r.label)}</strong><div class="text-xs text-faint">${esc(humanize(r.scope))}</div></div>
              <div>${esc(r.source_a_value || '—')}${r.source_a_confidence != null ? `<div class="text-xs text-faint">Conf: ${Math.round(r.source_a_confidence * 100)}%</div>` : ''}</div>
              <div>${esc(r.source_b_value || '—')}${r.source_b_confidence != null ? `<div class="text-xs text-faint">Conf: ${Math.round(r.source_b_confidence * 100)}%</div>` : ''}</div>
              <div>${factorStatusBadge(r.status)}<div class="text-xs text-muted mt-4">${esc(r.note)}</div></div>
            </div>`).join('')}` : `<div class="empty-state">No cross-document comparisons available (upload supporting document or enter applicant fields during screening).</div>`}
      </div>`;
  }

  function renderWorkspaceForensics(c) {
    const q = c.document_quality || {};
    const face = c.face_verification || {};
    const liv = face.liveness || {};
    const src = c.authorized_source || {};
    const ml = c.learned_model;
    return `
      <div class="dash-grid-equal">
        <div class="card card-pad">
          <div class="section-title">Document Quality Assessment</div>
          <div class="section-sub">Grade: ${factorStatusBadge(q.grade || 'UNKNOWN')} · Score: ${q.score_pct ?? 'N/A'}%</div>
          <div class="kv-list">
            <div class="kv-item"><span class="k">Sharpness (Laplacian)</span><span class="v">${q.metrics?.sharpness_laplacian ?? 'N/A'}</span></div>
            <div class="kv-item"><span class="k">Brightness Mean</span><span class="v">${q.metrics?.brightness_mean ?? 'N/A'}</span></div>
            <div class="kv-item"><span class="k">Contrast Std</span><span class="v">${q.metrics?.contrast_std ?? 'N/A'}</span></div>
            <div class="kv-item"><span class="k">Glare Ratio</span><span class="v">${q.metrics?.glare_ratio != null ? (q.metrics.glare_ratio * 100).toFixed(1) + '%' : 'N/A'}</span></div>
          </div>
          ${(q.issues || []).length ? `<ul class="text-xs mt-8" style="color:var(--warn);padding-left:18px;">${q.issues.map((i) => `<li>${esc(i)}</li>`).join('')}</ul>` : `<div class="text-xs mt-8" style="color:var(--safe);">No significant image quality issues detected.</div>`}
        </div>
        <div class="card card-pad">
          <div class="section-title">Identity / Face Matching &amp; Liveness</div>
          <div class="section-sub">${factorStatusBadge(face.status || 'NOT_SUBMITTED')} · Provider: <strong>${esc(face.provider || 'none')}</strong></div>
          <div class="kv-list">
            <div class="kv-item"><span class="k">Similarity Score</span><span class="v">${face.similarity != null ? (face.similarity * 100).toFixed(1) + '%' : 'N/A'}</span></div>
            <div class="kv-item"><span class="k">Biometric Grade</span><span class="v">${face.biometric_grade ? 'Validated Model' : 'Heuristic Only / Unavailable'}</span></div>
            <div class="kv-item"><span class="k">Liveness Status</span><span class="v">${esc(humanize(liv.status || 'UNAVAILABLE'))}</span></div>
            <div class="kv-item"><span class="k">Certified PAD</span><span class="v">${liv.certified_pad ? 'Yes' : 'No (passive heuristic only)'}</span></div>
          </div>
          <div class="banner banner-warn mt-12" style="margin-bottom:0;">${icon('alert')}<span>${esc(face.disclaimer || 'Similarity scores are probabilistic and never conclusive proof of identity or wrongdoing.')}</span></div>
        </div>
      </div>
      <div class="dash-grid-equal">
        <div class="card card-pad">
          <div class="section-title">Authorized Government Source Provenance</div>
          <div class="section-sub">Strictly truthful integration status (never fabricated).</div>
          <div class="flex justify-between items-center mb-8">
            <strong>${esc(src.provider || 'DigiLocker')}</strong>
            ${factorStatusBadge(src.status || 'NOT_CONFIGURED')}
          </div>
          <p class="text-sm text-muted" style="margin:0;">${esc(src.message || 'Not configured.')}</p>
        </div>
        <div class="card card-pad">
          <div class="section-title">ML Model Second Opinion</div>
          <div class="section-sub">Advisory only; does not override rule-based evidence.</div>
          ${ml && ml.status === 'predicted' ? `
            <div class="kv-list">
              <div class="kv-item"><span class="k">Model Version</span><span class="v mono">${esc(ml.version)}</span></div>
              <div class="kv-item"><span class="k">Prediction</span><span class="v">${clsBadge(ml.classification)}</span></div>
              <div class="kv-item"><span class="k">Confidence</span><span class="v">${ml.confidence != null ? (ml.confidence * 100).toFixed(1) + '%' : 'N/A'}</span></div>
            </div>` : `<div class="empty-state">${esc(ml?.reason || 'No active ML model deployed.')}</div>`}
        </div>
      </div>`;
  }

  function renderWorkspaceHistory(c) {
    const decs = c.decisions || [];
    const canNote = state.user.role !== 'Auditor';
    return `
      ${canNote ? `
        <div class="card card-pad mb-16">
          <div class="section-title">Add Audit-Logged Case Note</div>
          <div class="section-sub">Record an observation or follow-up comment without changing the case disposition.</div>
          <div class="flex gap-8 flex-wrap">
            <input class="input" id="caseQuickNoteInput" style="flex:1;min-width:240px;" placeholder="e.g. Called regional office to verify stamp legibility…">
            <button class="btn btn-outline btn-sm" data-action="add-case-note">${icon('plus')} Add Note</button>
          </div>
        </div>` : ''}
      <div class="card card-pad">
        <div class="section-title">Immutable Decision &amp; Override History</div>
        <div class="section-sub">Every original AI assessment, officer decision, override, justification, and note is permanently preserved.</div>
        ${decs.length ? `<div class="timeline mt-12">
          ${decs.slice().reverse().map((d) => `
            <div class="tl-item ${d.is_override ? 'tl-danger' : d.new_status === 'VERIFIED' ? 'tl-safe' : ''}">
              <div class="tl-title">
                ${esc(humanize(d.decision_type))}: ${esc(d.previous_status ? humanize(d.previous_status) + ' → ' : '')}${esc(humanize(d.new_status))}
                ${d.is_override ? `<span class="badge badge-danger">AI Override</span>` : ''}
              </div>
              <div class="tl-meta">${esc(d.actor_name)} (${esc(d.actor_role)}) · ${fmtDateTime(d.created_at)} · AI baseline: ${esc(d.ai_classification_at_time || '—')} (${d.ai_risk_score_at_time ?? '—'}/100)</div>
              <div class="tl-note">${esc(d.justification)}${d.audit_event_id ? `<div class="text-xs text-faint mono mt-4 flex items-center gap-6"><span>Audit Event: ${esc(d.audit_event_id.slice(0, 16))}…</span><button class="copy-btn" data-copy-text="${esc(d.audit_event_id)}">Copy</button></div>` : ''}</div>
            </div>`).join('')}
        </div>` : `<div class="empty-state">No decision history entries yet.</div>`}
      </div>`;
  }

  function renderWorkspaceAudit(c) {
    const rows = c.audit_trail || [];
    return `
      <div class="card card-pad">
        <div class="section-title">Case SHA-256 Hash-Linked Audit Trail</div>
        <div class="section-sub">Verified backend audit events tied directly to this case.</div>
        ${rows.length ? `<div class="timeline mt-12">
          ${rows.slice().reverse().map((a) => `
            <div class="tl-item">
              <div class="tl-title">#${a.sequence_no || '—'} · ${esc(a.action)} <span class="badge badge-neutral">${esc(a.result)}</span></div>
              <div class="tl-meta">${esc(a.actor_username || 'system')} (${esc(a.actor_role || 'SYSTEM')}) · ${fmtDateTime(a.timestamp)}</div>
              <div class="tl-note">
                ${esc(a.details || '')}
                <div class="text-xs text-faint mono mt-4">Hash: ${esc((a.event_hash || '').slice(0, 32))}…</div>
              </div>
            </div>`).join('')}
        </div>` : `<div class="empty-state">No audit events recorded for this case.</div>`}
      </div>`;
  }

  // =========================================================================
  // OPERATIONAL ANALYTICS
  // =========================================================================
  function renderAnalytics() {
    const a = state.analyticsData;
    if (!a) return `<div class="loading-box"><span class="spinner"></span> Loading operational analytics…</div>`;
    return `
      <div class="page-head">
        <div>
          <h2>Operational Analytics</h2>
          <p>Anonymized processing performance, document-quality insights, reviewer workload, and model metrics.</p>
        </div>
      </div>
      <div class="banner banner-info">${icon('shield')}<span>${esc(a.fairness_notice)}</span></div>
      <div class="stat-grid" style="grid-template-columns:repeat(4,minmax(0,1fr));">
        <div class="stat-card" style="cursor:default;"><div class="stat-label">Avg Processing Time</div><div class="stat-val">${a.avg_processing_ms != null ? a.avg_processing_ms + 'ms' : '—'}</div><div class="stat-delta">p95: ${a.p95_processing_ms != null ? a.p95_processing_ms + 'ms' : '—'}</div></div>
        <div class="stat-card" style="cursor:default;"><div class="stat-label">Avg Review Turnaround</div><div class="stat-val">${a.avg_review_turnaround_hours != null ? a.avg_review_turnaround_hours + 'h' : '—'}</div><div class="stat-delta">Submit to officer review</div></div>
        <div class="stat-card" style="cursor:default;"><div class="stat-label">Avg OCR Confidence</div><div class="stat-val" style="color:var(--brand-dark)">${a.avg_ocr_confidence_pct != null ? a.avg_ocr_confidence_pct + '%' : '—'}</div><div class="stat-delta">Across readable scans</div></div>
        <div class="stat-card" style="cursor:default;"><div class="stat-label">Avg Document Quality</div><div class="stat-val" style="color:var(--safe)">${a.avg_document_quality_pct != null ? a.avg_document_quality_pct + '%' : '—'}</div><div class="stat-delta">${a.unassigned_pending} unassigned pending</div></div>
      </div>
      <div class="dash-grid-equal">
        <div class="card card-pad">
          <div class="section-title">Document Quality by Category</div>
          <div class="section-sub">Identify scan quality bottlenecks by document type</div>
          ${a.quality_by_doc_type.length ? `<div class="chart-box-sm"><canvas id="chartAnalyticsQuality"></canvas></div>` : `<div class="empty-state">No document quality metrics yet.</div>`}
        </div>
        <div class="card card-pad">
          <div class="section-title">Reviewer Workload Distribution</div>
          <div class="section-sub">Current pending assignments and completed reviews</div>
          <table class="data-table">
            <thead><tr><th>Officer</th><th>Role</th><th>Assigned Pending</th><th>Completed</th></tr></thead>
            <tbody>
              ${a.reviewer_workload.map((r) => `<tr><td><strong>${esc(r.reviewer)}</strong></td><td>${esc(r.role)}</td><td>${r.assigned_pending}</td><td>${r.completed_reviews}</td></tr>`).join('') || `<tr><td colspan="4" class="text-muted">No reviewers provisioned.</td></tr>`}
            </tbody>
          </table>
        </div>
      </div>`;
  }

  function renderAnalyticsCharts() {
    if (typeof Chart === 'undefined' || !state.analyticsData) return;
    const el = document.getElementById('chartAnalyticsQuality');
    const items = state.analyticsData.quality_by_doc_type || [];
    if (el && items.length) {
      state.charts.aq = new Chart(el, {
        type: 'bar',
        data: {
          labels: items.map((x) => x.document_type),
          datasets: [{ label: 'Avg Quality %', data: items.map((x) => x.avg_quality_pct), backgroundColor: '#0AA6A6', borderRadius: 6 }],
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { min: 0, max: 100 } } },
      });
    }
  }

  // =========================================================================
  // AUDIT & INTEGRITY CENTER
  // =========================================================================
  function renderAudit() {
    const f = state.auditFilters;
    const vr = state.auditVerifyReport;
    const actions = state.auditData?.available_actions || [];
    return `
      <div class="page-head">
        <div>
          <h2>Audit &amp; Integrity Center</h2>
          <p>SHA-256 hash-linked backend audit trail with sequence verification and independent backup anchors.</p>
        </div>
        <div class="flex gap-8 flex-wrap">
          ${can('verify_audit') ? `<button class="btn btn-dark btn-sm" data-action="verify-audit">${icon('shield')} Verify Hash Chain</button>` : ''}
          ${can('manage_settings') ? `<button class="btn btn-primary btn-sm" data-action="backup-audit">${icon('download')} Create Independent Backup</button>` : ''}
        </div>
      </div>

      ${vr ? `
        <div class="banner ${vr.valid ? 'banner-safe' : 'banner-danger'}">
          ${icon(vr.valid ? 'check' : 'alert')}
          <div>
            <strong>Integrity Verification: ${esc(vr.overall_status)}</strong> (${vr.passed_events}/${vr.total_events} events verified)
            <div class="text-xs mt-4">${esc(vr.anchor_check?.message || '')}</div>
          </div>
        </div>` : ''}

      <div class="card card-pad mb-16">
        <div class="filter-bar">
          <div class="search-input-wrap">${icon('search')}<input class="input" id="auditSearchInput" placeholder="Search actor, action, case ID, details…" value="${esc(f.q)}"></div>
          <select class="input" id="afAction"><option value="All">All Actions</option>${actions.map((a) => `<option ${f.action === a ? 'selected' : ''}>${esc(a)}</option>`).join('')}</select>
          <select class="input" id="afRole">${['All', 'Administrator', 'Analyst', 'Reviewer', 'Auditor', 'SYSTEM'].map((r) => `<option ${f.actor_role === r ? 'selected' : ''}>${r}</option>`).join('')}</select>
        </div>
      </div>

      <div class="card card-pad mb-16" id="auditTableHost">
        ${state.auditData ? renderAuditTableHtml() : `<div class="loading-box"><span class="spinner"></span> Loading audit logs…</div>`}
      </div>

      <div class="card card-pad">
        <div class="section-title">Independent Backup Anchors</div>
        <div class="section-sub">Checkpointed JSONL snapshots stored separately to detect truncation or chain rewriting.</div>
        ${state.auditBackups.length ? `
          <div class="scroll-x"><table class="data-table">
            <thead><tr><th>Backup ID</th><th>Events</th><th>Head Hash</th><th>File SHA-256</th><th>Created</th></tr></thead>
            <tbody>
              ${state.auditBackups.map((b) => `<tr><td class="mono">${esc(b.backup_id)}</td><td>${b.event_count}</td><td class="mono text-xs">${esc((b.head_event_hash || '—').slice(0, 16))}…</td><td class="mono text-xs">${esc((b.backup_file_sha256 || '').slice(0, 16))}…</td><td class="text-xs text-muted">${fmtDateTime(b.created_at)}</td></tr>`).join('')}
            </tbody>
          </table></div>` : `<div class="empty-state">No independent backups created yet. Administrators can create one above.</div>`}
      </div>`;
  }

  function renderAuditTableHtml() {
    const d = state.auditData;
    if (!d || !d.items.length) return `<div class="empty-state">No audit events match your filter criteria.</div>`;
    return `
      <div class="scroll-x"><table class="data-table">
        <thead><tr><th>#</th><th>Timestamp</th><th>Action</th><th>Actor / Role</th><th>Result</th><th>Entity / Case</th><th>Event Hash</th><th>Diff</th></tr></thead>
        <tbody>
          ${d.items.map((a) => `
            <tr>
              <td class="mono text-xs">${a.sequence_no ?? a.id}</td>
              <td class="text-xs">${fmtDateTime(a.timestamp)}</td>
              <td><strong>${esc(a.action)}</strong><div class="text-xs text-muted">${esc(a.details || '')}</div></td>
              <td class="text-xs"><strong>${esc(a.actor_username || 'system')}</strong><div>${esc(a.actor_role || '')}</div></td>
              <td>${factorStatusBadge(a.result)}</td>
              <td class="case-id">${a.request_id ? `<a href="#" data-open-case="${esc(a.request_id)}">${esc(a.request_id.slice(0, 8))}</a>` : esc(a.entity_id ? String(a.entity_id).slice(0, 12) : '—')}</td>
              <td class="mono text-xs">${esc((a.event_hash || '').slice(0, 12))}…</td>
              <td>${(a.before_state || a.after_state) ? `<button class="btn btn-outline btn-xs" data-view-diff='${esc(JSON.stringify({ action: a.action, before: a.before_state, after: a.after_state }))}'>View</button>` : '—'}</td>
            </tr>`).join('')}
        </tbody>
      </table></div>
      <div class="pagination">
        <span>Total: ${d.total} event(s) · Page ${d.page} of ${d.total_pages}</span>
        <div class="flex gap-8">
          <button class="btn btn-outline btn-xs" data-audit-page="${d.page - 1}" ${d.page <= 1 ? 'disabled' : ''}>Previous</button>
          <button class="btn btn-outline btn-xs" data-audit-page="${d.page + 1}" ${d.page >= d.total_pages ? 'disabled' : ''}>Next</button>
        </div>
      </div>`;
  }

  // =========================================================================
  // ML GOVERNANCE CENTER
  // =========================================================================
  function renderMl() {
    const ov = state.mlData;
    if (!ov) return `<div class="loading-box"><span class="spinner"></span> Loading ML governance metrics…</div>`;
    const c = ov.counts;
    const drift = ov.drift || {};
    return `
      <div class="page-head">
        <div>
          <h2>ML Training &amp; Model Governance</h2>
          <p>Leakage-free raw features, class-balanced training, dataset versioning, confusion matrices, drift monitoring, and controlled rollback.</p>
        </div>
        ${can('manage_models') ? `<button class="btn btn-primary btn-sm" data-action="train-model">${icon('plus')} Train Candidate Model</button>` : ''}
      </div>

      <div class="stat-grid" style="grid-template-columns:repeat(4,minmax(0,1fr));">
        <div class="stat-card" style="cursor:default;"><div class="stat-label">Captured Samples</div><div class="stat-val">${c.total_samples}</div></div>
        <div class="stat-card" style="cursor:default;"><div class="stat-label">Human Reviewed</div><div class="stat-val" style="color:var(--brand-dark)">${c.reviewed_samples}</div></div>
        <div class="stat-card" style="cursor:default;"><div class="stat-label">Training Eligible</div><div class="stat-val" style="color:var(--safe)">${c.training_eligible}</div></div>
        <div class="stat-card" style="cursor:default;"><div class="stat-label">Drift Status</div><div class="stat-val" style="font-size:20px;">${esc(drift.overall_drift || 'UNKNOWN')}</div><div class="stat-delta">${esc(drift.message || (drift.max_z_shift != null ? `Max z-shift: ${drift.max_z_shift}` : ''))}</div></div>
      </div>

      <div class="tabs">
        <button class="tab-btn ${state.mlTab === 'models' ? 'active' : ''}" data-ml-tab="models">Model Versions (${ov.models.length})</button>
        <button class="tab-btn ${state.mlTab === 'samples' ? 'active' : ''}" data-ml-tab="samples">Feedback Queue (${state.mlSamples.length})</button>
        <button class="tab-btn ${state.mlTab === 'drift' ? 'active' : ''}" data-ml-tab="drift">Drift Monitoring</button>
      </div>

      ${state.mlTab === 'models' ? `
        <div class="card card-pad">
          ${ov.models.length ? `
            <div class="scroll-x"><table class="data-table">
              <thead><tr><th>Version</th><th>Algorithm</th><th>Dataset</th><th>Status</th><th>Acc</th><th>Prec</th><th>Rec</th><th>Macro F1</th><th>CV F1</th><th>Actions</th></tr></thead>
              <tbody>
                ${ov.models.map((m) => `
                  <tr>
                    <td class="mono text-xs"><strong>${esc(m.version)}</strong></td>
                    <td class="text-xs">${esc(m.algorithm || '—')}</td>
                    <td class="mono text-xs">${esc((m.dataset_version || '—'))}</td>
                    <td>${factorStatusBadge(m.status.toUpperCase())}</td>
                    <td>${m.validation_accuracy != null ? (m.validation_accuracy * 100).toFixed(1) + '%' : '—'}</td>
                    <td>${m.validation_precision != null ? (m.validation_precision * 100).toFixed(1) + '%' : '—'}</td>
                    <td>${m.validation_recall != null ? (m.validation_recall * 100).toFixed(1) + '%' : '—'}</td>
                    <td><strong>${m.macro_f1 != null ? (m.macro_f1 * 100).toFixed(1) + '%' : '—'}</strong></td>
                    <td>${m.cv_mean_f1 != null ? (m.cv_mean_f1 * 100).toFixed(1) + '%' : '—'}</td>
                    <td>
                      ${can('manage_models') ? (
                        m.status === 'active'
                          ? `<button class="btn btn-warn btn-xs" data-rollback-model="${m.id}">Rollback</button>`
                          : `<button class="btn btn-safe btn-xs" data-activate-model="${m.id}">Activate</button>`
                      ) : '—'}
                    </td>
                  </tr>`).join('')}
              </tbody>
            </table></div>` : `<div class="empty-state">No trained model versions yet. Collect at least 10 reviewed cases across 2+ classes to train a candidate.</div>`}
        </div>` : ''}

      ${state.mlTab === 'samples' ? `
        <div class="card card-pad">
          ${state.mlSamples.length ? `
            <div class="scroll-x"><table class="data-table">
              <thead><tr><th>ID</th><th>Case #</th><th>AI Class</th><th>OCR</th><th>Anomaly</th><th>Label</th><th>Reviewed</th><th>Validated</th><th>Actions</th></tr></thead>
              <tbody>
                ${state.mlSamples.map((s) => `
                  <tr>
                    <td>#${s.id}</td>
                    <td>#${s.screening_id}</td>
                    <td>${clsBadge(s.classification)}</td>
                    <td>${s.ocr_confidence != null ? Math.round(s.ocr_confidence * 100) + '%' : '—'}</td>
                    <td>${s.anomaly_score != null ? (s.anomaly_score * 100).toFixed(0) + '%' : '—'}</td>
                    <td>${s.reviewer_label ? esc(s.reviewer_label) : '—'}</td>
                    <td>${s.is_reviewed ? 'Yes' : 'No'}</td>
                    <td>${s.is_validated ? '<span class="badge badge-safe">Yes</span>' : '<span class="badge badge-neutral">No</span>'}</td>
                    <td>
                      ${s.is_reviewed && !s.is_validated && can('manage_models') ? `<button class="btn btn-outline btn-xs" data-validate-sample="${s.id}">Validate</button>` : '—'}
                    </td>
                  </tr>`).join('')}
              </tbody>
            </table></div>` : `<div class="empty-state">No learning samples recorded yet.</div>`}
        </div>` : ''}

      ${state.mlTab === 'drift' ? `
        <div class="card card-pad">
          ${(drift.features || []).length ? `
            <div class="scroll-x"><table class="data-table">
              <thead><tr><th>Feature</th><th>Training Mean</th><th>Training Std</th><th>Recent Mean</th><th>Z-Shift</th><th>Level</th></tr></thead>
              <tbody>
                ${drift.features.map((f) => `<tr><td class="mono">${esc(f.feature)}</td><td>${f.baseline_mean}</td><td>${f.baseline_std}</td><td>${f.recent_mean}</td><td><strong>${f.z_shift}</strong></td><td>${factorStatusBadge(f.drift_level === 'HIGH' ? 'FLAGGED' : f.drift_level === 'MODERATE' ? 'CAUTION' : 'CLEAR')}</td></tr>`).join('')}
              </tbody>
            </table></div>` : `<div class="empty-state">${esc(drift.message || 'Drift monitoring requires an active model and >= 10 recent screenings.')}</div>`}
        </div>` : ''}`;
  }

  // =========================================================================
  // SETTINGS, RBAC, USERS, INTEGRATIONS, CAPABILITIES
  // =========================================================================
  function renderSettings() {
    const tabs = [
      ['rbac', 'RBAC & Users'],
      ['security', 'Security & Sessions'],
      ['privacy', 'Privacy & Retention'],
      ['integrations', 'Integrations'],
      ['capabilities', 'Capabilities Matrix'],
    ];
    return `
      <div class="page-head">
        <div>
          <h2>Settings &amp; Platform Governance</h2>
          <p>Enforced backend permissions, account provisioning, encryption posture, privacy policies, and honest capability reporting.</p>
        </div>
      </div>
      <div class="tabs">
        ${tabs.map(([id, label]) => `<button class="tab-btn ${state.settingsTab === id ? 'active' : ''}" data-set-tab="${id}">${label}</button>`).join('')}
      </div>
      ${state.settingsTab === 'rbac' ? renderSettingsRbac() : ''}
      ${state.settingsTab === 'security' ? renderSettingsSecurity() : ''}
      ${state.settingsTab === 'privacy' ? renderSettingsPrivacy() : ''}
      ${state.settingsTab === 'integrations' ? renderSettingsIntegrations() : ''}
      ${state.settingsTab === 'capabilities' ? renderSettingsCapabilities() : ''}`;
  }

  function renderSettingsRbac() {
    const roles = Object.keys(state.roleMatrix || {});
    const permKeys = roles.length ? Object.keys(state.roleMatrix[roles[0]]) : [];
    return `
      <div class="card card-pad mb-16">
        <div class="section-title">Enforced Backend Role-Based Access Control</div>
        <div class="section-sub">Loaded live from backend RBAC policy. Auditors have strictly read-only access with masked PII.</div>
        <div class="scroll-x"><table class="data-table">
          <thead><tr><th>Permission</th>${roles.map((r) => `<th>${esc(r)}</th>`).join('')}</tr></thead>
          <tbody>
            ${permKeys.map((pk) => `<tr><td>${esc(humanize(pk))}</td>${roles.map((r) => `<td>${state.roleMatrix[r][pk] ? '<span class="badge badge-safe">Allow</span>' : '<span class="badge badge-neutral">Deny</span>'}</td>`).join('')}</tr>`).join('')}
          </tbody>
        </table></div>
      </div>
      <div class="card card-pad">
        <div class="flex justify-between items-center mb-12 flex-wrap gap-8">
          <div><div class="section-title">User Accounts</div><div class="section-sub" style="margin:0;">Provisioned platform accounts.</div></div>
          ${can('manage_users') ? `<button class="btn btn-primary btn-sm" data-action="open-create-user">${icon('plus')} Provision Account</button>` : ''}
        </div>
        <div class="scroll-x"><table class="data-table">
          <thead><tr><th>Name</th><th>Username</th><th>Role</th><th>Email</th><th>Status</th><th>Last Login</th><th>Actions</th></tr></thead>
          <tbody>
            ${state.usersList.map((u) => `
              <tr>
                <td><strong>${esc(u.name)}</strong></td>
                <td class="mono text-xs">${esc(u.username)}</td>
                <td><span class="badge badge-brand">${esc(u.role)}</span></td>
                <td class="text-xs text-muted">${esc(u.email || '—')}</td>
                <td>${u.is_active ? '<span class="badge badge-safe">Active</span>' : '<span class="badge badge-danger">Disabled</span>'}</td>
                <td class="text-xs text-muted">${fmtDateTime(u.last_login_at)}</td>
                <td>${can('manage_users') && u.id !== state.user.id ? `<button class="btn btn-outline btn-xs" data-toggle-user="${u.id}" data-user-active="${u.is_active}">${u.is_active ? 'Disable' : 'Enable'}</button>` : '—'}</td>
              </tr>`).join('')}
          </tbody>
        </table></div>
      </div>`;
  }

  function renderSettingsSecurity() {
    const st = state.settingsData?.storage_status || {};
    const cfg = state.settingsData?.settings || {};
    return `
      <div class="dash-grid-equal">
        <div class="card card-pad">
          <div class="section-title">Live Encryption &amp; Transport Posture</div>
          <div class="section-sub">Reflects actual server runtime configuration.</div>
          <div class="flex justify-between items-center" style="padding:10px 0;border-bottom:1px solid var(--border-soft);">
            <div><strong>Encryption at Rest</strong><div class="text-xs text-muted">${esc(st.message || 'Unknown')}</div></div>
            ${factorStatusBadge(st.encryption_at_rest ? 'IMPLEMENTED' : 'UNAVAILABLE')}
          </div>
          <div class="flex justify-between items-center" style="padding:10px 0;border-bottom:1px solid var(--border-soft);">
            <div><strong>HTTPS / HSTS Enforcement</strong><div class="text-xs text-muted">Controlled by REQUIRE_HTTPS environment setting</div></div>
            ${factorStatusBadge(state.settingsData?.https_required ? 'IMPLEMENTED' : 'LIMITED')}
          </div>
          <div class="field mt-12">
            <label class="field-label">Session Idle Timeout (minutes)</label>
            <div class="flex gap-8">
              <input type="number" class="input" id="setSessionTimeout" min="5" max="480" value="${cfg.session_timeout_minutes ?? 30}" ${can('manage_settings') ? '' : 'disabled'}>
              ${can('manage_settings') ? `<button class="btn btn-primary btn-sm" data-action="save-settings">Save</button>` : ''}
            </div>
          </div>
        </div>
        <div class="card card-pad">
          <div class="section-title">My Active Sessions</div>
          <div class="section-sub">Revoke any unrecognized session immediately.</div>
          <div class="scroll-x"><table class="data-table">
            <thead><tr><th>Session</th><th>IP</th><th>Last Seen</th><th>Status</th><th></th></tr></thead>
            <tbody>
              ${state.sessionsList.map((s) => `
                <tr>
                  <td class="mono text-xs">${esc(s.jti)} ${s.is_current ? '<span class="badge badge-brand">Current</span>' : ''}</td>
                  <td class="text-xs">${esc(s.ip_address || '—')}</td>
                  <td class="text-xs text-muted">${fmtDateTime(s.last_seen_at)}</td>
                  <td>${s.revoked ? '<span class="badge badge-danger">Revoked</span>' : '<span class="badge badge-safe">Active</span>'}</td>
                  <td>${!s.revoked ? `<button class="btn btn-outline btn-xs" data-revoke-session="${s.id}">Revoke</button>` : ''}</td>
                </tr>`).join('')}
            </tbody>
          </table></div>
        </div>
      </div>`;
  }

  function renderSettingsPrivacy() {
    const cfg = state.settingsData?.settings || {};
    const dis = can('manage_settings') ? '' : 'disabled';
    return `
      <div class="card card-pad" style="max-width:720px;">
        <div class="section-title">Privacy, Masking &amp; Retention Policies</div>
        <div class="section-sub">Changes are persisted to the database and logged in the SHA-256 audit chain.</div>
        <div class="field">
          <label class="field-label">Document Retention Period (days)</label>
          <input type="number" class="input" id="setRetentionDays" min="30" max="3650" value="${cfg.retention_days ?? 365}" ${dis}>
        </div>
        <div class="flex justify-between items-center" style="padding:10px 0;border-bottom:1px solid var(--border-soft);">
          <div><strong>Mask PII in exported PDF/CSV/JSON reports</strong><div class="text-xs text-muted">Masks document numbers, DOB, and addresses.</div></div>
          <label class="toggle"><input type="checkbox" id="setAnonExports" ${cfg.anonymize_exports ? 'checked' : ''} ${dis}><span class="slider"></span></label>
        </div>
        <div class="flex justify-between items-center" style="padding:10px 0;border-bottom:1px solid var(--border-soft);">
          <div><strong>Require applicant consent before screening</strong><div class="text-xs text-muted">Enforced server-side on POST /verify/document.</div></div>
          <label class="toggle"><input type="checkbox" id="setConsentReq" ${cfg.consent_required ? 'checked' : ''} ${dis}><span class="slider"></span></label>
        </div>
        <div class="flex justify-between items-center" style="padding:10px 0;">
          <div><strong>Require detailed justification for AI overrides</strong><div class="text-xs text-muted">Enforced when overriding HIGH_RISK or LOW_RISK baselines.</div></div>
          <label class="toggle"><input type="checkbox" id="setOverrideJust" ${cfg.require_justification_on_override ? 'checked' : ''} ${dis}><span class="slider"></span></label>
        </div>
        ${can('manage_settings') ? `<button class="btn btn-primary mt-12" data-action="save-settings">Save Policies</button>` : ''}
      </div>
      ${can('anonymize_data') ? `
        <div class="card card-pad mt-16" style="max-width:720px;">
          <div class="section-title">Right to Erasure (PII Anonymization)</div>
          <div class="section-sub">Permanently purge stored document files and anonymize applicant PII for a case while preserving its SHA-256 audit fingerprint.</div>
          <div class="flex gap-8 flex-wrap">
            <input class="input" id="anonymizeCaseId" style="flex:1;min-width:220px;" placeholder="Enter exact Case Request ID">
            <button class="btn btn-danger btn-sm" data-action="anonymize-case">${icon('lock')} Anonymize Case</button>
          </div>
        </div>` : ''}`;
  }

  function renderSettingsIntegrations() {
    const ints = state.integrationsData?.integrations || [];
    return `
      <div class="card card-pad">
        <div class="section-title">Authorized Government Source Integrations</div>
        <div class="section-sub">ShieldX never reports an external verification as successful unless an authenticated HTTP response is received.</div>
        <div class="scroll-x"><table class="data-table">
          <thead><tr><th>Provider</th><th>Status</th><th>Supported Documents</th><th>Setup Requirements</th></tr></thead>
          <tbody>
            ${ints.map((i) => `
              <tr>
                <td><strong>${esc(i.provider)}</strong></td>
                <td>${factorStatusBadge(i.status)}</td>
                <td class="text-xs">${esc((i.supported_documents || []).join(', '))}</td>
                <td class="text-xs text-muted">${esc((i.setup_requirements || []).join(' · '))}</td>
              </tr>`).join('')}
          </tbody>
        </table></div>
      </div>`;
  }

  function renderSettingsCapabilities() {
    const caps = state.capabilitiesData?.capabilities || [];
    return `
      <div class="card card-pad">
        <div class="section-title">Platform Capabilities &amp; Limitations Matrix</div>
        <div class="section-sub">Transparent distinction between implemented, heuristic-limited, unconfigured, and planned capabilities.</div>
        <div class="scroll-x"><table class="data-table">
          <thead><tr><th>Capability</th><th>Status</th><th>Runtime Detail</th></tr></thead>
          <tbody>
            ${caps.map((c) => `<tr><td><strong>${esc(c.name)}</strong></td><td>${factorStatusBadge(c.status)}</td><td class="text-xs text-muted">${esc(c.detail)}</td></tr>`).join('')}
          </tbody>
        </table></div>
      </div>`;
  }

  // =========================================================================
  // MODALS
  // =========================================================================
  function openModal(title, bodyHtml, footHtml = '') {
    const host = document.getElementById('modalHost');
    host.innerHTML = `
      <div class="modal-scrim" id="activeModal">
        <div class="modal-box">
          <div class="modal-head"><strong>${esc(title)}</strong><button class="btn btn-ghost btn-icon" data-action="close-modal">${icon('x')}</button></div>
          <div class="modal-body">${bodyHtml}</div>
          ${footHtml ? `<div class="modal-foot">${footHtml}</div>` : ''}
        </div>
      </div>`;
  }
  function closeModal() {
    document.getElementById('modalHost').innerHTML = '';
  }

  // =========================================================================
  // SINGLE DELEGATED EVENT DISPATCHER (no leaks, no focus loss!)
  // =========================================================================
  let caseSearchTimer = null;
  let auditSearchTimer = null;

  document.addEventListener('click', async (e) => {
    const t = e.target;

    // Copy to clipboard helper
    const copyEl = t.closest('[data-copy-text]');
    if (copyEl) {
      e.stopPropagation();
      const text = copyEl.dataset.copyText || '';
      try {
        await navigator.clipboard.writeText(text);
        toast('Copied to clipboard.', 'ok');
      } catch (_) {
        toast('Clipboard unavailable.', 'warn');
      }
      return;
    }

    // Close menus when clicking outside
    if (!t.closest('.topbar-right') && (state.userMenuOpen || state.notifOpen)) {
      state.userMenuOpen = false;
      state.notifOpen = false;
      render();
    }

    // Quick-fill demo credentials on login
    const qbtn = t.closest('[data-quick-user]');
    if (qbtn) {
      document.getElementById('loginUser').value = qbtn.dataset.quickUser;
      document.getElementById('loginPass').value = qbtn.dataset.quickPass;
      return;
    }

    const navEl = t.closest('[data-nav]');
    if (navEl) { e.preventDefault(); navigate(navEl.dataset.nav); return; }

    const openCaseEl = t.closest('[data-open-case]');
    if (openCaseEl) { e.preventDefault(); navigate('case-detail', { caseId: openCaseEl.dataset.openCase }); return; }

    const jumpEl = t.closest('[data-jump-filter]');
    if (jumpEl) {
      const f = JSON.parse(jumpEl.dataset.jumpFilter || '{}');
      navigate('cases', { caseFilters: { q: '', classification: 'All', case_status: 'All', doc_type: 'All', priority: 'All', ...f } });
      return;
    }

    if (t.id === 'sidebarScrim') { state.sidebarOpen = false; render(); return; }

    const notifItem = t.closest('[data-notif-id]');
    if (notifItem) {
      const nid = notifItem.dataset.notifId;
      const cid = notifItem.dataset.notifCase;
      await apiFetch(`/api/v1/notifications/${nid}/read`, { method: 'POST' }).catch(() => {});
      state.notifOpen = false;
      if (cid) navigate('case-detail', { caseId: cid });
      else { await loadNotifications(); render(); }
      return;
    }

    const sortTh = t.closest('[data-sort]');
    if (sortTh) {
      const col = sortTh.dataset.sort;
      if (state.caseFilters.sort_by === col) state.caseFilters.sort_dir = state.caseFilters.sort_dir === 'asc' ? 'desc' : 'asc';
      else { state.caseFilters.sort_by = col; state.caseFilters.sort_dir = 'desc'; }
      state.caseFilters.page = 1;
      loadCasesOnly();
      return;
    }

    const cpBtn = t.closest('[data-case-page]');
    if (cpBtn && !cpBtn.disabled) { state.caseFilters.page = Number(cpBtn.dataset.casePage); loadCasesOnly(); return; }

    const apBtn = t.closest('[data-audit-page]');
    if (apBtn && !apBtn.disabled) { state.auditFilters.page = Number(apBtn.dataset.auditPage); loadAuditOnly(); return; }

    const applyView = t.closest('[data-apply-view]');
    if (applyView && !t.closest('[data-del-view]')) {
      const sv = state.savedViews.find((x) => x.id === Number(applyView.dataset.applyView));
      if (sv) { Object.assign(state.caseFilters, sv.filters, { page: 1 }); render(); loadCasesOnly(); }
      return;
    }
    const delView = t.closest('[data-del-view]');
    if (delView) {
      e.stopPropagation();
      await apiFetch(`/api/v1/saved-views/${delView.dataset.delView}`, { method: 'DELETE' });
      loadSavedViews();
      toast('Saved view deleted.', 'ok');
      return;
    }

    const caseTab = t.closest('[data-case-tab]');
    if (caseTab) { state.caseTab = caseTab.dataset.caseTab; updateMainContent(); if (state.caseTab === 'overview') loadActiveDocPreview(); return; }

    const selDoc = t.closest('[data-select-doc]');
    if (selDoc) { state.selectedDocId = Number(selDoc.dataset.selectDoc); state.docZoom = 1; state.docRotate = 0; updateMainContent(); loadActiveDocPreview(); return; }

    const mlTab = t.closest('[data-ml-tab]');
    if (mlTab) { state.mlTab = mlTab.dataset.mlTab; updateMainContent(); return; }

    const setTab = t.closest('[data-set-tab]');
    if (setTab) { state.settingsTab = setTab.dataset.setTab; updateMainContent(); return; }

    const upBox = t.closest('[data-upload-key]');
    if (upBox && !t.closest('button') && !t.matches('input')) {
      const inp = upBox.querySelector('[data-wiz-file]');
      if (inp) inp.click();
      return;
    }

    const diffBtn = t.closest('[data-view-diff]');
    if (diffBtn) {
      const payload = JSON.parse(diffBtn.dataset.viewDiff);
      openModal(`Audit State Diff — ${payload.action}`, `
        <div class="text-xs text-muted"><strong>Before State</strong><pre class="code-box">${esc(JSON.stringify(payload.before, null, 2))}</pre></div>
        <div class="text-xs text-muted mt-12"><strong>After State</strong><pre class="code-box">${esc(JSON.stringify(payload.after, null, 2))}</pre></div>`);
      return;
    }

    const decBtn = t.closest('[data-decision]');
    if (decBtn && state.activeCase) {
      const newStatus = decBtn.dataset.decision;
      const just = (document.getElementById('decisionJustInput')?.value || '').trim();
      decBtn.disabled = true;
      try {
        await apiJson(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/decisions`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ status: newStatus, justification: just }),
        });
        toast(`Decision '${humanize(newStatus)}' recorded in immutable history.`, 'ok');
        await loadViewData('case-detail');
      } catch (err) {
        toast(err.message, 'err');
        decBtn.disabled = false;
      }
      return;
    }

    const actModel = t.closest('[data-activate-model]');
    if (actModel) {
      try {
        const res = await apiJson(`/api/v1/training/models/${actModel.dataset.activateModel}/activate`, { method: 'POST' });
        toast(res.message, 'ok');
        await loadViewData('ml');
      } catch (err) { toast(err.message, 'err'); }
      return;
    }
    const rbModel = t.closest('[data-rollback-model]');
    if (rbModel) {
      try {
        await apiJson(`/api/v1/training/models/${rbModel.dataset.rollbackModel}/rollback`, { method: 'POST' });
        toast('Rolled back to previous retired model.', 'ok');
        await loadViewData('ml');
      } catch (err) { toast(err.message, 'err'); }
      return;
    }
    const valSample = t.closest('[data-validate-sample]');
    if (valSample) {
      try {
        await apiJson(`/api/v1/learning-samples/${valSample.dataset.validateSample}/validate`, {
          method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ approved: true }),
        });
        toast('Sample validated for ML training.', 'ok');
        await loadViewData('ml');
      } catch (err) { toast(err.message, 'err'); }
      return;
    }

    const toggleUser = t.closest('[data-toggle-user]');
    if (toggleUser) {
      const uid = toggleUser.dataset.toggleUser;
      const active = toggleUser.dataset.userActive === 'true';
      try {
        await apiJson(`/api/v1/users/${uid}`, {
          method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ is_active: !active }),
        });
        toast(`Account ${active ? 'disabled' : 'enabled'}.`, 'ok');
        await loadViewData('settings');
      } catch (err) { toast(err.message, 'err'); }
      return;
    }
    const revSess = t.closest('[data-revoke-session]');
    if (revSess) {
      await apiFetch(`/api/v1/auth/sessions/${revSess.dataset.revokeSession}`, { method: 'DELETE' });
      toast('Session revoked.', 'ok');
      await loadViewData('settings');
      return;
    }

    const actionEl = t.closest('[data-action]');
    if (!actionEl) return;
    const action = actionEl.dataset.action;

    if (action === 'close-modal') closeModal();
    else if (action === 'toggle-sidebar') { state.sidebarOpen = !state.sidebarOpen; render(); }
    else if (action === 'toggle-user-menu') { e.stopPropagation(); state.userMenuOpen = !state.userMenuOpen; state.notifOpen = false; render(); }
    else if (action === 'toggle-notif') { e.stopPropagation(); state.notifOpen = !state.notifOpen; state.userMenuOpen = false; render(); }
    else if (action === 'read-all-notifs') { await apiFetch('/api/v1/notifications/read-all', { method: 'POST' }); await loadNotifications(); render(); }
    else if (action === 'logout') {
      await apiFetch('/api/v1/auth/logout', { method: 'POST' }).catch(() => {});
      forceClearSession();
      render();
      toast('Signed out securely.', 'ok');
    } else if (action === 'clear-case-filters') {
      state.caseFilters = { q: '', classification: 'All', case_status: 'All', doc_type: 'All', priority: 'All', data_source: 'all', duplicate_only: false, assigned_to_me: false, sort_by: 'created_at', sort_dir: 'desc', page: 1, page_size: 15 };
      render();
      loadCasesOnly();
    } else if (action === 'save-view') {
      openModal('Save Current Filter View', `<div class="field"><label class="field-label">View Name</label><input class="input" id="newViewName" placeholder="e.g. Urgent High-Risk Queue"></div>`, `<button class="btn btn-outline" data-action="close-modal">Cancel</button><button class="btn btn-primary" data-action="confirm-save-view">Save View</button>`);
    } else if (action === 'confirm-save-view') {
      const name = (document.getElementById('newViewName')?.value || '').trim();
      if (!name) return toast('Enter a view name.', 'warn');
      await apiJson('/api/v1/saved-views', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, filters: state.caseFilters }) });
      closeModal();
      loadSavedViews();
      toast('Saved view created.', 'ok');
    } else if (action === 'export-csv' || action === 'export-json') {
      const fmt = action === 'export-csv' ? 'csv' : 'json';
      const params = new URLSearchParams({ format: fmt });
      Object.entries(state.caseFilters).forEach(([k, v]) => { if (v && v !== 'All' && k !== 'page' && k !== 'page_size') params.set(k, String(v)); });
      downloadAuthenticatedFile(`/api/v1/cases/export?${params.toString()}`, `shieldx_cases.${fmt}`);
    } else if (action === 'download-pdf' && state.activeCase) {
      downloadAuthenticatedFile(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/report.pdf`, `ShieldX_Report_${state.activeCase.request_id.slice(0, 12)}.pdf`);
    } else if (action === 'preview-html-report' && state.activeCase) {
      const resp = await apiFetch(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/report.html`);
      const htmlText = await resp.text();
      const w = window.open('', '_blank');
      if (w) { w.document.write(htmlText); w.document.close(); }
    } else if (action === 'zoom-in') { state.docZoom = Math.min(3, state.docZoom + 0.25); const img = document.getElementById('viewerImg'); if (img) img.style.transform = `scale(${state.docZoom}) rotate(${state.docRotate}deg)`; }
    else if (action === 'zoom-out') { state.docZoom = Math.max(0.5, state.docZoom - 0.25); const img = document.getElementById('viewerImg'); if (img) img.style.transform = `scale(${state.docZoom}) rotate(${state.docRotate}deg)`; }
    else if (action === 'rotate-doc') { state.docRotate = (state.docRotate + 90) % 360; const img = document.getElementById('viewerImg'); if (img) img.style.transform = `scale(${state.docZoom}) rotate(${state.docRotate}deg)`; }
    else if (action === 'upload-evidence' && state.activeCase) {
      const fi = document.getElementById('evidenceFileInput');
      if (!fi?.files?.[0]) return toast('Select an evidence file first.', 'warn');
      const fd = new FormData();
      fd.append('file', fi.files[0]);
      fd.append('note', document.getElementById('evidenceNoteInput')?.value || '');
      try {
        await apiJson(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/evidence`, { method: 'POST', body: fd });
        toast('Evidence attached and hashed.', 'ok');
        await loadViewData('case-detail');
      } catch (err) { toast(err.message, 'err'); }
    } else if (action === 'add-case-note' && state.activeCase) {
      const note = (document.getElementById('caseQuickNoteInput')?.value || '').trim();
      if (!note) return toast('Enter a note first.', 'warn');
      try {
        await apiJson(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/notes`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ note }),
        });
        toast('Note recorded in audit history.', 'ok');
        await loadViewData('case-detail');
      } catch (err) { toast(err.message, 'err'); }
    } else if (action === 'anonymize-case') {
      const cid = (document.getElementById('anonymizeCaseId')?.value || '').trim();
      if (!cid) return toast('Enter a Case Request ID.', 'warn');
      try {
        const res = await apiJson(`/api/v1/cases/${encodeURIComponent(cid)}/anonymize`, { method: 'POST' });
        toast(`${res.message} (${res.deleted_files} file(s) purged).`, 'ok');
        document.getElementById('anonymizeCaseId').value = '';
      } catch (err) { toast(err.message, 'err'); }
    } else if (action === 'save-priority' && state.activeCase) {
      const p = document.getElementById('casePrioritySel').value;
      await apiJson(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/priority`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ priority: p }) });
      toast(`Priority updated to ${p}.`, 'ok');
      await loadViewData('case-detail');
    } else if (action === 'save-assign' && state.activeCase) {
      const val = document.getElementById('caseAssignSel').value;
      await apiJson(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/assign`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ reviewer_user_id: val ? Number(val) : null }) });
      toast('Reviewer assignment saved.', 'ok');
      await loadViewData('case-detail');
    } else if (action === 'verify-audit') {
      state.auditVerifyReport = await apiJson('/api/v1/audit/verify');
      updateMainContent();
      toast(`Audit check: ${state.auditVerifyReport.overall_status}`, state.auditVerifyReport.valid ? 'ok' : 'err');
    } else if (action === 'backup-audit') {
      const res = await apiJson('/api/v1/audit/backup', { method: 'POST' });
      toast(`Audit backup ${res.manifest.backup_id} created.`, 'ok');
      await loadViewData('audit');
    } else if (action === 'train-model') {
      try {
        const res = await apiJson('/api/v1/training/run', { method: 'POST' });
        toast(`Trained candidate ${res.version} (${res.algorithm}).`, 'ok');
        await loadViewData('ml');
      } catch (err) { toast(err.message, 'err'); }
    } else if (action === 'save-settings') {
      const payload = {};
      const st = document.getElementById('setSessionTimeout');
      if (st) payload.session_timeout_minutes = Number(st.value);
      const rd = document.getElementById('setRetentionDays');
      if (rd) payload.retention_days = Number(rd.value);
      const ae = document.getElementById('setAnonExports');
      if (ae) payload.anonymize_exports = ae.checked;
      const cr = document.getElementById('setConsentReq');
      if (cr) payload.consent_required = cr.checked;
      const oj = document.getElementById('setOverrideJust');
      if (oj) payload.require_justification_on_override = oj.checked;
      await apiJson('/api/v1/settings', { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ settings: payload }) });
      toast('Settings saved and audited.', 'ok');
      await loadViewData('settings');
    } else if (action === 'open-create-user') {
      openModal('Provision Authorized Account', `
        <div class="field-row"><div class="field"><label class="field-label">Full Name</label><input class="input" id="nuName"></div><div class="field"><label class="field-label">Username</label><input class="input" id="nuUser"></div></div>
        <div class="field-row"><div class="field"><label class="field-label">Email</label><input class="input" type="email" id="nuEmail"></div><div class="field"><label class="field-label">Role</label><select class="input" id="nuRole"><option>Analyst</option><option>Reviewer</option><option>Auditor</option><option>Administrator</option></select></div></div>
        <div class="field"><label class="field-label">Initial Password (8+ chars, letters &amp; digits)</label><input class="input" type="password" id="nuPass"></div>
      `, `<button class="btn btn-outline" data-action="close-modal">Cancel</button><button class="btn btn-primary" data-action="confirm-create-user">Create Account</button>`);
    } else if (action === 'confirm-create-user') {
      try {
        await apiJson('/api/v1/users', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            name: document.getElementById('nuName').value.trim(),
            username: document.getElementById('nuUser').value.trim(),
            email: document.getElementById('nuEmail').value.trim(),
            role: document.getElementById('nuRole').value,
            password: document.getElementById('nuPass').value,
          }),
        });
        closeModal();
        toast('Account provisioned.', 'ok');
        await loadViewData('settings');
      } catch (err) { toast(err.message, 'err'); }
    } else if (action === 'open-pw-reset') {
      openModal('Password Recovery', `
        <p class="text-sm text-muted">Enter your username or agency email to request a recovery token.</p>
        <div class="field"><label class="field-label">Username or Email</label><input class="input" id="pwResetIdent"></div>
        <div id="pwResetMsg" class="text-xs"></div>
      `, `<button class="btn btn-outline" data-action="close-modal">Close</button><button class="btn btn-primary" data-action="submit-pw-reset">Request Recovery</button>`);
    } else if (action === 'submit-pw-reset') {
      const ident = document.getElementById('pwResetIdent').value.trim();
      if (!ident) return;
      const resp = await fetch('/api/v1/auth/password-reset/request', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ identifier: ident }),
      });
      const data = await resp.json();
      document.getElementById('pwResetMsg').innerHTML = `<div class="banner banner-info mt-8"><span>${esc(data.message)}${data.dev_reset_token ? `<br><br><strong>Dev token:</strong> <code class="mono">${esc(data.dev_reset_token)}</code>` : ''}</span></div>`;
    } else if (action === 'reset-wizard') {
      state.wizard = freshWizard();
      updateMainContent();
    } else if (action === 'open-camera') {
      openCameraModal();
    }
  });

  // Form submissions (Login + Wizard)
  document.addEventListener('submit', async (e) => {
    if (e.target.id === 'loginForm') {
      e.preventDefault();
      const errBox = document.getElementById('loginError');
      const btn = document.getElementById('loginSubmitBtn');
      errBox.classList.add('hidden');
      btn.disabled = true;
      try {
        const resp = await fetch('/api/v1/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            username: document.getElementById('loginUser').value.trim(),
            password: document.getElementById('loginPass').value,
          }),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.detail || 'Authentication failed.');
        state.token = data.access_token;
        localStorage.setItem('shieldx_access_token', data.access_token);
        const me = await apiJson('/api/v1/auth/me');
        state.user = me.user;
        state.permissions = me.permissions || {};
        state.roleMatrix = me.role_matrix || {};
        state.view = 'dashboard';
        render();
        loadViewData('dashboard');
        toast(`Welcome back, ${state.user.name.split(' ')[0]}.`, 'ok');
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.remove('hidden');
      } finally {
        btn.disabled = false;
      }
    }
  });

  // Submit Screening Pipeline button
  document.addEventListener('click', async (e) => {
    if (e.target.id !== 'wizSubmitBtn') return;
    const w = state.wizard;
    if (!w?.files?.idFront?.file) return toast('Please upload the primary identity document.', 'err');
    captureWizardFields();
    if (!w.consent) return toast('Applicant consent must be recorded before screening.', 'warn');
    w.submitting = true;
    updateMainContent();
    try {
      const fd = new FormData();
      fd.append('document', w.files.idFront.file);
      if (w.files.idBack?.file) fd.append('back_doc', w.files.idBack.file);
      if (w.files.supporting?.file) fd.append('supporting_doc', w.files.supporting.file);
      if (w.files.selfie?.file) fd.append('selfie', w.files.selfie.file);
      fd.append('document_type', w.docType);
      fd.append('ocr_language', w.ocrLanguage);
      fd.append('consent_recorded', String(w.consent));
      const a = w.applicant;
      if (a.name) fd.append('applicant_name', a.name);
      if (a.dob) fd.append('applicant_dob', a.dob);
      if (a.idNumber) fd.append('applicant_id_number', a.idNumber);
      if (a.country) fd.append('applicant_country', a.country);
      if (a.address) fd.append('applicant_address', a.address);
      if (a.gender) fd.append('gender', a.gender);
      if (a.panFatherName) fd.append('pan_father_name', a.panFatherName);
      if (a.dlState) fd.append('dl_state', a.dlState);
      if (a.dlValidTill) fd.append('dl_valid_till', a.dlValidTill);

      const res = await apiJson('/api/v1/verify/document', { method: 'POST', body: fd });
      w.result = res;
      w.step = 2;
      w.submitting = false;
      toast('Screening completed successfully.', 'ok');
      updateMainContent();
      loadNotifications();
    } catch (err) {
      w.submitting = false;
      toast(err.message, 'err');
      updateMainContent();
    }
  });

  function captureWizardFields() {
    if (!state.wizard) return;
    const g = (id) => document.getElementById(id)?.value ?? '';
    const a = state.wizard.applicant;
    if (document.getElementById('wizDocType')) state.wizard.docType = g('wizDocType');
    if (document.getElementById('wizOcrLang')) state.wizard.ocrLanguage = g('wizOcrLang');
    if (document.getElementById('wizConsent')) state.wizard.consent = document.getElementById('wizConsent').checked;
    if (document.getElementById('wizName')) a.name = g('wizName').trim();
    if (document.getElementById('wizDob')) a.dob = g('wizDob');
    if (document.getElementById('wizIdNum')) a.idNumber = g('wizIdNum').trim();
    if (document.getElementById('wizCountry')) a.country = g('wizCountry').trim();
    if (document.getElementById('wizAddress')) a.address = g('wizAddress').trim();
    if (document.getElementById('wizGender')) a.gender = g('wizGender');
    if (document.getElementById('wizPanFather')) a.panFatherName = g('wizPanFather').trim();
    if (document.getElementById('wizDlState')) a.dlState = g('wizDlState').trim();
    if (document.getElementById('wizDlValid')) a.dlValidTill = g('wizDlValid');
  }

  // Change & Input events (no focus loss!)
  document.addEventListener('change', (e) => {
    const t = e.target;
    if (t.matches('[data-wiz-file]')) {
      const key = t.dataset.wizFile;
      const file = t.files?.[0];
      if (!file || !state.wizard) return;
      captureWizardFields();
      const sizeLabel = file.size > 1048576 ? (file.size / 1048576).toFixed(1) + ' MB' : Math.round(file.size / 1024) + ' KB';
      state.wizard.files[key] = {
        file, name: file.name, sizeLabel,
        previewUrl: file.type.startsWith('image/') ? URL.createObjectURL(file) : null,
      };
      updateMainContent();
    } else if (t.id === 'wizDocType') {
      captureWizardFields();
      updateMainContent();
    } else if (t.id === 'dashRangeSelect') {
      state.dashRange = t.value; loadViewData('dashboard');
    } else if (t.id === 'dashSourceSelect') {
      state.dashSource = t.value; loadViewData('dashboard');
    } else if (['cfClass', 'cfStatus', 'cfDoc', 'cfPrio', 'cfSource', 'cfDup', 'cfMine'].includes(t.id)) {
      state.caseFilters.classification = document.getElementById('cfClass').value;
      state.caseFilters.case_status = document.getElementById('cfStatus').value;
      state.caseFilters.doc_type = document.getElementById('cfDoc').value;
      state.caseFilters.priority = document.getElementById('cfPrio').value;
      state.caseFilters.data_source = document.getElementById('cfSource').value;
      state.caseFilters.duplicate_only = document.getElementById('cfDup').checked;
      state.caseFilters.assigned_to_me = document.getElementById('cfMine')?.checked || false;
      state.caseFilters.page = 1;
      loadCasesOnly();
    } else if (t.id === 'afAction' || t.id === 'afRole') {
      state.auditFilters.action = document.getElementById('afAction').value;
      state.auditFilters.actor_role = document.getElementById('afRole').value;
      state.auditFilters.page = 1;
      loadAuditOnly();
    }
  });

  document.addEventListener('input', (e) => {
    const t = e.target;
    if (t.id === 'caseSearchInput') {
      state.caseFilters.q = t.value;
      state.caseFilters.page = 1;
      clearTimeout(caseSearchTimer);
      caseSearchTimer = setTimeout(loadCasesOnly, 240);
    } else if (t.id === 'wizIdNum' && state.wizard) {
      const hint = docNumberHint(state.wizard.docType, t.value);
      const el = document.getElementById('wizIdHint');
      if (el) { el.className = `format-hint ${hint.cls}`; el.textContent = hint.text; }
    } else if (t.id === 'auditSearchInput') {
      state.auditFilters.q = t.value;
      state.auditFilters.page = 1;
      clearTimeout(auditSearchTimer);
      auditSearchTimer = setTimeout(loadAuditOnly, 240);
    }
  });

  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      document.getElementById('globalSearchInput')?.focus();
    }
    if (e.key === 'Enter' && e.target.id === 'globalSearchInput') {
      navigate('cases', { caseFilters: { q: e.target.value.trim(), page: 1 } });
    }
  });

  async function openCameraModal() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' }, audio: false });
      openModal('Capture Selfie Photo', `<video id="camVideo" autoplay playsinline style="width:100%;border-radius:10px;background:#000;"></video>`, `<button class="btn btn-outline" id="camCancel">Cancel</button><button class="btn btn-primary" id="camSnap">Capture Photo</button>`);
      const video = document.getElementById('camVideo');
      video.srcObject = stream;
      const stop = () => stream.getTracks().forEach((tr) => tr.stop());
      document.getElementById('camCancel').onclick = () => { stop(); closeModal(); };
      document.getElementById('camSnap').onclick = () => {
        const cv = document.createElement('canvas');
        cv.width = video.videoWidth; cv.height = video.videoHeight;
        cv.getContext('2d').drawImage(video, 0, 0);
        cv.toBlob((blob) => {
          stop();
          const file = new File([blob], 'selfie-camera.jpg', { type: 'image/jpeg' });
          state.wizard.files.selfie = { file, name: file.name, sizeLabel: Math.round(file.size / 1024) + ' KB', previewUrl: URL.createObjectURL(blob) };
          closeModal();
          updateMainContent();
        }, 'image/jpeg', 0.92);
      };
    } catch (_) {
      toast('Camera permission denied or unavailable on this device.', 'warn');
    }
  }

  // =========================================================================
  // BOOTSTRAP
  // =========================================================================
  async function init() {
    try {
      const [pub, hlth] = await Promise.all([
        fetch('/api/v1/system/public-info').then((r) => r.json()),
        fetch('/api/v1/health').then((r) => r.json()).catch(() => ({ status: 'degraded' })),
      ]);
      state.publicInfo = pub;
      state.healthStatus = hlth.status || 'degraded';
    } catch (_) {
      state.healthStatus = 'degraded';
    }

    if (state.token) {
      try {
        const me = await apiJson('/api/v1/auth/me');
        state.user = me.user;
        state.permissions = me.permissions || {};
        state.roleMatrix = me.role_matrix || {};
      } catch (_) {
        forceClearSession();
      }
    }
    render();
    if (state.user) {
      loadViewData('dashboard');
    }
  }

  init();
})();
