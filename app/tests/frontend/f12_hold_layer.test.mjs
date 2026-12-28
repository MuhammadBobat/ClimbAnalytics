// Hold layer plumbing (contract 0.2.0, overnight phase 6), against the mock API with hand-written stand-in holds for
// c_aaaa0001 only. Checks the wiring (layers, route check, tap-to-correct, keyboard) from the DOM; no accuracy meaning.
import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage, openTab, noHorizontalOverflow } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4612); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });
// job 7 (0.8.0): hold-based results show only with the Settings switch on (default off); these tests switch it on
const holdOn = () => fetch(mock.base + '/api/settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ show_hold_results: true }) });

test('F12: without hold data the three layers are Not available and Route check says the five settings are unset', async () => {
  await mock.reset('seeded'); await holdOn();
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0002', allow: ['status of 409'] });
  await openTab(page, 'layers');
  for (const k of ['holds', 'route', 'contacts']) {
    assert.ok(await page.locator(`[data-layer-row=${k}] input`).isDisabled(), k);
    assert.match(await page.locator(`[data-layer-row=${k}]`).innerText(), /Not available/i);
  }
  await page.locator('[data-testid=route-check]').click();
  await page.locator('[data-testid=unset-params] li').first().waitFor();
  assert.equal(await page.locator('[data-testid=unset-params] li').count(), 5);
  assert.match(await page.locator('[data-testid=empty]').innerText(), /Not available/);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F12: with stand-in hold data the layers draw, under one exploratory line; route check toggles holds by tap and keyboard and saves', async () => {
  await mock.reset('holds'); await holdOn();
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=chart]').waitFor();
  await openTab(page, 'layers');
  for (const k of ['holds', 'route', 'contacts']) {
    assert.equal(await page.locator(`[data-layer-row=${k}] input`).isDisabled(), false, k);
    // ui-tidy-1228 (D-099): no tag per layer; the hold layers share one "Exploratory and unvalidated" line
    assert.doesNotMatch(await page.locator(`[data-layer-row=${k}]`).innerText(), /Exploratory/i);
  }
  assert.match(await page.locator('[data-testid=hold-status-line]').innerText(), /^Exploratory and unvalidated/);
  assert.equal(await page.locator('[data-testid=overlay] g[data-layer=holds]').evaluate((g) => g.style.display), 'none', 'off by default');
  await page.locator('[data-layer-row=holds] label').click();
  await page.locator('[data-layer-row=route] label').click();
  await page.waitForFunction(() => document.querySelector('[data-testid=overlay] g[data-layer=holds]').style.display === '');
  assert.equal(await page.locator('[data-testid=overlay] g[data-layer=holds] polygon').count(), 5);
  assert.equal(await page.locator('[data-testid=overlay] g[data-layer=route] polygon').count(), 3);

  await page.locator('[data-testid=route-check]').click();
  await page.locator('[data-testid=hold-map] polygon').first().waitFor();
  assert.match(await page.locator('.ca-banner--warn').innerText(), /Exploratory/);
  assert.equal(await page.locator('[data-testid=hold-map] polygon[data-in-route=true]').count(), 3);
  // tap hold 1 (not in the found route): in; keyboard Enter on hold 2 (in the route): out
  await page.locator('[data-testid=hold-map] polygon[data-hold="1"]').click();
  assert.equal(await page.locator('[data-testid=hold-map] polygon[data-hold="1"]').getAttribute('aria-pressed'), 'true');
  await page.locator('[data-testid=hold-map] polygon[data-hold="2"]').focus();
  await page.keyboard.press('Enter');
  assert.equal(await page.locator('[data-testid=hold-map] polygon[data-hold="2"]').getAttribute('aria-pressed'), 'false');
  assert.equal(await page.locator('[data-testid=hold-list] input[data-hold="2"]').isChecked(), false, 'list alternative follows');
  // a volume is not a route hold and cannot be toggled
  assert.equal(await page.locator('[data-testid=hold-map] polygon[data-hold="3"]').getAttribute('tabindex'), '-1');
  const put = page.waitForRequest((r) => r.method() === 'PUT' && r.url().endsWith('/route/correction'));
  await page.locator('[data-testid=save-route]').click();
  assert.deepEqual(JSON.parse((await put).postData()), { add: [1], remove: [2] });
  await page.locator('[data-testid=route-msg]', { hasText: 'does not change any whole-clip measure' }).waitFor();
  const r = await (await fetch(mock.base + '/api/clips/c_aaaa0001/route')).json();
  assert.deepEqual(r.route_hold_ids, [0, 1, 4]); assert.equal(r.corrected, true);
  await page.locator('[data-testid=reset-route]').click();
  await page.locator('[data-testid=route-msg]', { hasText: 'found' }).waitFor();
  assert.deepEqual((await (await fetch(mock.base + '/api/clips/c_aaaa0001/route')).json()).route_hold_ids, [0, 2, 4]);
  assert.ok(await noHorizontalOverflow(page));
  assert.deepEqual(errors, []);
  await ctx.close();
});
