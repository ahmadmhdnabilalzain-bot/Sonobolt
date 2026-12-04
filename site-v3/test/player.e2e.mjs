// Browser test of the player: a generated test tone (made here, never stored) is streamed with Range support; the page
// builds its picture from a generated record. Checks the waveform canvas paints, the playhead advances while playing,
// the audio element is really playing, zoom keeps the mounted canvases few, and pausing stops the playhead.
// Run: node test/player.e2e.mjs   (Chromium is preinstalled; no install step.)
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');

const HERE = path.dirname(new URL(import.meta.url).pathname), PLAYER = path.resolve(HERE, '../src/app/player');
const DUR = 8, RATE = 22050, COLS = 150;

// ---- the tone: 440 Hz with a slow swell, 16-bit mono WAV ----
const env = (t) => 0.25 + 0.6 * Math.abs(Math.sin((Math.PI * t) / 2));
function wav() {
  const n = DUR * RATE, buf = Buffer.alloc(44 + n * 2);
  buf.write('RIFF', 0); buf.writeUInt32LE(36 + n * 2, 4); buf.write('WAVEfmt ', 8); buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20); buf.writeUInt16LE(1, 22);
  buf.writeUInt32LE(RATE, 24); buf.writeUInt32LE(RATE * 2, 28); buf.writeUInt16LE(2, 32); buf.writeUInt16LE(16, 34); buf.write('data', 36); buf.writeUInt32LE(n * 2, 40);
  for (let i = 0; i < n; i++) buf.writeInt16LE(Math.round(0.5 * env(i / RATE) * Math.sin((2 * Math.PI * 440 * i) / RATE) * 32767), 44 + i * 2);
  return buf;
}
// ---- the record, in the JSON format waveform.py writes ----
function record() {
  const n = DUR * COLS, q = Buffer.alloc(n * 6), gamma = 0.6, scale = 1, Q = (a) => Math.round(255 * Math.pow(Math.min(1, a / scale), gamma));
  for (let i = 0; i < n; i++) {
    const e = env(i / COLS), peaks = [e * 0.9, e * 0.55, e * 0.3];          // a low-heavy tone
    for (let b = 0; b < 3; b++) { q[i * 6 + b * 2] = Q(peaks[b] * 0.7); q[i * 6 + b * 2 + 1] = Q(peaks[b]); }
  }
  const beats = [], bars = []; for (let i = 0; i * 0.5 < DUR; i++) { beats.push(i * 0.5); if (i % 4 === 0) bars.push(i * 0.5); }
  return { format: 'djai-waveform-3band', version: 1, rate: RATE, duration_s: DUR, gamma, scale, encoding: 'uint8-base64', levels: { detail: { columns: n, cols_per_s: COLS, data: q.toString('base64') } }, beats, bars, sections: [{ start: 0, end: 4, label: 'Intro' }, { start: 4, end: DUR, label: 'Drop' }] };
}

const tone = wav(), rec = JSON.stringify(record());
const MIME = { '.js': 'text/javascript', '.html': 'text/html', '.json': 'application/json' };
const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://x').pathname;
  if (url === '/') { res.writeHead(200, { 'content-type': 'text/html' }); return res.end(fs.readFileSync(path.join(HERE, 'player-fixture/index.html'))); }
  if (url === '/record.json') { res.writeHead(200, { 'content-type': 'application/json', 'cache-control': 'no-store' }); return res.end(rec); }
  if (url === '/tone.wav') {
    const m = /^bytes=(\d+)-(\d*)$/.exec(req.headers.range || '');
    if (!m) { res.writeHead(200, { 'content-type': 'audio/wav', 'accept-ranges': 'bytes', 'content-length': tone.length, 'cache-control': 'no-store' }); return res.end(tone); }
    const a = +m[1], b = m[2] ? Math.min(+m[2], tone.length - 1) : tone.length - 1;
    res.writeHead(206, { 'content-type': 'audio/wav', 'accept-ranges': 'bytes', 'content-range': `bytes ${a}-${b}/${tone.length}`, 'content-length': b - a + 1, 'cache-control': 'no-store' });
    return res.end(tone.subarray(a, b + 1));
  }
  if (url.startsWith('/player/') && /^[\w.-]+$/.test(url.slice(8))) {
    const f = path.join(PLAYER, url.slice(8));
    if (fs.existsSync(f)) { res.writeHead(200, { 'content-type': MIME[path.extname(f)] || 'text/plain' }); return res.end(fs.readFileSync(f)); }
  }
  res.writeHead(404); res.end();
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}`;

const browser = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
let failed = null;
try {
  const page = await browser.newPage({ viewport: { width: 900, height: 400 }, deviceScaleFactor: 2 });
  const errors = []; page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  await page.goto(base);
  await page.waitForFunction(() => document.title === 'ready', null, { timeout: 15000 });

  // 1. the waveform canvas paints (before any audio plays), at the device pixel ratio
  const painted = await page.evaluate(() => {
    const c = document.querySelector('[data-wave] canvas'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
    let on = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 0) on++;
    return { on, w: c.width, h: c.height, cssW: parseFloat(c.style.width), dpr: devicePixelRatio, mounted: sb.view.mounted() };
  });
  assert.ok(painted.on > painted.w * 2, `canvas has pixels (${painted.on})`);
  assert.equal(painted.w, Math.round(painted.cssW * painted.dpr), 'bitmap is css width x dpr');
  assert.ok(painted.mounted >= 1 && painted.mounted <= 2);

  // 2. play: the playhead advances and the element is really playing
  const t0 = Number(await page.getAttribute('[data-playhead]', 'data-t') || 0);
  await page.click('#play');
  await page.waitForFunction(() => !audio.paused && audio.currentTime > 0.8, null, { timeout: 15000 });
  const t1 = Number(await page.getAttribute('[data-playhead]', 'data-t'));
  assert.ok(t1 > t0 + 0.3, `playhead advanced (${t0} -> ${t1})`);
  const x = await page.$eval('[data-playhead]', (e) => e.style.transform);
  assert.match(x, /translate3d\(/);
  assert.ok(await page.evaluate(() => navigator.mediaSession.metadata && navigator.mediaSession.metadata.title === 'Test tone'), 'media session metadata set');
  assert.equal(await page.textContent('[data-section]'), 'Intro');

  // 3. zoom in: the view repaints and the canvas count stays small
  await page.click('#zoom');
  const z = await page.evaluate(() => ({ pps: sb.pxPerSecond(), mounted: sb.view.mounted(), painted: (() => { const c = document.querySelector('[data-wave] canvas'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let on = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 0) on++; return on; })() }));
  assert.ok(z.mounted <= 4 && z.painted > 0, JSON.stringify(z));

  // 4. pause: the playhead stops
  await page.evaluate(() => sb.pause());
  await page.waitForFunction(() => audio.paused);
  const p1 = Number(await page.getAttribute('[data-playhead]', 'data-t'));
  await page.waitForTimeout(500);
  const p2 = Number(await page.getAttribute('[data-playhead]', 'data-t'));
  assert.equal(p1, p2, 'playhead holds while paused');
  assert.deepEqual(errors, [], 'no page errors');
  console.log('player e2e: ok', JSON.stringify({ painted: painted.on, t0, t1, zoom: z }));
} catch (e) { failed = e; } finally { await browser.close(); server.close(); }
if (failed) { console.error(failed); process.exit(1); }
