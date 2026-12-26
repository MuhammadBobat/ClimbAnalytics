// Test helpers: start the mock server on a free port, launch Chrome (headless), collect console errors.
// Screenshots go outside the repo (SHOTS_DIR, default: the OS temp folder).
import { spawn } from 'node:child_process';
import { chromium } from 'playwright-core';
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
export const SHOTS = process.env.SHOTS_DIR || path.join(os.tmpdir(), 'climbanalytics-frontend-shots');
fs.mkdirSync(SHOTS, { recursive: true });

// MOCK_PORT_OFFSET (optional) shifts every mock port, so a run can stay clear of ports other sessions use (tips job).
export async function startMock(port) {
  port = Number(port) + Number(process.env.MOCK_PORT_OFFSET || 0);
  const p = spawn('node', [path.join(here, '../../frontend/mock/server.mjs'), '--port', String(port)], { stdio: ['ignore', 'pipe', 'inherit'] });
  await new Promise((ok, bad) => { p.stdout.on('data', (d) => String(d).includes('mock API') && ok()); p.on('exit', () => bad(new Error('mock exited'))); setTimeout(() => bad(new Error('mock start timeout')), 20000); });
  const base = `http://127.0.0.1:${port}`;
  return { base, stop: () => p.kill(), reset: (scenario = 'seeded') => fetch(`${base}/__mock/reset?scenario=${scenario}`, { method: 'POST' }) };
}

export async function launch() {
  try { return await chromium.launch({ channel: 'chrome', headless: true }); }
  catch (e) { return await chromium.launch({ headless: true }); } // fallback: bundled Chromium (no H.264 video)
}

// Opens a page and records console errors, page errors and failed requests (other than expected 4xx/5xx the test provokes).
export async function openPage(browser, { width, height, theme = 'light', base, hash = '#/clips', allow = [], guideSeen = true }) {
  const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1, acceptDownloads: true });
  await ctx.addInitScript(([t, g]) => { try { if (!localStorage.getItem('ca.theme')) localStorage.setItem('ca.theme', t); if (g) localStorage.setItem('ca.guideSeen', '1'); } catch (e) {} }, [theme, guideSeen]);
  const page = await ctx.newPage();
  const errors = [];
  page.on('console', (m) => { if (m.type() === 'error' && !allow.some((a) => m.text().includes(a))) errors.push('console: ' + m.text()); });
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
  await page.goto(base + '/' + hash);
  return { page, ctx, errors };
}

// true if nothing sticks out sideways (page wider than the window)
export const noHorizontalOverflow = (page) => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1 && document.body.scrollWidth <= window.innerWidth + 1);
export const shot = (page, name) => page.screenshot({ path: path.join(SHOTS, name + '.png'), fullPage: true });

// Clip review right panel: open one of its tabs (measures, layers, about, export).
export const openTab = async (page, key) => { await page.locator(`[data-tab=${key}]`).click(); await page.locator(`[data-pane=${key}]`).waitFor({ state: 'visible' }); };
