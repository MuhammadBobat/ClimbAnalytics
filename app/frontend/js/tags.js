// ALL status tags live in this file. They are temporary (CONTRACT section 1, BRIEF): when every measure is
// available, set SHOW_STATUS_TAGS to false (or delete this file's tag calls) and they disappear everywhere.
import { h } from './dom.js';

export const SHOW_STATUS_TAGS = true;

const MEASURE_TAGS = {
  available: ['Available', 'ca-tag--ok'],
  exploratory: ['Exploratory', 'ca-tag--warn'],
  reference: ['Reference', 'ca-tag--info'],
  not_available: ['Not available', 'ca-tag--off'],
};

export function statusTag(status) {
  if (!SHOW_STATUS_TAGS) return null;
  const [text, cls] = MEASURE_TAGS[status] || MEASURE_TAGS.not_available;
  return h('span', { class: `ca-tag ${cls}`, 'data-status': status in MEASURE_TAGS ? status : 'not_available' }, text);
}

export const STATUS_ORDER = ['available', 'exploratory', 'reference', 'not_available'];
export const STATUS_NAMES = { available: 'Available', exploratory: 'Exploratory', reference: 'Reference', not_available: 'Not available' };

// A chart that draws a frames column has no measure entry of its own. It takes the status of the measure named
// here. If that measure is missing, the chart is Not available (CONTRACT v0.1.1 item 4), never Exploratory.
export const SERIES_MEASURE = { pelvis_speed: 'pelvis_speed_median' };
export function seriesStatus(seriesKey, measures) {
  const m = (measures || []).find((x) => x.id === SERIES_MEASURE[seriesKey]);
  return m ? m.status : 'not_available';
}

// Tags that are not measure statuses (clip state, outcome, check result). These are not "status tags".
export function pill(text, cls = '') { return h('span', { class: `ca-tag ${cls}`.trim() }, text); }
export const OUTCOME = { topped: ['Topped', 'ca-tag--ok'], not_topped: ['Not topped', ''], not_sure: ['Not sure', 'ca-tag--off'] };
export function outcomeTag(o) { return o && OUTCOME[o] ? pill(OUTCOME[o][0], OUTCOME[o][1]) : null; }
