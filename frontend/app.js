/* =========================================================================
   ShieldX 2.0 — VEIL Redesign (Pass 2)
   Reuses tokens.css, components.css, and window.ShieldXUI consistently.
   Preserves all backend API contracts, auth, RBAC, and live persistence.
   ========================================================================= */
(function () {
  'use strict';

  const UI = window.ShieldXUI;
  const { esc, humanize, icon, badge, statusBadge, alert, emptyState, skeletonRows, copyChip, tooltip, statCard, riskGauge, confirmModal, chartPalette, docCategoryColor } = UI;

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

  // Demo account quick-fill hints come strictly from backend /public-info in non-production.
  // No passwords are ever embedded in client-side source code.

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

    // Dashboard
    dashRange: '30d',
    dashSource: 'all',
    dashData: null,

    // Cases
    caseFilters: {
      q: '', classification: 'All', case_status: 'All', doc_type: 'All',
      priority: 'All', data_source: 'all', duplicate_only: false, assigned_to_me: false,
      date_from: '', date_to: '',
      sort_by: 'created_at', sort_dir: 'desc', page: 1, page_size: 15,
    },
    casesData: null,
    savedViews: [],
    reviewersList: [],

    // Case Review Workspace
    activeCaseId: null,
    activeCase: null,
    caseTab: 'overview',
    selectedDocId: null,
    docZoom: 1,
    docRotate: 0,

    // Analytics
    analyticsData: null,

    // Audit & Integrity
    auditFilters: { q: '', action: 'All', actor_role: 'All', result: 'All', page: 1, page_size: 25 },
    auditData: null,
    auditVerifyReport: null,
    auditBackups: [],
    auditAnchorStatus: null,

    // ML Governance
    mlData: null,
    mlSamples: [],
    mlTab: 'models',
    selectedModelId: null,

    // Settings
    settingsTab: 'rbac',
    settingsData: null,
    retentionPreview: null,
    erasureCases: [],
    usersList: [],
    sessionsList: [],
    integrationsData: null,
    capabilitiesData: null,

    // New Screening Wizard
    wizard: null,
  };

  const fmtDate = (iso) => {
    if (!iso) return '—';
    const d = new Date(iso);
    return isNaN(d) ? esc(iso) : d.toLocaleDateString('en-IN', { year: 'numeric', month: 'short', day: 'numeric' });
  };
  const fmtDateTime = (iso) => {
    if (!iso) return '—';
    const d = new Date(iso);
    return isNaN(d) ? esc(iso) : d.toLocaleString('en-IN', { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  };
  const initials = (name) => (name || 'SX').split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase();
  const can = (perm) => !!state.permissions[perm];

  function clsBadge(cls) {
    const labels = {
      LOW_RISK: 'Low Risk',
      REVIEW_REQUIRED: 'Review Required',
      HIGH_RISK: 'High Risk',
      INSUFFICIENT_EVIDENCE: 'Insufficient Evidence',
    };
    return statusBadge(cls, labels[cls] || humanize(cls));
  }
  function prioBadge(p) {
    const map = { URGENT: 'danger', HIGH: 'warn', NORMAL: 'neutral', LOW: 'safe' };
    return badge(p || 'NORMAL', map[p] || 'neutral');
  }
  function renderCoverageBar(pct) {
    const val = pct == null ? 0 : Math.max(0, Math.min(100, Number(pct)));
    return `<div style="width:100%;max-width:220px;">
      <div class="flex justify-between text-xs text-muted"><span>Evidence Coverage</span><strong>${pct != null ? Math.round(val) + '%' : 'N/A'}</strong></div>
      <div class="coverage-bar"><div class="coverage-fill ${val < 40 ? 'low' : ''}" style="width:${val}%"></div></div>
    </div>`;
  }
  function docNumberHint(docType, value) {
    const v = (value || '').trim().toUpperCase().replace(/[\s\-]/g, '');
    if (!v) return { cls: '', text: '' };
    if (docType === 'Aadhaar Card') return /^[2-9]\d{11}$/.test(v) ? { cls: 'ok', text: 'Valid 12-digit Aadhaar format (Verhoeff verified server-side).' } : { cls: 'warn', text: 'Aadhaar numbers have 12 digits starting with 2–9.' };
    if (docType === 'PAN Card') return /^[A-Z]{5}[0-9]{4}[A-Z]$/.test(v) ? { cls: 'ok', text: 'Valid PAN format (AAAAA9999A).' } : { cls: 'warn', text: 'Expected 5 letters, 4 digits, 1 letter (e.g. ABCPE1234F).' };
    if (docType === 'Passport') return /^[A-Z][0-9]{7}$/.test(v) ? { cls: 'ok', text: 'Valid Indian Passport format.' } : { cls: 'warn', text: 'Expected 1 letter followed by 7 digits.' };
    if (docType === 'Voter ID') return /^[A-Z]{3}[0-9]{7}$/.test(v) ? { cls: 'ok', text: 'Valid EPIC format.' } : { cls: 'warn', text: 'Expected 3 letters followed by 7 digits.' };
    return { cls: '', text: '' };
  }

  function toast(msg, type = 'ok') {
    const host = document.getElementById('toastHost');
    if (!host) return;
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.innerHTML = `${icon(type === 'err' ? 'x' : type === 'warn' ? 'alert' : 'check', 15)}<span>${esc(msg)}</span>`;
    host.appendChild(el);
    setTimeout(() => { el.style.opacity = '0'; el.style.transition = '240ms'; setTimeout(() => el.remove(), 260); }, 3600);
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
      const errData = await resp.clone().json().catch(() => ({}));
      const msg = errData.detail || 'Session expired or revoked. Please sign in again.';
      forceClearSession(true, msg);
      toast(msg, 'warn');
      render();
      throw new Error(msg);
    }
    return resp;
  }
  async function apiJson(url, options = {}) {
    const resp = await apiFetch(url, options);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || `Request failed (${resp.status})`);
    return data;
  }
  function forceClearSession(broadcast = true, reason = '') {
    state.token = null;
    state.user = null;
    state.permissions = {};
    localStorage.removeItem('shieldx_access_token');
    if (broadcast) {
      try {
        localStorage.setItem('shieldx_logout_event', JSON.stringify({ ts: Date.now(), reason: reason || '' }));
      } catch (_) {}
    }
    clearBlobUrls();
    destroyCharts();
  }
  // Cross-tab logout & session expiration sync
  window.addEventListener('storage', (e) => {
    if ((e.key === 'shieldx_logout_event' || (e.key === 'shieldx_access_token' && !e.newValue)) && state.token) {
      let reason = 'You were signed out in another tab.';
      if (e.key === 'shieldx_logout_event' && e.newValue) {
        try {
          const parsed = JSON.parse(e.newValue);
          if (parsed && parsed.reason) reason = parsed.reason;
        } catch (_) {}
      }
      forceClearSession(false);
      toast(reason, 'warn');
      render();
    }
  });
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
    } catch (err) { toast(err.message, 'err'); }
  }

  function freshWizard() {
    return {
      step: 1,
      docType: 'Aadhaar Card',
      ocrLanguage: 'eng',
      consent: true,
      applicant: { name: '', dob: '', idNumber: '', country: 'India', address: '', gender: '', panFatherName: '', dlState: '', dlValidTill: '' },
      files: { idFront: null, idBack: null, supporting: null, selfie: null },
      result: null,
      submitting: false,
    };
  }

  // =========================================================================
  // MODAL (with Escape key + ARIA dialog semantics)
  // =========================================================================
  let activeModalEsc = null;
  function openModal(title, bodyHtml, footHtml = '', maxWidth = '540px') {
    const host = document.getElementById('modalHost');
    if (activeModalEsc) document.removeEventListener('keydown', activeModalEsc);
    host.innerHTML = `<div class="sx-modal-backdrop" id="activeModalBackdrop" role="dialog" aria-modal="true" aria-labelledby="sxModalTitle">
      <div class="sx-modal" style="max-width:${maxWidth}">
        <div class="sx-modal-head">
          <strong id="sxModalTitle" class="sx-h2">${esc(title)}</strong>
          <button type="button" class="sx-btn sx-btn-ghost sx-btn-icon" data-action="close-modal" aria-label="Close dialog">${icon('x', 16)}</button>
        </div>
        <div class="sx-modal-body">${bodyHtml}</div>
        ${footHtml ? `<div class="sx-modal-foot">${footHtml}</div>` : ''}
      </div>
    </div>`;
    activeModalEsc = (e) => { if (e.key === 'Escape') closeModal(); };
    document.addEventListener('keydown', activeModalEsc);
  }
  function closeModal() {
    if (activeModalEsc) { document.removeEventListener('keydown', activeModalEsc); activeModalEsc = null; }
    const host = document.getElementById('modalHost');
    if (host) host.innerHTML = '';
  }

  // =========================================================================
  // NAVIGATION & DATA LOADING
  // =========================================================================
  async function navigate(view, opts = {}) {
    if (view === 'new-screening' && !can('screen')) return toast('Your role is not authorized to create screenings.', 'err');
    if (view === 'audit' && !can('audit')) return toast('Your role is not authorized to view system audit logs.', 'err');
    if (view === 'ml' && !can('view_analytics')) return toast('Access denied.', 'err');

    state.view = view;
    state.sidebarOpen = false;
    state.userMenuOpen = false;
    state.notifOpen = false;
    if (opts.caseFilters) Object.assign(state.caseFilters, { page: 1 }, opts.caseFilters);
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
      state.notifications = await apiJson('/api/v1/notifications', { headers: { 'X-Background-Poll': '1' } });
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
        if (!state.selectedDocId && state.activeCase.documents?.length) state.selectedDocId = state.activeCase.documents[0].id;
        if (!state.reviewersList.length) state.reviewersList = await apiJson('/api/v1/users').catch(() => []);
        updateMainContent();
        loadActiveDocPreview();
      } else if (view === 'analytics') {
        state.analyticsData = await apiJson(`/api/v1/analytics/operational?range=${encodeURIComponent(state.dashRange)}&data_source=${encodeURIComponent(state.dashSource)}`);
        updateMainContent();
        renderAnalyticsCharts();
      } else if (view === 'audit') {
        await Promise.all([loadAuditOnly(), loadAuditBackups()]);
        updateMainContent();
      } else if (view === 'ml') {
        const [ov, samples] = await Promise.all([
          apiJson('/api/v1/training/overview'),
          apiJson('/api/v1/learning-samples?include_reviewed=true'),
        ]);
        state.mlData = ov;
        state.mlSamples = samples;
        if (!state.selectedModelId && ov.models?.length) state.selectedModelId = ov.models[0].id;
        updateMainContent();
      } else if (view === 'settings') {
        const tasks = [
          apiJson('/api/v1/settings').then((d) => { state.settingsData = d; }),
          apiJson('/api/v1/users').then((d) => { state.usersList = d; }).catch(() => {}),
          apiJson('/api/v1/auth/sessions').then((d) => { state.sessionsList = d; }).catch(() => {}),
          apiJson('/api/v1/integrations/status').then((d) => { state.integrationsData = d; }).catch(() => {}),
          apiJson('/api/v1/system/capabilities').then((d) => { state.capabilitiesData = d; }).catch(() => {}),
        ];
        if (can('manage_settings')) {
          tasks.push(apiJson('/api/v1/privacy/retention-preview').then((d) => { state.retentionPreview = d; }).catch(() => {}));
        }
        if (can('anonymize_data')) {
          tasks.push(apiJson('/api/v1/cases?page_size=50').then((d) => { state.erasureCases = d.items || []; }).catch(() => {}));
        }
        await Promise.all(tasks);
        updateMainContent();
      }
      loadNotifications();
    } catch (err) {
      const area = document.getElementById('contentArea');
      if (area) {
        area.innerHTML = `<div class="sx-card sx-card-pad">${alert(err.message, { variant: 'danger', title: 'Failed to load view data.' })}<div class="mt-12"><button class="sx-btn sx-btn-secondary sx-btn-sm" id="retryViewBtn">${icon('refresh', 14)} Retry</button></div></div>`;
        document.getElementById('retryViewBtn')?.addEventListener('click', () => loadViewData(view));
      }
    }
  }

  async function loadCasesOnly() {
    const f = state.caseFilters;
    const params = new URLSearchParams();
    Object.entries(f).forEach(([k, v]) => {
      if (v !== '' && v !== null && v !== undefined && v !== 'All' && v !== false) params.set(k, String(v));
    });
    state.casesData = await apiJson(`/api/v1/cases?${params.toString()}`);
    const holder = document.getElementById('casesTableHost');
    if (holder) holder.innerHTML = renderCasesTableHtml();
    else updateMainContent();
  }

  async function loadSavedViews() {
    try { state.savedViews = await apiJson('/api/v1/saved-views'); } catch (_) { state.savedViews = []; }
    const host = document.getElementById('savedViewsHost');
    if (host) host.innerHTML = renderSavedViewsChips();
  }

  async function loadAuditOnly() {
    const f = state.auditFilters;
    const params = new URLSearchParams();
    Object.entries(f).forEach(([k, v]) => { if (v !== '' && v !== null && v !== 'All') params.set(k, String(v)); });
    state.auditData = await apiJson(`/api/v1/audit/logs?${params.toString()}`);
    const holder = document.getElementById('auditTableHost');
    if (holder) holder.innerHTML = renderAuditTableHtml();
    else updateMainContent();
  }

  async function loadAuditBackups() {
    try {
      const d = await apiJson('/api/v1/audit/backups');
      state.auditBackups = d.backups || [];
      state.auditAnchorStatus = d.external_anchoring || null;
    } catch (_) { state.auditBackups = []; state.auditAnchorStatus = null; }
  }

  async function loadActiveDocPreview() {
    const container = document.getElementById('docViewerStage');
    if (!container || !state.activeCase || !state.selectedDocId) return;
    const doc = (state.activeCase.documents || []).find((d) => d.id === state.selectedDocId);
    if (!doc) return;
    container.innerHTML = `<div class="loading-box" style="color:var(--veil-sage-light)"><span class="spinner"></span> Decrypting &amp; loading document…</div>`;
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
        container.innerHTML = `<pre class="code-box" style="width:100%;max-height:460px">${esc(text.slice(0, 8000))}</pre>`;
      }
    } catch (err) {
      container.innerHTML = `<div style="color:#E7C3BF;text-align:center;padding:28px;font-size:13px">${icon('alert', 18)}<div class="mt-8">${esc(err.message)}</div></div>`;
    }
  }

  // =========================================================================
  // 1. SHELL, SIDEBAR & TOPBAR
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
        <aside class="sidebar ${state.sidebarOpen ? 'open' : ''}" aria-label="Primary navigation">
          <div class="sidebar-brand">
            <div class="brand-lockup">
              ${icon('brand', 38)}
              <div class="brand-lockup-text">
                <span class="brand-wordmark">Shield<span class="brand-x">X</span></span>
                <span class="brand-tagline">Identity Intelligence Platform</span>
              </div>
            </div>
          </div>
          <nav class="sidebar-nav">
            ${navGroups.map((g) => {
              const visible = g.items.filter((i) => i.show);
              if (!visible.length) return '';
              return `<div class="nav-group-label">${g.label}</div>` +
                visible.map((i) => {
                  const active = state.view === i.id || (i.id === 'cases' && state.view === 'case-detail');
                  return `<button class="nav-item ${active ? 'active' : ''}" data-nav="${i.id}" aria-current="${active ? 'page' : 'false'}">
                    ${icon(i.icon, 16)}<span>${i.label}</span>
                    ${i.badge ? `<span class="nav-badge">${i.badge}</span>` : ''}
                  </button>`;
                }).join('');
            }).join('')}
          </nav>
          <div class="sidebar-foot">
            <div class="flex items-center justify-between mb-8">
              <span class="flex items-center gap-6"><span class="health-dot ${state.healthStatus === 'ok' ? '' : 'degraded'}"></span> API ${state.healthStatus === 'ok' ? 'Healthy' : 'Degraded'}</span>
              ${envPill}
            </div>
            <div style="font-size:10.6px;opacity:0.8">v${esc(state.publicInfo.version)} · Decision-Support Platform</div>
          </div>
        </aside>

        <div class="main-col">
          <header class="topbar">
            <div class="topbar-left">
              <button class="hamburger" data-action="toggle-sidebar" aria-label="Toggle navigation" aria-expanded="${state.sidebarOpen}">${icon('menu', 20)}</button>
              <div class="topbar-title">${titles[state.view] || 'ShieldX'}</div>
            </div>
            <div class="global-search-wrap">
              <span class="g-icon">${icon('search', 14)}</span>
              <input id="globalSearchInput" aria-label="Global case search" placeholder="Search cases by ID, name, doc no…" value="${esc(state.caseFilters.q)}">
              <span class="kbd-hint">Ctrl+K</span>
            </div>
            <div class="topbar-right">
              <button class="sx-btn sx-btn-ghost sx-btn-icon notif-btn" data-action="toggle-notif" aria-label="Notifications" aria-expanded="${state.notifOpen}">
                ${icon('bell', 17)}
                <span class="notif-dot ${state.notifications.unread_count ? '' : 'hidden'}" id="notifCountBadge">${state.notifications.unread_count || 0}</span>
              </button>
              <button type="button" class="user-chip" data-action="toggle-user-menu" aria-expanded="${state.userMenuOpen}" aria-haspopup="menu">
                <div class="avatar">${initials(state.user.name)}</div>
                <div style="text-align:left">
                  <div class="uname">${esc(state.user.name)}</div>
                  <div class="urole">${esc(state.user.role)}</div>
                </div>
              </button>
              ${state.notifOpen ? renderNotifPanel() : ''}
              ${state.userMenuOpen ? `
                <div class="dropdown-panel user-menu" role="menu">
                  <button data-nav="settings" role="menuitem">${icon('settings', 14)} Account &amp; Settings</button>
                  <button data-action="logout" role="menuitem">${icon('logout', 14)} Sign out</button>
                </div>` : ''}
            </div>
          </header>

          ${state.publicInfo.is_demo ? `<div class="demo-strip">${icon('alert', 14)}<span>DEMONSTRATION ENVIRONMENT — Records tagged DEMO are synthetic evaluation data and must never be used for operational decisions.</span></div>` : ''}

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
    return `<div class="dropdown-panel notif-panel" style="right:42px;">
      <div class="notif-head">
        <span>Notifications (${state.notifications.unread_count})</span>
        <button class="sx-btn sx-btn-ghost sx-btn-xs" data-action="read-all-notifs">Mark all read</button>
      </div>
      <div class="notif-list">
        ${items.length ? items.map((n) => `
          <div class="notif-item ${n.is_read ? '' : 'unread'}" data-notif-id="${n.id}" data-notif-case="${esc(n.case_request_id || '')}">
            <div class="flex justify-between items-center gap-8">
              <strong style="font-size:12.4px;color:var(--veil-ink)">${esc(n.title)}</strong>
              ${statusBadge(n.severity)}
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
  // 2. LOGIN & 2-STEP PASSWORD RECOVERY
  // =========================================================================
  function renderLogin() {
    const isNonProd = state.publicInfo.environment !== 'production';
    return `<div class="login-wrap">
      <div class="login-aside">
        <div class="brand-lockup">
          ${icon('brand', 40)}
          <div class="brand-lockup-text">
            <span class="brand-wordmark" style="font-size:21px;color:#EDF3F8">Shield<span class="brand-x">X</span></span>
            <span class="brand-tagline" style="color:#AEC5D8">Identity Intelligence Platform</span>
          </div>
        </div>
        <div>
          <h1 class="login-headline">Calm, Evidence-Driven Identity Intelligence</h1>
          <p class="login-copy">Multilingual document verification, cross-document discrepancy analysis, explainable risk assessment, immutable case review, and SHA-256 hash-linked auditing — designed for institutional clarity and human oversight.</p>
          <div class="login-pillars">
            <div class="login-pillar"><b>Explainable Risk</b><span>Individual factors with severity, confidence &amp; citations</span></div>
            <div class="login-pillar"><b>Tamper-Evident</b><span>Hash-chained audit ledger with backup anchors</span></div>
            <div class="login-pillar"><b>Human Oversight</b><span>Immutable overrides &amp; explicit uncertainty states</span></div>
          </div>
        </div>
        <div class="flex items-center justify-between text-xs" style="color:var(--veil-sage)">
          <span>ShieldX v${esc(state.publicInfo.version)}</span>
          <span class="env-pill env-${esc(state.publicInfo.environment)}">${esc(state.publicInfo.environment)} mode</span>
        </div>
      </div>
      <div class="login-form-side">
        <div class="login-box">
          <div class="brand-lockup mb-16">
            ${icon('brand', 36)}
            <div class="brand-lockup-text">
              <span class="brand-wordmark" style="color:var(--veil-ink)">Shield<span class="brand-x" style="color:var(--veil-brass-dark)">X</span></span>
              <span class="brand-tagline" style="color:var(--veil-muted)">Identity Intelligence Platform</span>
            </div>
          </div>
          <h2>Authorized Sign In</h2>
          <p class="sub">Authenticate with your agency account to access the workspace.</p>
          <div id="loginError" class="hidden mb-12"></div>
          <form id="loginForm">
            <div class="sx-field">
              <label class="sx-label" for="loginUser">Username</label>
              <input class="sx-input" id="loginUser" autocomplete="username" placeholder="Enter username" required>
            </div>
            <div class="sx-field">
              <label class="sx-label" for="loginPass">Password</label>
              <input class="sx-input" id="loginPass" type="password" autocomplete="current-password" placeholder="Enter password" required>
            </div>
            <button type="submit" class="sx-btn sx-btn-primary sx-btn-block" id="loginSubmitBtn">${icon('lock', 14)} Sign in securely</button>
          </form>
          <div class="text-right mt-8">
            <button type="button" class="sx-btn sx-btn-ghost sx-btn-xs" data-action="open-pw-reset">${icon('key', 12)} Forgot password?</button>
          </div>
          ${isNonProd && (state.publicInfo.demo_accounts_hint || []).length ? `<div style="border-top:1px solid var(--veil-border);margin-top:18px;padding-top:14px;">
            <div class="text-xs text-muted"><strong>${esc(state.publicInfo.environment.toUpperCase())} accounts</strong> (never shown in production; enter password manually):</div>
            <div class="demo-creds">
              ${(state.publicInfo.demo_accounts_hint || []).map((a) => `<button type="button" class="demo-cred-btn" data-quick-user="${esc(a.username)}"><strong>${esc(a.role)}</strong><span>${esc(a.username)}</span></button>`).join('')}
            </div>
          </div>` : ''}
        </div>
      </div>
    </div>`;
  }

  // =========================================================================
  // 3. DASHBOARD
  // =========================================================================
  function renderDashboard() {
    const d = state.dashData;
    if (!d) return `<div class="sx-card sx-card-pad">${skeletonRows(6)}</div>`;

    const kpis = [
      { label: 'Total Cases', meta: 'Selected window', value: d.total, foot: `${d.production_cases} live · ${d.demo_cases} demo`, accent: 'var(--veil-forest)', color: 'var(--veil-ink)', filter: { classification: 'All', case_status: 'All' } },
      { label: 'Verified Identities', meta: 'Human disposition', value: d.verified_identities, foot: d.total ? `${Math.round((d.verified_identities / d.total) * 100)}% approved` : 'No cases', accent: 'var(--sx-safe)', color: 'var(--sx-safe)', filter: { case_status: 'VERIFIED', classification: 'All' } },
      { label: 'Pending Review', meta: 'Overlaps AI buckets', value: d.pending_review, foot: `${d.escalated} escalated · ${d.further_verification_required} follow-up`, accent: 'var(--veil-sage-strong)', color: 'var(--veil-forest)', filter: { case_status: 'PENDING_REVIEW', classification: 'All' } },
      { label: 'Review Required', meta: 'AI assessment bucket', value: d.review_required, foot: d.total ? `${Math.round((d.review_required / d.total) * 100)}% of total` : 'No cases', accent: 'var(--veil-brass)', color: 'var(--sx-warn)', filter: { classification: 'REVIEW_REQUIRED', case_status: 'All' } },
      { label: 'High Risk', meta: 'AI assessment bucket', value: d.high_risk, foot: `${d.duplicate_flagged} duplicate flag(s)`, accent: 'var(--sx-danger)', color: 'var(--sx-danger)', filter: { classification: 'HIGH_RISK', case_status: 'All' } },
      { label: 'Insufficient Evidence', meta: 'AI — NOT fraud', value: d.insufficient_evidence, foot: 'Missing / unavailable checks', accent: 'var(--sx-neutral-status)', color: 'var(--sx-neutral-status)', filter: { classification: 'INSUFFICIENT_EVIDENCE', case_status: 'All' } },
    ];

    const pending = d.pending_officer_actions || [];
    const srcEntries = Object.entries(d.authorized_source_outcomes || {});

    return `
      <div class="page-head">
        <div>
          <h1 class="sx-h1">Welcome back, ${esc(state.user.name.split(' ')[0])}</h1>
          <p class="sx-subtitle">Real-time operational overview computed from database records. Select any metric card to inspect matching cases.</p>
        </div>
        <div class="sx-cluster">
          <select class="sx-select" id="dashRangeSelect" style="width:auto;" aria-label="Date range">
            ${[['7d', 'Last 7 days'], ['14d', 'Last 14 days'], ['30d', 'Last 30 days'], ['90d', 'Last 90 days'], ['all', 'All time']].map(([v, l]) => `<option value="${v}" ${state.dashRange === v ? 'selected' : ''}>${l}</option>`).join('')}
          </select>
          <select class="sx-select" id="dashSourceSelect" style="width:auto;" aria-label="Record source filter">
            <option value="all" ${state.dashSource === 'all' ? 'selected' : ''}>All Records</option>
            <option value="production" ${state.dashSource === 'production' ? 'selected' : ''}>Live / Production Only</option>
            <option value="demo" ${state.dashSource === 'demo' ? 'selected' : ''}>Demo Only</option>
          </select>
          ${can('screen') ? `<button class="sx-btn sx-btn-primary" data-nav="new-screening">${icon('plus', 14)} New Screening</button>` : ''}
        </div>
      </div>

      <div class="kpi-grid-6">
        ${kpis.map((k) => statCard({ ...k, attrs: `role="button" tabindex="0" data-jump-filter='${JSON.stringify(k.filter)}'` })).join('')}
      </div>

      <div class="mb-16">${alert('Low Risk / Review Required / High Risk / Insufficient Evidence are mutually exclusive AI assessments. Verified / Pending Review / Escalated / Rejected reflect human officer decisions and intentionally overlap.', { variant: 'info', iconName: 'shield', title: 'Metric clarity:' })}</div>

      <div class="sx-grid-asym mb-16">
        <div class="sx-card sx-card-pad">
          <div class="sx-h2">Screening Trends</div>
          <div class="sx-subtitle mb-12">Daily submissions grouped by AI risk assessment</div>
          ${d.total ? `<div class="chart-box"><canvas id="chartDashTrend"></canvas></div>` : emptyState('No screenings recorded in this date range.', { iconName: 'analytics' })}
        </div>
        <div class="sx-card sx-card-pad">
          <div class="sx-h2">Risk Assessment Distribution</div>
          <div class="sx-subtitle mb-12">Includes explicit Insufficient Evidence category</div>
          ${d.total ? `<div class="chart-box"><canvas id="chartDashRisk"></canvas></div>` : emptyState('No assessment data available yet.', { iconName: 'shield' })}
        </div>
      </div>

      <div class="sx-grid-3 mb-16">
        <div class="sx-card sx-card-pad">
          <div class="sx-h2">Document-Type Distribution</div>
          <div class="sx-subtitle mb-12">Submissions by ID category</div>
          ${d.document_type_distribution.length ? `<div class="chart-box-sm"><canvas id="chartDashDocType"></canvas></div>` : emptyState('No document submissions yet.')}
        </div>
        <div class="sx-card sx-card-pad">
          <div class="sx-h2">Human Verification Outcomes</div>
          <div class="sx-subtitle mb-12">Recorded officer dispositions</div>
          ${d.total ? `<div class="chart-box-sm"><canvas id="chartDashOutcomes"></canvas></div>` : emptyState('No case dispositions yet.')}
        </div>
        <div class="sx-card sx-card-pad">
          <div class="sx-h2">Authorized-Source Outcomes</div>
          <div class="sx-subtitle mb-12">Actual responses only (never simulated)</div>
          ${srcEntries.length ? srcEntries.map(([st, cnt]) => `
            <div class="flex justify-between items-center" style="padding:8px 0;border-bottom:1px solid var(--veil-border-soft);">
              ${statusBadge(st)}<strong>${cnt}</strong>
            </div>`).join('') : emptyState('No external source checks logged yet.', { iconName: 'database' })}
          <div class="text-xs text-faint mt-8">Configure DigiLocker credentials in deployment env for live authenticated checks.</div>
        </div>
      </div>

      <div class="sx-grid-asym">
        <div class="sx-card sx-card-pad">
          <div class="sx-between mb-12">
            <div><div class="sx-h2">Pending Officer Actions</div><div class="sx-subtitle" style="margin:0">Cases awaiting review, follow-up, or escalation</div></div>
            <button class="sx-btn sx-btn-secondary sx-btn-sm" data-jump-filter='{"case_status":"PENDING_REVIEW"}'>Open queue</button>
          </div>
          ${pending.length ? `<div class="sx-table-wrap"><table class="sx-table sx-table-compact">
            <thead><tr><th>Case</th><th>Applicant</th><th>Document</th><th>AI Assessment</th><th>Priority</th><th>Submitted</th></tr></thead>
            <tbody>${pending.map((c) => `
              <tr class="sx-row-link" data-open-case="${esc(c.request_id)}">
                <td style="white-space:nowrap"><span class="sx-mono text-xs">${esc(c.request_id.slice(0, 8))}</span>${c.is_demo ? `<div style="margin-top:3px">${badge('Demo', 'brass')}</div>` : ''}</td>
                <td><strong>${esc(c.applicant_name)}</strong></td>
                <td style="white-space:nowrap">${esc(c.document_type)}</td>
                <td>${clsBadge(c.classification)}</td>
                <td>${prioBadge(c.priority)}</td>
                <td class="text-xs text-muted" style="white-space:nowrap">${fmtDate(c.created_at)}</td>
              </tr>`).join('')}</tbody>
          </table></div>` : emptyState('No pending officer actions in this window.', { iconName: 'check' })}
        </div>
        <div class="sx-card sx-card-pad">
          <div class="sx-h2">Reviewer Activity</div>
          <div class="sx-subtitle mb-12">Immutable human decisions recorded</div>
          ${d.reviewer_activity.length ? `<div class="sx-table-wrap"><table class="sx-table sx-table-compact">
            <thead><tr><th>Officer</th><th>Total</th><th>Verified</th><th title="Escalated">Esc.</th><th title="Rejected">Rej.</th><th title="AI Overrides">Ovr.</th></tr></thead>
            <tbody>${d.reviewer_activity.map((r) => `
              <tr>
                <td><strong>${esc(r.reviewer)}</strong></td>
                <td>${r.total}</td>
                <td style="color:var(--sx-safe);font-weight:600">${r.verified}</td>
                <td style="color:var(--sx-warn);font-weight:600">${r.escalated}</td>
                <td style="color:var(--sx-danger);font-weight:600">${r.rejected}</td>
                <td>${r.overrides}</td>
              </tr>`).join('')}</tbody>
          </table></div>` : emptyState('No human review decisions recorded yet.', { iconName: 'user' })}
        </div>
      </div>`;
  }

  function renderDashboardCharts() {
    if (typeof Chart === 'undefined' || !state.dashData) return;
    const d = state.dashData;
    const p = chartPalette();
    const commonScales = { grid: { color: p.border }, ticks: { color: p.muted } };

    const trendEl = document.getElementById('chartDashTrend');
    if (trendEl && d.total) {
      state.charts.trend = new Chart(trendEl, {
        type: 'bar',
        data: {
          labels: d.screening_trends.map((x) => x.label),
          datasets: [
            { label: 'Low Risk', data: d.screening_trends.map((x) => x.low_risk), backgroundColor: p.safe, stack: 'a', borderRadius: 2 },
            { label: 'Review Required', data: d.screening_trends.map((x) => x.review_required), backgroundColor: p.brass, stack: 'a' },
            { label: 'High Risk', data: d.screening_trends.map((x) => x.high_risk), backgroundColor: p.danger, stack: 'a' },
            { label: 'Insufficient Evidence', data: d.screening_trends.map((x) => x.insufficient), backgroundColor: p.insufficient, stack: 'a' },
          ],
        },
        options: {
          responsive: true, maintainAspectRatio: false,
          plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, color: p.muted, font: { size: 11 } } } },
          scales: { y: { beginAtZero: true, stacked: true, ticks: { precision: 0, color: p.muted }, grid: { color: p.border } }, x: { stacked: true, grid: { display: false }, ticks: { color: p.muted } } },
        },
      });
    }
    const riskEl = document.getElementById('chartDashRisk');
    if (riskEl && d.total) {
      state.charts.risk = new Chart(riskEl, {
        type: 'doughnut',
        data: {
          labels: ['Low Risk', 'Review Required', 'High Risk', 'Insufficient Evidence'],
          datasets: [{ data: [d.low_risk, d.review_required, d.high_risk, d.insufficient_evidence], backgroundColor: [p.safe, p.brass, p.danger, p.insufficient], borderWidth: 2, borderColor: p.surface }],
        },
        options: { responsive: true, maintainAspectRatio: false, cutout: '66%', plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, color: p.muted, font: { size: 11 } } } } },
      });
    }
    const dtEl = document.getElementById('chartDashDocType');
    if (dtEl && d.document_type_distribution.length) {
      const dtLabels = d.document_type_distribution.map((x) => x.type);
      const dtColors = dtLabels.map((lbl, idx) => docCategoryColor(lbl, p, idx));
      state.charts.docType = new Chart(dtEl, {
        type: 'bar',
        data: {
          labels: dtLabels,
          datasets: [{
            label: 'Cases',
            data: d.document_type_distribution.map((x) => x.count),
            backgroundColor: dtColors,
            borderColor: p.surface,
            borderWidth: 1,
            borderRadius: 5,
          }],
        },
        options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false }, tooltip: { callbacks: { label: (ctx) => ` ${ctx.parsed.x} case${ctx.parsed.x === 1 ? '' : 's'}` } } }, scales: { x: { beginAtZero: true, ticks: { precision: 0, color: p.muted }, grid: { color: p.border } }, y: { grid: { display: false }, ticks: { color: p.muted } } } },
      });
    }
    const outEl = document.getElementById('chartDashOutcomes');
    if (outEl && d.total) {
      const o = d.verification_outcomes;
      state.charts.outcomes = new Chart(outEl, {
        type: 'bar',
        data: {
          labels: ['Verified', 'Pending', 'Follow-up', 'Escalated', 'Rejected', 'Undetermined'],
          datasets: [{ label: 'Cases', data: [o.VERIFIED, o.PENDING_REVIEW, o.FURTHER_VERIFICATION_REQUIRED, o.ESCALATED, o.REJECTED, o.UNABLE_TO_DETERMINE], backgroundColor: [p.safe, p.forest, p.info, p.brass, p.danger, p.insufficient], borderRadius: 5 }],
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ...commonScales, ticks: { precision: 0, color: p.muted } }, x: { grid: { display: false }, ticks: { font: { size: 10 }, color: p.muted } } } },
      });
    }
  }

  // =========================================================================
  // 4. NEW SCREENING WIZARD & DOCUMENT INTELLIGENCE
  // =========================================================================
  function renderNewScreening() {
    if (!state.wizard) state.wizard = freshWizard();
    const w = state.wizard;
    const steps = ['Applicant & Documents', 'Screening & Document Intelligence'];
    const stepper = `<div class="stepper">${steps.map((l, i) => {
      const n = i + 1;
      const cls = n < w.step ? 'done' : n === w.step ? 'active' : '';
      return `<div class="step ${cls}"><div class="num">${n < w.step ? icon('check', 13) : n}</div><span>${l}</span></div>${i < steps.length - 1 ? `<div class="line ${n < w.step ? 'done' : ''}"></div>` : ''}`;
    }).join('')}</div>`;

    if (w.step === 2 && w.result) return stepper + renderWizardResults(w);

    const a = w.applicant;
    const upBox = (key, title, sub, ic) => {
      const f = w.files[key];
      return `<div class="upload-box ${f ? 'filled' : ''}" data-upload-key="${key}">
        <input type="file" accept="${key === 'selfie' ? 'image/*' : 'image/*,.pdf,application/pdf'}" data-wiz-file="${key}" class="hidden">
        ${f?.previewUrl ? `<img class="upload-thumb" src="${f.previewUrl}" alt="preview">` : `<div style="color:${f ? 'var(--sx-safe)' : 'var(--veil-sage-strong)'}">${icon(f ? 'check' : ic, 24)}</div>`}
        <strong style="font-size:13px;color:var(--veil-ink)">${f ? esc(f.name) : title}</strong>
        <span class="text-xs text-muted">${f ? esc(f.sizeLabel) : sub}</span>
        ${key === 'selfie' ? `<button type="button" class="sx-btn sx-btn-secondary sx-btn-xs mt-4" data-action="open-camera">Use Camera</button>` : ''}
      </div>`;
    };

    return `
      <div class="page-head">
        <div><h1 class="sx-h1">New Identity Screening</h1><p class="sx-subtitle">Run preprocessing, multilingual OCR, quality checks, duplicate detection, and evidence-based risk assessment.</p></div>
      </div>
      ${stepper}
      <div class="sx-card sx-card-pad mb-16">
        <div class="sx-h2">Applicant &amp; Document Details</div>
        <div class="sx-subtitle mb-16">Provide accurate details to enable cross-verification against extracted document fields.</div>
        <div class="sx-grid-3">
          <div class="sx-field"><label class="sx-label">Document Type</label><select class="sx-select" id="wizDocType">${DOC_TYPES.map((d) => `<option ${w.docType === d ? 'selected' : ''}>${d}</option>`).join('')}</select></div>
          <div class="sx-field"><label class="sx-label">OCR Language / Indian Script</label><select class="sx-select" id="wizOcrLang">${OCR_LANGUAGES.map(([v, l]) => `<option value="${v}" ${w.ocrLanguage === v ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
          <div class="sx-field"><label class="sx-label">Country / Region</label><input class="sx-input" id="wizCountry" value="${esc(a.country)}" placeholder="India"></div>
        </div>
        <div class="sx-grid-2">
          <div class="sx-field"><label class="sx-label">Applicant Full Name</label><input class="sx-input" id="wizName" value="${esc(a.name)}" placeholder="e.g. Aarav Sharma"></div>
          <div class="sx-field"><label class="sx-label">Date of Birth</label><input class="sx-input" id="wizDob" type="date" value="${esc(a.dob)}" max="${new Date().toISOString().split('T')[0]}"></div>
        </div>
        <div class="sx-grid-2">
          <div class="sx-field"><label class="sx-label">Document Number</label><input class="sx-input" id="wizIdNum" value="${esc(a.idNumber)}" placeholder="e.g. 12-digit Aadhaar / ABCPE1234F / A1234567"><div id="wizIdHint" class="format-hint"></div></div>
          <div class="sx-field"><label class="sx-label">Gender (optional)</label><select class="sx-select" id="wizGender"><option value="">Not specified</option><option ${a.gender === 'Male' ? 'selected' : ''}>Male</option><option ${a.gender === 'Female' ? 'selected' : ''}>Female</option><option ${a.gender === 'Transgender' ? 'selected' : ''}>Transgender</option></select></div>
        </div>
        <div class="sx-field"><label class="sx-label">Address (optional)</label><input class="sx-input" id="wizAddress" value="${esc(a.address)}" placeholder="Street, City, State, PIN"></div>
        ${w.docType === 'PAN Card' ? `<div class="sx-field"><label class="sx-label">Father's Name (optional)</label><input class="sx-input" id="wizPanFather" value="${esc(a.panFatherName)}"></div>` : ''}
        ${w.docType === 'Driver’s License' ? `<div class="sx-grid-2"><div class="sx-field"><label class="sx-label">Issuing State</label><input class="sx-input" id="wizDlState" value="${esc(a.dlState)}"></div><div class="sx-field"><label class="sx-label">Valid Till</label><input class="sx-input" type="date" id="wizDlValid" value="${esc(a.dlValidTill)}"></div></div>` : ''}
      </div>

      <div class="sx-card sx-card-pad mb-16">
        <div class="sx-h2">Document &amp; Biometric Uploads</div>
        <div class="sx-subtitle mb-16">JPG, PNG, WebP, or PDF (max 10 MB each). Files are magic-byte verified and encrypted at rest when configured.</div>
        <div class="sx-grid-2">
          ${upBox('idFront', 'Primary Document — Front *', 'JPG, PNG, WebP or PDF', 'fileText')}
          ${upBox('idBack', 'Primary Document — Back (optional)', 'Address / reverse page', 'fileText')}
          ${upBox('supporting', 'Supporting Document (optional)', 'For cross-document comparison', 'layers')}
          ${upBox('selfie', 'Selfie Photo (optional)', 'Clear front-facing portrait', 'user')}
        </div>
        <label class="flex items-center gap-8 mt-16 text-sm" style="cursor:pointer;">
          <input type="checkbox" id="wizConsent" ${w.consent ? 'checked' : ''}>
          <span>Applicant consent has been recorded for automated document screening and authorized human review.</span>
        </label>
      </div>

      <div class="sx-between">
        <button class="sx-btn sx-btn-secondary" data-nav="dashboard">Cancel</button>
        <button class="sx-btn sx-btn-primary" id="wizSubmitBtn" ${w.submitting ? 'disabled' : ''}>
          ${w.submitting ? '<span class="spinner"></span> Running Screening Pipeline…' : `${icon('scan', 14)} Run Screening Pipeline`}
        </button>
      </div>`;
  }

  function renderValidationsList(vals) {
    const entries = Object.entries(vals || {});
    if (!entries.length) return '';
    return `<div class="sx-cluster mt-8">${entries.map(([k, v]) => {
      const ok = v && (v.valid === true || v.check_digits?.all_valid === true);
      const label = k.replace(/_/g, ' ');
      return badge(`${label}: ${ok ? 'PASS' : 'CHECK'}`, ok ? 'safe' : 'warn');
    }).join('')}</div>`;
  }

  function renderWizardResults(w) {
    const r = w.result;
    const doc = r.document || {};
    return `
      <div class="sx-card sx-card-pad mb-16">
        <div class="sx-between">
          <div>
            <div class="sx-cluster">
              <h1 class="sx-h1">Screening Complete</h1>
              <span class="sx-mono text-xs">${esc(r.request_id.slice(0, 12))}</span>
              ${copyChip('Copy ID', r.request_id)}
              ${clsBadge(r.classification)}
              ${statusBadge(r.case_status)}
            </div>
            <p class="sx-subtitle">Processed in ${r.processing_ms}ms · OCR engine: <strong>${esc(doc.ocr_engine || 'unavailable')}</strong> · Scripts: <strong>${esc((doc.scripts_detected || []).join(', ') || 'None detected')}</strong></p>
          </div>
          <div class="sx-cluster">
            <button class="sx-btn sx-btn-secondary" data-action="reset-wizard">${icon('plus', 14)} New Screening</button>
            <button class="sx-btn sx-btn-primary" data-open-case="${esc(r.request_id)}">${icon('cases', 14)} Open Case Review Workspace</button>
          </div>
        </div>
      </div>

      ${r.classification === 'INSUFFICIENT_EVIDENCE' ? `<div class="mb-16">${alert('Too many verification signals were missing or unavailable to reach a reliable assessment. This is NOT evidence of fraud — collect clearer scans or perform manual review.', { variant: 'info', title: 'Insufficient Evidence:' })}</div>` : ''}
      ${r.is_duplicate_flagged ? `<div class="mb-16">${alert(`Matched ${r.duplicate_matches.length} prior case(s) via SHA-256 or perceptual hash. Open Case Review Workspace to inspect linked records.`, { variant: 'danger', title: 'Duplicate Document Flagged:' })}</div>` : ''}

      <div class="sx-grid-asym">
        <div class="sx-card sx-card-pad">
          <div class="sx-between mb-12">
            <div><div class="sx-h2">Evidence-Based Risk Factors</div><div class="sx-subtitle" style="margin:0">Severity, confidence, and evidence links</div></div>
            ${riskGauge(r.risk_score, r.classification, 148)}
          </div>
          ${(r.risk_assessment?.factors || []).map(renderFactorCard).join('')}
        </div>
        <div class="sx-stack">
          <div class="sx-card sx-card-pad">
            <div class="sx-h2">Document Intelligence &amp; OCR</div>
            <div class="sx-subtitle mb-12">Field-level confidence from ${esc(doc.ocr_engine || 'unavailable')}</div>
            ${renderExtractedFieldsList(doc.extracted_fields, doc.field_confidences)}
            ${renderValidationsList(doc.validations)}
            ${doc.raw_text ? `<details class="sx-details mt-12"><summary>View raw OCR text</summary><pre class="code-box">${esc(doc.raw_text)}</pre></details>` : ''}
          </div>
          <div class="sx-card sx-card-pad">
            <div class="sx-h2">Authorized Source Status</div>
            <div class="sx-between mt-8" style="padding:10px 12px;background:var(--veil-bg-ivory);border-radius:var(--sx-r-sm);border:1px solid var(--veil-border);">
              <div><strong>${esc(r.authorized_source?.provider || 'DigiLocker')}</strong><div class="text-xs text-muted">${esc(r.authorized_source?.message || '')}</div></div>
              ${statusBadge(r.authorized_source?.status || 'NOT_CONFIGURED')}
            </div>
            <div class="sx-h2 mt-16">Recommended Next Steps</div>
            <ul style="margin:6px 0 0;padding-left:18px;" class="text-sm text-muted">
              ${(r.risk_assessment?.recommended_next_steps || []).map((s) => `<li>${esc(s)}</li>`).join('')}
            </ul>
          </div>
        </div>
      </div>`;
  }

  function renderFactorCard(f) {
    return `<div class="factor-card st-${esc(f.status)}">
      <div class="sx-between">
        <strong style="font-size:13px;color:var(--veil-ink)">${esc(f.label)}</strong>
        <div class="sx-cluster">
          ${statusBadge(f.status)}
          ${f.contribution > 0 ? badge(`+${f.contribution} pts`, 'neutral') : ''}
        </div>
      </div>
      <div class="text-xs text-muted mt-4">${esc(f.explanation)}</div>
      <div class="sx-cluster text-xs text-faint mt-4">
        <span>Severity: <strong>${esc(f.severity)}</strong></span>
        <span>Confidence: <strong>${f.confidence != null ? Math.round(f.confidence * 100) + '%' : 'N/A'}</strong></span>
        ${f.evidence_refs?.length ? `<span>Ref: <code class="sx-mono">${esc(f.evidence_refs[0])}</code></span>` : ''}
      </div>
    </div>`;
  }

  function renderExtractedFieldsList(fields, confMap) {
    const entries = Object.entries(fields || {}).filter(([k, v]) => v != null && k !== 'detected_document_type');
    if (!entries.length) return emptyState('No structured fields extracted (OCR unavailable or unreadable scan). Missing extraction is not treated as fraud.', { iconName: 'fileText' });
    return `<div class="kv-list">` + entries.map(([k, v]) => {
      const m = (confMap || {})[k] || {};
      const isManual = m.level === 'MANUAL' || m.source === 'reviewer_correction';
      const labelTxt = isManual ? 'Manual' : (m.confidence_pct != null ? `${m.confidence_pct}%` : 'N/A');
      const vnt = isManual ? 'info' : m.level === 'HIGH' ? 'safe' : m.level === 'MEDIUM' ? 'warn' : m.level === 'LOW' ? 'danger' : 'neutral';
      const tipTxt = isManual
        ? `Manually corrected by ${m.corrected_by || 'reviewer'}`
        : `OCR confidence level: ${m.level || 'UNAVAILABLE'}${m.status ? ' · ' + m.status : ''}`;
      return `<div class="kv-item"><span class="k">${esc(humanize(k))}</span><span class="v sx-cluster">${esc(v)} ${tooltip(tipTxt, badge(labelTxt, vnt))}</span></div>`;
    }).join('') + `</div>`;
  }

  // =========================================================================
  // 5. CASE MANAGEMENT
  // =========================================================================
  function renderSavedViewsChips() {
    if (!state.savedViews.length) return '';
    return `<div class="sx-cluster mt-8"><span class="text-xs text-faint">Saved views:</span>` +
      state.savedViews.map((sv) => `<span class="saved-view-chip" data-apply-view="${sv.id}">${esc(sv.name)}<button type="button" data-del-view="${sv.id}" title="Delete view">&times;</button></span>`).join('') + `</div>`;
  }

  function renderCases() {
    const f = state.caseFilters;
    const docOpts = [...new Set([...DOC_TYPES, ...(state.casesData?.available_doc_types || [])])];
    return `
      <div class="page-head">
        <div><h1 class="sx-h1">Case Management</h1><p class="sx-subtitle">Search, filter by date or assessment, prioritize, export, and open cases in the Review Workspace.</p></div>
        <div class="sx-cluster">
          ${can('export_reports') ? `<button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="export-csv">${icon('download', 13)} CSV</button><button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="export-json">${icon('download', 13)} JSON</button>` : ''}
          ${can('screen') ? `<button class="sx-btn sx-btn-primary sx-btn-sm" data-nav="new-screening">${icon('plus', 13)} New Screening</button>` : ''}
        </div>
      </div>

      <div class="sx-card sx-card-pad mb-16">
        <div class="filter-bar">
          <div class="search-input-wrap"><span class="s-icon">${icon('search', 14)}</span><input class="sx-input" id="caseSearchInput" placeholder="Search by applicant name, case ID, masked ID, filename…" value="${esc(f.q)}"></div>
          <select class="sx-select" id="cfClass">${['All', 'LOW_RISK', 'REVIEW_REQUIRED', 'HIGH_RISK', 'INSUFFICIENT_EVIDENCE'].map((v) => `<option value="${v}" ${f.classification === v ? 'selected' : ''}>${v === 'All' ? 'All AI Assessments' : humanize(v)}</option>`).join('')}</select>
          <select class="sx-select" id="cfStatus">${['All', 'PENDING_REVIEW', 'VERIFIED', 'FURTHER_VERIFICATION_REQUIRED', 'ESCALATED', 'REJECTED', 'UNABLE_TO_DETERMINE'].map((v) => `<option value="${v}" ${f.case_status === v ? 'selected' : ''}>${v === 'All' ? 'All Dispositions' : humanize(v)}</option>`).join('')}</select>
          <select class="sx-select" id="cfDoc"><option value="All">All Document Types</option>${docOpts.map((v) => `<option value="${esc(v)}" ${f.doc_type === v ? 'selected' : ''}>${esc(v)}</option>`).join('')}</select>
          <select class="sx-select" id="cfPrio">${['All', 'URGENT', 'HIGH', 'NORMAL', 'LOW'].map((v) => `<option value="${v}" ${f.priority === v ? 'selected' : ''}>${v === 'All' ? 'All Priorities' : v}</option>`).join('')}</select>
          <select class="sx-select" id="cfSource"><option value="all" ${f.data_source === 'all' ? 'selected' : ''}>All Sources</option><option value="production" ${f.data_source === 'production' ? 'selected' : ''}>Live Only</option><option value="demo" ${f.data_source === 'demo' ? 'selected' : ''}>Demo Only</option></select>
          <input class="sx-input" type="date" id="cfFrom" title="Submitted from" value="${esc(f.date_from)}" aria-label="Date from">
          <input class="sx-input" type="date" id="cfTo" title="Submitted to" value="${esc(f.date_to)}" aria-label="Date to">
          <label class="flex items-center gap-6 text-xs text-muted" style="cursor:pointer;"><input type="checkbox" id="cfDup" ${f.duplicate_only ? 'checked' : ''}> Duplicates</label>
          <label class="flex items-center gap-6 text-xs text-muted" style="cursor:pointer;"><input type="checkbox" id="cfMine" ${f.assigned_to_me ? 'checked' : ''}> Assigned to me</label>
          <button class="sx-btn sx-btn-secondary sx-btn-xs" data-action="save-view">Save View</button>
          <button class="sx-btn sx-btn-ghost sx-btn-xs" data-action="clear-case-filters">Clear</button>
        </div>
        <div id="savedViewsHost">${renderSavedViewsChips()}</div>
      </div>

      <div class="sx-card sx-card-pad" id="casesTableHost">
        ${state.casesData ? renderCasesTableHtml() : skeletonRows(6)}
      </div>`;
  }

  function renderCasesTableHtml() {
    const d = state.casesData;
    if (!d || !d.items.length) return emptyState('No cases match your current filters. Adjust filters or submit a new screening.', { iconName: 'cases' });
    const f = state.caseFilters;
    const arrow = (col) => (f.sort_by === col ? (f.sort_dir === 'asc' ? ' ▲' : ' ▼') : '');
    return `<div class="sx-table-wrap"><table class="sx-table">
      <thead><tr>
        <th>Case ID</th>
        <th style="cursor:pointer" data-sort="applicant_name">Applicant${arrow('applicant_name')}</th>
        <th style="cursor:pointer" data-sort="document_type">Document${arrow('document_type')}</th>
        <th style="cursor:pointer" data-sort="risk_score">Score${arrow('risk_score')}</th>
        <th>AI Assessment</th>
        <th style="cursor:pointer" data-sort="case_status">Disposition${arrow('case_status')}</th>
        <th style="cursor:pointer" data-sort="priority">Priority${arrow('priority')}</th>
        <th>Reviewer</th>
        <th style="cursor:pointer" data-sort="created_at">Submitted${arrow('created_at')}</th>
      </tr></thead>
      <tbody>${d.items.map((c) => `
        <tr class="sx-row-link" data-open-case="${esc(c.request_id)}">
          <td class="sx-mono text-xs">${esc(c.request_id.slice(0, 8))} ${c.is_demo ? badge('Demo', 'brass') : ''} ${c.is_duplicate_flagged ? badge('Dup', 'danger') : ''}</td>
          <td><strong>${esc(c.applicant_name)}</strong><div class="text-xs text-faint sx-mono">${esc(c.applicant_id_number_masked || '—')}</div></td>
          <td>${esc(c.document_type)}<div class="text-xs text-faint">${esc(c.quality_grade || '—')}</div></td>
          <td class="sx-mono"><strong>${c.risk_score}</strong><span class="text-xs text-faint">/100</span></td>
          <td>${clsBadge(c.classification)}</td>
          <td>${statusBadge(c.case_status)}</td>
          <td>${prioBadge(c.priority)}</td>
          <td class="text-xs">${esc(c.assigned_reviewer_name || 'Unassigned')}</td>
          <td class="text-xs text-muted">${fmtDate(c.created_at)}</td>
        </tr>`).join('')}</tbody>
    </table></div>
    <div class="pagination">
      <span>Showing ${d.items.length} of ${d.total} case(s) · Page ${d.page} of ${d.total_pages}</span>
      <div class="sx-cluster">
        <button class="sx-btn sx-btn-secondary sx-btn-xs" data-case-page="${d.page - 1}" ${d.page <= 1 ? 'disabled' : ''}>Previous</button>
        <button class="sx-btn sx-btn-secondary sx-btn-xs" data-case-page="${d.page + 1}" ${d.page >= d.total_pages ? 'disabled' : ''}>Next</button>
      </div>
    </div>`;
  }

  // =========================================================================
  // 6. DEDICATED CASE REVIEW WORKSPACE
  // =========================================================================
  function renderCaseDetail() {
    const c = state.activeCase;
    if (!c) return `<div class="sx-card sx-card-pad">${skeletonRows(8)}</div>`;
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
          <button class="sx-btn sx-btn-ghost sx-btn-xs mb-8" data-nav="cases" style="padding-left:0">${icon('back', 13)} Back to Cases</button>
          <div class="sx-cluster">
            <h1 class="sx-h1">${esc(c.applicant_name)}</h1>
            ${copyChip(c.request_id.slice(0, 10), c.request_id)}
            ${clsBadge(c.classification)}
            ${statusBadge(c.case_status)}
            ${prioBadge(c.priority)}
            ${c.is_demo ? badge('Demo Record', 'brass') : ''}
            ${c.pii_masked ? badge('PII Masked', 'info') : ''}
          </div>
          <p class="sx-subtitle">${esc(c.document_type)} · Submitted ${fmtDateTime(c.created_at)} · Evidence coverage: <strong>${c.evidence_coverage_pct != null ? c.evidence_coverage_pct + '%' : 'N/A'}</strong></p>
        </div>
        <div class="sx-cluster">
          ${can('export_reports') ? `<button class="sx-btn sx-btn-primary sx-btn-sm" data-action="download-pdf">${icon('download', 13)} PDF Report</button><button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="preview-html-report">Print Preview</button>` : ''}
        </div>
      </div>

      ${c.classification === 'INSUFFICIENT_EVIDENCE' ? `<div class="mb-12">${alert('Missing documents, unreadable text, or unavailable external services are never scored as fraud. Gather additional evidence or record Unable to Determine / Further Verification Required.', { variant: 'info', title: 'Insufficient Evidence:' })}</div>` : ''}
      ${c.is_duplicate_flagged ? `<div class="mb-12">${alert(`Duplicate matched ${(c.duplicate_matches || []).length} prior record(s). Check linked cases before deciding.`, { variant: 'danger', title: 'Duplicate Document Detected:' })}</div>` : ''}

      <div class="sx-tabs mb-16" role="tablist">
        ${tabs.map(([id, label]) => `<button class="sx-tab ${state.caseTab === id ? 'is-active' : ''}" role="tab" aria-selected="${state.caseTab === id}" data-case-tab="${id}">${label}</button>`).join('')}
      </div>

      ${state.caseTab === 'overview' ? renderWorkspaceOverview(c) : ''}
      ${state.caseTab === 'comparison' ? renderWorkspaceComparison(c) : ''}
      ${state.caseTab === 'forensics' ? renderWorkspaceForensics(c) : ''}
      ${state.caseTab === 'history' ? renderWorkspaceHistory(c) : ''}
      ${state.caseTab === 'audit' ? renderWorkspaceAudit(c) : ''}`;
  }

  function renderWorkspaceOverview(c) {
    const docs = c.documents || [];
    const activeDoc = docs.find((d) => d.id === state.selectedDocId) || docs[0];
    const ra = c.risk_assessment || {};

    return `<div class="workspace-split">
      <div class="sx-stack">
        <div class="sx-card sx-card-pad">
          <div class="doc-viewer-toolbar">
            <div class="sx-cluster">
              ${docs.map((d) => `<button class="sx-btn ${activeDoc?.id === d.id ? 'sx-btn-primary' : 'sx-btn-secondary'} sx-btn-xs" data-select-doc="${d.id}">${esc(humanize(d.doc_role))}</button>`).join('') || `<span class="text-xs text-muted">No stored document files</span>`}
            </div>
            ${docs.length ? `<div class="sx-cluster">
              <button class="sx-btn sx-btn-secondary sx-btn-xs" data-action="zoom-out" title="Zoom out">${icon('zoomOut', 13)}</button>
              <button class="sx-btn sx-btn-secondary sx-btn-xs" data-action="zoom-in" title="Zoom in">${icon('zoomIn', 13)}</button>
              <button class="sx-btn sx-btn-secondary sx-btn-xs" data-action="rotate-doc" title="Rotate 90°">${icon('rotate', 13)}</button>
              <button class="sx-btn sx-btn-secondary sx-btn-xs" data-action="reset-doc-view" title="Reset view">Fit</button>
            </div>` : ''}
          </div>
          <div class="doc-viewer" id="docViewerStage">
            ${docs.length ? `<div class="loading-box" style="color:var(--veil-sage-light)"><span class="spinner"></span> Loading document…</div>` : `<div style="color:var(--veil-sage);font-size:13px">No stored image available (may be anonymized or purged).</div>`}
          </div>
          ${activeDoc ? `<div class="sx-between text-xs text-muted mt-8">
            <span>${esc(activeDoc.original_filename)} · ${(activeDoc.file_size_bytes / 1024).toFixed(1)} KB · ${activeDoc.is_encrypted ? `<strong style="color:var(--sx-safe)">AES-256-GCM</strong>` : 'Plaintext'}</span>
            ${copyChip(`SHA-256: ${(activeDoc.sha256_hash || '').slice(0, 12)}…`, activeDoc.sha256_hash || '')}
          </div>` : ''}
        </div>

        <div class="sx-card sx-card-pad">
          <div class="sx-between mb-8">
            <div>
              <div class="sx-h2">Extracted OCR Information</div>
              <div class="sx-subtitle" style="margin:0">Engine: ${esc(c.ocr_engine || 'unavailable')} · Language: ${esc(c.ocr_language || 'eng')} · Avg confidence: ${c.ocr_confidence != null ? (c.ocr_confidence * 100).toFixed(1) + '%' : 'N/A'}</div>
            </div>
            ${can('review') && !c.is_anonymized ? `<button class="sx-btn sx-btn-secondary sx-btn-xs" data-action="edit-ocr-fields">${icon('edit', 12)} Edit Fields</button>` : ''}
          </div>
          ${renderExtractedFieldsList(c.extracted_fields, c.field_confidences)}
          ${c.raw_text && !c.pii_masked ? `<details class="sx-details mt-12"><summary>View raw extracted OCR text</summary><pre class="code-box">${esc(c.raw_text)}</pre></details>` : ''}
        </div>

        ${can('upload_evidence') && state.user.role !== 'Auditor' ? `<div class="sx-card sx-card-pad">
          <div class="sx-h2">Attach Supporting Evidence</div>
          <div class="sx-subtitle mb-12">Upload corroborating correspondence or verification records.</div>
          <div class="sx-field"><input type="file" id="evidenceFileInput" class="sx-input" accept=".jpg,.jpeg,.png,.pdf,.webp,.txt,.csv"></div>
          <div class="sx-field"><input type="text" id="evidenceNoteInput" class="sx-input" placeholder="Short description of evidence"></div>
          <button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="upload-evidence">${icon('upload', 13)} Upload Evidence</button>
        </div>` : ''}
      </div>

      <div class="sx-stack">
        <div class="sx-card sx-card-pad">
          <div class="sx-between mb-12">
            <div style="flex:1;min-width:190px">
              <div class="sx-h2">Evidence-Based Risk Assessment</div>
              <div class="sx-subtitle mb-12">Baseline AI assessment is preserved immutably even when overridden.</div>
              ${renderCoverageBar(c.evidence_coverage_pct)}
            </div>
            ${riskGauge(c.risk_score, c.classification, 156)}
          </div>
          ${(ra.factors || []).length ? ra.factors.map(renderFactorCard).join('') : emptyState('No structured factor breakdown recorded.')}
          ${(ra.recommended_next_steps || []).length ? `<div class="sx-card sx-card-compact sx-card-ivory mt-12">
            <div class="sx-eyebrow">Recommended Next Steps</div>
            <ul style="margin:6px 0 0;padding-left:18px" class="text-xs text-muted">${ra.recommended_next_steps.map((s) => `<li>${esc(s)}</li>`).join('')}</ul>
          </div>` : ''}
        </div>

        <div class="sx-card sx-card-pad">
          <div class="sx-h2">Officer Review Decision</div>
          ${can('review') ? `
            <div class="sx-subtitle mb-12">Justification is required for Follow-Up, Escalation, Rejection, Unable to Determine, or AI overrides.</div>
            <div class="sx-field">
              <label class="sx-label" for="decisionJustInput">Documented Justification / Evidence Summary</label>
              <textarea class="sx-textarea" id="decisionJustInput" rows="3" placeholder="Cite inspected fields, comparison results, or reason for overriding AI assessment…"></textarea>
            </div>
            <div class="sx-cluster">
              <button class="sx-btn sx-btn-safe sx-btn-sm" data-decision="VERIFIED">${icon('check', 13)} Verified</button>
              <button class="sx-btn sx-btn-info sx-btn-sm" data-decision="FURTHER_VERIFICATION_REQUIRED">Further Verification</button>
              <button class="sx-btn sx-btn-brass sx-btn-sm" data-decision="ESCALATED">${icon('alert', 13)} Escalated</button>
              <button class="sx-btn sx-btn-danger sx-btn-sm" data-decision="REJECTED">${icon('x', 13)} Rejected</button>
              <button class="sx-btn sx-btn-secondary sx-btn-sm" data-decision="UNABLE_TO_DETERMINE">Unable to Determine</button>
            </div>
          ` : `<div class="mt-8">${alert(`Your role (${state.user.role}) has read-only access to review decisions.`, { variant: 'info', iconName: 'lock' })}</div>`}

          ${can('assign_cases') || can('review') ? `<hr class="sx-divider"><div class="sx-grid-2">
            ${can('review') ? `<div class="sx-field" style="margin:0"><label class="sx-label">Case Priority</label><div class="flex gap-6"><select class="sx-select" id="casePrioritySel">${['LOW', 'NORMAL', 'HIGH', 'URGENT'].map((p) => `<option ${c.priority === p ? 'selected' : ''}>${p}</option>`).join('')}</select><button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="save-priority">Set</button></div></div>` : ''}
            ${can('assign_cases') ? `<div class="sx-field" style="margin:0"><label class="sx-label">Assign Reviewer</label><div class="flex gap-6"><select class="sx-select" id="caseAssignSel"><option value="">Unassigned</option>${state.reviewersList.filter((u) => u.role === 'Reviewer' || u.role === 'Administrator').map((u) => `<option value="${u.id}" ${c.assigned_reviewer_id === u.id ? 'selected' : ''}>${esc(u.name)} (${u.role})</option>`).join('')}</select><button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="save-assign">Assign</button></div></div>` : ''}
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
      <div class="sx-card sx-card-pad mb-16">
        <div class="sx-between">
          <div><div class="sx-h2">Intelligent Cross-Document &amp; Applicant Comparison</div><div class="sx-subtitle" style="margin:0">Distinguishes genuine contradictions from OCR uncertainty and missing fields.</div></div>
          <div class="sx-cluster">
            ${badge(`Matches: ${sum.matches || 0}`, 'safe')}
            ${badge(`Uncertainty: ${sum.extraction_uncertainties || 0}`, 'warn')}
            ${badge(`Contradictions: ${sum.contradictions || 0}`, 'danger')}
            ${badge(`Unavailable: ${sum.unavailable || 0}`, 'neutral')}
          </div>
        </div>
      </div>
      <div class="sx-card sx-card-pad">
        ${rows.length ? `<div class="sx-table-wrap"><div class="comp-row head"><div>Attribute &amp; Scope</div><div>Source A</div><div>Source B</div><div>Finding</div></div>
          ${rows.map((r) => `<div class="comp-row ${r.is_contradiction ? 'is-contradiction' : r.is_uncertainty ? 'is-uncertainty' : ''}">
            <div><strong>${esc(r.label)}</strong><div class="text-xs text-faint">${esc(humanize(r.scope))}</div></div>
            <div>${esc(r.source_a_value || '—')}${r.source_a_confidence != null ? `<div class="text-xs text-faint">Conf: ${Math.round(r.source_a_confidence * 100)}%</div>` : ''}</div>
            <div>${esc(r.source_b_value || '—')}${r.source_b_confidence != null ? `<div class="text-xs text-faint">Conf: ${Math.round(r.source_b_confidence * 100)}%</div>` : ''}</div>
            <div>${statusBadge(r.status)}<div class="text-xs text-muted mt-4">${esc(r.note)}</div></div>
          </div>`).join('')}</div>` : emptyState('No cross-document comparisons available (upload supporting document or provide applicant fields during screening).')}
      </div>`;
  }

  function renderWorkspaceForensics(c) {
    const q = c.document_quality || {};
    const face = c.face_verification || {};
    const liv = face.liveness || {};
    const src = c.authorized_source || {};
    const ml = c.learned_model;
    return `<div class="sx-stack">
      <div class="sx-grid-2">
        <div class="sx-card sx-card-pad">
          <div class="sx-h2">Document Quality Assessment</div>
          <div class="sx-subtitle mb-12">Grade: ${statusBadge(q.grade || 'UNKNOWN')} · Score: ${q.score_pct ?? 'N/A'}%</div>
          <div class="kv-list">
            <div class="kv-item"><span class="k">Sharpness (Laplacian)</span><span class="v sx-mono">${q.metrics?.sharpness_laplacian ?? 'N/A'}</span></div>
            <div class="kv-item"><span class="k">Brightness Mean</span><span class="v sx-mono">${q.metrics?.brightness_mean ?? 'N/A'}</span></div>
            <div class="kv-item"><span class="k">Contrast Std</span><span class="v sx-mono">${q.metrics?.contrast_std ?? 'N/A'}</span></div>
            <div class="kv-item"><span class="k">Glare Ratio</span><span class="v sx-mono">${q.metrics?.glare_ratio != null ? (q.metrics.glare_ratio * 100).toFixed(1) + '%' : 'N/A'}</span></div>
          </div>
          ${(q.issues || []).length ? `<ul class="text-xs mt-8" style="color:var(--sx-warn);padding-left:18px">${q.issues.map((i) => `<li>${esc(i)}</li>`).join('')}</ul>` : `<div class="text-xs mt-8" style="color:var(--sx-safe)">No significant image quality issues detected.</div>`}
        </div>
        <div class="sx-card sx-card-pad">
          <div class="sx-h2">Identity / Face Matching &amp; Liveness</div>
          <div class="sx-subtitle mb-12">${statusBadge(face.status || 'NOT_SUBMITTED')} · Provider: <strong>${esc(face.provider || 'none')}</strong></div>
          <div class="kv-list">
            <div class="kv-item"><span class="k">Similarity Score</span><span class="v sx-mono">${face.similarity != null ? (face.similarity * 100).toFixed(1) + '%' : 'N/A'}</span></div>
            <div class="kv-item"><span class="k">Biometric Grade</span><span class="v">${face.biometric_grade ? 'Validated Model' : 'Heuristic Only / Unavailable'}</span></div>
            <div class="kv-item"><span class="k">Liveness Status</span><span class="v">${esc(humanize(liv.status || 'UNAVAILABLE'))}</span></div>
            <div class="kv-item"><span class="k">Certified PAD</span><span class="v">${liv.certified_pad ? 'Yes' : 'No (passive heuristic only)'}</span></div>
          </div>
          <div class="mt-12">${alert(face.disclaimer || 'Similarity scores are probabilistic and never conclusive proof of identity or wrongdoing.', { variant: 'warn' })}</div>
        </div>
      </div>
      <div class="sx-grid-2">
        <div class="sx-card sx-card-pad">
          <div class="sx-between mb-8">
            <div>
              <div class="sx-h2">Authorized Government Source Provenance</div>
              <div class="sx-subtitle" style="margin:0">Strictly truthful status (never simulated).</div>
            </div>
            ${can('review') ? `<button class="sx-btn sx-btn-secondary sx-btn-xs" data-action="recheck-source">Re-check Source</button>` : ''}
          </div>
          <div class="sx-between mb-8"><strong>${esc(src.provider || 'DigiLocker')}</strong>${statusBadge(src.status || 'NOT_CONFIGURED')}</div>
          <p class="text-sm text-muted" style="margin:0">${esc(src.message || 'Not configured.')}</p>
          ${src.reference ? `<div class="mt-8">${copyChip(`Ref: ${src.reference}`, src.reference)}</div>` : ''}
        </div>
        <div class="sx-card sx-card-pad">
          <div class="sx-h2">ML Model Second Opinion</div>
          <div class="sx-subtitle mb-12">Advisory only; never overrides rule-based evidence or human review.</div>
          ${ml && ml.status === 'predicted' ? `<div class="kv-list">
            <div class="kv-item"><span class="k">Model Version</span><span class="v sx-mono">${esc(ml.version)}</span></div>
            <div class="kv-item"><span class="k">Validation Status</span><span class="v">${statusBadge(ml.validation_status || 'VALIDATED')}</span></div>
            <div class="kv-item"><span class="k">Prediction</span><span class="v">${clsBadge(ml.classification)}</span></div>
            <div class="kv-item"><span class="k">Confidence</span><span class="v sx-mono">${ml.confidence != null ? (ml.confidence * 100).toFixed(1) + '%' : 'N/A'}</span></div>
            ${ml.validation_metrics?.validation_f1 != null ? `<div class="kv-item"><span class="k">Validation F1</span><span class="v sx-mono">${(ml.validation_metrics.validation_f1 * 100).toFixed(1)}%</span></div>` : ''}
          </div>` : emptyState(ml?.reason || 'No active validated ML model deployed.')}
        </div>
      </div>
    </div>`;
  }

  function renderWorkspaceHistory(c) {
    const decs = c.decisions || [];
    const canNote = state.user.role !== 'Auditor';
    return `<div class="sx-stack">
      ${canNote ? `<div class="sx-card sx-card-pad">
        <div class="sx-h2">Add Audit-Logged Case Note</div>
        <div class="sx-subtitle mb-12">Record an observation without altering the case disposition.</div>
        <div class="flex gap-8 flex-wrap">
          <input class="sx-input" id="caseQuickNoteInput" style="flex:1;min-width:240px" placeholder="e.g. Called regional office to verify stamp legibility…">
          <button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="add-case-note">${icon('plus', 13)} Add Note</button>
        </div>
      </div>` : ''}
      <div class="sx-card sx-card-pad">
        <div class="sx-h2">Immutable Decision &amp; Override History</div>
        <div class="sx-subtitle mb-12">Preserves every AI baseline, reviewer decision, override, justification, and note.</div>
        ${decs.length ? `<div class="timeline mt-12">${decs.slice().reverse().map((d) => `
          <div class="tl-item ${d.is_override ? 'tl-override' : d.new_status === 'VERIFIED' ? 'tl-safe' : d.new_status === 'REJECTED' ? 'tl-danger' : ''}">
            <div class="tl-title">${esc(humanize(d.decision_type))}: ${esc(d.previous_status ? humanize(d.previous_status) + ' → ' : '')}${esc(humanize(d.new_status))} ${d.is_override ? badge('AI Override', 'brass') : ''}</div>
            <div class="tl-meta">${esc(d.actor_name)} (${esc(d.actor_role)}) · ${fmtDateTime(d.created_at)} · AI baseline: ${esc(d.ai_classification_at_time || '—')} (${d.ai_risk_score_at_time ?? '—'}/100)</div>
            <div class="tl-note">${esc(d.justification)}${d.audit_event_id ? `<div class="mt-4">${copyChip(`Audit: ${d.audit_event_id.slice(0, 12)}…`, d.audit_event_id)}</div>` : ''}</div>
          </div>`).join('')}</div>` : emptyState('No decision history entries yet.')}
      </div>
    </div>`;
  }

  function renderWorkspaceAudit(c) {
    const rows = c.audit_trail || [];
    return `<div class="sx-card sx-card-pad">
      <div class="sx-h2">Case SHA-256 Hash-Linked Audit Trail</div>
      <div class="sx-subtitle mb-12">Verified backend audit events linked to this case.</div>
      ${rows.length ? `<div class="timeline mt-12">${rows.slice().reverse().map((a) => `
        <div class="tl-item">
          <div class="tl-title">#${a.sequence_no || '—'} · ${esc(a.action)} ${statusBadge(a.result)}</div>
          <div class="tl-meta">${esc(a.actor_username || 'system')} (${esc(a.actor_role || 'SYSTEM')}) · ${fmtDateTime(a.timestamp)}</div>
          <div class="tl-note">${esc(a.details || '')}<div class="mt-4">${copyChip(`Hash: ${(a.event_hash || '').slice(0, 16)}…`, a.event_hash || '')}</div></div>
        </div>`).join('')}</div>` : emptyState('No audit events recorded for this case.')}
    </div>`;
  }

  // =========================================================================
  // 7. OPERATIONAL ANALYTICS
  // =========================================================================
  function renderAnalytics() {
    const a = state.analyticsData;
    if (!a) return `<div class="sx-card sx-card-pad">${skeletonRows(6)}</div>`;
    return `
      <div class="page-head">
        <div><h1 class="sx-h1">Operational Analytics</h1><p class="sx-subtitle">Anonymized screening throughput, document quality insights, and reviewer workload.</p></div>
      </div>
      <div class="mb-16">${alert(a.fairness_notice, { variant: 'info', iconName: 'shield' })}</div>
      <div class="sx-grid-4 mb-16">
        ${statCard({ label: 'Avg Processing Time', value: a.avg_processing_ms != null ? a.avg_processing_ms + 'ms' : '—', foot: `p95: ${a.p95_processing_ms != null ? a.p95_processing_ms + 'ms' : '—'}`, accent: 'var(--veil-forest)' })}
        ${statCard({ label: 'Avg Review Turnaround', value: a.avg_review_turnaround_hours != null ? a.avg_review_turnaround_hours + 'h' : '—', foot: 'Submission to officer review', accent: 'var(--veil-brass)' })}
        ${statCard({ label: 'Avg OCR Confidence', value: a.avg_ocr_confidence_pct != null ? a.avg_ocr_confidence_pct + '%' : '—', foot: 'Across readable scans', accent: 'var(--sx-info)', color: 'var(--sx-info)' })}
        ${statCard({ label: 'Avg Document Quality', value: a.avg_document_quality_pct != null ? a.avg_document_quality_pct + '%' : '—', foot: `${a.unassigned_pending} unassigned pending`, accent: 'var(--sx-safe)', color: 'var(--sx-safe)' })}
      </div>
      <div class="sx-grid-2">
        <div class="sx-card sx-card-pad">
          <div class="sx-h2">Document Quality by Category</div>
          <div class="sx-subtitle mb-12">Spot scan quality bottlenecks by ID type</div>
          ${a.quality_by_doc_type.length ? `<div class="chart-box-sm"><canvas id="chartAnalyticsQuality"></canvas></div><div id="chartAnalyticsQualityLegend" style="display:flex;flex-wrap:wrap;gap:8px 14px;margin-top:12px;font-size:12px;color:var(--veil-muted)"></div>` : emptyState('No document quality metrics yet.', { iconName: 'analytics' })}
        </div>
        <div class="sx-card sx-card-pad">
          <div class="sx-h2">Reviewer Workload Distribution</div>
          <div class="sx-subtitle mb-12">Assigned pending cases &amp; completed reviews</div>
          <div class="sx-table-wrap"><table class="sx-table">
            <thead><tr><th>Officer</th><th>Role</th><th>Assigned Pending</th><th>Completed</th></tr></thead>
            <tbody>${a.reviewer_workload.map((r) => `<tr><td><strong>${esc(r.reviewer)}</strong></td><td>${esc(r.role)}</td><td>${r.assigned_pending}</td><td>${r.completed_reviews}</td></tr>`).join('') || `<tr><td colspan="4" class="text-muted">No reviewers provisioned.</td></tr>`}</tbody>
          </table></div>
        </div>
      </div>`;
  }

  function renderAnalyticsCharts() {
    if (typeof Chart === 'undefined' || !state.analyticsData) return;
    const p = chartPalette();
    const el = document.getElementById('chartAnalyticsQuality');
    const items = state.analyticsData.quality_by_doc_type || [];
    if (el && items.length) {
      const labels = items.map((x) => x.document_type);
      const colors = labels.map((lbl, idx) => docCategoryColor(lbl, p, idx));
      state.charts.aq = new Chart(el, {
        type: 'bar',
        data: {
          labels,
          datasets: [{
            label: 'Avg Quality %',
            data: items.map((x) => x.avg_quality_pct),
            backgroundColor: colors,
            borderColor: p.surface,
            borderWidth: 1,
            borderRadius: 6,
            maxBarThickness: 56,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                title: (ctxs) => (ctxs[0] ? ctxs[0].label : ''),
                label: (ctx) => {
                  const row = items[ctx.dataIndex];
                  const countTxt = row && row.count != null ? ` (${row.count} case${row.count === 1 ? '' : 's'})` : '';
                  return ` Avg Quality: ${ctx.parsed.y}%${countTxt}`;
                },
              },
            },
          },
          scales: {
            y: { min: 0, max: 100, grid: { color: p.border }, ticks: { color: p.muted, callback: (v) => `${v}%` } },
            x: { grid: { display: false }, ticks: { color: p.muted } },
          },
        },
      });
      const legendEl = document.getElementById('chartAnalyticsQualityLegend');
      if (legendEl) {
        legendEl.innerHTML = items.map((x, idx) => (
          `<span style="display:inline-flex;align-items:center;gap:6px">` +
          `<span style="width:10px;height:10px;border-radius:3px;background:${colors[idx]};display:inline-block;flex-shrink:0"></span>` +
          `<span>${esc(x.document_type)} <strong style="color:var(--veil-ink)">${x.avg_quality_pct}%</strong></span>` +
          `</span>`
        )).join('');
      }
    }
  }

  // =========================================================================
  // 8. AUDIT & INTEGRITY CENTER (adds `result` filter!)
  // =========================================================================
  function renderAudit() {
    const f = state.auditFilters;
    const vr = state.auditVerifyReport;
    const actions = state.auditData?.available_actions || [];
    return `
      <div class="page-head">
        <div><h1 class="sx-h1">Audit &amp; Integrity Center</h1><p class="sx-subtitle">SHA-256 hash-linked backend audit trail with sequence checks and independent backup anchors.</p></div>
        <div class="sx-cluster">
          ${can('verify_audit') ? `<button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="verify-audit">${icon('shield', 13)} Verify Hash Chain</button>` : ''}
          ${can('manage_settings') ? `<button class="sx-btn sx-btn-primary sx-btn-sm" data-action="backup-audit">${icon('download', 13)} Create Independent Backup</button>` : ''}
        </div>
      </div>

      ${vr ? `<div class="mb-16">${alert(`${vr.passed_events}/${vr.total_events} events verified · ${vr.anchor_check?.message || ''}`, { variant: vr.valid ? 'safe' : 'danger', title: `Integrity Check: ${vr.overall_status}` })}</div>` : ''}
      ${state.auditAnchorStatus ? `<div class="mb-16">${alert(state.auditAnchorStatus.message || 'External immutable audit anchoring is unavailable.', { variant: state.auditAnchorStatus.external_anchoring_configured ? 'info' : 'warn', iconName: 'shield', title: `External Anchoring: ${state.auditAnchorStatus.external_anchoring_status || 'UNAVAILABLE'}` })}</div>` : ''}

      <div class="sx-card sx-card-pad mb-16">
        <div class="filter-bar">
          <div class="search-input-wrap"><span class="s-icon">${icon('search', 14)}</span><input class="sx-input" id="auditSearchInput" placeholder="Search actor, action, case ID, details…" value="${esc(f.q)}"></div>
          <select class="sx-select" id="afAction"><option value="All">All Actions</option>${actions.map((a) => `<option ${f.action === a ? 'selected' : ''}>${esc(a)}</option>`).join('')}</select>
          <select class="sx-select" id="afRole">${['All', 'Administrator', 'Analyst', 'Reviewer', 'Auditor', 'SYSTEM'].map((r) => `<option ${f.actor_role === r ? 'selected' : ''}>${r}</option>`).join('')}</select>
          <select class="sx-select" id="afResult">${['All', 'SUCCESS', 'FAILED', 'DENIED', 'PASS', 'FAIL', 'VERIFIED', 'REJECTED', 'ESCALATED', 'HIGH_RISK', 'REVIEW_REQUIRED', 'LOW_RISK', 'INSUFFICIENT_EVIDENCE'].map((r) => `<option value="${r}" ${f.result === r ? 'selected' : ''}>${r === 'All' ? 'All Results' : humanize(r)}</option>`).join('')}</select>
        </div>
      </div>

      <div class="sx-card sx-card-pad mb-16" id="auditTableHost">${state.auditData ? renderAuditTableHtml() : skeletonRows(6)}</div>

      <div class="sx-card sx-card-pad">
        <div class="sx-h2">Independent Backup Anchors</div>
        <div class="sx-subtitle mb-12">Checkpointed JSONL snapshots stored independently to detect truncation or rewriting.</div>
        ${state.auditBackups.length ? `<div class="sx-table-wrap"><table class="sx-table">
          <thead><tr><th>Backup ID</th><th>Events</th><th>Head Hash</th><th>File SHA-256</th><th>Created</th></tr></thead>
          <tbody>${state.auditBackups.map((b) => `<tr><td class="sx-mono">${esc(b.backup_id)}</td><td>${b.event_count}</td><td>${copyChip((b.head_event_hash || '—').slice(0, 12) + '…', b.head_event_hash || '')}</td><td>${copyChip((b.backup_file_sha256 || '').slice(0, 12) + '…', b.backup_file_sha256 || '')}</td><td class="text-xs text-muted">${fmtDateTime(b.created_at)}</td></tr>`).join('')}</tbody>
        </table></div>` : emptyState('No independent backups created yet. Administrators can create one above.', { iconName: 'database' })}
      </div>`;
  }

  function renderAuditTableHtml() {
    const d = state.auditData;
    if (!d || !d.items.length) return emptyState('No audit events match your filter criteria.', { iconName: 'audit' });
    return `<div class="sx-table-wrap"><table class="sx-table">
      <thead><tr><th>#</th><th>Timestamp</th><th>Action</th><th>Actor / Role</th><th>Result</th><th>Entity / Case</th><th>Event Hash</th><th>Diff</th></tr></thead>
      <tbody>${d.items.map((a) => `
        <tr>
          <td class="sx-mono text-xs">${a.sequence_no ?? a.id}</td>
          <td class="text-xs">${fmtDateTime(a.timestamp)}</td>
          <td><strong>${esc(a.action)}</strong><div class="text-xs text-muted">${esc(a.details || '')}</div></td>
          <td class="text-xs"><strong>${esc(a.actor_username || 'system')}</strong><div>${esc(a.actor_role || '')}</div></td>
          <td>${statusBadge(a.result)}</td>
          <td class="sx-mono text-xs">${a.request_id ? `<a href="#" data-open-case="${esc(a.request_id)}">${esc(a.request_id.slice(0, 8))}</a>` : esc(a.entity_id ? String(a.entity_id).slice(0, 12) : '—')}</td>
          <td>${copyChip((a.event_hash || '').slice(0, 10) + '…', a.event_hash || '')}</td>
          <td>${(a.before_state || a.after_state) ? `<button class="sx-btn sx-btn-secondary sx-btn-xs" data-view-diff='${esc(JSON.stringify({ action: a.action, before: a.before_state, after: a.after_state }))}'>Diff</button>` : '—'}</td>
        </tr>`).join('')}</tbody>
    </table></div>
    <div class="pagination">
      <span>Total: ${d.total} event(s) · Page ${d.page} of ${d.total_pages}</span>
      <div class="sx-cluster">
        <button class="sx-btn sx-btn-secondary sx-btn-xs" data-audit-page="${d.page - 1}" ${d.page <= 1 ? 'disabled' : ''}>Previous</button>
        <button class="sx-btn sx-btn-secondary sx-btn-xs" data-audit-page="${d.page + 1}" ${d.page >= d.total_pages ? 'disabled' : ''}>Next</button>
      </div>
    </div>`;
  }

  // =========================================================================
  // 9. ML GOVERNANCE (adds Sample Review Modal, Confusion Matrix & Comparison!)
  // =========================================================================
  function renderConfusionMatrixHtml(cm) {
    if (!cm || !cm.labels || !cm.matrix) return emptyState('No confusion matrix recorded for this model version.');
    return `<div class="sx-scroll-x"><table class="cm-table">
      <thead><tr><th>Actual \\ Pred</th>${cm.labels.map((l) => `<th>${esc(l)}</th>`).join('')}</tr></thead>
      <tbody>${cm.matrix.map((row, rIdx) => `<tr><th>${esc(cm.labels[rIdx])}</th>${row.map((val, cIdx) => `<td class="${rIdx === cIdx ? 'cm-cell-diag' : ''}">${val}</td>`).join('')}</tr>`).join('')}</tbody>
    </table></div>`;
  }

  function renderMl() {
    const ov = state.mlData;
    if (!ov) return `<div class="sx-card sx-card-pad">${skeletonRows(6)}</div>`;
    const c = ov.counts;
    const drift = ov.drift || {};
    const selModel = ov.models.find((m) => m.id === state.selectedModelId) || ov.models[0];

    return `
      <div class="page-head">
        <div><h1 class="sx-h1">ML Training &amp; Model Governance</h1><p class="sx-subtitle">Leakage-free raw features, dataset versioning, algorithm comparison, confusion matrices, drift monitoring, and rollback.</p></div>
        ${can('manage_models') ? `<button class="sx-btn sx-btn-primary sx-btn-sm" data-action="train-model">${icon('plus', 13)} Train Candidate Model</button>` : ''}
      </div>

      <div class="sx-grid-4 mb-16">
        ${statCard({ label: 'Captured Samples', value: c.total_samples, accent: 'var(--veil-forest)' })}
        ${statCard({ label: 'Human Reviewed', value: c.reviewed_samples, accent: 'var(--sx-info)', color: 'var(--sx-info)' })}
        ${statCard({ label: 'Training Eligible', value: c.training_eligible, accent: 'var(--sx-safe)', color: 'var(--sx-safe)' })}
        ${statCard({ label: 'Drift Status', value: drift.overall_drift || 'UNKNOWN', foot: drift.max_z_shift != null ? `Max z-shift: ${drift.max_z_shift}` : (drift.message || ''), accent: 'var(--veil-brass)', color: drift.overall_drift === 'HIGH' ? 'var(--sx-danger)' : 'var(--veil-ink)' })}
      </div>

      <div class="sx-tabs mb-16">
        <button class="sx-tab ${state.mlTab === 'models' ? 'is-active' : ''}" data-ml-tab="models">Model Versions (${ov.models.length})</button>
        <button class="sx-tab ${state.mlTab === 'samples' ? 'is-active' : ''}" data-ml-tab="samples">Feedback Queue (${state.mlSamples.length})</button>
        <button class="sx-tab ${state.mlTab === 'drift' ? 'is-active' : ''}" data-ml-tab="drift">Drift Monitoring</button>
      </div>

      ${state.mlTab === 'models' ? `<div class="sx-stack">
        <div class="sx-card sx-card-pad">
          ${ov.models.length ? `<div class="sx-table-wrap"><table class="sx-table">
            <thead><tr><th>Version</th><th>Algorithm</th><th>Dataset</th><th>Status</th><th>Acc</th><th>Prec</th><th>Rec</th><th>Macro F1</th><th>CV F1</th><th>Actions</th></tr></thead>
            <tbody>${ov.models.map((m) => `
              <tr class="sx-row-link" data-select-model="${m.id}" style="${selModel?.id === m.id ? 'background:var(--veil-sage-light)' : ''}">
                <td class="sx-mono text-xs"><strong>${esc(m.version)}</strong></td>
                <td class="text-xs">${esc(m.algorithm || '—')}</td>
                <td class="sx-mono text-xs">${esc(m.dataset_version || '—')}</td>
                <td>${statusBadge(m.status)}</td>
                <td>${m.validation_accuracy != null ? (m.validation_accuracy * 100).toFixed(1) + '%' : '—'}</td>
                <td>${m.validation_precision != null ? (m.validation_precision * 100).toFixed(1) + '%' : '—'}</td>
                <td>${m.validation_recall != null ? (m.validation_recall * 100).toFixed(1) + '%' : '—'}</td>
                <td><strong>${m.macro_f1 != null ? (m.macro_f1 * 100).toFixed(1) + '%' : '—'}</strong></td>
                <td>${m.cv_mean_f1 != null ? (m.cv_mean_f1 * 100).toFixed(1) + '%' : '—'}</td>
                <td>${can('manage_models') ? (m.status === 'active' ? `<button class="sx-btn sx-btn-brass sx-btn-xs" data-rollback-model="${m.id}" data-model-ver="${esc(m.version)}">Rollback</button>` : `<button class="sx-btn sx-btn-safe sx-btn-xs" data-activate-model="${m.id}" data-model-ver="${esc(m.version)}">Activate</button>`) : '—'}</td>
              </tr>`).join('')}</tbody>
          </table></div>` : emptyState('No trained model versions yet. Collect at least 10 reviewed cases across 2+ classes to train a candidate.', { iconName: 'ml' })}
        </div>
        ${selModel ? `<div class="sx-grid-2">
          <div class="sx-card sx-card-pad">
            <div class="sx-h2">Confusion Matrix — ${esc(selModel.version)}</div>
            <div class="sx-subtitle mb-12">Held-out validation fold predictions</div>
            ${renderConfusionMatrixHtml(selModel.confusion_matrix)}
          </div>
          <div class="sx-card sx-card-pad">
            <div class="sx-h2">Algorithm Comparison</div>
            <div class="sx-subtitle mb-12">Candidate models evaluated on the same dataset fingerprint</div>
            ${(selModel.comparison || []).length ? `<div class="sx-table-wrap"><table class="sx-table">
              <thead><tr><th>Algorithm</th><th>Macro F1</th><th>Weighted F1</th><th>CV F1</th></tr></thead>
              <tbody>${selModel.comparison.map((x) => `<tr><td class="text-xs"><strong>${esc(x.algorithm)}</strong></td><td>${(x.f1_macro * 100).toFixed(1)}%</td><td>${(x.f1_weighted * 100).toFixed(1)}%</td><td>${x.cv_mean_f1_macro != null ? (x.cv_mean_f1_macro * 100).toFixed(1) + '%' : '—'}</td></tr>`).join('')}</tbody>
            </table></div>` : emptyState('No candidate comparison recorded.')}
          </div>
        </div>` : ''}
      </div>` : ''}

      ${state.mlTab === 'samples' ? `<div class="sx-card sx-card-pad">
        ${state.mlSamples.length ? `<div class="sx-table-wrap"><table class="sx-table">
          <thead><tr><th>ID</th><th>Case #</th><th>AI Class</th><th>OCR</th><th>Anomaly</th><th>Label</th><th>Reviewed</th><th>Validated</th><th>Actions</th></tr></thead>
          <tbody>${state.mlSamples.map((s) => `
            <tr>
              <td class="sx-mono">#${s.id}</td>
              <td class="sx-mono">#${s.screening_id}</td>
              <td>${clsBadge(s.classification)}</td>
              <td>${s.ocr_confidence != null ? Math.round(s.ocr_confidence * 100) + '%' : '—'}</td>
              <td>${s.anomaly_score != null ? (s.anomaly_score * 100).toFixed(0) + '%' : '—'}</td>
              <td>${s.reviewer_label ? statusBadge(s.reviewer_label) : '—'}</td>
              <td>${s.is_reviewed ? badge('Yes', 'safe') : badge('Pending', 'neutral')}</td>
              <td>${s.is_validated ? badge('Yes', 'safe') : badge('No', 'neutral')}</td>
              <td>
                ${!s.is_reviewed && can('review') ? `<button class="sx-btn sx-btn-secondary sx-btn-xs" data-review-sample="${s.id}">Review</button>` : ''}
                ${s.is_reviewed && !s.is_validated && can('manage_models') ? `<button class="sx-btn sx-btn-safe sx-btn-xs" data-validate-sample="${s.id}">Validate</button>` : ''}
                ${(!can('review') && !can('manage_models')) || s.is_validated ? '—' : ''}
              </td>
            </tr>`).join('')}</tbody>
        </table></div>` : emptyState('No learning samples recorded yet.')}
      </div>` : ''}

      ${state.mlTab === 'drift' ? `<div class="sx-card sx-card-pad">
        ${(drift.features || []).length ? `<div class="sx-table-wrap"><table class="sx-table">
          <thead><tr><th>Feature</th><th>Training Mean</th><th>Training Std</th><th>Recent Mean</th><th>Z-Shift</th><th>Level</th></tr></thead>
          <tbody>${drift.features.map((f) => `<tr><td class="sx-mono">${esc(f.feature)}</td><td>${f.baseline_mean}</td><td>${f.baseline_std}</td><td>${f.recent_mean}</td><td><strong>${f.z_shift}</strong></td><td>${statusBadge(f.drift_level === 'HIGH' ? 'FLAGGED' : f.drift_level === 'MODERATE' ? 'CAUTION' : 'CLEAR')}</td></tr>`).join('')}</tbody>
        </table></div>` : emptyState(drift.message || 'Drift monitoring requires an active model and >= 10 recent screenings.', { iconName: 'analytics' })}
      </div>` : ''}`;
  }

  // =========================================================================
  // 10. SETTINGS, ADMINISTRATION, INTEGRATIONS & CAPABILITIES
  // =========================================================================
  function renderSettings() {
    const tabs = [
      ['rbac', 'RBAC & Users'],
      ['security', 'Security & Sessions'],
      ['privacy', 'Privacy & Retention'],
      ['integrations', 'Integrations & Logs'],
      ['capabilities', 'Capabilities Matrix'],
    ];
    return `
      <div class="page-head">
        <div><h1 class="sx-h1">Settings &amp; Platform Governance</h1><p class="sx-subtitle">Enforced backend RBAC, account provisioning, encryption posture, privacy policies, and honest capability reporting.</p></div>
      </div>
      <div class="sx-tabs mb-16">
        ${tabs.map(([id, label]) => `<button class="sx-tab ${state.settingsTab === id ? 'is-active' : ''}" data-set-tab="${id}">${label}</button>`).join('')}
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
    return `<div class="sx-stack">
      <div class="sx-card sx-card-pad">
        <div class="sx-h2">Enforced Backend Role-Based Access Control</div>
        <div class="sx-subtitle mb-12">Loaded live from backend RBAC policy. Auditors have strictly read-only access with masked PII.</div>
        <div class="sx-table-wrap"><table class="sx-table">
          <thead><tr><th>Permission</th>${roles.map((r) => `<th>${esc(r)}</th>`).join('')}</tr></thead>
          <tbody>${permKeys.map((pk) => `<tr><td>${esc(humanize(pk))}</td>${roles.map((r) => `<td>${state.roleMatrix[r][pk] ? badge('Allow', 'safe') : badge('Deny', 'neutral')}</td>`).join('')}</tr>`).join('')}</tbody>
        </table></div>
      </div>
      <div class="sx-card sx-card-pad">
        <div class="sx-between mb-12">
          <div><div class="sx-h2">User Accounts</div><div class="sx-subtitle" style="margin:0">Provisioned platform accounts.</div></div>
          ${can('manage_users') ? `<button class="sx-btn sx-btn-primary sx-btn-sm" data-action="open-create-user">${icon('plus', 13)} Provision Account</button>` : ''}
        </div>
        <div class="sx-table-wrap"><table class="sx-table">
          <thead><tr><th>Name</th><th>Username</th><th>Role</th><th>Email</th><th>Status</th><th>Last Login</th><th>Actions</th></tr></thead>
          <tbody>${state.usersList.map((u) => `
            <tr>
              <td><strong>${esc(u.name)}</strong></td>
              <td class="sx-mono text-xs">${esc(u.username)}</td>
              <td>${badge(u.role, 'forest')}</td>
              <td class="text-xs text-muted">${esc(u.email || '—')}</td>
              <td>${u.is_active ? badge('Active', 'safe') : badge('Disabled', 'danger')}</td>
              <td class="text-xs text-muted">${fmtDateTime(u.last_login_at)}</td>
              <td>${can('manage_users') ? `<div class="sx-cluster">
                <button class="sx-btn sx-btn-secondary sx-btn-xs" data-edit-user='${esc(JSON.stringify(u))}'>${icon('edit', 11)} Edit</button>
                ${u.id !== state.user.id ? `<button class="sx-btn sx-btn-secondary sx-btn-xs" data-toggle-user="${u.id}" data-user-name="${esc(u.name)}" data-user-active="${u.is_active}">${u.is_active ? 'Disable' : 'Enable'}</button>` : ''}
              </div>` : '—'}</td>
            </tr>`).join('')}</tbody>
        </table></div>
      </div>
    </div>`;
  }

  function renderSettingsSecurity() {
    const st = state.settingsData?.storage_status || {};
    const cfg = state.settingsData?.settings || {};
    return `<div class="sx-grid-2">
      <div class="sx-card sx-card-pad">
        <div class="sx-h2">Live Encryption &amp; Transport Posture</div>
        <div class="sx-subtitle mb-12">Reflects actual server runtime configuration.</div>
        <div class="sx-between" style="padding:10px 0;border-bottom:1px solid var(--veil-border-soft)">
          <div><strong>Encryption at Rest</strong><div class="text-xs text-muted">${esc(st.message || 'Unknown')}</div></div>
          ${statusBadge(st.encryption_at_rest ? 'IMPLEMENTED' : 'UNAVAILABLE')}
        </div>
        <div class="sx-between" style="padding:10px 0;border-bottom:1px solid var(--veil-border-soft)">
          <div><strong>HTTPS / HSTS Enforcement</strong><div class="text-xs text-muted">Controlled by REQUIRE_HTTPS environment setting</div></div>
          ${statusBadge(state.settingsData?.https_required ? 'IMPLEMENTED' : 'LIMITED')}
        </div>
        <div class="sx-field mt-12">
          <label class="sx-label">Session Idle Timeout (minutes)</label>
          <div class="flex gap-8">
            <input type="number" class="sx-input" id="setSessionTimeout" min="5" max="480" value="${cfg.session_timeout_minutes ?? 30}" ${can('manage_settings') ? '' : 'disabled'}>
            ${can('manage_settings') ? `<button class="sx-btn sx-btn-primary sx-btn-sm" data-action="save-settings">Save</button>` : ''}
          </div>
        </div>
      </div>
      <div class="sx-card sx-card-pad">
        <div class="sx-h2">My Active Sessions</div>
        <div class="sx-subtitle mb-12">Revoke any unrecognized session immediately.</div>
        <div class="sx-table-wrap"><table class="sx-table">
          <thead><tr><th>Session</th><th>IP</th><th>Last Seen</th><th>Status</th><th></th></tr></thead>
          <tbody>${state.sessionsList.map((s) => `
            <tr>
              <td class="sx-mono text-xs">${esc(s.jti)} ${s.is_current ? badge('Current', 'forest') : ''}</td>
              <td class="text-xs">${esc(s.ip_address || '—')}</td>
              <td class="text-xs text-muted">${fmtDateTime(s.last_seen_at)}</td>
              <td>${s.revoked ? badge('Revoked', 'danger') : badge('Active', 'safe')}</td>
              <td>${!s.revoked ? `<button class="sx-btn sx-btn-secondary sx-btn-xs" data-revoke-session="${s.id}">Revoke</button>` : ''}</td>
            </tr>`).join('')}</tbody>
        </table></div>
      </div>
    </div>`;
  }

  function renderSettingsPrivacy() {
    const cfg = state.settingsData?.settings || {};
    const dis = can('manage_settings') ? '' : 'disabled';
    const rp = state.retentionPreview;
    return `<div class="sx-stack" style="max-width:780px">
      <div class="sx-card sx-card-pad">
        <div class="sx-h2">Privacy, Masking &amp; Retention Policies</div>
        <div class="sx-subtitle mb-12">Persisted to the database and recorded in the SHA-256 audit chain.</div>
        <div class="sx-field">
          <label class="sx-label">Document Retention Period (days)</label>
          <input type="number" class="sx-input" id="setRetentionDays" min="30" max="3650" value="${cfg.retention_days ?? 365}" ${dis}>
        </div>
        ${rp ? `<div class="mb-12">${alert(`Retention preview: ${rp.expired_unpurged_cases} case(s) have passed their retention window (checked ${fmtDateTime(rp.checked_at)}). Batch automated purge is disabled until agency sign-off.`, { variant: rp.expired_unpurged_cases > 0 ? 'warn' : 'safe', iconName: 'clock' })}</div>` : ''}
        <div class="sx-between" style="padding:10px 0;border-bottom:1px solid var(--veil-border-soft)">
          <div><strong>Mask PII in exported PDF/CSV/JSON reports</strong><div class="text-xs text-muted">Masks document numbers, DOB, and addresses.</div></div>
          <label class="sx-switch"><input type="checkbox" id="setAnonExports" ${cfg.anonymize_exports ? 'checked' : ''} ${dis}><span class="sx-switch-track"></span></label>
        </div>
        <div class="sx-between" style="padding:10px 0;border-bottom:1px solid var(--veil-border-soft)">
          <div><strong>Require applicant consent before screening</strong><div class="text-xs text-muted">Enforced server-side on POST /verify/document.</div></div>
          <label class="sx-switch"><input type="checkbox" id="setConsentReq" ${cfg.consent_required ? 'checked' : ''} ${dis}><span class="sx-switch-track"></span></label>
        </div>
        <div class="sx-between" style="padding:10px 0">
          <div><strong>Require detailed justification for AI overrides</strong><div class="text-xs text-muted">Enforced when overriding HIGH_RISK or LOW_RISK baselines.</div></div>
          <label class="sx-switch"><input type="checkbox" id="setOverrideJust" ${cfg.require_justification_on_override ? 'checked' : ''} ${dis}><span class="sx-switch-track"></span></label>
        </div>
        ${can('manage_settings') ? `<button class="sx-btn sx-btn-primary mt-12" data-action="save-settings">Save Policies</button>` : ''}
      </div>

      ${can('anonymize_data') ? `<div class="sx-card sx-card-pad">
        <div class="sx-h2">Right to Erasure (PII Anonymization)</div>
        <div class="sx-subtitle mb-12">Purge stored files and anonymize applicant PII while preserving the SHA-256 audit fingerprint.</div>
        <div class="sx-field">
          <label class="sx-label" for="anonymizeCaseSelect">Select Case (or paste exact ID)</label>
          <select class="sx-select" id="anonymizeCaseSelect">
            <option value="">Choose a case to anonymize…</option>
            ${state.erasureCases.filter((c) => !c.is_anonymized).map((c) => `<option value="${esc(c.request_id)}">${esc(c.request_id.slice(0, 12))} — ${esc(c.applicant_name)} (${esc(c.document_type)})</option>`).join('')}
          </select>
        </div>
        <div class="flex gap-8 flex-wrap">
          <input class="sx-input" id="anonymizeCaseId" style="flex:1;min-width:220px" placeholder="Or enter exact Case Request ID">
          <button class="sx-btn sx-btn-danger sx-btn-sm" data-action="anonymize-case">${icon('lock', 13)} Anonymize Case</button>
        </div>
      </div>` : ''}
    </div>`;
  }

  function renderSettingsIntegrations() {
    const ints = state.integrationsData?.integrations || [];
    const logs = state.integrationsData?.recent_logs || [];
    return `<div class="sx-stack">
      <div class="sx-card sx-card-pad">
        <div class="sx-h2">Authorized Government Source Integrations</div>
        <div class="sx-subtitle mb-12">ShieldX never reports an external verification as successful unless an authenticated HTTP response is received.</div>
        <div class="sx-table-wrap"><table class="sx-table">
          <thead><tr><th>Provider</th><th>Status</th><th>Supported Documents</th><th>Setup Requirements</th></tr></thead>
          <tbody>${ints.map((i) => `<tr><td><strong>${esc(i.provider)}</strong></td><td>${statusBadge(i.status)}</td><td class="text-xs">${esc((i.supported_documents || []).join(', '))}</td><td class="text-xs text-muted">${esc((i.setup_requirements || []).join(' · '))}</td></tr>`).join('')}</tbody>
        </table></div>
      </div>
      <div class="sx-card sx-card-pad">
        <div class="sx-h2">Recent Integration Lookup Logs</div>
        <div class="sx-subtitle mb-12">Audit trail of actual outbound verification attempts (secrets/PII excluded).</div>
        ${logs.length ? `<div class="sx-table-wrap"><table class="sx-table">
          <thead><tr><th>Timestamp</th><th>Provider</th><th>Status</th><th>Case Ref</th><th>HTTP / Latency</th><th>Message</th></tr></thead>
          <tbody>${logs.map((l) => `<tr><td class="text-xs">${fmtDateTime(l.created_at)}</td><td><strong>${esc(l.provider)}</strong></td><td>${statusBadge(l.status)}</td><td class="sx-mono text-xs">${l.request_id ? esc(l.request_id.slice(0, 8)) : '—'}</td><td class="text-xs sx-mono">${l.response_code ?? '—'} / ${l.latency_ms != null ? l.latency_ms + 'ms' : '—'}</td><td class="text-xs text-muted">${esc(l.message || '—')}</td></tr>`).join('')}</tbody>
        </table></div>` : emptyState('No outbound integration lookups have been recorded yet.', { iconName: 'database' })}
      </div>
    </div>`;
  }

  function renderSettingsCapabilities() {
    const caps = state.capabilitiesData?.capabilities || [];
    return `<div class="sx-card sx-card-pad">
      <div class="sx-h2">Platform Capabilities &amp; Limitations Matrix</div>
      <div class="sx-subtitle mb-12">Honest distinction between implemented, heuristic-limited, unconfigured, and planned capabilities.</div>
      <div class="sx-table-wrap"><table class="sx-table">
        <thead><tr><th>Capability</th><th>Status</th><th>Runtime Detail</th></tr></thead>
        <tbody>${caps.map((c) => `<tr><td><strong>${esc(c.name)}</strong></td><td>${statusBadge(c.status)}</td><td class="text-xs text-muted">${esc(c.detail)}</td></tr>`).join('')}</tbody>
      </table></div>
    </div>`;
  }

  // =========================================================================
  // DELEGATED EVENT DISPATCHER
  // =========================================================================
  let caseSearchTimer = null;
  let auditSearchTimer = null;

  document.addEventListener('click', async (e) => {
    const t = e.target;

    const copyEl = t.closest('[data-copy-text]');
    if (copyEl) {
      e.stopPropagation();
      try { await navigator.clipboard.writeText(copyEl.dataset.copyText || ''); toast('Copied to clipboard.', 'ok'); }
      catch (_) { toast('Clipboard unavailable.', 'warn'); }
      return;
    }

    if (!t.closest('.topbar-right') && (state.userMenuOpen || state.notifOpen)) {
      state.userMenuOpen = false; state.notifOpen = false; render();
    }

    const qbtn = t.closest('[data-quick-user]');
    if (qbtn) {
      document.getElementById('loginUser').value = qbtn.dataset.quickUser;
      const pwEl = document.getElementById('loginPass');
      if (pwEl) { pwEl.value = ''; pwEl.focus(); }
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
      const cid = notifItem.dataset.notifCase;
      await apiFetch(`/api/v1/notifications/${notifItem.dataset.notifId}/read`, { method: 'POST' }).catch(() => {});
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
      state.caseFilters.page = 1; loadCasesOnly(); return;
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
      loadSavedViews(); toast('Saved view deleted.', 'ok'); return;
    }

    const caseTab = t.closest('[data-case-tab]');
    if (caseTab) { state.caseTab = caseTab.dataset.caseTab; updateMainContent(); if (state.caseTab === 'overview') loadActiveDocPreview(); return; }
    const selDoc = t.closest('[data-select-doc]');
    if (selDoc) { state.selectedDocId = Number(selDoc.dataset.selectDoc); state.docZoom = 1; state.docRotate = 0; updateMainContent(); loadActiveDocPreview(); return; }
    const mlTab = t.closest('[data-ml-tab]');
    if (mlTab) { state.mlTab = mlTab.dataset.mlTab; updateMainContent(); return; }
    const selModelRow = t.closest('[data-select-model]');
    if (selModelRow && !t.closest('button')) { state.selectedModelId = Number(selModelRow.dataset.selectModel); updateMainContent(); return; }
    const setTab = t.closest('[data-set-tab]');
    if (setTab) { state.settingsTab = setTab.dataset.setTab; updateMainContent(); return; }

    const upBox = t.closest('[data-upload-key]');
    if (upBox && !t.closest('button') && !t.matches('input')) { upBox.querySelector('[data-wiz-file]')?.click(); return; }

    const diffBtn = t.closest('[data-view-diff]');
    if (diffBtn) {
      const payload = JSON.parse(diffBtn.dataset.viewDiff);
      openModal(`Audit State Diff — ${payload.action}`, `<div class="text-xs text-muted"><strong>Before State</strong><pre class="code-box">${esc(JSON.stringify(payload.before, null, 2))}</pre></div><div class="text-xs text-muted mt-12"><strong>After State</strong><pre class="code-box">${esc(JSON.stringify(payload.after, null, 2))}</pre></div>`);
      return;
    }

    // Immutable Case Decision (with confirmModal on AI Override or Reject!)
    const decBtn = t.closest('[data-decision]');
    if (decBtn && state.activeCase) {
      const newStatus = decBtn.dataset.decision;
      const just = (document.getElementById('decisionJustInput')?.value || '').trim();
      const isOverride = (state.activeCase.classification === 'HIGH_RISK' && newStatus === 'VERIFIED') || (state.activeCase.classification === 'LOW_RISK' && newStatus === 'REJECTED');
      const submitDecision = async () => {
        try {
          await apiJson(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/decisions`, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status: newStatus, justification: just }),
          });
          toast(`Decision '${humanize(newStatus)}' recorded in immutable history.`, 'ok');
          await loadViewData('case-detail');
        } catch (err) { toast(err.message, 'err'); }
      };
      if (isOverride || newStatus === 'REJECTED') {
        confirmModal({
          title: isOverride ? 'Confirm AI Assessment Override' : 'Confirm Case Rejection',
          message: isOverride
            ? `You are overriding the AI baseline (${state.activeCase.classification}) with '${humanize(newStatus)}'. This action is permanently recorded in the audit ledger.`
            : `Record disposition '${humanize(newStatus)}' with your documented justification?`,
          confirmLabel: isOverride ? 'Record Override' : 'Confirm Reject',
          variant: isOverride ? 'brass' : 'danger',
          onConfirm: submitDecision,
        });
      } else {
        submitDecision();
      }
      return;
    }

    // ML Actions
    const actModel = t.closest('[data-activate-model]');
    if (actModel) {
      confirmModal({
        title: 'Activate ML Model',
        message: `Promote candidate model ${actModel.dataset.modelVer} to active advisory inference? The current active model will be retired.`,
        confirmLabel: 'Activate Model', variant: 'safe',
        onConfirm: async () => {
          try {
            const res = await apiJson(`/api/v1/training/models/${actModel.dataset.activateModel}/activate`, { method: 'POST' });
            toast(res.message, 'ok'); await loadViewData('ml');
          } catch (err) { toast(err.message, 'err'); }
        },
      });
      return;
    }
    const rbModel = t.closest('[data-rollback-model]');
    if (rbModel) {
      confirmModal({
        title: 'Rollback Active Model',
        message: `Roll back ${rbModel.dataset.modelVer} to the most recently retired model?`,
        confirmLabel: 'Rollback', variant: 'brass',
        onConfirm: async () => {
          try {
            await apiJson(`/api/v1/training/models/${rbModel.dataset.rollbackModel}/rollback`, { method: 'POST' });
            toast('Rolled back to previous retired model.', 'ok'); await loadViewData('ml');
          } catch (err) { toast(err.message, 'err'); }
        },
      });
      return;
    }
    const revSample = t.closest('[data-review-sample]');
    if (revSample) {
      const sid = revSample.dataset.reviewSample;
      openModal(`Review Learning Sample #${sid}`, `
        <div class="sx-field"><label class="sx-label">Human Ground-Truth Label</label>
          <select class="sx-select" id="mlRevLabel"><option value="VERIFIED">VERIFIED</option><option value="HIGH_RISK">HIGH_RISK</option><option value="MISMATCH_DETECTED">MISMATCH_DETECTED</option><option value="REVIEW_REQUIRED">REVIEW_REQUIRED</option></select>
        </div>
        <div class="sx-field"><label class="sx-label">Reviewer Notes</label><textarea class="sx-textarea" id="mlRevNotes" rows="3" placeholder="Basis for label assignment…"></textarea></div>
        ${can('manage_models') ? `<label class="flex items-center gap-8 text-sm"><input type="checkbox" id="mlRevValidate"> Validate immediately for training eligibility</label>` : ''}
      `, `<button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="close-modal">Cancel</button><button class="sx-btn sx-btn-primary sx-btn-sm" id="mlRevSaveBtn" data-sid="${sid}">Save Review</button>`);
      document.getElementById('mlRevSaveBtn').onclick = async () => {
        try {
          await apiJson(`/api/v1/learning-samples/${sid}/review`, {
            method: 'PATCH', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              label: document.getElementById('mlRevLabel').value,
              notes: document.getElementById('mlRevNotes').value.trim() || null,
              validate_immediately: !!document.getElementById('mlRevValidate')?.checked,
            }),
          });
          closeModal(); toast(`Sample #${sid} reviewed.`, 'ok'); await loadViewData('ml');
        } catch (err) { toast(err.message, 'err'); }
      };
      return;
    }
    const valSample = t.closest('[data-validate-sample]');
    if (valSample) {
      try {
        await apiJson(`/api/v1/learning-samples/${valSample.dataset.validateSample}/validate`, {
          method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ approved: true }),
        });
        toast('Sample validated for ML training.', 'ok'); await loadViewData('ml');
      } catch (err) { toast(err.message, 'err'); }
      return;
    }

    // User Management
    const editUserBtn = t.closest('[data-edit-user]');
    if (editUserBtn) {
      const u = JSON.parse(editUserBtn.dataset.editUser);
      openModal(`Edit Account — ${u.username}`, `
        <div class="sx-grid-2"><div class="sx-field"><label class="sx-label">Full Name</label><input class="sx-input" id="euName" value="${esc(u.name)}"></div><div class="sx-field"><label class="sx-label">Role</label><select class="sx-select" id="euRole">${['Administrator', 'Analyst', 'Reviewer', 'Auditor'].map((r) => `<option ${u.role === r ? 'selected' : ''}>${r}</option>`).join('')}</select></div></div>
        <div class="sx-field"><label class="sx-label">Email</label><input class="sx-input" type="email" id="euEmail" value="${esc(u.email || '')}"></div>
        <div class="sx-field"><label class="sx-label">Reset Password (leave blank to keep unchanged)</label><input class="sx-input" type="password" id="euPass" placeholder="8+ chars, letters & digits"></div>
      `, `<button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="close-modal">Cancel</button><button class="sx-btn sx-btn-primary sx-btn-sm" id="euSaveBtn">Save Changes</button>`);
      document.getElementById('euSaveBtn').onclick = async () => {
        const body = { name: document.getElementById('euName').value.trim(), email: document.getElementById('euEmail').value.trim(), role: document.getElementById('euRole').value };
        const pw = document.getElementById('euPass').value;
        if (pw) body.password = pw;
        try {
          await apiJson(`/api/v1/users/${u.id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
          closeModal(); toast('Account updated and audited.', 'ok'); await loadViewData('settings');
        } catch (err) { toast(err.message, 'err'); }
      };
      return;
    }
    const toggleUser = t.closest('[data-toggle-user]');
    if (toggleUser) {
      const uid = toggleUser.dataset.toggleUser;
      const active = toggleUser.dataset.userActive === 'true';
      confirmModal({
        title: active ? 'Disable User Account' : 'Enable User Account',
        message: active ? `Disable ${toggleUser.dataset.userName} and revoke all active sessions?` : `Re-enable ${toggleUser.dataset.userName}?`,
        confirmLabel: active ? 'Disable Account' : 'Enable Account', variant: active ? 'danger' : 'safe',
        onConfirm: async () => {
          try {
            await apiJson(`/api/v1/users/${uid}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ is_active: !active }) });
            toast(`Account ${active ? 'disabled' : 'enabled'}.`, 'ok'); await loadViewData('settings');
          } catch (err) { toast(err.message, 'err'); }
        },
      });
      return;
    }
    const revSess = t.closest('[data-revoke-session]');
    if (revSess) {
      confirmModal({
        title: 'Revoke Session',
        message: 'Revoke this active session immediately? That device will be required to sign in again.',
        confirmLabel: 'Revoke', variant: 'danger',
        onConfirm: async () => {
          await apiFetch(`/api/v1/auth/sessions/${revSess.dataset.revokeSession}`, { method: 'DELETE' });
          toast('Session revoked.', 'ok'); await loadViewData('settings');
        },
      });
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
    else if (action === 'logout') { await apiFetch('/api/v1/auth/logout', { method: 'POST' }).catch(() => {}); forceClearSession(); render(); toast('Signed out securely.', 'ok'); }
    else if (action === 'clear-case-filters') {
      state.caseFilters = { q: '', classification: 'All', case_status: 'All', doc_type: 'All', priority: 'All', data_source: 'all', duplicate_only: false, assigned_to_me: false, date_from: '', date_to: '', sort_by: 'created_at', sort_dir: 'desc', page: 1, page_size: 15 };
      render(); loadCasesOnly();
    } else if (action === 'save-view') {
      openModal('Save Current Filter View', `<div class="sx-field"><label class="sx-label">View Name</label><input class="sx-input" id="newViewName" placeholder="e.g. Urgent High-Risk Queue"></div>`, `<button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="close-modal">Cancel</button><button class="sx-btn sx-btn-primary sx-btn-sm" data-action="confirm-save-view">Save View</button>`);
    } else if (action === 'confirm-save-view') {
      const name = (document.getElementById('newViewName')?.value || '').trim();
      if (!name) return toast('Enter a view name.', 'warn');
      await apiJson('/api/v1/saved-views', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, filters: state.caseFilters }) });
      closeModal(); loadSavedViews(); toast('Saved view created.', 'ok');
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
    else if (action === 'reset-doc-view') { state.docZoom = 1; state.docRotate = 0; const img = document.getElementById('viewerImg'); if (img) img.style.transform = 'scale(1) rotate(0deg)'; }
    else if (action === 'upload-evidence' && state.activeCase) {
      const fi = document.getElementById('evidenceFileInput');
      if (!fi?.files?.[0]) return toast('Select an evidence file first.', 'warn');
      const fd = new FormData();
      fd.append('file', fi.files[0]); fd.append('note', document.getElementById('evidenceNoteInput')?.value || '');
      try {
        await apiJson(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/evidence`, { method: 'POST', body: fd });
        toast('Evidence attached and hashed.', 'ok'); await loadViewData('case-detail');
      } catch (err) { toast(err.message, 'err'); }
    } else if (action === 'add-case-note' && state.activeCase) {
      const note = (document.getElementById('caseQuickNoteInput')?.value || '').trim();
      if (!note) return toast('Enter a note first.', 'warn');
      try {
        await apiJson(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/notes`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ note }) });
        toast('Note recorded in audit history.', 'ok'); await loadViewData('case-detail');
      } catch (err) { toast(err.message, 'err'); }
    } else if (action === 'recheck-source' && state.activeCase) {
      try {
        const res = await apiJson(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/verify-source`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({}),
        });
        toast(`Authorized source status: ${humanize(res.authorized_source?.status || 'NOT_CONFIGURED')}`, 'info');
        await loadViewData('case-detail');
      } catch (err) { toast(err.message, 'err'); }
    } else if (action === 'edit-ocr-fields' && state.activeCase) {
      const c = state.activeCase;
      const ef = c.extracted_fields || {};
      const editable = [
        ['name', 'Full Name'],
        ['date_of_birth', 'Date of Birth'],
        ['document_number', 'Document Number'],
        ['issue_date', 'Issue Date'],
        ['expiry_date', 'Expiry Date'],
        ['address', 'Address'],
      ];
      const host = document.getElementById('modalHost');
      if (host) {
        host.innerHTML = `<div class="sx-modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="ocrEditTitle">
          <div class="sx-modal" style="max-width:520px">
            <div class="sx-modal-head">
              <strong id="ocrEditTitle" class="sx-h2">Correct Extracted Fields</strong>
              <button type="button" class="sx-btn sx-btn-ghost sx-btn-icon" id="ocrEditClose" aria-label="Close">${icon('x', 16)}</button>
            </div>
            <div class="sx-modal-body">
              <p class="text-xs text-muted mb-12">Corrections are marked <strong>Manual</strong> (never fabricated OCR confidence) and logged immutably to the audit trail.</p>
              ${editable.map(([k, lbl]) => `<div class="sx-field"><label class="sx-label">${esc(lbl)}</label><input class="sx-input" data-ocr-edit="${k}" value="${esc(ef[k] || '')}"></div>`).join('')}
              <div class="sx-field"><label class="sx-label">Reason for Correction (required)</label><input class="sx-input" id="ocrEditReason" placeholder="e.g. Verified directly from high-res original scan"></div>
            </div>
            <div class="sx-modal-foot">
              <button type="button" class="sx-btn sx-btn-secondary sx-btn-sm" id="ocrEditCancel">Cancel</button>
              <button type="button" class="sx-btn sx-btn-primary sx-btn-sm" id="ocrEditSave">Save &amp; Audit</button>
            </div>
          </div>
        </div>`;
        const close = () => { host.innerHTML = ''; };
        document.getElementById('ocrEditClose').onclick = close;
        document.getElementById('ocrEditCancel').onclick = close;
        document.getElementById('ocrEditSave').onclick = async () => {
          const reason = (document.getElementById('ocrEditReason')?.value || '').trim();
          if (reason.length < 5) return toast('Enter a reason (at least 5 characters).', 'warn');
          const fields = {};
          host.querySelectorAll('[data-ocr-edit]').forEach((inp) => {
            const k = inp.dataset.ocrEdit;
            const v = inp.value.trim();
            if (v !== String(ef[k] || '').trim()) fields[k] = v || null;
          });
          if (!Object.keys(fields).length) return toast('No field values changed.', 'info');
          try {
            const res = await apiJson(`/api/v1/cases/${encodeURIComponent(c.request_id)}/fields`, {
              method: 'PATCH',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ fields, reason }),
            });
            close();
            toast(res.message || 'Fields updated.', 'ok');
            await loadViewData('case-detail');
          } catch (err) { toast(err.message, 'err'); }
        };
      }
    } else if (action === 'anonymize-case') {
      const cid = (document.getElementById('anonymizeCaseId')?.value || document.getElementById('anonymizeCaseSelect')?.value || '').trim();
      if (!cid) return toast('Select a case or enter a Case Request ID.', 'warn');
      confirmModal({
        title: 'Confirm Right-to-Erasure Anonymization',
        message: `Permanently purge stored document files and anonymize applicant PII for case ${cid}? The SHA-256 audit fingerprint remains intact. This cannot be undone.`,
        confirmLabel: 'Anonymize Permanently', variant: 'danger',
        onConfirm: async () => {
          try {
            const res = await apiJson(`/api/v1/cases/${encodeURIComponent(cid)}/anonymize`, { method: 'POST' });
            toast(`${res.message} (${res.deleted_files} file(s) purged).`, 'ok'); await loadViewData('settings');
          } catch (err) { toast(err.message, 'err'); }
        },
      });
    } else if (action === 'save-priority' && state.activeCase) {
      const p = document.getElementById('casePrioritySel').value;
      await apiJson(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/priority`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ priority: p }) });
      toast(`Priority updated to ${p}.`, 'ok'); await loadViewData('case-detail');
    } else if (action === 'save-assign' && state.activeCase) {
      const val = document.getElementById('caseAssignSel').value;
      await apiJson(`/api/v1/cases/${encodeURIComponent(state.activeCase.request_id)}/assign`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ reviewer_user_id: val ? Number(val) : null }) });
      toast('Reviewer assignment saved.', 'ok'); await loadViewData('case-detail');
    } else if (action === 'verify-audit') {
      state.auditVerifyReport = await apiJson('/api/v1/audit/verify');
      updateMainContent(); toast(`Audit check: ${state.auditVerifyReport.overall_status}`, state.auditVerifyReport.valid ? 'ok' : 'err');
    } else if (action === 'backup-audit') {
      confirmModal({
        title: 'Create Independent Audit Backup',
        message: 'Generate a checksummed JSONL snapshot and update the latest tamper-detection anchor?',
        confirmLabel: 'Create Backup', variant: 'primary',
        onConfirm: async () => {
          const res = await apiJson('/api/v1/audit/backup', { method: 'POST' });
          toast(`Audit backup ${res.manifest.backup_id} created.`, 'ok'); await loadViewData('audit');
        },
      });
    } else if (action === 'train-model') {
      try {
        const res = await apiJson('/api/v1/training/run', { method: 'POST' });
        toast(`Trained candidate ${res.version} (${res.algorithm}).`, 'ok'); await loadViewData('ml');
      } catch (err) { toast(err.message, 'err'); }
    } else if (action === 'save-settings') {
      const payload = {};
      const st = document.getElementById('setSessionTimeout'); if (st) payload.session_timeout_minutes = Number(st.value);
      const rd = document.getElementById('setRetentionDays'); if (rd) payload.retention_days = Number(rd.value);
      const ae = document.getElementById('setAnonExports'); if (ae) payload.anonymize_exports = ae.checked;
      const cr = document.getElementById('setConsentReq'); if (cr) payload.consent_required = cr.checked;
      const oj = document.getElementById('setOverrideJust'); if (oj) payload.require_justification_on_override = oj.checked;
      await apiJson('/api/v1/settings', { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ settings: payload }) });
      toast('Settings saved and audited.', 'ok'); await loadViewData('settings');
    } else if (action === 'open-create-user') {
      openModal('Provision Authorized Account', `
        <div class="sx-grid-2"><div class="sx-field"><label class="sx-label">Full Name</label><input class="sx-input" id="nuName"></div><div class="sx-field"><label class="sx-label">Username</label><input class="sx-input" id="nuUser"></div></div>
        <div class="sx-grid-2"><div class="sx-field"><label class="sx-label">Email</label><input class="sx-input" type="email" id="nuEmail"></div><div class="sx-field"><label class="sx-label">Role</label><select class="sx-select" id="nuRole"><option>Analyst</option><option>Reviewer</option><option>Auditor</option><option>Administrator</option></select></div></div>
        <div class="sx-field"><label class="sx-label">Initial Password (8+ chars, letters &amp; digits)</label><input class="sx-input" type="password" id="nuPass"></div>
      `, `<button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="close-modal">Cancel</button><button class="sx-btn sx-btn-primary sx-btn-sm" data-action="confirm-create-user">Create Account</button>`);
    } else if (action === 'confirm-create-user') {
      try {
        await apiJson('/api/v1/users', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: document.getElementById('nuName').value.trim(), username: document.getElementById('nuUser').value.trim(), email: document.getElementById('nuEmail').value.trim(), role: document.getElementById('nuRole').value, password: document.getElementById('nuPass').value }),
        });
        closeModal(); toast('Account provisioned.', 'ok'); await loadViewData('settings');
      } catch (err) { toast(err.message, 'err'); }
    } else if (action === 'open-pw-reset') {
      openModal('Password Recovery (2-Step)', `
        <p class="text-sm text-muted" style="margin-top:0">Step 1: Request a recovery token using your username or email. Step 2: Confirm with the token and a new password.</p>
        <div class="sx-field"><label class="sx-label">Username or Email</label><div class="flex gap-8"><input class="sx-input" id="pwResetIdent"><button type="button" class="sx-btn sx-btn-secondary sx-btn-sm" data-action="submit-pw-reset">Request Token</button></div></div>
        <div id="pwResetMsg" class="mb-12"></div>
        <hr class="sx-divider">
        <div class="sx-field"><label class="sx-label">Recovery Token</label><input class="sx-input sx-mono" id="pwResetToken" placeholder="Paste recovery token"></div>
        <div class="sx-field"><label class="sx-label">New Password (8+ chars, letters &amp; digits)</label><input class="sx-input" type="password" id="pwResetNewPass" placeholder="Enter new password"></div>
        <div id="pwConfirmMsg"></div>
      `, `<button class="sx-btn sx-btn-secondary sx-btn-sm" data-action="close-modal">Close</button><button class="sx-btn sx-btn-primary sx-btn-sm" data-action="confirm-pw-reset">Update Password</button>`);
    } else if (action === 'submit-pw-reset') {
      const ident = document.getElementById('pwResetIdent').value.trim();
      if (!ident) return;
      const resp = await fetch('/api/v1/auth/password-reset/request', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ identifier: ident }) });
      const data = await resp.json();
      document.getElementById('pwResetMsg').innerHTML = alert(data.message + (data.dev_reset_token ? ` (Dev token copied into box below)` : ''), { variant: 'info' });
      if (data.dev_reset_token) document.getElementById('pwResetToken').value = data.dev_reset_token;
    } else if (action === 'confirm-pw-reset') {
      const tok = document.getElementById('pwResetToken').value.trim();
      const np = document.getElementById('pwResetNewPass').value;
      const resp = await fetch('/api/v1/auth/password-reset/confirm', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: tok, new_password: np }) });
      const data = await resp.json();
      document.getElementById('pwConfirmMsg').innerHTML = alert(data.message || data.detail || 'Error', { variant: resp.ok ? 'safe' : 'danger' });
      if (resp.ok) toast('Password updated. Please sign in.', 'ok');
    } else if (action === 'reset-wizard') {
      state.wizard = freshWizard(); updateMainContent();
    } else if (action === 'open-camera') {
      openCameraModal();
    } else if (action === 'wiz-submit') {
      submitScreeningWizard();
    }
  });

  // Login submit
  document.addEventListener('submit', async (e) => {
    if (e.target.id !== 'loginForm') return;
    e.preventDefault();
    const errBox = document.getElementById('loginError');
    const btn = document.getElementById('loginSubmitBtn');
    errBox.classList.add('hidden');
    btn.disabled = true;
    try {
      const resp = await fetch('/api/v1/auth/login', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: document.getElementById('loginUser').value.trim(), password: document.getElementById('loginPass').value }),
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
      render(); loadViewData('dashboard');
      toast(`Welcome back, ${state.user.name.split(' ')[0]}.`, 'ok');
    } catch (err) {
      errBox.innerHTML = alert(err.message, { variant: 'danger' });
      errBox.classList.remove('hidden');
    } finally {
      btn.disabled = false;
    }
  });

  // Wizard submit button delegation
  document.addEventListener('click', (e) => {
    if (e.target.id === 'wizSubmitBtn') submitScreeningWizard();
  });

  async function submitScreeningWizard() {
    const w = state.wizard;
    if (!w?.files?.idFront?.file) return toast('Please upload the primary identity document.', 'err');
    captureWizardFields();
    if (!w.consent) return toast('Applicant consent must be recorded before screening.', 'warn');
    w.submitting = true; updateMainContent();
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
      w.result = res; w.step = 2; w.submitting = false;
      toast('Screening completed successfully.', 'ok');
      updateMainContent(); loadNotifications();
    } catch (err) {
      w.submitting = false; toast(err.message, 'err'); updateMainContent();
    }
  }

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

  document.addEventListener('change', (e) => {
    const t = e.target;
    if (t.matches('[data-wiz-file]')) {
      const key = t.dataset.wizFile;
      const file = t.files?.[0];
      if (!file || !state.wizard) return;
      captureWizardFields();
      const sizeLabel = file.size > 1048576 ? (file.size / 1048576).toFixed(1) + ' MB' : Math.round(file.size / 1024) + ' KB';
      state.wizard.files[key] = { file, name: file.name, sizeLabel, previewUrl: file.type.startsWith('image/') ? URL.createObjectURL(file) : null };
      updateMainContent();
    } else if (t.id === 'wizDocType') {
      captureWizardFields(); updateMainContent();
    } else if (t.id === 'dashRangeSelect') {
      state.dashRange = t.value; loadViewData('dashboard');
    } else if (t.id === 'dashSourceSelect') {
      state.dashSource = t.value; loadViewData('dashboard');
    } else if (['cfClass', 'cfStatus', 'cfDoc', 'cfPrio', 'cfSource', 'cfDup', 'cfMine', 'cfFrom', 'cfTo'].includes(t.id)) {
      state.caseFilters.classification = document.getElementById('cfClass').value;
      state.caseFilters.case_status = document.getElementById('cfStatus').value;
      state.caseFilters.doc_type = document.getElementById('cfDoc').value;
      state.caseFilters.priority = document.getElementById('cfPrio').value;
      state.caseFilters.data_source = document.getElementById('cfSource').value;
      state.caseFilters.duplicate_only = document.getElementById('cfDup').checked;
      state.caseFilters.assigned_to_me = document.getElementById('cfMine')?.checked || false;
      state.caseFilters.date_from = document.getElementById('cfFrom')?.value || '';
      state.caseFilters.date_to = document.getElementById('cfTo')?.value || '';
      state.caseFilters.page = 1;
      loadCasesOnly();
    } else if (['afAction', 'afRole', 'afResult'].includes(t.id)) {
      state.auditFilters.action = document.getElementById('afAction').value;
      state.auditFilters.actor_role = document.getElementById('afRole').value;
      state.auditFilters.result = document.getElementById('afResult')?.value || 'All';
      state.auditFilters.page = 1;
      loadAuditOnly();
    }
  });

  document.addEventListener('input', (e) => {
    const t = e.target;
    if (t.id === 'caseSearchInput') {
      state.caseFilters.q = t.value; state.caseFilters.page = 1;
      clearTimeout(caseSearchTimer); caseSearchTimer = setTimeout(loadCasesOnly, 240);
    } else if (t.id === 'wizIdNum' && state.wizard) {
      const hint = docNumberHint(state.wizard.docType, t.value);
      const el = document.getElementById('wizIdHint');
      if (el) { el.className = `format-hint ${hint.cls}`; el.textContent = hint.text; }
    } else if (t.id === 'auditSearchInput') {
      state.auditFilters.q = t.value; state.auditFilters.page = 1;
      clearTimeout(auditSearchTimer); auditSearchTimer = setTimeout(loadAuditOnly, 240);
    }
  });

  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault(); document.getElementById('globalSearchInput')?.focus();
    } else if (e.key === 'Enter' && e.target.id === 'globalSearchInput') {
      navigate('cases', { caseFilters: { q: e.target.value.trim(), page: 1 } });
    } else if (e.key === 'Escape' && (state.userMenuOpen || state.notifOpen)) {
      state.userMenuOpen = false; state.notifOpen = false; render();
    }
  });

  async function openCameraModal() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' }, audio: false });
      openModal('Capture Selfie Photo', `<video id="camVideo" autoplay playsinline style="width:100%;border-radius:var(--sx-r-md);background:#182E23"></video>`, `<button class="sx-btn sx-btn-secondary sx-btn-sm" id="camCancel">Cancel</button><button class="sx-btn sx-btn-primary sx-btn-sm" id="camSnap">Capture Photo</button>`);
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
          closeModal(); updateMainContent();
        }, 'image/jpeg', 0.92);
      };
    } catch (_) { toast('Camera permission denied or unavailable on this device.', 'warn'); }
  }

  async function init() {
    try {
      const [pub, hlth] = await Promise.all([
        fetch('/api/v1/system/public-info').then((r) => r.json()),
        fetch('/api/v1/health').then((r) => r.json()).catch(() => ({ status: 'degraded' })),
      ]);
      state.publicInfo = pub;
      state.healthStatus = hlth.status || 'degraded';
    } catch (_) { state.healthStatus = 'degraded'; }

    if (state.token) {
      try {
        const me = await apiJson('/api/v1/auth/me');
        state.user = me.user;
        state.permissions = me.permissions || {};
        state.roleMatrix = me.role_matrix || {};
      } catch (_) { forceClearSession(); }
    }
    render();
    if (state.user) loadViewData('dashboard');
  }

  init();
})();
