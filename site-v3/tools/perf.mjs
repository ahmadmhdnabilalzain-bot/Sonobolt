// Frame pacing and load measurements on this PC. Desktop numbers don't prove phone numbers.
// PW=<playwright index.js> node tools/perf.mjs [seconds], with the server on 4320. Always closes the browser.
import { createRequire } from 'node:module';
const req = createRequire(import.meta.url);
const { chromium } = req(process.env.PW);
const secs = +process.argv[2] || 15;
const base = process.env.BASE || 'http://localhost:4320';

async function frames(b, label, rate, mobile) {
  const ctx = await b.newContext(mobile ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true } : { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const p = await ctx.newPage();
  const cdp = await ctx.newCDPSession(p);
  await p.goto(base + '/speedcheck/', { waitUntil: 'load' });
  await p.waitForFunction(() => window.__speed && window.__film);
  await p.waitForTimeout(600);
  if (rate > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate });
  await p.evaluate((s) => window.__speed.auto(s, 'auto'), secs);
  await p.waitForTimeout(secs * 1000 + 800);
  const r = await p.evaluate(() => window.__speed.stats());
  // Browser's own view of frame timing and the main thread, independent of our log.
  const m = await cdp.send('Performance.enable').then(() => cdp.send('Performance.getMetrics'));
  const gpu = await p.evaluate(() => { const g = document.createElement('canvas').getContext('webgl2'); const x = g.getExtension('WEBGL_debug_renderer_info'); return x ? g.getParameter(x.UNMASKED_RENDERER_WEBGL) : ''; });
  const task = m.metrics.find((x) => x.name === 'TaskDuration')?.value;
  console.log(label.padEnd(26), `cpu ${rate}x`, `frames ${r.frames} raf ${r.rafHz}Hz p50 ${r.p50} p95 ${r.p95} p99 ${r.p99} worst ${r.worst} over25 ${r.over25pct}% js p50 ${r.jsP50} p95 ${r.jsP95} gpu ${r.gpuMs}ms worstAt ${r.worstAtScreens} draws ${r.draws} tris ${r.tris} canvas ${r.canvas} dpr ${r.dpr} taskS ${task?.toFixed(1)}`, gpu.slice(0, 40));
  await ctx.close();
}

async function load(b, path, label) {
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true });
  const p = await ctx.newPage();
  const cdp = await ctx.newCDPSession(p);
  await cdp.send('Network.enable');
  await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
  await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 150, downloadThroughput: (1.6e6 / 8), uploadThroughput: (750e3 / 8) });
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  let bytes = 0;
  cdp.on('Network.loadingFinished', (e) => { bytes += e.encodedDataLength; });
  await p.addInitScript(() => {
    window.__lcp = 0; window.__cls = 0;
    new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__lcp = e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true });
    new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; }).observe({ type: 'layout-shift', buffered: true });
  });
  await p.goto(base + path, { waitUntil: 'load' });
  await p.waitForTimeout(4000);
  const r = await p.evaluate(() => ({ lcp: Math.round(window.__lcp), cls: +window.__cls.toFixed(4), first: performance.getEntriesByName('first-contentful-paint')[0]?.startTime }));
  console.log(label.padEnd(26), 'mobile profile: 150 ms RTT, 1.6 Mbps, 4x CPU', r, 'bytes', bytes);
  await ctx.close();
}

const gpuArgs = ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'];
const b = await chromium.launch({ channel: 'chrome', headless: true, args: gpuArgs });
try {
  await load(b, '/', 'home');
  await load(b, '/create/', 'create');
  await frames(b, 'phone 390x844@3', 1, true);
  await frames(b, 'phone 390x844@3', 4, true);
  await frames(b, 'phone 390x844@3', 6, true);
  await frames(b, 'desktop 1440x900', 1, false);
} finally { await b.close(); }
// A worst-case stand-in for a weak GPU: software rendering, no GPU at all, at phone pixel count.
const sw = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
try { await frames(sw, 'SwiftShader phone', 1, true); } finally { await sw.close(); }
