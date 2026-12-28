// Status-tag count (ui-tidy-1228). Not a test: counts, on each screen of the front end against the mock API, the visible
// elements that show a status (Exploratory, Unvalidated, Draft, Available, Reference, Not available) and, separately, the
// "Corrected by you" provenance marks. Counted from the DOM (visible elements only), never from pixels. Usage:
//   node a11y/tag_count.mjs [out.json]
// A "tag" is a .ca-tag pill whose text is a status word. A "status line" is any other visible element whose own text is
// one of the default-status notes (for example "Everything here is exploratory ..."); both are reported.
import fs from 'node:fs';
import { startMock, launch, openPage, openTab } from '../lib.mjs';

const STATUS_WORDS = ['Exploratory', 'Unvalidated', 'Draft', 'Available', 'Reference', 'Not available', 'Exploratory and unvalidated'];
// [name, hash, ready selector, scenario, tab, setup]
const SCREENS = [
  ['clips', '#/clips', '.ca-clip'],
  ['upload', '#/upload', '[data-testid=dropzone]'],
  ['review: measures', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'measures'],
  ['review: layers', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'layers'],
  ['review: about', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'about'],
  ['review: export', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'export'],
  ['review corrected: measures', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'measures', 'window'],
  ['review corrected: about', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'about', 'window'],
  ['review corrected: export', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'export', 'window'],
  ['review hold switch on: moves', '#/clips/c_aaaa0001', '[data-testid=chart]', 'holds', 'moves', 'hold'],
  ['review hold switch on: layers', '#/clips/c_aaaa0001', '[data-testid=chart]', 'holds', 'layers', 'hold'],
  ['route: table', '#/routes/r_00000001', '[data-testid=attempts]'],
  ['route: compare', '#/routes/r_00000001', '[data-testid=attempts]', 'seeded', null, 'compare'],
  ['method', '#/method', '.ca-index'],
  ['method: measures open', '#/method', '.ca-index', 'seeded', null, 'section:measures'],
  ['method: tags open', '#/method', '.ca-index', 'seeded', null, 'section:tags'],
  ['settings', '#/settings', '.ca-seg'],
];

const mock = await startMock(4660);
const browser = await launch();
const out = [];
try {
  for (const [name, hash, ready, scenario = 'seeded', tab, setup] of SCREENS) {
    await mock.reset(scenario);
    if (setup === 'window') await fetch(`${mock.base}/api/clips/c_aaaa0001/corrections/window`, { method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ start_s: 1.2, end_s: 10.5 }) });
    if (setup === 'hold') await fetch(`${mock.base}/api/settings`, { method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ show_hold_results: true }) });
    const { page, ctx } = await openPage(browser, { width: 1280, height: 900, theme: 'light', base: mock.base, hash, allow: ['status of 4'] });
    await page.locator(ready).first().waitFor({ timeout: 15000 });
    if (tab) await openTab(page, tab);
    if (setup === 'compare') { await page.locator('text=Compare two').first().click(); await page.locator('[data-testid=compare]').waitFor({ timeout: 15000 }); }
    if (setup && setup.startsWith('section:')) await page.locator(`[data-section=${setup.slice(8)}] [role=button]`).click();
    if (setup === 'window') await page.waitForTimeout(400);
    const r = await page.evaluate((WORDS) => {
      const vis = (e) => { const b = e.getBoundingClientRect(); const s = getComputedStyle(e); return b.width > 0 && b.height > 0 && s.visibility !== 'hidden' && !e.closest('[hidden]'); };
      const own = (e) => [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join('').trim();
      const tags = [...document.querySelectorAll('.ca-tag')].filter(vis);
      const status = tags.filter((e) => WORDS.includes(e.textContent.trim()));
      const by = {};
      status.forEach((e) => { const t = e.textContent.trim(); by[t] = (by[t] || 0) + 1; });
      const lines = [...document.querySelectorAll('[data-status-note]')].filter(vis).length;
      const banners = [...document.querySelectorAll('.ca-banner')].filter(vis).filter((b) => /^(Exploratory|Exploratory and unvalidated)\b/.test((b.querySelector('.ca-banner__title, strong, b') || b).textContent.trim())).length;
      const corrected = [...document.querySelectorAll('*')].filter(vis).filter((e) => own(e) === 'Corrected by you').length;
      const srNotes = [...document.querySelectorAll('[data-status-note]')].filter((e) => !e.closest('[hidden]')).map((e) => e.textContent.trim().slice(0, 60));
      return { status_tags: status.length, by_word: by, status_notes: lines, exploratory_banners: banners, corrected_by_you: corrected, notes: srNotes };
    }, STATUS_WORDS);
    out.push({ screen: name, ...r });
    await ctx.close();
  }
} finally { await browser.close(); mock.stop(); }
const fmt = (o) => Object.entries(o).map(([k, v]) => `${k} ${v}`).join(', ');
for (const r of out) console.log(`${r.screen.padEnd(34)} tags ${String(r.status_tags).padStart(3)}  notes ${r.status_notes}  banners ${r.exploratory_banners}  corrected ${r.corrected_by_you}  (${fmt(r.by_word)})`);
if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify(out, null, 2));
