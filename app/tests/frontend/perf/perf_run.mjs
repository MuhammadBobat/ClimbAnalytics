// Browser performance run (second overnight run, phase 5). Not a test: prints JSON with every run and the medians.
// Drives the REAL app (any server: give its base URL) in headless Chrome through Playwright, with the Chrome DevTools
// Protocol for heap size. Usage:
//   node perf/perf_run.mjs <base-url> <clip-id>[,<clip-id>...] [runs=5] [out.json]
// Per clip and run, in a fresh browser context (empty cache):
//   review_load_ms     navigation start to the measure list on screen
//   first_chart_ms     navigation start to the first chart's line drawn (svg path with data)
//   scrub              a 3 s pointer drag across the scrub bar: frame intervals (rAF) median and p95, frames over 50 ms,
//                      long tasks (PerformanceObserver 'longtask', > 50 ms) count and total ms
//   tab_switch_ms      click on each tab to its pane visible, then the median over the four tabs
//   heap_mb            JSHeapUsedSize from CDP Performance.getMetrics after the scrub
// Plus: clips_page_ms   navigation start to all rows on screen on #/clips (whatever the server holds)
//       pdf_ms          wall time of GET /api/clips/<id>/export/pdf (server side work), per run
import { chromium } from 'playwright-core';
import fs from 'node:fs';

const [base, ids, runsArg, outPath] = process.argv.slice(2);
const RUNS = +(runsArg || 5);
const med = (a) => { const s = [...a].filter((x) => x != null).sort((x, y) => x - y); if (!s.length) return null; const k = s.length >> 1; return s.length % 2 ? s[k] : (s[k - 1] + s[k]) / 2; };
const r1 = (x) => (x == null ? null : Math.round(x * 10) / 10);

let browser;
try { browser = await chromium.launch({ channel: 'chrome', headless: true }); } catch (e) { browser = await chromium.launch({ headless: true }); }
const version = browser.version();

async function fresh() {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 1 });
  await ctx.addInitScript(() => {
    try { localStorage.setItem('ca.guideSeen', '1'); } catch (e) {}
    window.__lt = [];
    try { new PerformanceObserver((l) => l.getEntries().forEach((e) => window.__lt.push([e.startTime, e.duration]))).observe({ type: 'longtask', buffered: true }); } catch (e) {}
  });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  return { ctx, page, errors };
}

async function reviewRun(id) {
  const { ctx, page, errors } = await fresh();
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('Performance.enable');
  await page.goto(`${base}/#/clips/${id}`);
  await page.locator('[data-measure]').first().waitFor({ timeout: 60000 });
  const review_load_ms = await page.evaluate(() => performance.now());
  await page.waitForFunction(() => [...document.querySelectorAll('[data-testid=chart] path')].some((p) => (p.getAttribute('d') || '').length > 200), null, { timeout: 60000 });
  const first_chart_ms = await page.evaluate(() => performance.now());
  await page.waitForTimeout(500);

  // scrub: drag across the bar for about 3 s while recording frame intervals and long tasks
  const bar = await page.locator('[data-testid=scrub]').boundingBox();
  await page.evaluate(() => { window.__lt = []; window.__ft = []; let last = performance.now(); window.__go = true;
    const f = (t) => { window.__ft.push(t - last); last = t; if (window.__go) requestAnimationFrame(f); }; requestAnimationFrame(f); });
  const y = bar.y + bar.height / 2, steps = 90;
  await page.mouse.move(bar.x + 2, y); await page.mouse.down();
  for (let i = 0; i <= steps; i++) { await page.mouse.move(bar.x + 2 + (bar.width - 4) * (i / steps), y); await page.waitForTimeout(33); }
  await page.mouse.up();
  const sc = await page.evaluate(() => { window.__go = false; const ft = window.__ft.slice(1).sort((a, b) => a - b);
    return { n: ft.length, med: ft[ft.length >> 1], p95: ft[Math.floor(ft.length * 0.95)], over50: ft.filter((x) => x > 50).length,
      lt_n: window.__lt.length, lt_ms: window.__lt.reduce((s, [, d]) => s + d, 0) }; });
  const m = (await cdp.send('Performance.getMetrics')).metrics;
  const heap_mb = (m.find((x) => x.name === 'JSHeapUsedSize')?.value || 0) / 1048576;

  const tabs = {};
  for (const k of ['layers', 'about', 'export', 'measures']) {
    // measured inside the page: click, then the frame after the next paint (two rAF), so Playwright's round trips are not counted
    tabs[k] = await page.evaluate((k) => new Promise((ok) => {
      const t0 = performance.now();
      document.querySelector(`[data-tab=${k}]`).click();
      requestAnimationFrame(() => requestAnimationFrame(() => ok(document.querySelector(`[data-pane=${k}]`).hidden ? null : performance.now() - t0)));
    }), k);
  }
  await ctx.close();
  return { review_load_ms, first_chart_ms, scrub_frame_med_ms: sc.med, scrub_frame_p95_ms: sc.p95, scrub_frames: sc.n, scrub_frames_over_50ms: sc.over50,
    long_tasks_n: sc.lt_n, long_tasks_ms: sc.lt_ms, tab_switch_ms: med(Object.values(tabs)), tabs, heap_mb, errors };
}

async function clipsRun() {
  const { ctx, page, errors } = await fresh();
  const n = (await (await fetch(`${base}/api/clips`)).json()).length;
  await page.goto(`${base}/#/clips`);
  await page.waitForFunction((n) => document.querySelectorAll('[data-clip]').length >= n, n, { timeout: 60000 });
  const ms = await page.evaluate(() => performance.now());
  const lt = await page.evaluate(() => window.__lt.length);
  await ctx.close();
  return { clips_page_ms: ms, rows: n, long_tasks_n: lt, errors };
}

const out = { base, chrome: version, runs: RUNS, clips: {}, clips_page: [], pdf: {} };
for (const id of ids.split(',')) {
  out.clips[id] = [];
  out.pdf[id] = [];
  for (let i = 0; i < RUNS; i++) {
    out.clips[id].push(await reviewRun(id));
    const t0 = performance.now();
    const r = await fetch(`${base}/api/clips/${id}/export/pdf`);
    await r.arrayBuffer();
    out.pdf[id].push(r.ok ? performance.now() - t0 : null);
  }
}
for (let i = 0; i < RUNS; i++) out.clips_page.push(await clipsRun());
await browser.close();

const keys = ['review_load_ms', 'first_chart_ms', 'scrub_frame_med_ms', 'scrub_frame_p95_ms', 'scrub_frames_over_50ms', 'long_tasks_n', 'long_tasks_ms', 'tab_switch_ms', 'heap_mb'];
out.median = {};
for (const [id, rs] of Object.entries(out.clips)) {
  out.median[id] = Object.fromEntries(keys.map((k) => [k, r1(med(rs.map((r) => r[k])))]));
  out.median[id].pdf_ms = r1(med(out.pdf[id]));
  out.median[id].errors = rs.flatMap((r) => r.errors);
}
out.median.clips_page_ms = r1(med(out.clips_page.map((r) => r.clips_page_ms)));
out.median.clips_page_rows = out.clips_page[0]?.rows;
if (outPath) fs.writeFileSync(outPath, JSON.stringify(out, null, 1));
console.log(JSON.stringify(out.median, null, 1));
