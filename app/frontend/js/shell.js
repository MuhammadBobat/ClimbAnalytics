// The page frame: desktop nav bar, phone header, bottom tab bar (phones), and the theme toggle.
import { h } from './dom.js';
import { getTheme, toggleTheme } from './theme.js';

export const NAV = [['clips', 'Clips', '#/clips'], ['routes', 'Routes', '#/routes'], ['method', 'Method', '#/method'], ['settings', 'Settings', '#/settings']];

function themeToggle(extraId) {
  const input = h('input', { type: 'checkbox', class: 'tgl', 'data-testid': 'theme-toggle' + (extraId || ''), checked: getTheme() === 'dark', onchange: () => toggleTheme(), 'aria-label': 'Dark theme' });
  window.addEventListener('ca-theme', () => { input.checked = getTheme() === 'dark'; });
  return h('label', { class: 'ca-tgl', title: 'Dark theme' }, input, '\u25D0');
}

export function buildShell() {
  const main = h('main', { id: 'main', class: 'wrap pg', tabindex: '-1' });
  const links = NAV.map(([key, text, href]) => h('a', { href, 'data-nav': key }, text));
  const tabs = NAV.map(([key, text, href]) => h('a', { href, 'data-nav': key }, text));
  const desk = h('div', { class: 'wrap desk-nav', style: 'padding-top:24px' },
    h('header', { class: 'ca-nav', style: 'flex-wrap:wrap;gap:16px' },
      h('a', { href: '#/clips', class: 'ca-nav__mark' }, 'ClimbAnalytics'),
      h('nav', { class: 'nav-links', 'aria-label': 'Main' }, links),
      h('span', { class: 'nav-tools' }, h('a', { class: 'ca-btn ca-btn--sm', href: '#/upload', 'data-testid': 'nav-upload' }, 'Upload'), themeToggle())));
  const phone = h('div', { class: 'phone-head' }, h('a', { href: '#/clips', class: 'ca-nav__mark' }, 'ClimbAnalytics'), themeToggle('-phone'));
  const tabbar = h('nav', { class: 'ca-tabbar', 'aria-label': 'Main (phone)' }, tabs);
  const root = document.getElementById('app');
  root.replaceChildren(desk, phone, main, tabbar);
  return {
    main,
    setActive(key) {
      for (const a of [...links, ...tabs]) {
        if (a.dataset.nav === key) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
      }
    },
  };
}
