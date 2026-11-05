// Generates the still WebPs from the real engine. PW=<playwright index.js> node tools/stills.mjs assets/stills, with the server running on 4320.
import { createRequire } from 'node:module';
import fs from 'node:fs';
const req = createRequire(import.meta.url);
const { chromium } = req(process.env.PW);
const dir = process.argv[2];
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist'] });
const shots = { hero: 0, macro: 1.7, seam: 3.3, column: 4.0, close: 'close', band: 2.62 };
try {
  for (const [w, h, d, tag, q] of [[428, 926, 1.4, 'p', 0.62], [1440, 900, 1, 'd', 0.7]]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: d });
    const p = await ctx.newPage();
    await p.goto('http://localhost:4320/?force&noarrival&grab', { waitUntil: 'load' });
    await p.waitForFunction(() => window.__film, null, { timeout: 20000 });
    for (const [name, s] of Object.entries(shots)) {
      await p.evaluate((s) => {
        const vh = document.getElementById('zip').clientHeight;
        const y = s === 'close' ? document.querySelector('[data-scene=close]').getBoundingClientRect().top + scrollY : s * vh;
        scrollTo({ top: y, behavior: 'instant' });
      }, s);
      await p.waitForTimeout(500);
      const data = await p.evaluate((q) => { window.__film.zip.render(window.__film.st); return document.getElementById('zip').toDataURL('image/webp', q); }, name === 'band' ? q * 0.62 : q);
      const buf = Buffer.from(data.split(',')[1], 'base64');
      fs.writeFileSync(`${dir}/${name}-${tag}.webp`, buf);
      console.log(name, tag, buf.length);
    }
    await ctx.close();
  }
} finally { await b.close(); }
