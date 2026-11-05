// Derives src/film-data.json from the analysis of tracks 31-40 (CC-licensed test tracks).
// Only numbers leave this script: no audio, titles, lyrics or labels.
// Run from site-v2/a: node tools/derive-data.mjs [path-to-work/tracks]
import fs from 'node:fs';
import path from 'node:path';

const root = process.argv[2] || '../../../work/tracks';
const load = (id, f) => JSON.parse(fs.readFileSync(path.join(root, id, f)));
const unpack = (lv) => ({ col: lv.columns, rate: lv.cols_per_s, b: Buffer.from(lv.data, 'base64') });
// Band index in band_order: 0 low_rms, 1 low_peak, 2 mid_rms, 3 mid_peak, 4 high_rms, 5 high_peak.
const band = (lv, c, i) => lv.b[Math.min(lv.col - 1, c) * 6 + i];

const norm = (a, gamma = 1) => {
  const sorted = [...a].sort((x, y) => x - y);
  const hi = sorted[Math.floor(sorted.length * 0.995)] || 1;
  return Uint8Array.from(a, (v) => Math.round(255 * Math.min(1, v / hi) ** gamma));
};
const b64 = (u8) => Buffer.from(u8).toString('base64');

function resample(lv, from, to, out, bandI) {
  const r = new Array(out);
  for (let i = 0; i < out; i++) {
    const c0 = Math.floor(from + (to - from) * (i / out));
    const c1 = Math.max(c0 + 1, Math.floor(from + (to - from) * ((i + 1) / out)));
    let m = 0;
    for (let c = c0; c < c1; c++) m = Math.max(m, band(lv, c, bandI));
    r[i] = m;
  }
  return r;
}

// The set: ten tracks end to end. The record's rings are their real loudness.
const ids = Array.from({ length: 10 }, (_, i) => String(31 + i));
const SET = 1024;
const durs = ids.map((id) => load(id, 'waveform_v2.json').duration_s);
const total = durs.reduce((a, b) => a + b, 0);
const setBands = [[], [], []];
const seps = [];
let acc = 0;
ids.forEach((id, k) => {
  const ov = unpack(load(id, 'waveform_v2.json').levels.overview);
  const n = k === ids.length - 1 ? SET - setBands[0].length : Math.round((durs[k] / total) * SET);
  [0, 2, 4].forEach((bi, j) => setBands[j].push(...resample(ov, 0, ov.col, n, bi)));
  acc += durs[k];
  if (k < ids.length - 1) seps.push(+(acc / total).toFixed(4));
});

// The loudest stretch of a track, found from its real bars and levels.
function loudestWindow(id, nBars) {
  const w = load(id, 'waveform_v2.json');
  const det = unpack(w.levels.detail);
  const bars = w.bars;
  let best = 0;
  let bestV = -1;
  for (let b = 0; b + nBars < bars.length; b++) {
    const c0 = Math.floor(bars[b] * det.rate);
    const c1 = Math.floor(bars[b + nBars] * det.rate);
    let s = 0;
    for (let c = c0; c < c1; c += 8) s += band(det, c, 0) + band(det, c, 2);
    s /= (c1 - c0) / 8;
    if (s > bestV) { bestV = s; best = b; }
  }
  return { w, det, t0: bars[best], t1: bars[best + nBars] };
}

// The pair: eight real bars of two tracks at different tempos, with their real beat grids.
const PAIR = 720;
const pairOf = (id) => {
  const { w, det, t0, t1 } = loudestWindow(id, 8);
  const c0 = t0 * det.rate;
  const c1 = t1 * det.rate;
  return {
    bpm: w.meta.bpm,
    beats: w.beats.filter((b) => b >= t0 - 1e-3 && b < t1 - 1e-3).map((b) => +((b - t0) / (t1 - t0)).toFixed(5)),
    low: b64(norm(resample(det, c0, c1, PAIR, 1), 0.9)),
    mid: b64(norm(resample(det, c0, c1, PAIR, 3), 0.9)),
    high: b64(norm(resample(det, c0, c1, PAIR, 5), 0.9)),
  };
};

// The layers: sixteen real bars of one track, each separated part as RMS per column.
function readWavMono(file, t0, t1) {
  const fd = fs.openSync(file, 'r');
  const h = Buffer.alloc(4096);
  fs.readSync(fd, h, 0, 4096, 0);
  let p = 12;
  let fmt;
  let data;
  while (p < 4088) {
    const id = h.toString('ascii', p, p + 4);
    const len = h.readUInt32LE(p + 4);
    if (id === 'fmt ') fmt = { ch: h.readUInt16LE(p + 10), rate: h.readUInt32LE(p + 12), bits: h.readUInt16LE(p + 22) };
    if (id === 'data') { data = p + 8; break; }
    p += 8 + len + (len & 1);
  }
  const step = fmt.bits / 8;
  const fb = step * fmt.ch;
  const s0 = Math.floor(t0 * fmt.rate);
  const s1 = Math.floor(t1 * fmt.rate);
  const buf = Buffer.alloc((s1 - s0) * fb);
  fs.readSync(fd, buf, 0, buf.length, data + s0 * fb);
  fs.closeSync(fd);
  const rd = fmt.bits === 32 ? (o) => buf.readFloatLE(o) : fmt.bits === 16 ? (o) => buf.readInt16LE(o) / 32768 : (o) => buf.readIntLE(o, 3) / 8388608;
  const mono = new Float32Array(s1 - s0);
  for (let i = 0; i < mono.length; i++) {
    let s = 0;
    for (let c = 0; c < fmt.ch; c++) s += rd(i * fb + c * step);
    mono[i] = s / fmt.ch;
  }
  return mono;
}
const rms = (x, a, b) => {
  let s = 0;
  for (let i = a; i < b; i++) s += x[i] * x[i];
  return Math.sqrt(s / Math.max(1, b - a));
};
const cols = (x, n) => Array.from({ length: n }, (_, i) => rms(x, Math.floor((i * x.length) / n), Math.floor(((i + 1) * x.length) / n)));

const LAY_ID = '40';
const lay = loudestWindow(LAY_ID, 16);
const layers = {};
let pulse = null;
for (const s of ['vocals', 'other', 'bass', 'drums']) {
  const mono = readWavMono(path.join(root, LAY_ID, 'stems', 'aligned', s + '.wav'), lay.t0, lay.t1);
  layers[s] = b64(norm(cols(mono, PAIR), s === 'drums' ? 1.2 : 0.8));
  // The live pulse: the real drum part in sixteenths over those sixteen bars.
  if (s === 'drums') pulse = { bpm: lay.w.meta.bpm, steps: b64(norm(cols(mono, 256), 1.5)) };
}

const out = {
  note: 'Derived numbers only, from the analysis of ten CC-licensed test tracks. No audio.',
  set: { n: SET, seps, low: b64(norm(setBands[0])), mid: b64(norm(setBands[1])), high: b64(norm(setBands[2])) },
  pair: { n: PAIR, a: pairOf('36'), b: pairOf('37') },
  layers: { n: PAIR, ...layers },
  pulse,
};
fs.writeFileSync('src/film-data.json', JSON.stringify(out));
console.log('wrote', fs.statSync('src/film-data.json').size, 'bytes; pair bpm', out.pair.a.bpm, out.pair.b.bpm, '; pulse bpm', pulse.bpm);
