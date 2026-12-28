import { buildShell } from './shell.js';
import { route, startRouter } from './router.js';
import { h } from './dom.js';
import { pageHead, empty, btn } from './ui.js';

const shell = buildShell();
const page = (mod, fn = 'render') => async (el, params, alive) => (await import(mod))[fn](el, params, alive);

route('/clips', 'clips', page('./pages/clips.js'));
route('/upload', 'clips', page('./pages/upload.js'));
route('/clips/:id/route', 'clips', page('./pages/routecheck.js'));
route('/clips/:id', 'clips', page('./pages/clip.js'));
route('/routes', 'routes', page('./pages/routes.js'));
route('/routes/:id', 'routes', page('./pages/route.js'));
route('/method', 'method', page('./pages/method.js'));
route('/settings', 'settings', page('./pages/settings.js'));
// labelling job 6: hidden page, direct address only (not in NAV)
route('/labelling', null, page('./pages/labelling.js', 'renderList'));
route('/labelling/:id', null, page('./pages/labelling.js'));

startRouter(shell, (el) => {
  el.replaceChildren(pageHead('Not found', 'No such page'), empty('Nothing here', 'The address does not match a screen', btn('Back to clips', { href: '#/clips' })));
});
