// Shared interface pieces built from the ca-* classes of design/components/bundle.css.
import { h, mount } from './dom.js';

export const btn = (text, o = {}) => h(o.href ? 'a' : 'button', {
  class: ['ca-btn', o.kind && `ca-btn--${o.kind}`, o.sm && 'ca-btn--sm'].filter(Boolean).join(' '),
  href: o.href, type: o.href ? null : 'button', onclick: o.onClick, disabled: o.disabled, download: o.download, 'aria-label': o.label, 'data-testid': o.testid,
}, text);

export const label = (text, style) => h('span', { class: 'ca-label', style }, text);
export const data = (text, cls = '') => h('span', { class: `ca-data ${cls}`.trim() }, text);

export function panel(title, headRight, ...body) {
  return h('div', { class: 'ca-panel' },
    h('div', { class: 'ca-panel__head' }, label(title), headRight || null), ...body);
}

export function banner(kind, title, text, ...extra) {
  return h('div', { class: `ca-banner ca-banner--${kind}`, role: kind === 'error' ? 'alert' : 'status', 'data-kind': kind },
    h('span', { class: 'ca-banner__label' }, title), text ? h('span', null, text) : null, ...extra);
}

export function empty(title, line, action) {
  return h('div', { class: 'ca-empty', 'data-testid': 'empty' }, h('div', { class: 'h2' }, title),
    line ? h('span', { class: 'ca-label' }, line) : null, action || null);
}

export function pageHead(eyebrow, title, right) {
  return h('div', { class: 'head' },
    h('div', null, h('p', { class: 'ca-label', style: 'margin-bottom:12px' }, eyebrow), h('h1', { class: 'ttl' }, title)),
    right || null);
}

export function seg(options, value, onChange, o = {}) {
  const wrap = h('span', { class: 'ca-seg', role: 'group', 'aria-label': o.label || null, style: o.style });
  const buttons = options.map(([val, text]) => h('button', {
    type: 'button', 'aria-pressed': String(val === value), 'data-value': val, disabled: o.disabled,
    onclick: () => { if (o.disabled) return; onChange(val === value && o.allowClear ? null : val); },
  }, text));
  mount(wrap, buttons);
  return wrap;
}

export function toggle(labelText, checked, onChange, o = {}) {
  const input = h('input', { type: 'checkbox', checked: !!checked, disabled: o.disabled, 'aria-label': labelText,
    onchange: (e) => onChange(e.target.checked) });
  return h('label', { class: 'ca-switch', 'data-testid': o.testid }, input, h('i'), o.showText ? h('span', null, labelText) : null);
}

export function progress(frac, label) {
  const pct = Math.max(0, Math.min(100, Math.round((frac || 0) * 100)));
  return h('span', { class: 'ca-progress', role: 'progressbar', 'aria-label': label || 'Progress', 'aria-valuenow': pct, 'aria-valuemin': 0, 'aria-valuemax': 100 }, h('i', { style: { width: pct + '%' } }));
}

export function legend(items) {
  return h('div', { class: 'ca-legend' }, items.map(([text, style]) => h('span', null, h('i', { style }), text)));
}

// Modal confirm. Resolves true on confirm, false on cancel / Escape / click on the scrim.
export function confirmDialog({ kicker, title, text, confirmText = 'Delete', cancelText = 'Cancel' }) {
  return new Promise((resolve) => {
    const prev = document.activeElement;
    const done = (v) => { document.removeEventListener('keydown', onKey, true); scrim.remove(); if (prev && prev.focus) prev.focus(); resolve(v); };
    const onKey = (e) => {
      if (e.key === 'Escape') { e.stopPropagation(); done(false); }
      if (e.key === 'Tab') { // keep focus inside the dialog
        const f = [...scrim.querySelectorAll('button')]; const i = f.indexOf(document.activeElement);
        e.preventDefault(); f[(i + (e.shiftKey ? f.length - 1 : 1)) % f.length].focus();
      }
    };
    const ok = h('button', { class: 'ca-btn ca-btn--danger', type: 'button', 'data-testid': 'confirm-yes', onclick: () => done(true) }, confirmText);
    const no = h('button', { class: 'ca-btn ca-btn--ghost', type: 'button', 'data-testid': 'confirm-no', onclick: () => done(false) }, cancelText);
    const scrim = h('div', { class: 'ca-scrim', onclick: (e) => { if (e.target === scrim) done(false); } },
      h('div', { class: 'ca-modal', role: 'alertdialog', 'aria-modal': 'true', 'aria-label': title, 'data-testid': 'confirm-dialog' },
        h('span', { class: 'ca-label' }, kicker), h('div', { class: 'h2' }, title),
        h('span', { style: 'color:var(--ink-muted)' }, text), h('div', { class: 'ca-row' }, ok, no)));
    document.body.append(scrim);
    document.addEventListener('keydown', onKey, true);
    no.focus();
  });
}

// Plain info dialog with one button (used for the filming guide).
export function infoDialog({ kicker, title, body, okText = 'Got it' }) {
  return new Promise((resolve) => {
    const prev = document.activeElement;
    const done = () => { document.removeEventListener('keydown', onKey, true); scrim.remove(); if (prev && prev.focus) prev.focus(); resolve(); };
    const onKey = (e) => { if (e.key === 'Escape') { e.stopPropagation(); done(); } };
    const ok = h('button', { class: 'ca-btn', type: 'button', 'data-testid': 'guide-ok', onclick: done }, okText);
    const scrim = h('div', { class: 'ca-scrim', onclick: (e) => { if (e.target === scrim) done(); } },
      h('div', { class: 'ca-modal', role: 'dialog', 'aria-modal': 'true', 'aria-label': title, 'data-testid': 'guide-dialog' },
        h('span', { class: 'ca-label' }, kicker), h('div', { class: 'h2' }, title), body, h('div', { class: 'ca-row' }, ok)));
    document.body.append(scrim);
    document.addEventListener('keydown', onKey, true);
    ok.focus();
  });
}

// Show an error that belongs to one form field (overnight phase 7, WCAG 3.3.1): the message box gets an id, the field is
// marked invalid and described by it, and focus goes back to the field. Typing in the field clears the mark.
let fieldErrN = 0;
export function fieldError(input, box, err) {
  if (!box.id) box.id = `field-err-${++fieldErrN}`;
  box.replaceChildren(errorBanner(err));
  input.setAttribute('aria-invalid', 'true'); input.setAttribute('aria-describedby', box.id); input.focus();
  input.addEventListener('input', () => { input.removeAttribute('aria-invalid'); input.removeAttribute('aria-describedby'); }, { once: true });
}

export function errorBanner(err, retry) {
  return banner('error', (err && err.title) || (err && err.status === 0 ? 'Server not reachable' : 'Something went wrong'), err && err.message ? err.message : 'The request failed. Try again.',
    retry ? h('div', { class: 'ca-row', style: 'margin-top:8px' }, btn('Try again', { sm: true, onClick: retry })) : null);
}

// A failed clip's message, with "Retry or delete the clip." added only when the message does not already say what to do
// (phase 6 error audit: older messages repeated it).
export const failText = (f) => { const m = f && f.message ? f.message : 'The clip failed.'; return /retry|delete/i.test(m) ? m : `${m} Retry or delete the clip.`; };
