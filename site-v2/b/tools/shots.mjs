// Page tools. Needs the dev server (npm run dev) and Playwright with Chrome.
//   PW=<path to playwright/index.js> node tools/shots.mjs stills|preview|check|video
// stills:  renders the poster and the designed fallback frames into public/stills (the engine's own output, type hidden)
// preview: saves preview/*.png
// check:   walks the whole scroll; measures text contrast over the picture, text overlaps and overflow; exits 1 on failure
// video:   writes frames for a scroll capture
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const req = createRequire(process.env.PW || import.meta.url);
const { chromium } = req(process.env.PW || 'playwright');
const here = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const URL_ = process.env.URL || 'http://localhost:4180/';
const mode = process.argv[2];
const HIDE = '.t,.t *,.top,.top *,.foot,.foot *,.pause{color:transparent!important;background:transparent!important}.t img,.top img,.pause svg{visibility:hidden!important}';
const POSES = [0, 1.5, 2.65, 3.3, 4.74, 5.6, 6.55, 7.5, 8.46];

async function open(width, height, dpr, query) {
  const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] });
  const ctx = await b.newContext({ viewport: { width, height }, deviceScaleFactor: dpr, isMobile: width < 600, hasTouch: width < 600 });
  const page = await ctx.newPage();
  const logs = [];
  page.on('console', (x) => { if (x.type() === 'error' && !/404/.test(x.text())) logs.push(x.text()); });
  page.on('pageerror', (e) => logs.push(e.message));
  await page.goto(`${URL_}?${query}`);
  await page.waitForFunction(() => window.__sono && window.__sono.mode !== 'poster', { timeout: 30000 });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(500);
  return { b, page, logs };
}
// Waits for frames, not for time: the type and the picture must both show this pose before anything is read.
const pose = async (page, s, ms = 300) => {
  await page.evaluate((v) => new Promise((res) => { window.__sono.go(v); requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(res))); }), s);
  await page.waitForTimeout(ms);
};

if (mode === 'stills') {
  const out = path.join(here, 'public', 'stills');
  fs.mkdirSync(out, { recursive: true });
  for (const [k, w, h, d, tier] of [['d', 1600, 1000, 1, 0], ['p', 390, 844, 2, 1]]) {
    const { b, page } = await open(w, h, d, `gl&tier=${tier}`);
    await page.addStyleTag({ content: HIDE });
    for (let i = 0; i < POSES.length; i++) {
      await pose(page, POSES[i], 500);
      await page.screenshot({ path: path.join(out, `${k}-${i}.png`) });
    }
    await b.close();
  }
} else if (mode === 'preview') {
  const out = path.join(here, 'preview');
  fs.mkdirSync(out, { recursive: true });
  for (const [k, w, h, d, tier, poses] of [
    ['desktop', 1440, 900, 1, 0, [0, 2.65, 4.12, 6.55, 8.46]],
    ['phone', 390, 844, 2, 2, [0, 2.65, 4.76, 7.5, 8.95]],
  ]) {
    const { b, page } = await open(w, h, d, `gl&tier=${tier}`);
    for (const s of poses) { await pose(page, s, 450); await page.screenshot({ path: path.join(out, `${k}-${String(s).replace('.', '_')}.png`) }); }
    await b.close();
  }
} else if (mode === 'check') {
  const lum = (r, g, b) => { const f = (c) => { c /= 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; }; return .2126 * f(r) + .7152 * f(g) + .0722 * f(b); };
  let failed = 0;
  for (const [w, h, d, tier, q] of [[1440, 900, 1, 0], [390, 844, 2, 2], [1024, 768, 1, 1], [844, 390, 2, 2], [1440, 900, 1, 0, 'stills'], [390, 844, 2, 0, 'stills']]) {
    const { b, page, logs } = await open(w, h, d, q ?? `gl&tier=${tier}`);
    const reader = await page.context().newPage();
    await reader.goto('about:blank');
    await page.addStyleTag({ content: '.hidetext .t *,.hidetext .top *,.hidetext .pause{color:transparent!important;transition:none!important}.hidetext .cta{background:transparent!important}.hidetext .t img,.hidetext .top img,.hidetext .pause svg{visibility:hidden!important}' });
    let worst = { ratio: 99 }, overlaps = 0, overflow = 0, seen = 0;
    for (let s = 0; s <= 8.999; s += .06) {
      await pose(page, s, 120);
      const items = await page.evaluate(() => {
        const out = [];
        const add = (el, opacity) => {
          const c = getComputedStyle(el), r = el.getBoundingClientRect();
          if (r.width && r.height) out.push({ tag: el.tagName, text: (el.textContent || '').trim().slice(0, 28), x: r.left, y: r.top, w: r.width, h: r.height, opacity, color: c.color, size: parseFloat(c.fontSize), weight: +c.fontWeight, cta: el.classList.contains('cta') });
        };
        for (const t of document.querySelectorAll('.t')) {
          const o = +t.style.opacity;
          if (t.style.visibility === 'hidden' || o < .02) continue;
          for (const el of t.querySelectorAll('h1,h2,p:not(.act),li,.price,.close a')) add(el, o);
        }
        if (!document.querySelector('.top').classList.contains('quiet')) for (const el of document.querySelectorAll('.top a')) if (getComputedStyle(el).display !== 'none') add(el, 1);
        return out;
      });
      // Overlap and overflow, between any two visible pieces of type.
      for (let i = 0; i < items.length; i++) {
        const a = items[i];
        if (a.x < -1 || a.x + a.w > w + 1 || a.y < -1 || a.y + a.h > h + 1) { overflow++; console.log(`OVERFLOW ${w}x${h} s=${s.toFixed(2)} "${a.text}"`); }
        for (let j = i + 1; j < items.length; j++) {
          const c = items[j];
          if (a.x < c.x + c.w && c.x < a.x + a.w && a.y < c.y + c.h && c.y < a.y + a.h) { overlaps++; console.log(`OVERLAP ${w}x${h} s=${s.toFixed(2)} "${a.text}" / "${c.text}"`); }
        }
      }
      const solid = items.filter((i) => i.opacity > .97 && !i.cta);
      if (!solid.length) continue;
      seen++;
      await page.evaluate(() => document.documentElement.classList.add('hidetext'));
      await page.waitForTimeout(60);
      const shot = (await page.screenshot({ type: 'png' })).toString('base64');
      await page.evaluate(() => document.documentElement.classList.remove('hidetext'));
      const rects = solid.map((i) => ({ x: i.x * d, y: i.y * d, w: i.w * d, h: i.h * d }));
      const peaks = await reader.evaluate(async ({ shot, rects }) => {
        const im = new Image(); im.src = `data:image/png;base64,${shot}`; await im.decode();
        const c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
        const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0);
        return rects.map((r) => {
          const x = Math.max(0, Math.floor(r.x)), y = Math.max(0, Math.floor(r.y));
          const W = Math.min(im.width - x, Math.ceil(r.w)), H = Math.min(im.height - y, Math.ceil(r.h));
          if (W <= 0 || H <= 0) return [0, 0, 0];
          const D = g.getImageData(x, y, W, H).data;
          let top = [0, 0, 0], tl = -1;
          for (let i = 0; i < D.length; i += 4) { const l = D[i] + D[i + 1] + D[i + 2]; if (l > tl) { tl = l; top = [D[i], D[i + 1], D[i + 2]]; } }
          return top;
        });
      }, { shot, rects });
      solid.forEach((it, n) => {
        const [r, g, bl] = it.color.match(/[\d.]+/g).map(Number);
        const L1 = lum(r, g, bl), L2 = lum(...peaks[n]);
        const ratio = (Math.max(L1, L2) + .05) / (Math.min(L1, L2) + .05);
        const large = it.size >= 24 || (it.size >= 18.66 && it.weight >= 700);
        const need = large ? 3 : 4.5;
        if (ratio < worst.ratio) worst = { ratio, s, text: it.text, peak: peaks[n] };
        if (ratio < need) { failed++; console.log(`CONTRAST ${w}x${h} s=${s.toFixed(2)} "${it.text}" ${ratio.toFixed(2)}:1 needs ${need} (brightest behind: ${peaks[n]})`); }
      });
    }
    console.log(`${w}x${h}${q ? ' ' + q : ''}: ${seen} poses read. Worst contrast ${worst.ratio.toFixed(2)}:1 at s=${worst.s?.toFixed(2)} on "${worst.text}" (brightest pixel behind: ${worst.peak}). Overlaps ${overlaps}, overflow ${overflow}. Errors: ${logs.length ? logs.join(' | ') : 'none'}`);
    failed += overlaps + overflow + logs.length;
    await b.close();
  }
  console.log(failed ? `FAILED: ${failed}` : 'PASSED');
  process.exit(failed ? 1 : 0);
} else if (mode === 'video') {
  const [outDir, kind] = [process.argv[3], process.argv[4]];
  fs.mkdirSync(outDir, { recursive: true });
  const [w, h, d, tier, frames] = kind === 'phone' ? [390, 844, 2, 2, 720] : [1440, 900, 1, 0, 1200];
  const { b, page } = await open(w, h, d, `gl&tier=${tier}`);
  // Real scrolling, one frame per step.
  for (let i = 0; i < frames; i++) {
    const u = i / (frames - 1);
    await page.evaluate((p) => { const max = document.documentElement.scrollHeight - innerHeight; scrollTo({ top: p * max, behavior: 'instant' }); }, u);
    await page.waitForTimeout(60);
    await page.screenshot({ path: path.join(outDir, `f${String(i).padStart(4, '0')}.jpg`), type: 'jpeg', quality: 86 });
  }
  await b.close();
}
