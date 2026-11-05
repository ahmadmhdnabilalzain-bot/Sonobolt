// Localhost stills. PW=<playwright index.js> node tools/shots.mjs <url-path> <out-prefix> <w> <h> <dpr> <s1,s2,...> [settle-ms] [touch]
// s values are scroll positions in screens. Always closes the browser.
import { createRequire } from 'node:module';
const req = createRequire(import.meta.url);
const { chromium } = req(process.env.PW);
const [path, out, w, h, dpr, list, settle = '250', touch = ''] = process.argv.slice(2);
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] });
try {
  const ctx = await b.newContext({ viewport: { width: +w, height: +h }, deviceScaleFactor: +dpr, isMobile: touch === 'touch', hasTouch: touch === 'touch' });
  const p = await ctx.newPage();
  p.on('pageerror', (e) => console.log('PAGEERROR', e.message));
  p.on('console', (m) => { if (m.type() === 'error') console.log('CONSOLE', m.text()); });
  const base = process.env.BASE || 'http://localhost:4320';
  await p.goto(base + path, { waitUntil: 'load' });
  await p.waitForTimeout(+settle + 300);
  for (const s of list.split(',')) {
    await p.evaluate((s) => scrollTo({ top: s * (document.getElementById('zip')?.clientHeight || innerHeight), behavior: 'instant' }), +s);
    await p.waitForTimeout(+settle);
    await p.screenshot({ path: `${out}-${s}.jpg`, type: 'jpeg', quality: 86 });
  }
  console.log(await p.evaluate(() => JSON.stringify(window.__film ? window.__film.zip.info : null)));
} finally { await b.close(); }
