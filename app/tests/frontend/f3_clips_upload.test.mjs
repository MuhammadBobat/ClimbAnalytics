import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { startMock, launch, openPage, noHorizontalOverflow } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4603); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

test('F3: clips list shows ready, warning, processing and failed rows; failed row offers retry and delete', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base });
  await page.locator('.ca-clip').first().waitFor();
  assert.equal(await page.locator('.ca-clip').count(), 5);
  assert.equal(await page.locator('[data-clip=c_aaaa0001] .ca-tag:text-is("Ready")').count(), 1);
  assert.match(await page.locator('[data-clip=c_aaaa0002]').innerText(), /2 warnings/i);
  assert.equal(await page.locator('[data-clip=c_aaaa0005] .ca-tag:text-is("Processing")').count(), 1);
  assert.equal(await page.locator('[data-failed=c_aaaa0004] .ca-tag:text-is("Failed")').count(), 1);
  assert.match(await page.locator('[data-failed=c_aaaa0004] .ca-banner').innerText(), /The file could not be read\./);
  assert.match(await page.locator('[data-clip=c_aaaa0001]').innerText(), /Blue arete/);
  // delete asks first
  await page.locator('[data-testid=delete-failed]').click();
  await page.locator('[data-testid=confirm-no]').click();
  assert.equal(await page.locator('[data-failed=c_aaaa0004]').count(), 1);
  await page.locator('[data-testid=delete-failed]').click();
  await page.locator('[data-testid=confirm-yes]').click();
  await page.locator('[data-failed=c_aaaa0004]').waitFor({ state: 'detached' });
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F3: empty state, and phone layout does not overflow', async () => {
  await mock.reset('empty');
  const { page, errors, ctx } = await openPage(browser, { width: 390, height: 844, base: mock.base });
  await page.locator('[data-testid=empty]').waitFor();
  assert.match(await page.locator('[data-testid=empty]').innerText(), /No clips yet/);
  assert.ok(await noHorizontalOverflow(page));
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F3: upload refuses when sex is unset, with a link to Settings', async () => {
  await mock.reset('nosex');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/upload' });
  await page.getByText('Set sex first').waitFor();
  assert.ok(await page.locator('[data-testid=choose]').isDisabled());
  await page.locator('[data-testid=to-settings]').click();
  assert.equal(new URL(page.url()).hash, '#/settings');
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F3: filming guide shows once on first use, upload goes to processing', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/upload', guideSeen: false });
  await page.locator('[data-testid=guide-dialog]').waitFor();
  await page.locator('[data-testid=guide-ok]').click();
  assert.equal(await page.locator('[data-testid=guide-dialog]').count(), 0);
  await page.reload();
  await page.locator('[data-testid=dropzone]').waitFor();
  assert.equal(await page.locator('[data-testid=guide-dialog]').count(), 0, 'not shown a second time');
  assert.equal(await page.locator('[data-testid=filming] .h2').count(), 3);
  // a stand-in file (text bytes named .mp4; the mock discards it)
  const f = path.join(os.tmpdir(), 'standin.mp4'); fs.writeFileSync(f, 'not a real video');
  // limits are shown; a file that is not a video is refused before upload with a plain message
  assert.match(await page.locator('[data-testid=limits]').innerText(), /Up to \d+ MB and \d+ min/i);
  const t = path.join(os.tmpdir(), 'notes.txt'); fs.writeFileSync(t, 'plain text');
  await page.locator('[data-testid=file-input]').setInputFiles(t);
  await page.locator('.ca-banner--error', { hasText: 'could not be read as a video' }).waitFor();
  // a video: confirmation with the facts and the estimate (labelled estimate), then Start (overnight phase 3)
  await page.locator('[data-testid=file-input]').setInputFiles(f);
  await page.locator('[data-testid=confirm-upload]').waitFor();
  assert.match(await page.locator('[data-testid=estimate]').innerText(), /\(estimate\)/);
  await page.locator('[data-testid=start-upload]').click();
  await page.waitForURL(/#\/clips\/c_[0-9a-f]{8}$/);
  assert.deepEqual(errors, []);
  await ctx.close();
});
