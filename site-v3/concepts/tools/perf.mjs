// Frame pacing with touch emulation and CPU throttling, while real touch gestures scroll the page through every screen.
// node tools/perf.mjs <concept> [cpu rates, default 1,4,6] [seconds=14]. PW=<playwright index.js>. Server on 4331. Always closes the browser.
// What this proves: JS and draw submission hold up under a slower CPU, on this PC's GPU. It does NOT prove an iPhone GPU, Safari, or heat.
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)(process.env.PW);
const [name, rates = '1,4,6', secs = '14'] = process.argv.slice(2);
async function run(b, rate, label) {
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true });
  const p = await ctx.newPage(); const cdp = await ctx.newCDPSession(p);
  await p.goto(`http://localhost:4331/concepts/${name}/`);
  await p.waitForFunction(() => window.__ready && window.__stats); await p.waitForTimeout(1200);
  if (rate > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate });
  await p.evaluate(() => window.__reset());
  const end = Date.now() + +secs * 1000; let dir = -1;
  while (Date.now() < end) { // touch flicks, down the page and back
    const max = await p.evaluate(() => document.documentElement.scrollHeight - innerHeight), y = await p.evaluate(() => scrollY);
    if (y >= max - 4) dir = 1; if (y <= 4) dir = -1;
    await cdp.send('Input.synthesizeScrollGesture', { x: 195, y: 500, yDistance: dir * 620, speed: 1600, gestureSourceType: 'touch', repeatCount: 1 }).catch(() => {});
    await p.waitForTimeout(450);
  }
  const r = await p.evaluate(() => window.__stats());
  console.log(`${name} ${label} cpu ${rate}x`, JSON.stringify(r));
  await ctx.close(); return r;
}
const gpu = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] });
try { for (const r of rates.split(',')) await run(gpu, +r, 'ArcGPU'); } finally { await gpu.close(); }
