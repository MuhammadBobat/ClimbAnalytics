// Hash router: works under any static file server. Routes are matched in order; ":x" captures a segment.
const routes = [];
export function route(pattern, nav, load) { routes.push({ re: new RegExp('^' + pattern.replace(/:([a-z]+)/g, '([^/]+)') + '$'), names: [...pattern.matchAll(/:([a-z]+)/g)].map((m) => m[1]), nav, load }); }

export function startRouter(shell, notFound) {
  let cleanup = null; let token = 0;
  async function go() {
    const path = (location.hash.replace(/^#/, '') || '/clips').split('?')[0];
    if (cleanup) { try { cleanup(); } catch (e) { console.error(e); } cleanup = null; }
    const my = ++token;
    for (const r of routes) {
      const m = path.match(r.re);
      if (!m) continue;
      const params = Object.fromEntries(r.names.map((n, i) => [n, decodeURIComponent(m[i + 1])]));
      shell.setActive(r.nav);
      shell.main.replaceChildren();
      const result = await r.load(shell.main, params, () => my === token);
      if (my === token) cleanup = typeof result === 'function' ? result : null;
      else if (typeof result === 'function') result();
      window.scrollTo(0, 0);
      return;
    }
    shell.setActive(null);
    notFound(shell.main);
  }
  window.addEventListener('hashchange', go);
  go();
}
