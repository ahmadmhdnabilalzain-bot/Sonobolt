// Frame pacing of the home page, per scene and across a scroll through every cut, at a phone and a desktop viewport.
// From site-v3, with `node tools/serve.mjs 4320` running: PW=<playwright index.js> node concepts/tools/perf.mjs [cpu rates=1,4] [hold seconds=5]
// ?level=0 pins full quality (depth of field on, quality ladder off), so the numbers are the full cost, not what the ladder settles at.
// What this proves: JS and draw submission hold up under a slower CPU, on this PC's GPU. It does NOT prove an iPhone GPU, Safari, or heat.
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)(process.env.PW);
const [rates = '1,4', hold = '5'] = process.argv.slice(2);
const VIEWS = { phone: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true }, desktop: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 } };
const SCENES = [['desk', 0], ['lock', 2], ['driver', 3], ['range', 4]];
const show = (r) => `p50 ${r.p50} p95 ${r.p95} p99 ${r.p99} worst ${r.worst} ms, over 25 ms ${r.over25pct}%, ${r.rafHz} Hz, js p95 ${r.jsP95} ms, draws ${r.calls}, tris ${r.tris}, dpr ${r.dpr}, canvas ${r.canvas.join('x')}, held ${r.held.join('+')}, scenes seen ${r.seen.join('+')}`;
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] });
try {
  for (const [view, opts] of Object.entries(VIEWS)) for (const rate of rates.split(',').map(Number)) {
    const ctx = await b.newContext(opts); const p = await ctx.newPage(); const cdp = await ctx.newCDPSession(p);
    p.on('pageerror', (e) => console.log('PAGEERROR', e.message));
    await p.goto('http://localhost:4320/?level=0'); await p.waitForFunction(() => window.__ready && window.__stats); await p.waitForTimeout(2500);
    if (rate > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate });
    const tops = await p.evaluate(() => { const s = [...document.querySelectorAll('[data-s]')]; return s.map((x, i) => x.getBoundingClientRect().top + scrollY + (i ? (x.offsetHeight - innerHeight) / 2 : 0)); });
    for (const [name, i] of SCENES) {
      await p.evaluate((y) => scrollTo(0, y), Math.round(tops[i])); await p.waitForTimeout(1800); // built and settled
      await p.evaluate(() => window.__reset()); await p.waitForTimeout(+hold * 1000);
      console.log(`${view} cpu ${rate}x ${name} at rest:`, show(await p.evaluate(() => window.__stats())));
    }
    // Scroll through: from the top to the close and back, through all three cuts and every build and free.
    await p.evaluate(() => scrollTo(0, 0)); await p.waitForTimeout(1500); await p.evaluate(() => window.__reset());
    await p.mouse.move(opts.viewport.width / 2, opts.viewport.height / 2); let dir = -1; const end = Date.now() + 16000;
    while (Date.now() < end) {
      const [y, max] = await p.evaluate(() => [scrollY, document.querySelector('.ft').offsetTop - innerHeight]);
      if (y >= max - 4) dir = 1; if (y <= 4) dir = -1;
      // Wheel steps, about 3,000 px a second. Synthesised touch flicks did not move this headless Chrome's page at all, on any page.
      await p.mouse.wheel(0, -dir * 180); await p.waitForTimeout(60);
    }
    console.log(`${view} cpu ${rate}x scroll through:`, show(await p.evaluate(() => window.__stats())));
    await ctx.close();
  }
} finally { await b.close(); }
