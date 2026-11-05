// Frame sequences and true 60 fps clips from deterministic frames: time and scroll are set per frame, so no frame can be dropped.
// Sequence: node tools/seq.mjs seq <concept> <out prefix> <t,y-screen;...>   y-screen may be fractional (1.5 = halfway from screen 1 to 2)
// Clip:     node tools/seq.mjs clip <concept> <out.mp4> <t0> [crf=20]  (390 x 844 CSS at 2x)
// PW=<playwright index.js>, FF=<ffmpeg>. Server on 4331. Always closes the browser.
import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
const { chromium } = createRequire(import.meta.url)(process.env.PW);
const [mode, name, out, arg, arg2] = process.argv.slice(2);
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] });
const flick = (x) => 1 - Math.pow(1 - x, 3); // fast start, soft stop, like a thumb
try {
  const wide = process.env.WIDE === '1';
  const ctx = await b.newContext(wide ? { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 } : { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const p = await ctx.newPage(); p.on('pageerror', (e) => console.log('PAGEERROR', e.message));
  await p.goto(`http://localhost:4331/concepts/${name}/?capture`); await p.waitForFunction(() => window.__ready, null, { timeout: 60000 });
  const tops = await p.evaluate(() => window.__measure());
  const yOf = (s) => { const i = Math.min(tops.length - 2, Math.floor(s)); return Math.round(tops[i] + (tops[i + 1] - tops[i]) * (s - i)); };
  if (mode === 'seq') {
    let n = 0;
    for (const f of arg.split(';')) { const [t, s] = f.split(',').map(Number); await p.evaluate(([t, y]) => window.__seek(t, y), [t, yOf(s)]); await p.screenshot({ path: `${out}-${String(n++).padStart(2, '0')}.jpg`, type: 'jpeg', quality: 86 }); }
    console.log('frames', n);
  } else {
    const FPS = 60, DUR = 10, t0 = +arg, N = FPS * DUR;
    // hero 2.5 s, flick, screen 2, flick, screen 3, flick, screen 4
    const beats = [[0, 2.4, 0, 0], [2.4, 3.0, 0, 1], [3.0, 4.9, 1, 1], [4.9, 5.5, 1, 2], [5.5, 7.4, 2, 2], [7.4, 8.0, 2, 3], [8.0, 10.01, 3, 3]];
    const scrollAt = (s) => { const k = beats.find((q) => s >= q[0] && s < q[1]); const u = (s - k[0]) / (k[1] - k[0]); return k[2] + (k[3] - k[2]) * flick(u); };
    const crf = arg2 || '20';
    const ff = spawn(process.env.FF, ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-preset', 'slow', '-crf', crf, '-g', '60', '-movflags', '+faststart', '-r', String(FPS), out], { stdio: ['pipe', 'inherit', 'inherit'] });
    const t00 = Date.now();
    for (let i = 0; i < N; i++) {
      const s = i / FPS; await p.evaluate(([t, y]) => window.__seek(t, y), [t0 + s, yOf(scrollAt(s))]);
      const jpg = await p.screenshot({ type: 'jpeg', quality: 92 });
      if (!ff.stdin.write(jpg)) await new Promise((r) => ff.stdin.once('drain', r));
      if (i % 120 === 0) console.log(i, ((Date.now() - t00) / 1000).toFixed(0) + 's');
    }
    ff.stdin.end(); await new Promise((r) => ff.on('close', r));
    console.log('wrote', out);
  }
  await ctx.close();
} finally { await b.close(); }
