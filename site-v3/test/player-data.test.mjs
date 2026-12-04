// The picture side of the player: decode, merge, aggregate, paint, canvas size, zoom, adapter seam.
import test from 'node:test';
import assert from 'node:assert/strict';
import { decodeRecord, parseWaveform, registerBinaryDecoder } from '../src/app/player/waveform-data.js';
import { mergeColumns, createPyramid } from '../src/app/player/pyramid.js';
import { aggregate, withGain } from '../src/app/player/aggregate.js';
import { joinRanges, rangesToRects, bandRects, drawChunk } from '../src/app/player/paint.js';
import { bitmapSize, prepareCanvas } from '../src/app/player/canvas.js';
import { visibleChunks, mountedWindow, CHUNK_PX } from '../src/app/player/view.js';
import { anchoredScrollLeft, zoomAnchorX, maxPxPerSecond, zoomSteps, clampPxPerSecond } from '../src/app/player/zoom.js';

// A small deterministic generator, so a failure is reproducible.
const rng = (seed) => () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 2 ** 32;
const record = (n, colsPerS, seed = 1, extra = {}) => {
  const r = rng(seed), q = new Uint8Array(n * 6);
  for (let i = 0; i < q.length; i++) q[i] = Math.floor(r() * 256);
  return { format: 'djai-waveform-3band', gamma: 0.6, scale: 0.8, duration_s: n / colsPerS, levels: { detail: { columns: n, cols_per_s: colsPerS, data: Buffer.from(q).toString('base64') } }, ...extra };
};

test('decode inverts the export: value = (q/255)^(1/gamma) * scale', () => {
  const d = decodeRecord({ gamma: 0.6, scale: 2, duration_s: 1, levels: { detail: { cols_per_s: 2, data: Buffer.from([255, 0, 128, 1, 2, 3, 0, 0, 0, 0, 0, 0]).toString('base64') } } });
  assert.equal(d.levels.detail.n, 2);
  assert.ok(Math.abs(d.levels.detail.cols[0] - 2) < 1e-6 && d.levels.detail.cols[1] === 0);
  assert.ok(Math.abs(d.levels.detail.cols[2] - Math.pow(128 / 255, 1 / 0.6) * 2) < 1e-6);
});

test('a record that is not a waveform is refused; binary bytes have a seam that is empty until the container lands', () => {
  assert.throws(() => decodeRecord({}), /not a waveform/);
  registerBinaryDecoder(null);
  assert.throws(() => parseWaveform(new Uint8Array([1, 2, 3])), /not supported yet/);
  registerBinaryDecoder((bytes) => ({ ...record(4, 2), seen: bytes.length }));
  assert.equal(parseWaveform(new Uint8Array([1, 2, 3]).buffer).levels.detail.n, 4);
  registerBinaryDecoder(null);
});

test('merge: peak is the max of the children and rms is the root mean square, against a brute-force reference', () => {
  const d = decodeRecord(record(1003, 150, 7)), { cols, n } = d.levels.detail;
  for (const factor of [1, 2, 3, 8, 64]) {
    const m = mergeColumns(cols, n, factor);
    assert.equal(m.n, Math.ceil(n / factor));
    for (let o = 0; o < m.n; o++) for (let c = 0; c < 6; c++) {
      const kids = []; for (let i = o * factor; i < Math.min(n, (o + 1) * factor); i++) kids.push(cols[i * 6 + c]);
      const ref = c % 2 ? Math.max(...kids) : Math.sqrt(kids.reduce((s, v) => s + v * v, 0) / kids.length);
      assert.ok(Math.abs(m.cols[o * 6 + c] - ref) < 1e-6, `factor ${factor} col ${o} ch ${c}`);
    }
  }
  assert.throws(() => mergeColumns(cols, n, 0.5), RangeError);
});

test('the pyramid never picks a level finer than the data, and always keeps a column per pixel when the data allows', () => {
  const d = decodeRecord({ ...record(1500, 150), levels: { ...record(1500, 150).levels, overview: { cols_per_s: 12, data: record(120, 12, 3).levels.detail.data } } });
  const p = createPyramid(d);
  for (let pps = 0.5; pps <= 300; pps *= 1.37) {
    const l = p.levelFor(pps);
    assert.ok(l.colsPerS <= d.finest.colsPerS + 1e-9, 'not finer than the finest');
    if (pps <= d.finest.colsPerS) assert.ok(l.colsPerS >= pps / 2 - 1e-9, `pps ${pps}: at least half a column per pixel kept (${l.colsPerS})`);
  }
  assert.equal(p.levelFor(100), p.levelFor(100), 'cached');
  assert.equal(p.levelFor(400).colsPerS, 150, 'beyond the data: the finest, unmerged');
});

test('aggregate equals a brute-force reference, and cutting the view into chunks does not change a pixel', () => {
  const d = decodeRecord(record(900, 150, 11)), lvl = d.levels.detail, pps = 40;          // 3.75 columns per pixel
  const whole = aggregate(lvl, pps, 0, 240);
  for (const x of [0, 1, 77, 239]) {
    const a = Math.floor(x * 3.75), b = Math.max(a + 1, Math.ceil((x + 1) * 3.75));
    for (let c = 0; c < 6; c++) {
      const v = []; for (let i = a; i < Math.min(900, b); i++) v.push(lvl.cols[i * 6 + c]);
      const ref = c % 2 ? Math.max(...v) : Math.sqrt(v.reduce((s, y) => s + y * y, 0) / v.length);
      assert.ok(Math.abs(whole[x * 6 + c] - ref) < 1e-6);
    }
  }
  const left = aggregate(lvl, pps, 0, 100), right = aggregate(lvl, pps, 100, 140);
  assert.deepEqual(Array.from(Float32Array.from([...left, ...right])), Array.from(whole));
  assert.ok(aggregate(lvl, pps, 5000, 10).every((v) => v === 0), 'past the end is silence');
});

test('view gain: unity returns the input, gain clamps at 1, negative gain scales by its size, NaN is ignored', () => {
  const a = Float32Array.from([0.2, 0.6, 1]);
  assert.equal(withGain(a, 1), a);
  assert.deepEqual(Array.from(withGain(a, 2)), [0.4, 1, 1].map(Math.fround));
  assert.deepEqual(Array.from(withGain(a, -2)), Array.from(withGain(a, 2)));
  assert.equal(withGain(a, NaN), a);
});

test('painter continuity: neighbouring ranges always overlap or touch, and every bar is at least 1px tall', () => {
  const r = rng(5);
  for (let trial = 0; trial < 50; trial++) {
    const w = 200, lo = new Float32Array(w), hi = new Float32Array(w);
    for (let x = 0; x < w; x++) { const a = r() * 2 - 1, b = r() * 2 - 1; lo[x] = Math.min(a, b); hi[x] = Math.max(a, b); }
    const j = joinRanges(lo, hi);
    for (let x = 1; x < w; x++) assert.ok(j.lo[x] <= j.hi[x - 1] && j.hi[x] >= j.lo[x - 1], `gap at ${x}`);
    for (let x = 0; x < w; x++) assert.ok(j.lo[x] <= lo[x] && j.hi[x] >= hi[x], 'only ever widened');
    const { y0, y1 } = rangesToRects(j.lo, j.hi, 100);
    for (let x = 0; x < w; x++) assert.ok(y1[x] - y0[x] >= 1 - 1e-6);
  }
  const silent = bandRects(new Float32Array(6 * 5), 0, 'peak', 100);
  assert.ok(silent.y1.every((v, i) => v - silent.y0[i] >= 1 - 1e-6), 'silence still draws a 1px line');
});

test('drawChunk draws three bands back to front into one path each and clears first', () => {
  const calls = [];
  const ctx = new Proxy({}, { get: (_, k) => (...a) => { calls.push([k, ...a]); }, set: (_, k, v) => { calls.push(['set', k, v]); return true; } });
  drawChunk(ctx, aggregate(decodeRecord(record(200, 150)).levels.detail, 100, 0, 50), 50, 80);
  assert.equal(calls[0][0], 'clearRect');
  assert.equal(calls.filter((c) => c[0] === 'fill').length, 6, 'peak tips and rms body for 3 bands');
  const fills = calls.filter((c) => c[0] === 'set' && c[1] === 'fillStyle').map((c) => c[2]);
  assert.deepEqual(fills.slice(0, 2), ['#1f6fff', '#1f6fff'], 'low is first, so it is at the back');
});

test('canvas: the bitmap is a whole number of device pixels and the scale is the bitmap ratio, so the last column is filled', () => {
  for (const dpr of [1, 1.25, 1.5, 2, 2.625]) {
    const canvas = { style: {}, getContext: () => ({ setTransform: (...m) => { canvas.m = m; } }) };
    prepareCanvas(canvas, 999, 120, dpr);
    assert.equal(canvas.width, Math.round(999 * dpr));
    assert.ok(Math.abs(canvas.m[0] * 999 - canvas.width) < 1e-9, `dpr ${dpr}: 999 css px cover the whole bitmap width`);
    assert.ok(Math.abs(canvas.m[3] * 120 - canvas.height) < 1e-9);
  }
  assert.equal(bitmapSize(0, 2), 1);
  assert.equal(bitmapSize(10, NaN), 10);
});

test('visibleChunks: empty, one chunk, exact edges, overscan, total not a multiple of the chunk, and a bound on how many mount', () => {
  assert.deepEqual(visibleChunks(0, 1000, 0, 500), []);
  assert.deepEqual(visibleChunks(800, 1000, 0, 500), [0]);
  assert.deepEqual(visibleChunks(5000, 1000, 1000, 2000), [1], 'ends exactly on the chunk edge');
  assert.deepEqual(visibleChunks(5000, 1000, 999, 1001), [0, 1]);
  assert.deepEqual(visibleChunks(2500, 1000, 0, 9999), [0, 1, 2], 'the last chunk is partial');
  for (const viewW of [320, 800, 1500]) for (let s = 0; s <= 90000; s += 997) {
    const [a, b] = mountedWindow(s, viewW), n = visibleChunks(90000, CHUNK_PX, a, b).length;
    assert.ok(n <= Math.ceil((4 * viewW) / CHUNK_PX) + 1, `${n} chunks at scroll ${s}, width ${viewW}`);
  }
});

test('zoom: the floor follows the record, steps end at the floor, the pointer point stays put, never past the content', () => {
  const a = decodeRecord(record(300, 150)), b = decodeRecord(record(600, 300));
  assert.equal(maxPxPerSecond(b), 2 * maxPxPerSecond(a));
  const steps = zoomSteps(2.5, 150);
  assert.equal(steps[0], 2.5); assert.equal(steps.at(-1), 150);
  assert.ok(steps.every((v, i) => i === 0 || v > steps[i - 1]));
  assert.equal(clampPxPerSecond(1e9, 2, 150), 150); assert.equal(clampPxPerSecond(NaN, 2, 150), 2);
  const base = { scrollLeft: 400, anchorX: 250, oldPps: 20, newPps: 40, contentW: 1e6, viewW: 800 };
  const t = (400 + 250) / 20;          // the time under the pointer
  const zoomed = anchoredScrollLeft(base);
  assert.ok(Math.abs((zoomed + 250) / 40 - t) <= 1 / 40, 'same time under the pointer');
  const back = anchoredScrollLeft({ ...base, scrollLeft: zoomed, oldPps: 40, newPps: 20 });
  assert.ok(Math.abs(back - 400) <= 1, 'zoom in then out returns within 1px');
  assert.equal(anchoredScrollLeft({ scrollLeft: 0, anchorX: 0, oldPps: 40, newPps: 20 }), 0);
  assert.equal(anchoredScrollLeft({ ...base, anchorX: 800, newPps: 1000, contentW: 5000 }), 5000 - 800, 'never past the end');
  assert.equal(zoomAnchorX({ pointerX: 100, playheadX: 300, viewW: 800 }), 100);
  assert.equal(zoomAnchorX({ pointerX: null, playheadX: 300, viewW: 800 }), 300);
  assert.equal(zoomAnchorX({ playheadX: 9000, sectionCenterX: 640, viewW: 800 }), 640);
  assert.equal(zoomAnchorX({ playheadX: -5, viewW: 800 }), 400);
});
