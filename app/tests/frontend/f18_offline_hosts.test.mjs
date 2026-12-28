import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startMock, launch, openPage } from './lib.mjs';

// Job 9 (DECISIONS.md D-100): the front end works offline. (1) A scan of every file the app serves from app/frontend for
// an outside host (any http(s):// or protocol-relative // address that is not this computer). (2) In the browser, every
// screen is opened against the mock and every request the page makes must go to the page's own address.
const here = path.dirname(fileURLToPath(import.meta.url));
const FRONT = path.resolve(here, '../../frontend');
// Not loaded by the page: the font licence texts (they carry the licence's own web addresses), the folder's README and the
// mock API (mock/, a node test server that only the tests start; it parses request paths against a dummy base 'http://x').
const NOT_SERVED_TO_THE_PAGE = [/^fonts\/LICENSE-[\w-]+\.txt$/, /^README\.md$/, /^mock\//];
// The SVG namespace is a name used by createElementNS, never fetched.
const NOT_A_REQUEST = new Set(['http://www.w3.org/2000/svg']);
const LOCAL = /^(127\.0\.0\.1|localhost)(:(\d+|\$\{\w+\}))?$/;

const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]));

test('F18: no file of the front end names an outside host', () => {
  const files = walk(FRONT).map((f) => path.relative(FRONT, f).split(path.sep).join('/')).filter((f) => !/\.(woff2|png|jpe?g|mp4|mov)$/i.test(f));
  assert.ok(files.length > 20, 'the scan found too few files');
  const hits = [];
  for (const rel of files) {
    if (NOT_SERVED_TO_THE_PAGE.some((r) => r.test(rel))) continue;
    const text = fs.readFileSync(path.join(FRONT, rel), 'utf8');
    for (const m of text.matchAll(/\b(https?|wss?|ftp):\/\/([^\s"'`)<>\\/]+)[^\s"'`)<>\\]*/gi)) {
      if (NOT_A_REQUEST.has(m[0]) || LOCAL.test(m[2])) continue;
      hits.push(`${rel}: ${m[0]}`);
    }
    // protocol-relative addresses in attributes, CSS url() and imports: src="//cdn...", url(//cdn...), from '//cdn...'
    for (const m of text.matchAll(/(?:src|href|action)\s*=\s*["']\/\/[^"']+|url\(\s*["']?\/\/[^)]+|(?:import|from)\s*\(?\s*["']\/\/[^"']+|@import\s+["']\/\/[^"']+/gi)) hits.push(`${rel}: ${m[0]}`);
  }
  assert.deepEqual(hits, [], hits.join('\n'));
});

let mock, browser;
test.before(async () => { mock = await startMock(4618); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

const SCREENS = [['#/clips', '.ca-clip'], ['#/upload', '[data-testid=dropzone]'], ['#/clips/c_aaaa0001', '[data-testid=chart]'],
  ['#/routes', '[data-testid=route-list]'], ['#/routes/r_00000001', '[data-testid=attempts]'], ['#/method', '.ca-index'], ['#/settings', '.ca-seg']];

test('F18: every request a screen makes goes to the app itself', async () => {
  const own = new URL(mock.base).host, outside = [];
  for (const [hash, ready] of SCREENS) {
    await mock.reset('seeded');
    const { page, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash, guideSeen: hash !== '#/upload', allow: ['status of 4'] });
    page.on('request', (r) => { const u = new URL(r.url()); if (!['data:', 'blob:'].includes(u.protocol) && u.host !== own) outside.push(`${hash}: ${r.url()}`); });
    await page.reload();
    await page.locator(ready).first().waitFor();
    await page.waitForLoadState('networkidle');
    await ctx.close();
  }
  assert.deepEqual(outside, [], outside.join('\n'));
});
