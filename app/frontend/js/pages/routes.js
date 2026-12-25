// Routes list: create, rename, optional V grade 0 to 15 (a label only), delete.
import { h } from '../dom.js';
import { api } from '../api.js';
import { pageHead, panel, label, empty, btn, errorBanner, confirmDialog, fieldError } from '../ui.js';

export const gradeSelect = (value, testid) => h('select', { class: 'ca-select', 'aria-label': 'Grade', 'data-testid': testid },
  h('option', { value: '' }, 'No grade'), ...Array.from({ length: 16 }, (_, g) => h('option', { value: String(g), selected: value === g }, `V${g}`)));
export const gradeOf = (sel) => (sel.value === '' ? null : Number(sel.value));
export const gradeText = (g) => (g === null || g === undefined ? 'No grade' : `V${g}`);

export async function render(el, _p, alive) {
  const body = h('div', { class: 'ca-stack' }), msg = h('div', { 'aria-live': 'polite' });
  el.replaceChildren(pageHead('Routes', 'Routes'), msg, body);
  let editing = null;

  async function load() {
    let routes, clips;
    try { [routes, clips] = await Promise.all([api.listRoutes(), api.listClips()]); } catch (e) { body.replaceChildren(errorBanner(e, load)); return; }
    if (!alive()) return;
    const count = (r) => clips.filter((c) => c.route_id === r.id).length;
    const fail = (e) => msg.replaceChildren(errorBanner(e));

    const name = h('input', { class: 'ca-input', placeholder: 'Route name', 'aria-label': 'Route name', 'data-testid': 'new-name', maxlength: 80 });
    const grade = gradeSelect(null, 'new-grade');
    const create = async () => { if (!name.value.trim()) { fieldError(name, msg, { title: 'Name needed', message: 'A route needs a name. Type one, then press Create route.' }); return; }
      try { const r = await api.createRoute({ name: name.value.trim(), grade: gradeOf(grade) }); msg.replaceChildren(); location.hash = `#/routes/${r.id}`; } catch (e) { fieldError(name, msg, e); } };
    name.addEventListener('keydown', (e) => { if (e.key === 'Enter') create(); });

    const rows = routes.map((r) => {
      if (editing === r.id) {
        const n = h('input', { class: 'ca-input', value: r.name, 'aria-label': 'Route name', 'data-testid': 'rename-input', maxlength: 80 }), g = gradeSelect(r.grade, 'rename-grade');
        return h('div', { class: 'ca-clip', 'data-route': r.id }, h('span', { class: 'ca-clip__main' }, n), g,
          btn('Save', { sm: true, testid: 'rename-save', onClick: async () => { try { await api.patchRoute(r.id, { name: n.value, grade: gradeOf(g) }); editing = null; msg.replaceChildren(); load(); } catch (e) { fieldError(n, msg, e); } } }),
          btn('Cancel', { sm: true, kind: 'ghost', onClick: () => { editing = null; load(); } }));
      }
      return h('div', { class: 'ca-clip', 'data-route': r.id },
        h('a', { class: 'ca-clip__main', href: `#/routes/${r.id}`, style: 'color:inherit' }, h('span', { style: 'display:block', class: 'break' }, r.name),
          h('span', { class: 'ca-data muted' }, `${gradeText(r.grade)} \u00b7 ${count(r)} attempt${count(r) === 1 ? '' : 's'}`)),
        btn('Open', { sm: true, kind: 'ghost', href: `#/routes/${r.id}` }),
        btn('Rename', { sm: true, kind: 'ghost', testid: 'rename', onClick: () => { editing = r.id; load(); } }),
        btn('Delete', { sm: true, kind: 'danger', testid: 'delete-route', onClick: async () => {
          if (!(await confirmDialog({ kicker: 'Delete route', title: 'Delete this route?', text: 'The clips stay, but they become unassigned.' }))) return;
          try { await api.deleteRoute(r.id); load(); } catch (e) { fail(e); } } }));
    });

    body.replaceChildren(
      routes.length ? h('div', { 'data-testid': 'route-list' }, ...rows) : empty('No routes yet', 'Create a route, then assign clips to it by hand'),
      panel('New route', null, h('div', { class: 'ca-row stack-phone' }, h('div', { style: 'flex:1 1 240px' }, name), grade, btn('Create route', { testid: 'create-route', onClick: create })),
        h('p', { class: 'ca-label', style: 'margin-top:12px' }, 'Grade is optional and is only a label')));
  }
  await load();
}
