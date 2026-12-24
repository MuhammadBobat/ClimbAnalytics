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
  catch (e) { throw new ApiError(0, 'network', 'The server could not be reached.'); }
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
  patchClip: (id, patch) => req('PATCH', `/clips/${id}`, patch),
  deleteClip: (id) => req('DELETE', `/clips/${id}`),
  deleteAll: () => req('DELETE', '/clips?confirm=delete-all'),
  listRoutes: () => req('GET', '/routes'),
  createRoute: (r) => req('POST', '/routes', r),
  patchRoute: (id, patch) => req('PATCH', `/routes/${id}`, patch),
  deleteRoute: (id) => req('DELETE', `/routes/${id}`),
  compare: (id, clipIds) => req('GET', `/routes/${id}/compare?clips=${clipIds.join(',')}`),
  catalogue: () => req('GET', '/catalogue'),
  storage: () => req('GET', '/storage'),
  // Export endpoints: fetch only to learn whether the server has built them (501 = not yet).
  probeExport: async (id, kind) => {
    try {
      const res = await fetch(base() + `/clips/${id}/export/${kind}`, { method: 'GET' });
      if (res.status === 501) return { ok: false, unavailable: true };
      if (!res.ok) return { ok: false, unavailable: false, status: res.status };
      return { ok: true, blob: await res.blob(), type: res.headers.get('content-type') };
    } catch (e) { return { ok: false, unavailable: false, status: 0 }; }
  },
};
