// F8: click through every screen at 1280 and 390 wide, light and dark. Nothing overflows sideways, no console errors,
// and each screen has the structure of its design file in app/design/screens/ (title, panel heads, ca-*/v-* parts).
// Screenshots go to SHOTS_DIR (outside the repo).
import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startMock, launch, openPage, noHorizontalOverflow, shot } from './lib.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const DESIGN = path.resolve(here, '../../design/screens');
let mock, browser;
test.before(async () => { mock = await startMock(4608); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

// screen name, design file, hash, a selector that is there when the screen has loaded
const SCREENS = [
  ['clips', 'Clips', '#/clips', '.ca-clip'],
  ['upload', 'Main', '#/upload', '[data-testid=dropzone]'],
  ['processing', 'Processing', '#/clips/c_aaaa0005', '[data-testid=stages]'],
  ['failed', null, '#/clips/c_aaaa0004', '.ca-banner--error'],
  ['review', 'Review', '#/clips/c_aaaa0001', '[data-testid=chart]'],
  ['review-warnings', null, '#/clips/c_aaaa0002', '.ca-banner--warn'],
  ['routes', null, '#/routes', '[data-testid=route-list]'],
  ['route', 'RoutePage', '#/routes/r_00000001', '[data-testid=attempts]'],
  ['method', 'Method', '#/method', '.ca-index'],
  ['settings', 'Settings', '#/settings', '.ca-seg'],
];
// Parts of the design that are not in this version (hold layer, heatmap), or that only exist inside a dialog or as mock-picture furniture.
const NOT_IN_VERSION = new Set(['v-hold', 'v-hold-route', 'v-hold-finish', 'v-route', 'v-contact', 'v-hold-start', 'v-pick', 'v-heat1', 'v-heat2', 'v-heat3', 'v-heat4', 'v-heat5', 'v-wall', 'v-grid',
  'ca-tag--warn' /* the design's Upload checks tag is a sample warning; ours says the checks run after upload */, 'ca-nav__crumb' /* "/ UK" in the design: no data for it in the contract */, 'v-filled', 'v-joint--filled' /* only on frames that have filled keypoints: checked below */, 'v-s2' /* design's "last attempt" line: not built */, 'ca-scrim', 'ca-modal', 'ca-scrub__tick', 'ca-scrub__band', 'ca-drop__glyph', 'ca-empty', 'ca-banner--error', 'ca-banner--info', 'ca-banner--warn']);

const probe = () => ({
  h1: (document.querySelector('h1') || {}).innerText || '',
  heads: [...document.querySelectorAll('.ca-panel__head > .ca-label')].map((e) => e.textContent.trim().toLowerCase()),
  classes: [...new Set([...document.querySelectorAll('[class]')].flatMap((e) => [...e.classList]).filter((c) => /^(ca|v)-/.test(c)))],
});

test('F8: every screen, 1280 and 390, light and dark: no overflow, no console errors', async () => {
  for (const width of [1280, 390]) for (const theme of ['light', 'dark']) {
    await mock.reset('seeded');
    for (const [name, , hash, ready] of SCREENS) {
      const { page, errors, ctx } = await openPage(browser, { width, height: width === 390 ? 844 : 900, theme, base: mock.base, hash });
      await page.locator(ready).first().waitFor({ timeout: 15000 });
      await page.waitForTimeout(250);
      const tag = `${name} ${width} ${theme}`;
      assert.equal(await page.locator('html').getAttribute('data-theme'), theme, tag);
      assert.ok(await noHorizontalOverflow(page), `overflow: ${tag}`);
      assert.deepEqual(errors, [], tag);
      if (width === 390) { assert.ok(await page.locator('.ca-tabbar').isVisible(), `tab bar: ${tag}`); assert.ok(!(await page.locator('.ca-nav').isVisible()), `nav: ${tag}`); }
      else { assert.ok(await page.locator('.ca-nav').isVisible(), `nav: ${tag}`); assert.ok(!(await page.locator('.ca-tabbar').isVisible()), `tabbar hidden: ${tag}`); }
      if (theme === 'dark') assert.equal(await page.evaluate(() => getComputedStyle(document.getElementById('app')).backgroundColor), 'rgb(11, 13, 15)', tag);
      if (name === 'method') for (const s of ['measures', 'tags', 'limits', 'filming']) { await page.locator(`[data-section=${s}]`).click(); assert.ok(await noHorizontalOverflow(page), `overflow: method/${s} ${tag}`); }
      await shot(page, `${name}-${width}-${theme}`);
      await ctx.close();
    }
  }
});

test('F8: each screen has the structure of its design file', async () => {
  await mock.reset('seeded');
  const design = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const dpage = await design.newPage();
  for (const [name, file, hash, ready] of SCREENS.filter((s) => s[1])) {
    await dpage.goto('file://' + path.join(DESIGN, file + '.html'), { waitUntil: 'domcontentloaded' });
    const want = await dpage.evaluate(probe);
    const { page, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash });
    await page.locator(ready).first().waitFor();
    let got = await page.evaluate(probe);
    if (name === 'route') { // the design shows both modes on one page: join the classes of the compare mode
      await page.locator('.ca-seg button', { hasText: 'Compare two' }).click(); await page.locator('[data-testid=compare]').waitFor();
      const c2 = await page.evaluate(probe); got = { ...got, classes: [...new Set([...got.classes, ...c2.classes])] };
    }
    if (name !== 'route') assert.equal(got.h1.toLowerCase(), want.h1.toLowerCase(), `${name}: title`);
    if (name === 'method') { // the design shows the measure panels under the first index item: join the classes of the Measures section
      await page.locator('[data-section=measures]').click(); await page.locator('.ca-panel .ca-tag').first().waitFor();
      const c2 = await page.evaluate(probe); got = { ...got, classes: [...new Set([...got.classes, ...c2.classes])] };
      // since overnight phase 2 a measure's tag comes from the catalogue, which has no 'Not available' measure: the
      // grey tag now shows in the Reliability tags section only, so join that section's classes too
      await page.locator('[data-section=tags]').click(); await page.locator('[data-tag-row]').first().waitFor();
      const c3 = await page.evaluate(probe); got = { ...got, classes: [...new Set([...got.classes, ...c3.classes])] };
    }
    // renamed on purpose (overnight phase 8): the chart panels use the everyday measure words of phase 4
    const RENAMED = { 'pelvis speed': 'hip speed' };
    for (const head0 of want.heads) {
      const head = RENAMED[head0] || head0;
      if (name === 'review' && head === 'time across the wall') continue; // heatmap: placeholder, not built (BRIEF)
      if (name === 'upload' && head === 'checks') assert.ok(got.heads.includes(head));
      assert.ok(got.heads.includes(head), `${name}: panel "${head}" missing; has ${got.heads}`);
    }
    const missing = want.classes.filter((c) => !got.classes.includes(c) && !NOT_IN_VERSION.has(c) && !(name === 'route' && c === 'v-band') && !(name === 'review' && c === 'v-band') && !(name === 'review' && c === 'ca-tag--off')); // ca-tag--off: on the review it marked the hold layers Not available; job 7 hides those rows unless the hold-based switch is on (D-097) // v-band: the design shades a stretch in the route chart; ours shaded pauses on the review chart until the tips follow-up hid them (OD-41)
    assert.deepEqual(missing, [], `${name}: design classes not used`);
    await ctx.close();
  }
  // reliability is a shape: a filled (gap) keypoint is drawn dotted, a seen one solid
  { const o = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0001' });
    await o.page.locator('[data-testid=chart]').waitFor();
    await o.page.locator('video').evaluate((v) => { v.currentTime = 4.3; });
    await o.page.locator('.v-joint--filled:visible').first().waitFor({ timeout: 5000 });
    assert.ok(await o.page.locator('line.v-filled:visible').count() > 0);
    assert.ok(await o.page.locator('.v-joint:not(.v-joint--filled):visible').count() > 5);
    await o.ctx.close(); }
  // design: the tag set and the layer list
  const { page, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-measure]').first().waitFor();
  assert.deepEqual(await page.locator('[data-layer-row]').evaluateAll((a) => a.map((x) => x.dataset.layerRow)), ['skeleton', 'com', 'climb_window']);   // climb_window: job 3 draft layer, not in the design file; holds, route, contacts: hidden unless the hold-based switch is on (job 7, D-097; shown in F12)
  await ctx.close(); await design.close();
});

test('F8: states: empty, failed, warnings, confirm delete (phone)', async () => {
  await mock.reset('empty');
  let o = await openPage(browser, { width: 390, height: 844, base: mock.base, hash: '#/clips' });
  await o.page.locator('[data-testid=empty]').waitFor(); await shot(o.page, 'state-empty-390'); assert.ok(await noHorizontalOverflow(o.page)); await o.ctx.close();
  await mock.reset('seeded');
  o = await openPage(browser, { width: 390, height: 844, base: mock.base, hash: '#/clips' });
  await o.page.locator('[data-failed]').waitFor(); await shot(o.page, 'state-failed-390');
  await o.page.locator('[data-testid=delete-failed]').click();
  await o.page.locator('[data-testid=confirm-dialog]').waitFor();
  const r = await o.page.locator('.ca-modal').boundingBox(); assert.ok(r.x >= 0 && r.x + r.width <= 390, 'dialog fits the phone');
  await shot(o.page, 'state-confirm-390'); assert.deepEqual(o.errors, []); await o.ctx.close();
});
