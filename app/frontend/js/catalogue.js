// Plain-language catalogue (GET /catalogue, CONTRACT 0.1.4): label, what_it_is, why_you_might_care, cannot_say per measure.
// Loaded once per page load; measure rows look entries up by id. If it cannot be loaded, rows fall back to the label in
// the clip's measures.json and show no explanation. 0.3.0: the answer also carries groups, the zero note and the glossary
// (catalogueMeta); an older server without them still works.
import { api } from './api.js';

let byId = null, meta = null, pending = null;
export function loadCatalogue() {
  if (byId) return Promise.resolve(byId);
  if (!pending) pending = api.catalogue().then((c) => { byId = new Map((c.measures || []).map((m) => [m.id, m])); meta = c; return byId; })
    .catch(() => { pending = null; return new Map(); });
  return pending;
}
export const entry = (id) => (byId && byId.get(id)) || null;
export const catalogueMeta = () => meta;
// The glossary's plain meaning of a timeline state (job 3, phase 1: the one line that says 'Calmer moments' is not 'still'); '' if absent
export const stateMeaning = (id) => { const g = meta && meta.glossary; const s = g && (g.states || []).find((x) => x.id === id); return (s && s.means) || ''; };
