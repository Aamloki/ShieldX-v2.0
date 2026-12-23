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

  // Uniform Lucide-style line icon library
  const ICONS = {
    brand: (size = 32) => `<svg width="${size}" height="${size}" viewBox="0 0 40 40" fill="none" aria-hidden="true">
      <rect width="40" height="40" rx="10" fill="#294C3A"/>
      <path d="M20 7.5 31 12.2v7.9c0 6.8-4.6 12-11 12.9-6.4-.9-11-6.1-11-12.9v-7.9L20 7.5Z" stroke="#E8EEE5" stroke-width="1.8" stroke-linejoin="round"/>
      <path d="m15.2 20.4 3.4 3.4 6.6-6.9" stroke="#B69A62" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>`,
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
    return {
      forest: token('--veil-forest', '#294C3A'),
      sage: token('--veil-sage', '#A3B49F'),
      sageLight: token('--veil-sage-light', '#E8EEE5'),
      brass: token('--veil-brass', '#B69A62'),
      safe: token('--sx-safe', '#2B6B4F'),
      warn: token('--sx-warn', '#8D6F34'),
      danger: token('--sx-danger', '#9B3F38'),
      info: token('--sx-info', '#3B5E6B'),
      insufficient: token('--sx-neutral-status', '#5F5570'),
      border: token('--veil-border', '#DFE5DC'),
      muted: token('--veil-muted', '#748078'),
    };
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
    const cx = size / 2, cy = size * 0.54, r = size * 0.39;
    const pt = (a, rad) => [cx + rad * Math.cos(a), cy - rad * Math.sin(a)];
    const arc = (a0, a1) => {
      const [x0, y0] = pt(a0, r), [x1, y1] = pt(a1, r);
      return `M ${x0.toFixed(1)} ${y0.toFixed(1)} A ${r.toFixed(1)} ${r.toFixed(1)} 0 0 0 ${x1.toFixed(1)} ${y1.toFixed(1)}`;
    };
    const isInsuff = classification === 'INSUFFICIENT_EVIDENCE';
    const segs = isInsuff
      ? `<path d="${arc(Math.PI, 0)}" stroke="${p.insufficient}" stroke-width="11" fill="none" stroke-linecap="round" stroke-dasharray="6 5" opacity="0.8"/>`
      : `<path d="${arc(Math.PI, Math.PI * 0.72)}" stroke="${p.safe}" stroke-width="11" fill="none" stroke-linecap="round"/>
         <path d="${arc(Math.PI * 0.70, Math.PI * 0.35)}" stroke="${p.brass}" stroke-width="11" fill="none" stroke-linecap="round"/>
         <path d="${arc(Math.PI * 0.33, 0)}" stroke="${p.danger}" stroke-width="11" fill="none" stroke-linecap="round"/>`;
    const ang = Math.PI - (clamped / 100) * Math.PI;
    const [nx, ny] = pt(ang, r * 0.78);
    const valColor = isInsuff ? p.insufficient : classification === 'HIGH_RISK' ? p.danger : classification === 'REVIEW_REQUIRED' ? p.warn : p.safe;
    return `<div style="display:flex;flex-direction:column;align-items:center">
      <svg viewBox="0 0 ${size} ${Math.round(size * 0.62)}" width="${size}" height="${Math.round(size * 0.62)}" role="img" aria-label="Risk assessment score ${isInsuff ? 'insufficient evidence' : clamped + ' out of 100'}">
        ${segs}
        <circle cx="${cx}" cy="${cy}" r="4.5" fill="#202B25"/>
        <line x1="${cx}" y1="${cy}" x2="${nx.toFixed(1)}" y2="${ny.toFixed(1)}" stroke="#202B25" stroke-width="2.4" stroke-linecap="round"/>
      </svg>
      <div style="font-family:var(--sx-font-display);font-size:30px;font-weight:700;margin-top:-34px;line-height:1;color:${valColor}">${isInsuff ? '—' : clamped}</div>
      <div class="sx-eyebrow" style="margin-top:4px">${isInsuff ? 'Insufficient Evidence' : 'Risk Score / 100'}</div>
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

  global.ShieldXUI = {
    esc,
    icon,
    token,
    chartPalette,
    badge,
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
