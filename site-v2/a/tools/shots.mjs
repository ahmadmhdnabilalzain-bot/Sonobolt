// Page tools for direction A. Needs the dev server (npm run dev) and Playwright with Chrome.
//   PW=<path to playwright/index.js> node tools/shots.mjs frames out-dir w h dpr p1 p2 ...   frozen frames with type
//   ... stills     poster and fallback frames into assets/stills (type hidden, WebP encoded by Chrome)
//   ... rest       share of pixels that change at rest in 1.2 s, phone and desktop
//   ... scroll out-dir   full scroll: frame timing, sequences, console errors, weight, heading coverage, contrast
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const req = createRequire(process.env.PW || import.meta.url);
const { chromium } = req(process.env.PW || 'playwright');
const here = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const BASE = process.env.URL || 'http://localhost:4311/';
const [mode, ...args] = process.argv.slice(2);

const launch = () => chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] });
async function open(b, w, h, dpr, query, extra = {}) {
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: dpr, isMobile: w < 600, hasTouch: w < 600, ...extra });
  const page = await ctx.newPage();
  page.logs = [];
  page.on('console', (x) => { if (['error', 'warning'].includes(x.type()) && !/404|GPU stall/.test(x.text())) page.logs.push(x.text()); });
  page.on('pageerror', (e) => page.logs.push(e.message));
  await page.goto(`${BASE}?${query}`);
  return page;
}
const live = (page) => page.waitForFunction(() => document.documentElement.classList.contains('live') && window.__sb, { timeout: 60000 });
const seek = (page, p) => page.evaluate((v) => new Promise((res) => { window.__sb.seek(v); requestAnimationFrame(() => requestAnimationFrame(res)); }), p);
const HIDE = '.nav,.copy,.foot,main{visibility:hidden!important}.poster{animation:none!important}';
const name = (p) => String(p).replace('.', '_');

// Decode screenshots in the page and compare them there: no image library needed.
async function diffShare(page, a, b, thresh = 10) {
  return page.evaluate(async ([x, y, t]) => {
    const load = async (d) => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode(); const c = new OffscreenCanvas(i.width, i.height); const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(i, 0, 0); return g.getImageData(0, 0, i.width, i.height).data; };
    const [p, q] = await Promise.all([load(x), load(y)]);
    let n = 0;
    for (let i = 0; i < p.length; i += 4) if (Math.abs(p[i] - q[i]) + Math.abs(p[i + 1] - q[i + 1]) + Math.abs(p[i + 2] - q[i + 2]) > t * 3) n++;
    return n / (p.length / 4);
  }, [a, b, thresh]);
}

// Contrast against the 99th-percentile brightest pixel behind each visible line of copy, as the critic measured it.
async function contrast(page) {
  const boxes = await page.evaluate(() => {
    const out = [];
    const texts = document.querySelectorAll('.copy h1,.copy h2,.copy p,.copy li,.nav-links a,.nav-price');
    for (const el of texts) {
      let o = 1;
      for (let n = el; n && n !== document.body; n = n.parentElement) o *= parseFloat(getComputedStyle(n).opacity);
      if (o < 0.92) continue;
      const cs = getComputedStyle(el);
      if (cs.visibility === 'hidden') continue;
      const m = /rgba?\(([^)]+)\)/.exec(cs.color)[1].split(',').map(Number);
      const range = document.createRange();
      range.selectNodeContents(el);
      for (const r of range.getClientRects()) {
        if (r.width < 8 || r.height < 8 || r.bottom < 0 || r.top > innerHeight) continue;
        out.push({ text: el.textContent.trim().slice(0, 28), x: r.x, y: r.y, w: r.width, h: r.height, c: m });
      }
    }
    return out;
  });
  if (!boxes.length) return { n: 0, worst: 99 };
  // Hide the type, photograph what is behind it.
  await page.addStyleTag({ content: '.hide-type .copy,.hide-type .nav,.hide-type .nav *{visibility:hidden!important;transition:none!important}' });
  await page.evaluate(() => document.documentElement.classList.add('hide-type'));
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  const png = (await page.screenshot({ type: 'png' })).toString('base64');
  await page.evaluate(() => document.documentElement.classList.remove('hide-type'));
  return page.evaluate(async ([d, bs]) => {
    const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode();
    const c = new OffscreenCanvas(i.width, i.height); const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(i, 0, 0);
    const k = i.width / innerWidth;
    const lum = (r, gg, b) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(gg) + 0.0722 * f(b); };
    let worst = 99, line = '';
    for (const b of bs) {
      const w = Math.max(1, Math.round(b.w * k)), h = Math.max(1, Math.round(b.h * k));
      const px = g.getImageData(Math.max(0, Math.round(b.x * k)), Math.max(0, Math.round(b.y * k)), w, h).data;
      const ls = [];
      for (let j = 0; j < px.length; j += 4) ls.push(lum(px[j], px[j + 1], px[j + 2]));
      ls.sort((x, y) => x - y);
      const bg = ls[Math.floor(ls.length * 0.99)] ?? 0;
      const ratio = (lum(...b.c) + 0.05) / (bg + 0.05);
      if (ratio < worst) { worst = ratio; line = b.text; }
    }
    return { n: bs.length, worst: +worst.toFixed(2), line };
  }, [png, boxes]);
}

if (mode === 'frames') {
  const [out, w, h, dpr, ...ps] = args;
  fs.mkdirSync(out, { recursive: true });
  const b = await launch();
  const page = await open(b, +w, +h, +dpr, `gl&freeze&p=${ps[0]}`);
  await live(page);
  await page.evaluate(() => document.fonts.ready);
  for (const p of ps) {
    await seek(page, +p);
    await page.waitForTimeout(700);
    await page.screenshot({ path: path.join(out, `${+w < 600 ? 'phone' : 'desktop'}-${name(p)}.png`) });
  }
  console.log('errors', page.logs);
  await b.close();
} else if (mode === 'stills') {
  const FROM = [0, 1.6, 2.5, 3.4, 3.88, 4.5, 4.85, 5.6, 6.7, 7.6, 8.3, 8.8, 9.2, 9.75, 11];
  const out = path.join(here, 'assets', 'stills');
  const b = await launch();
  for (const [k, w, h, dpr] of [['d', 1600, 1000, 1], ['m', 390, 844, 2.5]]) {
    const page = await open(b, w, h, dpr, 'gl&freeze&p=0');
    await live(page);
    await page.addStyleTag({ content: HIDE });
    for (let i = 0; i < FROM.length; i++) {
      await seek(page, FROM[i]);
      await page.waitForTimeout(200);
      const png = (await page.screenshot({ type: 'png' })).toString('base64');
      const webp = await page.evaluate(async (d) => {
        const im = new Image(); im.src = 'data:image/png;base64,' + d; await im.decode();
        const c = new OffscreenCanvas(im.width, im.height); c.getContext('2d').drawImage(im, 0, 0);
        const blob = await c.convertToBlob({ type: 'image/webp', quality: 0.66 });
        const buf = new Uint8Array(await blob.arrayBuffer());
        let t = '';
        for (let j = 0; j < buf.length; j += 8192) t += String.fromCharCode(...buf.subarray(j, j + 8192));
        return btoa(t);
      }, png);
      fs.writeFileSync(path.join(out, `${k}${i}.webp`), Buffer.from(webp, 'base64'));
    }
    await page.context().close();
  }
  await b.close();
} else if (mode === 'rest') {
  const b = await launch();
  for (const [label, w, h, dpr] of [['phone', 390, 844, 3], ['desktop', 1440, 900, 1]]) {
    const page = await open(b, w, h, dpr, 'gl');
    await live(page);
    await page.waitForTimeout(2500);
    const a = (await page.screenshot({ type: 'png' })).toString('base64');
    await page.waitForTimeout(1200);
    const c = (await page.screenshot({ type: 'png' })).toString('base64');
    console.log(label, 'changed at rest in 1.2 s:', (100 * await diffShare(page, a, c)).toFixed(2) + '%', 'errors', page.logs.length);
    await page.context().close();
  }
  await b.close();
} else if (mode === 'scroll') {
  const out = args[0] || 'preview';
  fs.mkdirSync(out, { recursive: true });
  const b = await launch();
  for (const [label, w, h, dpr] of [['desktop', 1440, 900, 1], ['phone', 390, 844, 3]]) {
    const page = await open(b, w, h, dpr, '');
    const t0 = Date.now();
    await page.waitForFunction(() => document.documentElement.classList.contains('live') || (window.__sb && false), { timeout: 60000 }).catch(() => {});
    const liveAt = Date.now() - t0;
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(1500);
    const total = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
    const screens = await page.evaluate(() => document.querySelector('main').offsetHeight / innerHeight);
    // 30 s clean scroll, only rAF timing and a heading census running.
    const res = await page.evaluate(async ([tot]) => {
      const ft = [];
      let none = 0, half = 0, all = 0, last = performance.now();
      const heads = [...document.querySelectorAll('h1,h2,.huge,.flank')];
      const op = (el) => { let o = 1; for (let n = el; n && n !== document.body; n = n.parentElement) o *= parseFloat(getComputedStyle(n).opacity); return o; };
      await new Promise((res) => {
        const start = performance.now();
        const go = (now) => {
          ft.push(now - last); last = now;
          const k = Math.min(1, (now - start) / 30000);
          scrollTo(0, tot * k);
          all++;
          const top = Math.max(...heads.map(op)); if (top < 0.1) none++; else if (top < 0.92) half++;
          if (k < 1) requestAnimationFrame(go); else res();
        };
        requestAnimationFrame(go);
      });
      ft.shift();
      ft.sort((x, y) => x - y);
      const q = (f) => +ft[Math.floor(ft.length * f)].toFixed(1);
      return { frames: ft.length, median: q(0.5), p95: q(0.95), p99: q(0.99), worst: +ft[ft.length - 1].toFixed(1), noHeading: +(100 * none / all).toFixed(1), halfFaded: +(100 * half / all).toFixed(1), tier: window.__sb?.engine.stats.tier };
    }, [total]);
    const net = await page.evaluate(() => performance.getEntriesByType('resource').reduce((s, r) => s + (r.transferSize || r.encodedBodySize || 0), 0));
    console.log(label, JSON.stringify({ liveAt, screens: +screens.toFixed(1), net: Math.round(net / 1024) + ' KB', ...res, errors: page.logs }));
    // Frame sequence while scrolling: moving, not settled, as a visitor sees it.
    let n = 0;
    for (let k = 0; k < 44; k++) {
      await page.evaluate((v) => scrollTo(0, v), total * k / 43);
      await page.waitForTimeout(90); // mid-settle: film and copy still catching up
      if (n % 3 === 0) await page.screenshot({ path: path.join(out, `seq-${label}-${String(n).padStart(2, '0')}.png`) });
      await page.waitForTimeout(160);
      n++;
    }
    await page.context().close();
    const still = await open(b, w, h, dpr, 'gl&freeze&p=0');
    await live(still);
    await still.waitForTimeout(700);
    let worst = { worst: 99 };
    const fails = [];
    for (let q = 0; q <= 11.001; q += 0.05) {
      await seek(still, q);
      const c = await contrast(still);
      if (c.worst < worst.worst) worst = { ...c, p: +q.toFixed(2) };
      if (c.worst < 4.5) fails.push(+q.toFixed(2));
    }
    console.log(label, 'lowest contrast, every 0.05 of the film', JSON.stringify(worst), 'below 4.5 at', JSON.stringify(fails), 'errors', still.logs.length);
    await still.context().close();
  }
  await b.close();
}

// Contact sheet of frozen frames, type on: PW=... node tools/shots.mjs sheet out.png w h dpr cols cellw p1 p2 ...
if (mode === 'sheet') {
  const [out, w, h, dpr, cols, cell, ...ps] = args;
  const b = await launch();
  const page = await open(b, +w, +h, +dpr, `gl&freeze&p=${ps[0]}`);
  await live(page);
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(700);
  const shots = [];
  for (const p of ps) {
    await seek(page, +p);
    await page.waitForTimeout(120);
    shots.push((await page.screenshot({ type: 'png' })).toString('base64'));
  }
  const png = await page.evaluate(async ([imgs, c, cw, ww, hh, labels]) => {
    const ch = Math.round(cw * hh / ww);
    const rows = Math.ceil(imgs.length / c);
    const cv = new OffscreenCanvas(c * (cw + 6), rows * (ch + 6));
    const g = cv.getContext('2d');
    g.fillStyle = '#333'; g.fillRect(0, 0, cv.width, cv.height);
    for (let i = 0; i < imgs.length; i++) {
      const im = new Image(); im.src = 'data:image/png;base64,' + imgs[i]; await im.decode();
      const x = (i % c) * (cw + 6), y = Math.floor(i / c) * (ch + 6);
      g.drawImage(im, x, y, cw, ch);
      g.fillStyle = '#ff0'; g.font = '13px sans-serif'; g.fillText(labels[i], x + 4, y + ch - 5);
    }
    const blob = await cv.convertToBlob({ type: 'image/png' });
    const buf = new Uint8Array(await blob.arrayBuffer());
    let s = ''; for (let i = 0; i < buf.length; i += 8192) s += String.fromCharCode(...buf.subarray(i, i + 8192));
    return btoa(s);
  }, [shots, +cols, +cell, +w, +h, ps]);
  fs.writeFileSync(out, Buffer.from(png, 'base64'));
  console.log('errors', page.logs);
  await b.close();
}

// Contrast over part of the film: PW=... node tools/shots.mjs contrast w h dpr from to step
if (mode === 'contrast') {
  const [w, h, dpr, from, to, step] = args.map(Number);
  const b = await launch();
  const page = await open(b, w, h, dpr, 'gl&freeze&p=0');
  await live(page);
  await page.waitForTimeout(700);
  const out = [];
  for (let q = from; q <= to + 1e-6; q += step) {
    await seek(page, q);
    const c = await contrast(page);
    if (c.worst < 4.5) out.push([+q.toFixed(2), c.worst, c.line]);
  }
  console.log(w + 'x' + h, 'below 4.5:', JSON.stringify(out), 'errors', page.logs.length);
  await b.close();
}

// The close, by rectangle: logo, words, mark and button may never overlap, at any scroll position, on the screens that can.
if (mode === 'close') {
  const b = await launch();
  for (const [w, h, dpr] of [[390, 844, 3], [360, 640, 3], [844, 390, 2], [1440, 900, 1]]) {
    const page = await open(b, w, h, dpr, 'gl');
    await live(page);
    const total = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
    const hits = {};
    let steps = 0;
    for (let y = total - Math.round(h * 2.2); y <= total; y += 24) {
      await page.evaluate((v) => scrollTo(0, v), y);
      await page.waitForTimeout(260);
      steps++;
      const found = await page.evaluate(() => {
        const op = (el) => { let o = 1; for (let n = el; n && n !== document.body; n = n.parentElement) { o *= parseFloat(getComputedStyle(n).opacity); if (getComputedStyle(n).visibility === 'hidden') o = 0; } return o; };
        const box = (el, name) => { const r = el.getBoundingClientRect(); return { name, l: r.left, r: r.right, t: r.top, b: r.bottom, o: op(el) }; };
        const text = (el, name) => { const g = document.createRange(); g.selectNodeContents(el); const r = g.getBoundingClientRect(); return { name, l: r.left, r: r.right, t: r.top, b: r.bottom, o: op(el) }; };
        const e = document.querySelector('.mark-edge');
        const shown = [box(document.querySelector('.logo'), 'logo'), text(document.querySelector('.flank--a'), 'bring'), text(document.querySelector('.flank--b'), 'songs'), box(e, 'mark'), box(document.querySelector('.end-cta .btn'), 'button'), box(document.querySelector('.foot'), 'footer')].filter((x) => x.o > 0.04);
        const out = [];
        for (let i = 0; i < shown.length; i++) for (let j = i + 1; j < shown.length; j++) {
          const [p, q] = [shown[i], shown[j]];
          if (p.name === 'mark' && q.name === 'footer') continue;
          if (p.name === 'bring' && q.name === 'songs') continue;
          if (p.l < q.r && q.l < p.r && p.t < q.b && q.t < p.b) out.push(p.name + '/' + q.name);
        }
        return out;
      });
      for (const f of found) hits[f] = (hits[f] || 0) + 1;
    }
    console.log(w + 'x' + h, 'steps', steps, 'overlaps', JSON.stringify(hits), 'errors', page.logs.length);
    await page.screenshot({ path: path.join(args[0] || 'preview', 'close-' + w + '.png') });
    await page.context().close();
  }
  await b.close();
}

// PW=... FFMPEG=... node tools/shots.mjs record phone|desktop out.mp4 [seconds]
if (mode === 'record') {
  const [kind, out, secs] = args;
  const phone = kind === 'phone';
  const [w, h, dpr] = phone ? [390, 844, 2] : [1440, 900, 1];
  const dur = (+secs || (phone ? 62 : 62)) * 1000;
  const tmp = fs.mkdtempSync(path.join(process.env.TEMP || '.', 'sb-rec-'));
  const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] });
  // isMobile makes the screencast deliver CSS pixels. The layout only depends on the screen's shape, so it stays off to record at 2x.
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: dpr, hasTouch: phone });
  const page = await ctx.newPage();
  const logs = [];
  page.on('console', (x) => { if (['error', 'warning'].includes(x.type()) && !/404|GPU stall/.test(x.text())) logs.push(x.text()); });
  page.on('pageerror', (e) => logs.push(e.message));
  const cdp = await ctx.newCDPSession(page);
  const shots = [];
  let n = 0;
  cdp.on('Page.screencastFrame', async (f) => {
    const name = 'f' + String(n++).padStart(6, '0') + '.jpg';
    fs.writeFileSync(path.join(tmp, name), Buffer.from(f.data, 'base64'));
    shots.push({ name, t: f.metadata.timestamp });
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  });
  await page.goto(BASE);
  // The screencast delivers CSS pixels, so a 2x screen is captured by a screenshot loop instead, each frame stamped with its real time.
  let capturing = dpr > 1;
  const loop = (async () => {
    while (capturing) {
      const t = Date.now() / 1000;
      const data = await page.screenshot({ type: 'jpeg', quality: 80, scale: 'device' });
      const name = 'f' + String(n++).padStart(6, '0') + '.jpg';
      fs.writeFileSync(path.join(tmp, name), data);
      shots.push({ name, t });
    }
  })();
  if (dpr === 1) await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 82, maxWidth: w, maxHeight: h, everyNthFrame: 1 });
  await page.waitForFunction(() => document.documentElement.classList.contains('live'), { timeout: 60000 });
  await page.waitForTimeout(2600);
  const total = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
  // Paced like a person: short flicks that settle, never a constant crawl. Phone: touch, desktop: wheel.
  const flick = phone ? 300 : 340;
  const flicks = Math.ceil(total / flick);
  const gap = (dur - 2600) / flicks;
  await page.mouse.move(w / 2, h / 2);
  for (let i = 0; i < flicks; i++) {
    const t0 = Date.now();
    const start = await page.evaluate(() => scrollY);
    const steps = 18;
    for (let k = 1; k <= steps; k++) {
      const e = 1 - (1 - k / steps) ** 3;
      await page.evaluate((v) => scrollTo(0, v), Math.min(total, start + flick * e));
      await page.waitForTimeout(16);
    }
    const rest = gap - (Date.now() - t0);
    if (rest > 0) await page.waitForTimeout(rest);
  }
  await page.waitForTimeout(2200);
  capturing = false;
  await loop;
  if (dpr === 1) await cdp.send('Page.stopScreencast');
  await page.waitForTimeout(300);
  await b.close();
  // Real durations, from the frames' own clock.
  const list = shots.map((x, i) => "file '" + x.name + "'\nduration " + Math.max(0.001, ((shots[i + 1]?.t ?? x.t + 0.04) - x.t)).toFixed(4)).join('\n') + "\nfile '" + shots.at(-1).name + "'\n";
  fs.writeFileSync(path.join(tmp, 'list.txt'), list);
  const { execFileSync } = await import('node:child_process');
  const abs = path.resolve(out);
  execFileSync(process.env.FFMPEG || 'ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', 'list.txt', '-vf', 'fps=30,scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', process.env.CRF || '24', '-movflags', '+faststart', '-an', abs], { cwd: tmp, maxBuffer: 1 << 24 });
  console.log(kind, 'frames', shots.length, 'seconds', (shots.at(-1).t - shots[0].t).toFixed(1), 'MB', (fs.statSync(abs).size / 1048576).toFixed(1), 'errors', logs, 'frames in', tmp);
}

// The hero at rest: mean brightness of the picture band, frame after frame, over 9 s. Critic's limit: hold within about 10%.
if (mode === 'swell') {
  const b = await launch();
  for (const [label, w, h, dpr] of [['phone', 390, 844, 2], ['desktop', 1440, 900, 1]]) {
    const page = await open(b, w, h, dpr, 'gl');
    await live(page);
    await page.waitForTimeout(2200);
    await page.addStyleTag({ content: '.nav,.copy{visibility:hidden!important}' });
    const shots = [];
    for (let i = 0; i < 30; i++) { shots.push((await page.screenshot({ type: 'jpeg', quality: 70, clip: { x: 0, y: h * 0.5, width: w, height: h * 0.5 } })).toString('base64')); await page.waitForTimeout(150); }
    const means = await page.evaluate(async (imgs) => {
      const out = [];
      for (const d of imgs) {
        const i = new Image(); i.src = 'data:image/jpeg;base64,' + d; await i.decode();
        const c = new OffscreenCanvas(64, 64); const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(i, 0, 0, 64, 64);
        const px = g.getImageData(0, 0, 64, 64).data; let s = 0;
        for (let k = 0; k < px.length; k += 4) s += px[k];
        out.push(s / (px.length / 4));
      }
      return out;
    }, shots);
    const lo = Math.min(...means); const hi = Math.max(...means); const mean = means.reduce((x, y) => x + y) / means.length;
    let jump = 0; for (let i = 1; i < means.length; i++) jump = Math.max(jump, Math.abs(means[i] - means[i - 1]));
    console.log(label, 'band mean', mean.toFixed(1), 'min', lo.toFixed(1), 'max', hi.toFixed(1), 'swing', (100 * (hi - lo) / mean).toFixed(1) + '%', 'largest step', jump.toFixed(1), 'errors', page.logs);
    await page.context().close();
  }
  await b.close();
}

// The end of the page: where the closing button and the logo are, at every step of the last two screens.
if (mode === 'end') {
  const b = await launch();
  for (const [label, w, h, dpr] of [['desktop', 1440, 900, 1], ['phone', 390, 844, 2]]) {
    const page = await open(b, w, h, dpr, 'gl');
    await live(page);
    const total = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
    const rows = [];
    let fullWhite = 0;
    for (let y = total - Math.round(h * 2.4); y <= total; y += 40) {
      await page.evaluate((v) => scrollTo(0, v), y);
      await page.waitForTimeout(420);
      rows.push(await page.evaluate(() => {
        const btn = document.querySelector('.end-cta .btn');
        const r = btn.getBoundingClientRect();
        let o = 1; for (let n = btn; n && n !== document.body; n = n.parentElement) o *= parseFloat(getComputedStyle(n).opacity);
        const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        const logo = document.querySelector('.logo');
        return { o: +o.toFixed(2), onScreen: r.top >= 0 && r.bottom <= innerHeight, hit: top === btn, y: Math.round(r.top), bg: getComputedStyle(btn).backgroundColor, logo: parseFloat(getComputedStyle(logo).opacity), headerBtn: getComputedStyle(document.querySelector('.nav-cta')).visibility, any: [...document.querySelectorAll('.btn')].some((x) => { const q = x.getBoundingClientRect(); let v = 1; for (let n = x; n && n !== document.body; n = n.parentElement) { v *= parseFloat(getComputedStyle(n).opacity); if (getComputedStyle(n).visibility === 'hidden') v = 0; } return v > 0.5 && q.bottom > 0 && q.top < innerHeight; }) };
      }));
      if (rows.at(-1).o > 0.98 && rows.at(-1).onScreen && rows.at(-1).hit) fullWhite += 40;
    }
    const last = rows.at(-1);
    const covered = rows.filter((r) => r.o > 0.98 && !r.hit).length;
    const noBtn = rows.filter((r) => !r.any).length;
    console.log(label, 'px of scroll with closing button fully white and hittable', fullWhite, 'of', h * 2.4, '| covered', covered, '| steps with no button anywhere', noBtn, '| last', JSON.stringify(last), '| logo min', Math.min(...rows.map((r) => r.logo)), 'errors', page.logs);
    await page.screenshot({ path: (args[0] || 'preview') + '/' + label + '-footer.png' });
    await page.context().close();
  }
  await b.close();
}

// The desktop header across repeated loads: links must end where the button ends, or where the button will be.
if (mode === 'nav') {
  const b = await launch();
  const seen = [];
  for (let i = 0; i < 6; i++) {
    const page = await open(b, 1440, 900, 1, '');
    await page.waitForTimeout(1500);
    seen.push(await page.evaluate(() => { const a = document.querySelector('.nav-cta').getBoundingClientRect().right; const l = document.querySelector('.nav-links'); return { buy: parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--buy')), linksEnd: Math.round(l.getBoundingClientRect().right), ctaEnd: Math.round(a) }; }));
    await page.context().close();
  }
  console.log('hero header, six loads', JSON.stringify(seen));
  await b.close();
}

// Everything else a visitor can hit: PW=... node tools/shots.mjs misc out-dir
if (mode === 'misc') {
  const out = args[0] || 'preview';
  fs.mkdirSync(out, { recursive: true });
  const b = await launch();

  // First visit: paint timings and long tasks while the film starts.
  for (const [label, w, h, dpr] of [['phone', 390, 844, 3], ['desktop', 1440, 900, 1]]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: dpr, isMobile: w < 600, hasTouch: w < 600 });
    const page = await ctx.newPage();
    await page.addInitScript(() => {
      window.__long = [];
      new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__long.push(Math.round(e.duration)); }).observe({ type: 'longtask', buffered: true });
      new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__lcp = Math.round(e.startTime); }).observe({ type: 'largest-contentful-paint', buffered: true });
    });
    await page.goto(BASE);
    const t0 = Date.now();
    await page.waitForFunction(() => document.documentElement.classList.contains('live'), { timeout: 60000 });
    console.log(label, 'film live after', Date.now() - t0, 'ms');
    await page.waitForTimeout(800);
    const r = await page.evaluate(() => ({ fcp: Math.round(performance.getEntriesByName('first-contentful-paint')[0]?.startTime), lcp: window.__lcp, longTasks: window.__long, jsHeapMB: performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1048576) : null, kb: Math.round(performance.getEntriesByType('resource').reduce((s, x) => s + (x.encodedBodySize || 0), 0) / 1024) }));
    console.log(label, 'first visit', JSON.stringify(r));
    await ctx.close();
  }

  // Phone menu and links.
  {
    const page = await open(b, 390, 844, 3, 'gl');
    await live(page);
    await page.waitForTimeout(800);
    const heroOverlap = await page.evaluate(() => getComputedStyle(document.querySelector('.nav-cta')).visibility);
    console.log('phone hero: header button', heroOverlap, 'header button height', await page.evaluate(() => document.querySelector('.nav-cta').offsetHeight));
    await page.tap('.menu summary');
    await page.waitForTimeout(350);
    await page.screenshot({ path: path.join(out, 'phone-menu.png') });
    await page.tap('.menu-sheet a[href="#price"]');
    await page.waitForTimeout(900);
    const atPrice = await page.evaluate(() => ({ p: window.__sb.engine.stats && document.querySelector('.price-num').closest('[data-t]').style.opacity, menuOpen: document.querySelector('.menu').open }));
    console.log('phone menu to price', JSON.stringify(atPrice));
    await page.screenshot({ path: path.join(out, 'phone-price-from-menu.png') });
    await page.tap('.menu summary');
    await page.waitForTimeout(200);
    await page.tap('.menu-sheet a[href="#mix"]');
    await page.waitForTimeout(900);
    console.log('phone menu to mix, statement opacity', await page.evaluate(() => document.querySelector('.statement').style.opacity));
    await page.context().close();
  }
  {
    const page = await open(b, 1440, 900, 1, 'gl');
    await live(page);
    await page.waitForTimeout(600);
    await page.click('.nav-links a[href="#price"]');
    await page.waitForTimeout(900);
    console.log('desktop nav to price', await page.evaluate(() => document.querySelector('.price-num').closest('[data-t]').style.opacity));
    await page.context().close();
  }

  // Reduced motion: stills, no film, copy intact, nothing throws.
  for (const [label, w, h, dpr] of [['phone', 390, 844, 3], ['desktop', 1440, 900, 1]]) {
    const page = await open(b, w, h, dpr, '', { reducedMotion: 'reduce' });
    await page.waitForTimeout(1500);
    const st = await page.evaluate(() => ({ live: document.documentElement.classList.contains('live'), stills: document.documentElement.classList.contains('stills'), engine: performance.getEntriesByType('resource').some((r) => /engine/.test(r.name)), kb: Math.round(performance.getEntriesByType('resource').reduce((s, x) => s + (x.encodedBodySize || 0), 0) / 1024) }));
    const total = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
    let worst = { worst: 99 };
    for (let s = 0; s <= 24; s++) {
      await page.evaluate((v) => scrollTo(0, v), total * s / 24);
      await page.waitForTimeout(260);
      const c = await contrast(page);
      if (c.worst < worst.worst) worst = { ...c, at: +(s / 24).toFixed(2) };
      if (s === 8) await page.screenshot({ path: path.join(out, `reduced-${label}.png`) });
    }
    console.log(label, 'reduced motion', JSON.stringify(st), 'lowest contrast', JSON.stringify(worst), 'errors', page.logs);
    await page.context().close();
  }

  // Other shapes: small phone, phone on its side, tablet.
  for (const [label, w, h, dpr] of [['small-phone', 360, 640, 3], ['landscape-phone', 844, 390, 3], ['tablet', 820, 1180, 2], ['big', 2560, 1440, 1]]) {
    const page = await open(b, w, h, dpr, 'gl');
    await live(page);
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(out, `shape-${label}.png`) });
    const over = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
    const total = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
    await page.evaluate((v) => scrollTo(0, v), total * 0.72);
    await page.waitForTimeout(700);
    await page.screenshot({ path: path.join(out, `shape-${label}-b.png`) });
    console.log(label, 'horizontal overflow', over, 'errors', page.logs.length);
    await page.context().close();
  }
  await b.close();

  // Weak GPU proxy: software graphics. The film must leave quickly, not after 45 slow frames.
  const sw = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await open(sw, 390, 844, 2, 'gl');
  const t0 = Date.now();
  const left = await page.waitForFunction(() => document.documentElement.classList.contains('stills'), { timeout: 90000 }).then(() => Date.now() - t0).catch(() => null);
  const after = await page.evaluate(async () => {
    const f = []; let l = performance.now();
    await new Promise((r) => { const go = (n) => { f.push(n - l); l = n; if (f.length < 120) requestAnimationFrame(go); else r(); }; requestAnimationFrame(go); });
    f.sort((x, y) => x - y);
    return { median: +f[60].toFixed(1), worst: +f[119].toFixed(1) };
  });
  console.log('software graphics: left the film after', left, 'ms from load; frames after', JSON.stringify(after), 'errors', page.logs);
  await sw.close();
}
