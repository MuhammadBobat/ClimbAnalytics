// API client for app/CONTRACT.md section 8. The base address is the single setting in config.js.
const base = () => ((window.CA_CONFIG && window.CA_CONFIG.apiBase) || '/api').replace(/\/$/, '');

export class ApiError extends Error {
  constructor(status, code, message) { super(message); this.status = status; this.code = code; }
}

async function req(method, path, body, opts = {}) {
  const init = { method, headers: {} };
  if (body instanceof FormData) init.body = body;
  else if (body !== undefined) { init.headers['Content-Type'] = 'application/json'; init.body = JSON.stringify(body); }
  let res;
  try { res = await fetch(base() + path, init); }
  catch (e) { throw new ApiError(0, 'network', 'The server could not be reached. Check that the app is still running (start it again with app/start.sh), then try again.'); }
  if (res.status === 204) return null;
  const type = res.headers.get('content-type') || '';
  const data = type.includes('json') ? await res.json().catch(() => null) : await res.text();
  if (!res.ok) {
    const err = data && data.error ? data.error : {};
    throw new ApiError(res.status, err.code || 'error', err.message || `Request failed (${res.status}).`);
  }
  return data;
}

export const api = {
  url: (path) => base() + path,
  getSettings: () => req('GET', '/settings'),
  putSettings: (s) => req('PUT', '/settings', s),
  listClips: () => req('GET', '/clips'),
  getClip: (id) => req('GET', `/clips/${id}`),
  getFrames: (id) => req('GET', `/clips/${id}/frames`),
  uploadClip: (file) => { const f = new FormData(); f.append('file', file); return req('POST', '/clips', f); },
  retryClip: (id) => req('POST', `/clips/${id}/retry`),
  cancelClip: (id) => req('POST', `/clips/${id}/cancel`),
  limits: () => req('GET', '/limits'),
  holdLayer: () => req('GET', '/hold-layer'),
  getHolds: (id) => req('GET', `/clips/${id}/holds`),
  getRoute: (id) => req('GET', `/clips/${id}/route`),
  getContacts: (id) => req('GET', `/clips/${id}/contacts`),
  putRouteCorrection: (id, c) => req('PUT', `/clips/${id}/route/correction`, c),
  resetRouteCorrection: (id) => req('DELETE', `/clips/${id}/route/correction`),
  // the three hold-layer reads, or null when the layer was not run for this clip (409 not_available)
  // call only when clip.stages has holds_route 'done' (hasHoldData); otherwise the answer is a 409
  hasHoldData: (clip) => !!(clip && (clip.stages || []).some((s) => s.id === 'holds_route' && s.status === 'done')),
  holdData: async (id) => { try { const [holds, route, contacts] = await Promise.all([api.getHolds(id), api.getRoute(id), api.getContacts(id).catch(() => ({ contacts: [] }))]); return { holds, route, contacts: contacts.contacts || [] }; } catch (e) { if (e.status === 409 || e.status === 404) return null; throw e; } },
  probeClip: (file) => { const f = new FormData(); f.append('file', file); return req('POST', '/clips/probe', f); },
  patchClip: (id, patch) => req('PATCH', `/clips/${id}`, patch),
  deleteClip: (id) => req('DELETE', `/clips/${id}`),
  deleteAll: () => req('DELETE', '/clips?confirm=delete-all'),
  listRoutes: () => req('GET', '/routes'),
  createRoute: (r) => req('POST', '/routes', r),
  patchRoute: (id, patch) => req('PATCH', `/routes/${id}`, patch),
  deleteRoute: (id) => req('DELETE', `/routes/${id}`),
  compare: (id, clipIds) => req('GET', `/routes/${id}/compare?clips=${clipIds.join(',')}`),
  // job 3 (contract 0.4.0): read-only extras of a done clip; an older server answers 404, the caller then shows nothing
  climbWindow: (id) => req('GET', `/clips/${id}/climb-window`),
  reliability: (id) => req('GET', `/clips/${id}/reliability`),
  observations: (id) => req('GET', `/clips/${id}/observations`),
  // tips job (contract 0.5.0) and follow-up (0.6.0): the spans in which the hips stayed still (data only, OD-41) and Things to try
  hipsStillSpans: (id) => req('GET', `/clips/${id}/hips-still-spans`),
  tips: (id) => req('GET', `/clips/${id}/tips`),
  catalogue: () => req('GET', '/catalogue'),
  version: () => req('GET', '/version'),        // 0.3.0; an older server answers 404
  filmingGuide: () => req('GET', '/filming-guide'),   // 0.10.0 (job 9, D-101); an older server answers 404
  storage: () => req('GET', '/storage'),
  // labelling job 6 (contract 0.7.0): the hidden labelling page
  labellingClips: () => req('GET', '/labelling/clips'),
  labellingClip: (id) => req('GET', `/labelling/clips/${id}`),
  labellingLayout: (id) => req('POST', `/labelling/clips/${id}/layout`),
  startLabelling: (id) => req('POST', `/labelling/clips/${id}/labellings`),
  saveLabelling: (id, lid, body) => req('PUT', `/labelling/clips/${id}/labellings/${lid}`, body),
  revealGuess: (id, lid) => req('POST', `/labelling/clips/${id}/labellings/${lid}/reveal`),
  getGuess: (id, lid) => req('GET', `/labelling/clips/${id}/labellings/${lid}/guess`),
  // job 7 (contract 0.8.0): the Moves tab (hidden unless the Settings switch show_hold_results is on) and the climber's
  // corrections (kept apart from the app's output, marked "corrected by you", never labels; D-090). An older server
  // answers 404 and the review then shows neither.
  moves: (id) => req('GET', `/clips/${id}/moves`),
  corrections: (id) => req('GET', `/clips/${id}/corrections`),
  putWindow: (id, w) => req('PUT', `/clips/${id}/corrections/window`, w),
  putMoveEdits: (id, e) => req('PUT', `/clips/${id}/corrections/moves`, e),
  putRoutePart: (id, c) => req('PUT', `/clips/${id}/corrections/route`, c),
  undoPart: (id, part) => req('DELETE', `/clips/${id}/corrections/${part}`),
  undoAll: (id) => req('DELETE', `/clips/${id}/corrections`),
  // Export endpoints: fetch only to learn whether the server has built them (501 = not yet).
  probeExport: async (id, kind) => {
    try {
      const res = await fetch(base() + `/clips/${id}/export/${kind}`, { method: 'GET' });
      if (res.status === 501) return { ok: false, unavailable: true };
      if (!res.ok) { const j = await res.json().catch(() => null); return { ok: false, unavailable: false, status: res.status, message: j && j.error && j.error.message }; }
      return { ok: true, blob: await res.blob(), type: res.headers.get('content-type') };
    } catch (e) { return { ok: false, unavailable: false, status: 0 }; }
  },
};
