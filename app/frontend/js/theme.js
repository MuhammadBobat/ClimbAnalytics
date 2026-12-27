// Light by default; dark is a toggle and the choice is remembered in the browser.
const KEY = 'ca.theme';
export const getTheme = () => document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
export function setTheme(t) {
  document.documentElement.setAttribute('data-theme', t === 'dark' ? 'dark' : 'light');
  try { localStorage.setItem(KEY, t === 'dark' ? 'dark' : 'light'); } catch (e) { /* private mode: not remembered */ }
  window.dispatchEvent(new CustomEvent('ca-theme', { detail: t }));
}
export const toggleTheme = () => setTheme(getTheme() === 'dark' ? 'light' : 'dark');
