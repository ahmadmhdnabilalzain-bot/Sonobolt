// Renders the home page's stills, one per section, phone and wide, into ../assets/scenes/<name>-<phone|wide>.webp.
// They are the reduced-motion page, the no-WebGL page, and the hero's first paint before the scene is built: time 0 and arrival 0,
// the live hero's own first frame.
// From site-v3: node build.mjs && node tools/serve.mjs 4320, then PW=<playwright index.js> node concepts/tools/stills.mjs
import { createRequire } from 'node:module';
import fs from 'node:fs';
const { chromium } = createRequire(import.meta.url)(process.env.PW);
const OUT = 'assets/scenes', T = 0, Q = +(process.env.Q || .74);
// name, section position, arrival (0 = the hero's first frame, which the live scene settles from)
const SHOTS = [['desk-hero', 0, 0], ['desk-meter', 1, 1], ['lock', 2, 1], ['driver', 3, 1], ['range', 4, 1], ['close', 5, 1]];
fs.mkdirSync(OUT, { recursive: true });
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] });
try {
  for (const [mode, vp] of [['phone', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }], ['wide', { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 }]]) {
    const ctx = await b.newContext(vp); const p = await ctx.newPage();
    p.on('pageerror', (e) => console.log('PAGEERROR', e.message));
    await p.goto('http://localhost:4320/?capture&level=0'); await p.waitForFunction(() => window.__ready, null, { timeout: 60000 });
    const tops = await p.evaluate(() => window.__measure());
    for (const [name, s, arrive] of SHOTS) {
      await p.evaluate(([t, y, a]) => window.__seek(t, y, a), [T, Math.round(tops[s]), arrive]);
      const url = await p.evaluate((q) => window.__still('image/webp', q), Q);
      const buf = Buffer.from(url.split(',')[1], 'base64'); fs.writeFileSync(`${OUT}/${name}-${mode}.webp`, buf);
      console.log(mode, name, buf.length);
    }
    await ctx.close();
  }
} finally { await b.close(); }
