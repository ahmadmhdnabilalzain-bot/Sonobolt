// Real homepage, real compositor scroll gestures through the film, read from the page's own ?hud log.
// PW=<playwright index.js> node tools/perf-home.mjs, with the server on 4320. Always closes the browser.
import { createRequire } from 'node:module';
const req = createRequire(import.meta.url);
const { chromium } = req(process.env.PW);
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] });
try {
  for (const rate of [1, 4, 6]) {
    const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true });
    const p = await ctx.newPage();
    const cdp = await ctx.newCDPSession(p);
    await p.goto('http://localhost:4320/?force&hud&noarrival', { waitUntil: 'load' });
    await p.waitForSelector('.hud');
    await p.waitForTimeout(800);
    if (rate > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate });
    const h = 844;
    for (let i = 0; i < 2; i++) {
      await cdp.send('Input.synthesizeScrollGesture', { x: 195, y: 500, yDistance: -h * 5, speed: 1400, gestureSourceType: 'touch', preventFling: true });
      await cdp.send('Input.synthesizeScrollGesture', { x: 195, y: 300, yDistance: h * 5, speed: 2600, gestureSourceType: 'touch', preventFling: true });
    }
    await p.waitForTimeout(700);
    const idleOk = await p.evaluate(() => new Promise((r) => { const o = window.requestAnimationFrame; let n = 0; window.requestAnimationFrame = (f) => { n++; return o(f); }; setTimeout(() => { window.requestAnimationFrame = o; r(n); }, 800); }));
    console.log(`cpu ${rate}x`, (await p.textContent('.hud')).replace(/\n/g, ' | '), `| rAF calls at rest in 800 ms: ${idleOk}`);
    await ctx.close();
  }
} finally { await b.close(); }
