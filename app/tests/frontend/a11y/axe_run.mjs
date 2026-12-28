// Accessibility scan (overnight phase 7). Not a test: runs axe-core (WCAG 2.0/2.1/2.2 A and AA rules) on every screen of
// the front end against the mock API, light and dark, and prints the violations as JSON. Usage:
//   node a11y/axe_run.mjs [out.json]
// A tool scan finds only part of the problems; the keyboard walk and the manual checks are in OVERNIGHT_REPORT.md.
import fs from 'node:fs';
import { createRequire } from 'node:module';
import { startMock, launch, openPage, openTab } from '../lib.mjs';

const require = createRequire(import.meta.url);
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const SCREENS = [
  ['clips', '#/clips', '.ca-clip'],
  ['clips-empty', '#/clips', '[data-testid=empty]', 'empty'],
  ['upload', '#/upload', '[data-testid=dropzone]'],
  ['processing', '#/clips/c_aaaa0005', '[data-testid=stages]'],
  ['failed', '#/clips/c_aaaa0004', '.ca-banner--error'],
  ['review', '#/clips/c_aaaa0001', '[data-testid=chart]'],
  ['review-layers', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'layers'],
  ['review-export', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'export'],
  ['review-warnings', '#/clips/c_aaaa0002', '.ca-banner--warn'],
  ['route-check-off', '#/clips/c_aaaa0002/route', '[data-testid=empty]'],
  ['route-check-on', '#/clips/c_aaaa0001/route', '[data-testid=hold-map] polygon', 'holds'],
  ['routes', '#/routes', '[data-testid=route-list]'],
  ['route', '#/routes/r_00000001', '[data-testid=attempts]'],
  ['method', '#/method', '.ca-index'],
  ['settings', '#/settings', '.ca-seg'],
  ['nosex', '#/upload', 'main', 'nosex'],
  // second overnight run: chart data tables open (phase 3), the new Method sections (phase 1)
  ['review-tables-open', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', null, 'tables'],
  ['method-words', '#/method', '.ca-index', 'seeded', null, 'section:words'],
  ['method-version', '#/method', '.ca-index', 'seeded', null, 'section:version'],
  ['method-measures', '#/method', '.ca-index', 'seeded', null, 'section:measures'],
  // job 3: body points seen and written observations, climb window layer on, a draft end rule chosen, two-attempt comparison
  ['review-about', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'about'],
  ['review-cw-layer', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'layers', 'click:[data-layer-row=climb_window] .ca-switch'],
  ['review-end-rule', '#/clips/c_aaaa0001', '[data-testid=cw-control]', 'seeded', null, 'click:[data-testid=cw-control] button:has-text("End A")'],
  ['route-compare', '#/routes/r_00000001', '[data-testid=attempts]', 'seeded', null, 'click:text=Compare two'],
  // tips job and follow-up: Things to try at the top of the review page (one R6 card), the empty state, and a body-point
  // warning at the top (mock scenario 'bodywarn'; the drop-down cannot fire since R7 was retired, so it has no screen)
  ['review-tips', '#/clips/c_aaaa0001', '[data-testid=tips]'],   // no rule is active since 0.7.0, so no card shows (ui-tidy-1228 fix)
  ['review-tips-empty', '#/clips/c_aaaa0001', '[data-testid=tips-empty]', 'notips'],
  ['review-bodywarn', '#/clips/c_aaaa0001', '[data-body-warning]', 'bodywarn'],
  // ui-tidy-1228: the Corrections section open, a saved corrected start and end (headline on the window, charts shaded),
  // the About tab on that basis, and the Route page comparing a corrected attempt with a whole-clip one
  ['review-corr-open', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', null, 'click:[data-testid=corr-edit]'],
  ['review-corrected', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', null, 'window'],
  ['review-corrected-about', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'about', 'window'],
  ['route-compare-bases', '#/routes/r_00000001', '[data-testid=attempts]', 'seeded', null, 'window+click:text=Compare two'],
];
// AXE_ONLY=<regex> scans only the screens whose name matches (tips job: to scan the new section without the whole set)
const ONLY = process.env.AXE_ONLY ? new RegExp(process.env.AXE_ONLY) : null;

const mock = await startMock(4630);
const browser = await launch();
const out = [];
try {
  for (const theme of ['light', 'dark']) {
    for (const [name, hash, ready, scenario = 'seeded', tab, act] of SCREENS) {
      if (ONLY && !ONLY.test(name)) continue;
      await mock.reset(scenario);
      // job 7 (0.8.0) hides hold-based screens unless the testing switch is on; the 'holds' screens need it (ui-tidy-1228 fix)
      if (scenario === 'holds') await fetch(`${mock.base}/api/settings`, { method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ show_hold_results: true }) });
      if (act && act.startsWith('window')) await fetch(`${mock.base}/api/clips/c_aaaa0001/corrections/window`, { method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ start_s: 1.2, end_s: 10.55 }) });
      const { page, ctx } = await openPage(browser, { width: 1280, height: 900, theme, base: mock.base, hash, allow: ['status of 409', 'status of 4'] });
      await page.locator(ready).first().waitFor({ timeout: 15000 });
      if (tab) await openTab(page, tab);
      if (act === 'tables') for (const b of await page.locator('[data-testid=chart-table-btn]:visible').all()) await b.click();   // visible: the About tab's table (job 3) is in a hidden tab
      if (act && act.startsWith('window+click:')) { await page.locator(act.slice(13)).first().click(); await page.waitForTimeout(1200); }
      if (act && act.startsWith('click:')) { await page.locator(act.slice(6)).first().click(); await page.waitForTimeout(1200); }
      if (act && act.startsWith('section:')) await page.locator(`[data-section=${act.slice(8)}] [role=button]`).click();
      await page.waitForTimeout(300);
      await page.addScriptTag({ content: AXE });
      const r = await page.evaluate(async () => {
        // eslint-disable-next-line no-undef
        const res = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] }, resultTypes: ['violations', 'incomplete'] });
        const pick = (v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.slice(0, 6).map((n) => ({ target: n.target.join(' '), summary: (n.failureSummary || '').split('\n').slice(0, 3).join(' | ') })), n: v.nodes.length });
        return { violations: res.violations.map(pick), incomplete: res.incomplete.map((v) => ({ id: v.id, n: v.nodes.length })) };
      });
      out.push({ theme, screen: name, ...r });
      console.log(`${theme.padEnd(5)} ${name.padEnd(16)} violations: ${r.violations.map((v) => `${v.id}(${v.n})`).join(', ') || 'none'}`);
      await ctx.close();
    }
  }
} finally { await browser.close(); mock.stop(); }
if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify(out, null, 1));
