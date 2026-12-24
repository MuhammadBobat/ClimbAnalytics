import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage, noHorizontalOverflow } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4606); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });
const J = async (p, o) => (await fetch(mock.base + '/api' + p, o)).json();

test('F6: create, rename, grade 0 to 15, delete a route', async () => {
  await mock.reset('empty');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/routes' });
  await page.locator('[data-testid=empty]').waitFor();
  assert.equal(await page.locator('[data-testid=new-grade] option').count(), 17, 'no grade + V0..V15');
  await page.locator('[data-testid=new-name]').fill('Green slab');
  await page.locator('[data-testid=new-grade]').selectOption('15');
  await page.locator('[data-testid=create-route]').click();
  await page.waitForURL(/#\/routes\/r_/);
  assert.match(await page.locator('[data-testid=eyebrow]').innerText(), /V15/i);
  await page.locator('[data-testid=edit-route]').click();
  await page.locator('[data-testid=rename-input]').fill('Green slab 2');
  await page.locator('[data-testid=rename-grade]').selectOption('');
  await page.locator('[data-testid=rename-save]').click();
  await page.getByRole('heading', { name: 'Green slab 2' }).waitFor();
  assert.match(await page.locator('[data-testid=eyebrow]').innerText(), /No grade/i);
  assert.equal((await J('/routes'))[0].grade, null);
  await page.locator('[data-testid=edit-route]').click();
  await page.locator('[data-testid=delete-route]').click();
  await page.locator('[data-testid=confirm-no]').click();
  assert.equal((await J('/routes')).length, 1);
  await page.locator('[data-testid=delete-route]').click();
  await page.locator('[data-testid=confirm-yes]').click();
  await page.waitForURL(/#\/routes$/);
  assert.equal((await J('/routes')).length, 0);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F6: route page table, chart, camera warning, assign, compare two', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/routes/r_00000001' });
  await page.locator('[data-testid=attempts]').waitFor();
  assert.equal(await page.locator('[data-attempt]').count(), 3);
  assert.match(await page.locator('.ca-banner--warn').innerText(), /Camera position was not checked\. Compare with care\./);
  assert.equal(await page.locator('[data-testid=chart] path[data-series]').count(), 3, 'three overlaid series');
  // columns follow the chosen measures
  const heads = await page.locator('[data-testid=attempts] thead th').count();
  await page.locator('[data-testid=measure-picker] summary').click();
  await page.locator('[data-measure-pick=pelvis_speed_p90]').check();
  await page.waitForFunction((n) => document.querySelectorAll('[data-testid=attempts] thead th').length === n + 1, heads);
  // unassign and assign by hand
  await page.locator('[data-attempt=c_aaaa0003] [data-testid=unassign]').click();
  await page.waitForFunction(() => document.querySelectorAll('[data-attempt]').length === 2);
  assert.equal((await J('/clips/c_aaaa0003')).clip.attempt.route_id, null);
  await page.locator('[data-testid=assign-select]').selectOption('c_aaaa0003');
  await page.locator('[data-testid=assign]').click();
  await page.waitForFunction(() => document.querySelectorAll('[data-attempt]').length === 3);
  // compare two
  await page.locator('.ca-seg button', { hasText: 'Compare two' }).click();
  await page.locator('[data-testid=compare]').waitFor();
  assert.equal(await page.locator('[data-side]').count(), 2);
  assert.equal(await page.locator('[data-testid=compare] [data-testid=overlay]').count(), 2);
  assert.ok(await page.locator('[data-side="0"] [data-measure]').count() > 5);
  await page.locator('[data-testid=cmp-1]').selectOption({ index: 2 });
  await page.locator('[data-side="1"] [data-measure]').first().waitFor();
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F6: route with one attempt says so; phone layout fits', async () => {
  await mock.reset('seeded');
  await J('/clips/c_aaaa0002', { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ route_id: 'r_00000002' }) });
  const { page, errors, ctx } = await openPage(browser, { width: 390, height: 844, base: mock.base, hash: '#/routes/r_00000002' });
  await page.locator('[data-testid=attempts]').waitFor();
  await page.locator('.ca-seg button', { hasText: 'Compare two' }).click();
  await page.locator('[data-testid=compare-empty]').waitFor();
  assert.match(await page.locator('[data-testid=compare-empty]').innerText(), /One attempt so far/);
  assert.ok(await noHorizontalOverflow(page));
  await page.goto(mock.base + '/#/routes/r_00000001'); await page.locator('[data-testid=attempts]').waitFor();
  assert.ok(await noHorizontalOverflow(page));
  assert.deepEqual(errors, []);
  await ctx.close();
});
