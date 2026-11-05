// Stills from a deterministic frame. node tools/shot.mjs <concept> <out prefix> [phone|wide|both] [t=6] [screens=0,1,2,3] [extra query]
// PW=<playwright index.js>. Always closes the browser. Server must be on 4331.
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)(process.env.PW);
const [name, out, mode = 'phone', tt = '6', sc = '0,1,2,3', extra = ''] = process.argv.slice(2);
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] });
try {
  for (const m of mode === 'both' ? ['phone', 'wide'] : [mode]) {
    const ctx = await b.newContext(m === 'phone' ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true } : { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    const p = await ctx.newPage(); const errs = [];
    p.on('console', (c) => { if (['error', 'warning'].includes(c.type()) && !/GPU stall|GL Driver/.test(c.text())) errs.push(c.text().slice(0, 700)); });
    p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
    await p.goto(`http://localhost:4331/concepts/${name}/?capture${extra}`);
    await p.waitForFunction(() => window.__ready, null, { timeout: 60000 }).catch(() => errs.push('never ready'));
    if (errs.length) console.log(errs.slice(0, 6).join('\n'));
    const tops = await p.evaluate(() => window.__measure());
    for (const s of sc.split(',')) for (const t of tt.split(',')) {
      const r = await p.evaluate(([t, y]) => window.__seek(t, y), [+t, Math.round(tops[+s])]);
      await p.screenshot({ path: `${out}-${m}-s${s}-t${t}.jpg`, type: 'jpeg', quality: 88 });
      console.log(m, 's', s, 't', t, JSON.stringify(r));
    }
    await ctx.close();
  }
} finally { await b.close(); }
