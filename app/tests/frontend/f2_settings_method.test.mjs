import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage, noHorizontalOverflow } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4602); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

test('F2: settings, required sex, storage, delete everything asks first', async () => {
  await mock.reset('nosex');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/settings' });
  await page.getByText('Required', { exact: true }).waitFor();
  assert.equal(await page.locator('.ca-seg button[aria-pressed="true"]').count(), 0, 'sex has no default');
  await page.locator('.ca-seg button', { hasText: 'Female' }).click();
  await page.locator('.ca-seg button[aria-pressed="true"]:text-is("Female")').waitFor();
  assert.equal((await (await fetch(mock.base + '/api/settings')).json()).sex, 'female');
  await page.getByText('Videos', { exact: true }).waitFor();
  assert.match(await page.locator('.ca-panel', { hasText: 'Storage' }).innerText(), /MB|KB|GB/);

  // theme switch here is the same theme as the nav toggle
  await page.locator('.ca-switch input[aria-label="Dark theme"]').check();   // job 3 added a second switch (written observations)
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
  assert.ok(await page.locator('[data-testid=theme-toggle]').isChecked());

  // delete: cancel keeps data, Escape keeps data, confirm removes it
  await page.locator('[data-testid=delete-all]').click();
  await page.locator('[data-testid=confirm-dialog]').waitFor();
  await page.locator('[data-testid=confirm-no]').click();
  assert.ok((await (await fetch(mock.base + '/api/clips')).json()).length > 0);
  await page.locator('[data-testid=delete-all]').click();
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('[data-testid=confirm-dialog]').count(), 0);
  assert.ok((await (await fetch(mock.base + '/api/clips')).json()).length > 0);
  await page.locator('[data-testid=delete-all]').click();
  await page.locator('[data-testid=confirm-yes]').click();
  await page.getByText('All clips and routes were removed.').waitFor();
  assert.equal((await (await fetch(mock.base + '/api/clips')).json()).length, 0);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F2: method page lists sections and the measures from the catalogue', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 390, height: 844, base: mock.base, hash: '#/method' });
  assert.equal(await page.locator('.ca-index li[aria-current="true"]').innerText(), 'Filming01');
  await page.locator('[data-section=measures]').click();
  await page.locator('.ca-panel', { hasText: 'Time in traction' }).waitFor();
  assert.ok(await page.locator('[data-catalogue-measure]').count() >= 5);   // from GET /catalogue (v0.1.1)
  await page.locator('[data-section=tags]').click();
  assert.equal(await page.locator('[data-tag-row]').count(), 4);
  assert.ok(await noHorizontalOverflow(page));
  assert.deepEqual(errors, []);
  await ctx.close();
});
