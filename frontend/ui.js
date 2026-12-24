/* =========================================================================
   ShieldX 2.0 — VEIL Reusable UI Component Primitives (`window.ShieldXUI`)
   Pass 1 Foundation — provides uniform Lucide-style line icons, token-aware
   chart palette, accessible badges, cards, alerts, empty states, skeletons,
   copy chips, risk gauges, coverage meters, tooltips, and confirm dialogs.
   ========================================================================= */
(function (global) {
  'use strict';

  function esc(val) {
    return (val == null ? '' : String(val)).replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[c]));
  }

  function svg(paths, size = 16) {
    return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
  }

  let _brandSeq = 0;
  // Uniform Lucide-style line icon library
  const ICONS = {
    brand: (size = 34) => {
      const uid = ++_brandSeq;
      return `<svg width="${size}" height="${size}" viewBox="0 0 44 44" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="sxBg${uid}" x1="4" y1="2" x2="40" y2="42" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#3A6968"/>
          <stop offset="0.55" stop-color="#294D50"/>
          <stop offset="1" stop-color="#1C363A"/>
        </linearGradient>
        <linearGradient id="sxFacetL${uid}" x1="12" y1="10" x2="22" y2="34" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#B9D0E6" stop-opacity="0.92"/>
          <stop offset="1" stop-color="#7EA6A4" stop-opacity="0.72"/>
        </linearGradient>
        <linearGradient id="sxFacetR${uid}" x1="32" y1="10" x2="22" y2="34" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#DCE8F4" stop-opacity="0.96"/>
          <stop offset="1" stop-color="#8FA1CF" stop-opacity="0.8"/>
        </linearGradient>
      </defs>
      <rect width="44" height="44" rx="11" fill="url(#sxBg${uid})"/>
      <rect x="0.75" y="0.75" width="42.5" height="42.5" rx="10.25" stroke="#B6CCE0" stroke-opacity="0.28" stroke-width="1"/>
      <path d="M22 7.2 33.4 12v8.8c0 7.5-4.9 13.4-11.4 15.6C15.5 34.2 10.6 28.3 10.6 20.8V12L22 7.2Z" stroke="#C6D9EA" stroke-opacity="0.9" stroke-width="1.4" stroke-linejoin="round"/>
      <path d="M22 10.4 13.6 14v6.4c0 5.4 3.4 9.7 8.4 11.7V10.4Z" fill="url(#sxFacetL${uid})" fill-opacity="0.22"/>
      <path d="M22 10.4 30.4 14v6.4c0 5.4-3.4 9.7-8.4 11.7V10.4Z" fill="url(#sxFacetR${uid})" fill-opacity="0.16"/>
      <path d="M16.8 16.5 27.2 26.9M27.2 16.5 16.8 26.9" stroke="#E4EEF7" stroke-width="2" stroke-linecap="round"/>
      <path d="M22 18.2 25.5 21.7 22 25.2 18.5 21.7 22 18.2Z" fill="#1D3348" stroke="#C9AD75" stroke-width="1.4" stroke-linejoin="round"/>
      <circle cx="22" cy="21.7" r="1.35" fill="#DFC793"/>
    </svg>`;
    },
    dashboard: (s) => svg('<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>', s),
    scan: (s) => svg('<path d="M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2"/><line x1="3" y1="12" x2="21" y2="12"/>', s),
    cases: (s) => svg('<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z"/>', s),
    analytics: (s) => svg('<path d="M3 3v18h18"/><path d="M7 16v-4M12 16V8M17 16v-6"/>', s),
    audit: (s) => svg('<path d="M9 3h6l1 3H8l1-3Z"/><rect x="4" y="6" width="16" height="15" rx="2"/><line x1="8" y1="11" x2="16" y2="11"/><line x1="8" y1="15" x2="13" y2="15"/>', s),
    ml: (s) => svg('<circle cx="12" cy="12" r="3"/><circle cx="19" cy="5" r="2"/><circle cx="5" cy="5" r="2"/><circle cx="19" cy="19" r="2"/><circle cx="5" cy="19" r="2"/><path d="M14.2 9.8 17.6 6.4M9.8 9.8 6.4 6.4M14.2 14.2l3.4 3.4M9.8 14.2l-3.4 3.4"/>', s),
    settings: (s) => svg('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 0 1-4 0v-.1a1.7 1.7 0 0 0-1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 0 1 0-4h.1a1.7 1.7 0 0 0 1.5-1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 0 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9V9c.2.7.8 1.2 1.5 1.2H21a2 2 0 0 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"/>', s),
    shield: (s) => svg('<path d="M12 3 4 6v6c0 5 3.4 8.4 8 9 4.6-.6 8-4 8-9V6l-8-3Z"/><path d="m9 12 2 2 4-4"/>', s),
    search: (s) => svg('<circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>', s),
    bell: (s) => svg('<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/>', s),
    menu: (s) => svg('<line x1="4" y1="6" x2="20" y2="6"/><line x1="4" y1="12" x2="20" y2="12"/><line x1="4" y1="18" x2="20" y2="18"/>', s),
    check: (s) => svg('<polyline points="20 6 9 17 4 12"/>', s),
    x: (s) => svg('<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>', s),
    alert: (s) => svg('<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.86 1.8 18a1.6 1.6 0 0 0 1.4 2.4h17.6a1.6 1.6 0 0 0 1.4-2.4L13.7 3.86a1.6 1.6 0 0 0-2.8 0Z"/>', s),
    info: (s) => svg('<circle cx="12" cy="12" r="9"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>', s),
    download: (s) => svg('<path d="M12 3v12"/><polyline points="7 10 12 15 17 10"/><path d="M4 19h16"/>', s),
    upload: (s) => svg('<path d="M12 15V3"/><polyline points="7 8 12 3 17 8"/><path d="M4 19h16"/>', s),
    lock: (s) => svg('<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>', s),
    copy: (s) => svg('<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>', s),
    plus: (s) => svg('<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>', s),
    back: (s) => svg('<polyline points="15 18 9 12 15 6"/>', s),
    chevRight: (s) => svg('<polyline points="9 18 15 12 9 6"/>', s),
    refresh: (s) => svg('<path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/>', s),
    fileText: (s) => svg('<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6M8 13h8M8 17h5"/>', s),
    user: (s) => svg('<circle cx="12" cy="8" r="4"/><path d="M4 20c1.6-3.8 4.4-5.5 8-5.5s6.4 1.7 8 5.5"/>', s),
    logout: (s) => svg('<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>', s),
    zoomIn: (s) => svg('<circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="11" y1="8" x2="11" y2="14"/><line x1="8" y1="11" x2="14" y2="11"/>', s),
    zoomOut: (s) => svg('<circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="8" y1="11" x2="14" y2="11"/>', s),
    rotate: (s) => svg('<path d="M21 2v6h-6"/><path d="M21 13a9 9 0 1 1-3-6.7L21 8"/>', s),
    filter: (s) => svg('<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/>', s),
    eye: (s) => svg('<path d="M2 12s3.8-7 10-7 10 7 10 7-3.8 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>', s),
    edit: (s) => svg('<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 1 1 3 3L7 19l-4 1 1-4 12.5-12.5Z"/>', s),
    clock: (s) => svg('<circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15 14"/>', s),
    database: (s) => svg('<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.7 4 3 9 3s9-1.3 9-3V5"/><path d="M3 12c0 1.7 4 3 9 3s9-1.3 9-3"/>', s),
    layers: (s) => svg('<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>', s),
    key: (s) => svg('<circle cx="7.5" cy="15.5" r="4.5"/><path d="m21 2-9.6 9.6M15.5 7.5l3 3"/>', s),
  };

  function icon(name, size = 16) {
    const fn = ICONS[name];
    return typeof fn === 'function' ? fn(size) : '';
  }

  function token(name, fallback = '') {
    try {
      const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
      return v || fallback;
    } catch (_) {
      return fallback;
    }
  }

  function chartPalette() {
    const categories = [
      token('--sx-cat-blue', '#4B6588'),
      token('--sx-cat-sage', '#6C9087'),
      token('--sx-cat-forest', '#2B5752'),
      token('--sx-cat-teal', '#3B7379'),
      token('--sx-cat-lavender', '#746E94'),
      token('--sx-cat-brass', '#A28550'),
      token('--sx-cat-slate', '#56687A'),
      token('--sx-cat-clay', '#8F6D5C'),
    ];
    return {
      forest: token('--veil-forest', '#2B5752'),
      periwinkle: token('--sx-periwinkle', '#4B6588'),
      sage: token('--veil-sage', '#89A59E'),
      sageLight: token('--veil-sage-light', '#C6D7DA'),
      surface: token('--veil-surface', '#D8E2E6'),
      brass: token('--veil-brass', '#AA8F5B'),
      teal: token('--sx-cat-teal', '#3B7379'),
      lavender: token('--sx-cat-lavender', '#746E94'),
      safe: token('--sx-safe', '#26604F'),
      warn: token('--sx-warn', '#765B29'),
      danger: token('--sx-danger', '#883A40'),
      info: token('--sx-info', '#2D536B'),
      insufficient: token('--sx-neutral-status', '#4D4D73'),
      border: token('--veil-border', '#AFC1C8'),
      muted: token('--veil-muted', '#425961'),
      categories,
    };
  }

  const DOC_CATEGORY_COLOR_INDEX = {
    'aadhaar card': 0,
    'aadhaar': 0,
    'pan card': 1,
    'pan': 1,
    'passport': 2,
    "driver's license": 3,
    'driving license': 3,
    'voter id': 4,
    'visa': 5,
    'residence permit': 6,
    'identity document': 6,
    'unspecified': 7,
  };

  function docCategoryColor(category, palette = null, fallbackIdx = 0) {
    const p = palette || chartPalette();
    const list = p.categories || [p.periwinkle, p.sage, p.forest, p.teal, p.lavender, p.brass];
    const key = String(category || '').trim().toLowerCase().replace(/\u2019/g, "'");
    if (key in DOC_CATEGORY_COLOR_INDEX) {
      return list[DOC_CATEGORY_COLOR_INDEX[key] % list.length];
    }
    if (key) {
      let h = 0;
      for (let i = 0; i < key.length; i += 1) h = (h * 31 + key.charCodeAt(i)) >>> 0;
      return list[h % list.length];
    }
    return list[fallbackIdx % list.length];
  }

  function badge(label, variant = 'neutral') {
    return `<span class="sx-badge sx-badge-${esc(variant)}">${esc(label)}</span>`;
  }

  function alert(message, { variant = 'info', iconName = null, title = null } = {}) {
    const ic = iconName || (variant === 'safe' ? 'check' : variant === 'danger' || variant === 'warn' ? 'alert' : 'info');
    return `<div class="sx-alert sx-alert-${esc(variant)}" role="status">
      <span style="flex-shrink:0;margin-top:1px">${icon(ic, 15)}</span>
      <div>${title ? `<strong>${esc(title)}</strong> ` : ''}${esc(message)}</div>
    </div>`;
  }

  function emptyState(message, { iconName = 'fileText', title = null, actionHtml = '' } = {}) {
    return `<div class="sx-empty">
      <div class="sx-empty-icon">${icon(iconName, 18)}</div>
      ${title ? `<strong style="color:var(--veil-ink);display:block;margin-bottom:4px">${esc(title)}</strong>` : ''}
      <div>${esc(message)}</div>
      ${actionHtml ? `<div style="margin-top:12px">${actionHtml}</div>` : ''}
    </div>`;
  }

  function skeletonRows(count = 4) {
    return Array.from({ length: count }, (_, i) => `
      <div class="sx-skeleton" style="width:${96 - (i % 3) * 14}%;margin-bottom:10px"></div>
    `).join('');
  }

  function copyChip(label, fullValue) {
    return `<button type="button" class="sx-copy" data-copy-text="${esc(fullValue)}" title="Copy to clipboard">
      ${icon('copy', 11)}<span>${esc(label)}</span>
    </button>`;
  }

  function tooltip(text, contentHtml) {
    return `<span class="sx-tooltip">${contentHtml}<span class="sx-tooltip-bubble" role="tooltip">${esc(text)}</span></span>`;
  }

  function statCard({ label, value, meta = '', foot = '', accent = 'var(--veil-forest)', color = 'var(--veil-ink)', attrs = '' }) {
    const clickable = attrs.includes('data-');
    return `<div class="sx-stat" style="--sx-stat-accent:${accent};--sx-stat-color:${color}" data-clickable="${clickable}" ${attrs}>
      <div class="sx-stat-label">${esc(label)}</div>
      ${meta ? `<div class="sx-stat-meta">${esc(meta)}</div>` : ''}
      <div class="sx-stat-value">${esc(value)}</div>
      ${foot ? `<div class="sx-stat-foot">${esc(foot)}</div>` : ''}
    </div>`;
  }

  function riskGauge(score, classification, size = 168) {
    const p = chartPalette();
    const clamped = Math.max(0, Math.min(100, Number(score) || 0));
    const cx = size / 2, cy = size * 0.52, r = size * 0.39;
    const pt = (a, rad) => [cx + rad * Math.cos(a), cy - rad * Math.sin(a)];
    const arc = (a0, a1) => {
      const [x0, y0] = pt(a0, r), [x1, y1] = pt(a1, r);
      return `M ${x0.toFixed(1)} ${y0.toFixed(1)} A ${r.toFixed(1)} ${r.toFixed(1)} 0 0 1 ${x1.toFixed(1)} ${y1.toFixed(1)}`;
    };
    const isInsuff = classification === 'INSUFFICIENT_EVIDENCE';
    const segs = isInsuff
      ? `<path d="${arc(Math.PI, 0)}" stroke="${p.insufficient}" stroke-width="11" fill="none" stroke-linecap="round" stroke-dasharray="6 5" opacity="0.78"/>`
      : `<path d="${arc(Math.PI, Math.PI * 0.72)}" stroke="${p.safe}" stroke-width="11" fill="none" stroke-linecap="round"/>
         <path d="${arc(Math.PI * 0.70, Math.PI * 0.35)}" stroke="${p.brass}" stroke-width="11" fill="none" stroke-linecap="round"/>
         <path d="${arc(Math.PI * 0.33, 0)}" stroke="${p.danger}" stroke-width="11" fill="none" stroke-linecap="round"/>`;
    const ang = Math.PI - (clamped / 100) * Math.PI;
    const [mx, my] = pt(ang, r);
    const valColor = isInsuff ? p.insufficient : classification === 'HIGH_RISK' ? p.danger : classification === 'REVIEW_REQUIRED' ? p.warn : p.safe;
    const ink = token('--veil-ink', '#16252A');
    const surface = token('--veil-surface', '#D8E2E6');
    return `<div style="display:flex;flex-direction:column;align-items:center">
      <svg viewBox="0 0 ${size} ${Math.round(size * 0.59)}" width="${size}" height="${Math.round(size * 0.59)}" role="img" aria-label="Risk assessment score ${isInsuff ? 'insufficient evidence' : clamped + ' out of 100'}">
        <path d="${arc(Math.PI, 0)}" stroke="rgba(22,37,42,0.08)" stroke-width="15" fill="none" stroke-linecap="round"/>
        ${segs}
        ${isInsuff ? '' : `<circle cx="${mx.toFixed(1)}" cy="${my.toFixed(1)}" r="7.5" fill="${surface}" stroke="${ink}" stroke-width="2.6"/>`}
        <text x="${cx}" y="${(cy - 6).toFixed(1)}" text-anchor="middle" font-family="Manrope, Inter, sans-serif" font-size="30" font-weight="700" fill="${valColor}">${isInsuff ? '—' : clamped}</text>
      </svg>
      <div class="sx-eyebrow" style="margin-top:-2px">${isInsuff ? 'Insufficient Evidence' : 'Risk Score / 100'}</div>
    </div>`;
  }

  function confirmModal({ title, message, confirmLabel = 'Confirm', variant = 'danger', onConfirm }) {
    const host = document.getElementById('modalHost');
    if (!host) return;
    host.innerHTML = `<div class="sx-modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="sxConfirmTitle">
      <div class="sx-modal" style="max-width:440px">
        <div class="sx-modal-head">
          <strong id="sxConfirmTitle" class="sx-h2">${esc(title)}</strong>
          <button type="button" class="sx-btn sx-btn-ghost sx-btn-icon" id="sxConfirmClose" aria-label="Close">${icon('x', 16)}</button>
        </div>
        <div class="sx-modal-body"><p style="margin:0;color:var(--veil-ink-soft);font-size:var(--sx-fs-sm);line-height:1.55">${esc(message)}</p></div>
        <div class="sx-modal-foot">
          <button type="button" class="sx-btn sx-btn-secondary sx-btn-sm" id="sxConfirmCancel">Cancel</button>
          <button type="button" class="sx-btn sx-btn-${esc(variant)} sx-btn-sm" id="sxConfirmOk">${esc(confirmLabel)}</button>
        </div>
      </div>
    </div>`;
    const close = () => {
      document.removeEventListener('keydown', onKey);
      host.innerHTML = '';
    };
    const onKey = (e) => { if (e.key === 'Escape') close(); };
    document.addEventListener('keydown', onKey);
    document.getElementById('sxConfirmClose').onclick = close;
    document.getElementById('sxConfirmCancel').onclick = close;
    document.getElementById('sxConfirmOk').onclick = async () => {
      close();
      if (typeof onConfirm === 'function') await onConfirm();
    };
  }

  function humanize(s) {
    return (s || '—').replace(/_/g, ' ');
  }

  function statusVariant(st) {
    const k = String(st || '').toUpperCase();
    if (['LOW_RISK', 'VERIFIED', 'VALIDATED', 'CLEAR', 'MATCH', 'FUZZY_MATCH', 'SUCCESS', 'GOOD', 'ACTIVE', 'IMPLEMENTED', 'PASS', 'APPROVED', 'CONSISTENT'].includes(k)) return 'safe';
    if (['HIGH_RISK', 'REJECTED', 'FLAGGED', 'CONTRADICTION', 'MISMATCH', 'FAILED', 'DENIED', 'FAIL', 'UNUSABLE', 'REVOKED', 'HIGH'].includes(k)) return 'danger';
    if (['REVIEW_REQUIRED', 'ESCALATED', 'CAUTION', 'UNCERTAIN', 'EXTRACTION_UNCERTAINTY', 'HEURISTIC_ONLY', 'LIMITED', 'MODERATE', 'DEMO', 'URGENT', 'CONNECTION_FAILED'].includes(k)) return 'warn';
    if (['INSUFFICIENT_EVIDENCE', 'INSUFFICIENT_DATA', 'UNABLE_TO_DETERMINE'].includes(k)) return 'purple';
    if (['FURTHER_VERIFICATION_REQUIRED', 'VERIFICATION_IN_PROGRESS', 'PLANNED', 'INFO'].includes(k)) return 'info';
    if (['PENDING_REVIEW', 'PENDING', 'CANDIDATE'].includes(k)) return 'forest';
    return 'neutral';
  }

  function statusBadge(st, customLabel = null) {
    return badge(customLabel || humanize(st), statusVariant(st));
  }

  global.ShieldXUI = {
    esc,
    humanize,
    icon,
    token,
    chartPalette,
    docCategoryColor,
    badge,
    statusVariant,
    statusBadge,
    alert,
    emptyState,
    skeletonRows,
    copyChip,
    tooltip,
    statCard,
    riskGauge,
    confirmModal,
  };
})(window);
