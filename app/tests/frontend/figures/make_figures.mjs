// Interface figures (second overnight run, phase 8). Regenerates the screenshots in app/tmp/figures/ (gitignored: the repo's
// pre-commit hook keeps new images out of git) from the MOCK
// server only: synthetic clips, synthetic frames and a test-pattern video, so no real person appears. Not a test.
//   cd app/tests/frontend && node figures/make_figures.mjs [out-dir]      (default: app/tmp/figures)
// Headless Chrome, 1280 x 900 CSS px at device scale 1. Each figure is listed in the README written
// beside the PNGs, with the mock scenario and address it shows.
import { startMock, launch, openPage, openTab } from '../lib.mjs';
import path from 'node:path';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(process.argv[2] || path.join(here, '../../../tmp/figures'));
fs.mkdirSync(OUT, { recursive: true });

// [file, caption, scenario, hash, theme, step]
const FIGS = [
  ['01_clips', 'Clips list: done, warning, failed and processing rows', 'seeded', '#/clips', 'light'],
  ['02_upload', 'Upload screen before a file is chosen', 'seeded', '#/upload', 'light'],
  ['03_review_measures', 'Clip review, Measures tab, with warnings shown above the video', 'seeded', '#/clips/c_aaaa0002', 'light'],
  ['04_review_layers', 'Clip review, Layers tab', 'seeded', '#/clips/c_aaaa0001', 'light', 'layers'],
  ['05_review_about', 'Clip review, About this clip tab: input checks and clip facts', 'seeded', '#/clips/c_aaaa0002', 'light', 'about'],
  ['06_review_export', 'Clip review, Export tab', 'seeded', '#/clips/c_aaaa0001', 'light', 'export'],
  ['07_review_table', 'Clip review with a chart data table open', 'seeded', '#/clips/c_aaaa0001', 'light', 'table'],
  ['08_review_dark', 'Clip review in the dark theme', 'seeded', '#/clips/c_aaaa0001', 'dark'],
  ['09_route', 'Route page, two attempts compared', 'seeded', '#/routes/r_00000001', 'light', 'compare'],
  ['10_method', 'Method page', 'seeded', '#/method', 'light'],
  ['11_settings', 'Settings page with the version panel', 'seeded', '#/settings', 'light'],
  ['12_first_use', 'First use: sex not yet set, so uploading is refused', 'nosex', '#/upload', 'light'],
];

const mock = await startMock(4651);
const browser = await launch();
const made = [];
try {
  for (const [file, caption, scenario, hash, theme, step] of FIGS) {
    await mock.reset(scenario);
    const ctxOpts = { width: 1280, height: 900, theme, base: mock.base, hash, allow: ['status of 4'] };
    const { page, ctx, errors } = await openPage(browser, ctxOpts);
    await page.waitForLoadState('networkidle');
    if (hash.startsWith('#/clips/')) await page.locator('[data-measure]').first().waitFor();
    if (step === 'table') await page.locator('[data-testid=chart-table-btn]').first().click();
    else if (step === 'compare') { await page.locator('.ca-seg button', { hasText: 'Compare two' }).click(); await page.locator('[data-testid=compare]').waitFor(); }
    else if (step) await openTab(page, step);
    await page.evaluate(() => { document.activeElement?.blur(); document.querySelectorAll('video').forEach((v) => v.pause()); });
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(OUT, file + '.png'), fullPage: false });
    made.push([file, caption, scenario, hash, theme, step || '', errors.length]);
    await ctx.close();
  }
} finally { await browser.close(); mock.stop(); }

const rows = made.map(([f, c, s, h, t, st, e]) => `| ${f}.png | ${c} | ${s} | \`${h}\` | ${t} | ${st} |${e ? ` ${e} console errors` : ''}`).join('\n');
fs.writeFileSync(path.join(OUT, 'README.md'), `# Interface figures

Made by \`app/tests/frontend/figures/make_figures.mjs\` on ${new Date().toISOString().slice(0, 10)}. Regenerate with:

    cd app/tests/frontend && node figures/make_figures.mjs

How they were made: the app's front end, served by the **mock API** (\`app/frontend/mock/server.mjs\`), in headless Chrome at
1280 x 900 CSS pixels, device scale 1. Every clip, number and chart is synthetic (\`app/frontend/mock/synth.mjs\`) and the
video is an ffmpeg test pattern, so **no real person and no real footage appears** in any figure. The numbers in them are
not results and must not be quoted as such. Clip names such as IMG_2412.MOV are only labels in the mock.

| File | Shows | Mock scenario | Address | Theme | Step |
|---|---|---|---|---|---|
${rows}
`);
console.log(`${made.length} figures in ${OUT}`);
for (const m of made) console.log(m.join('  '));
