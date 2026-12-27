// Formatting only. Nothing here computes a new measure.
export const NA = 'Not available';

export function isMissing(v) { return v === null || v === undefined || v === '' || (typeof v === 'number' && !Number.isFinite(v)); }

export function fmtNum(v, digits = 3) {
  if (isMissing(v)) return NA;
  if (typeof v !== 'number') return String(v);
  return new Intl.NumberFormat('en-GB', { maximumFractionDigits: digits }).format(v);
}
export function fmtValue(m) { return isMissing(m.value) ? null : fmtNum(m.value) + (m.unit ? ' ' + m.unit : ''); }

export function fmtSeconds(s) { return isMissing(s) ? NA : `${fmtNum(s, 1)} s`; }
export function fmtDate(iso) {
  if (!iso) return NA;
  const d = new Date(iso);
  if (isNaN(d)) return NA;
  return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) + ' ' + d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
}
export function fmtBytes(b) {
  if (isMissing(b)) return NA;
  const u = ['B', 'KB', 'MB', 'GB', 'TB']; let i = 0; let x = b;
  while (x >= 1000 && i < u.length - 1) { x /= 1000; i++; }
  return `${x.toFixed(i === 0 ? 0 : 1)} ${u[i]}`;
}
