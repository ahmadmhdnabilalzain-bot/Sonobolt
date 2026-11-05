// Turns the engine's analysis of two CC-licensed test tracks into numbers the metal can move to.
// Only derived numbers leave this script: no audio, titles, lyrics or file hashes.
// usage: DJ=/path/to/DJAI-lean node tools/extract-audio.mjs [idA idB]
import { readFileSync, writeFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const DJ = process.env.DJ || join(here, '../../../..');
const STEPS_PER_BEAT = 4, BARS = 32;
const ids = process.argv.slice(2);

function load(id) {
  const w = JSON.parse(readFileSync(join(DJ, 'work/tracks', id, 'waveform_v2.json')));
  const n = w.band_order.length;
  const decode = (l) => Buffer.from(l.data, 'base64');
  const det = decode(w.levels.detail), over = decode(w.levels.overview);
  const col = (buf, i, name) => buf[i * n + w.band_order.indexOf(name)] / 255;
  return { id, w, n, det, over, col, cols: w.levels.detail.columns, rate: w.levels.detail.cols_per_s };
}

// Average the three bands' RMS over one grid step, from the detail level.
function bandsAt(s, t0, t1) {
  const a = Math.max(0, Math.floor(t0 * s.rate)), b = Math.min(s.cols, Math.max(a + 1, Math.ceil(t1 * s.rate)));
  const out = [0, 0, 0];
  for (let i = a; i < b; i++) ['low_rms', 'mid_rms', 'high_rms'].forEach((name, k) => { out[k] += s.col(s.det, i, name); });
  return out.map((v) => v / Math.max(1, b - a));
}

// The loudest run of BARS bars is the part of the song the page plays.
function window(s) {
  const { bars, beats } = s.w;
  let best = 0, bestE = -1;
  for (let b = 0; b + BARS < bars.length; b += 4) {
    let e = 0;
    for (let i = b; i < b + BARS; i++) e += bandsAt(s, bars[i], bars[i + 1]).reduce((x, y) => x + y, 0);
    if (e > bestE) { bestE = e; best = b; }
  }
  const t0 = bars[best], t1 = bars[best + BARS];
  return { startBeat: beats.findIndex((x) => x >= t0 - 1e-3), t0, t1 };
}

function song(s) {
  const { beats, meta } = s.w;
  const { startBeat, t0 } = window(s);
  const count = BARS * 4 * STEPS_PER_BEAT;
  const steps = [];
  for (let b = 0; b < BARS * 4; b++) {
    const a = beats[startBeat + b], z = beats[startBeat + b + 1];
    for (let k = 0; k < STEPS_PER_BEAT; k++) steps.push(bandsAt(s, a + (z - a) * k / STEPS_PER_BEAT, a + (z - a) * (k + 1) / STEPS_PER_BEAT));
  }
  const peak = [0, 1, 2].map((k) => Math.max(1e-3, ...steps.map((v) => v[k])));
  const enc = (k) => steps.map((v) => Math.round(99 * Math.min(1, v[k] / peak[k])));
  // Whole-song energy, from the overview level.
  const curve = [];
  const N = 160, cols = s.w.levels.overview.columns;
  for (let i = 0; i < N; i++) {
    const a = Math.floor(i * cols / N), b = Math.floor((i + 1) * cols / N);
    let e = 0;
    for (let c = a; c < b; c++) e += s.col(s.over, c, 'low_rms') + s.col(s.over, c, 'mid_rms') + s.col(s.over, c, 'high_rms');
    curve.push(e / (b - a));
  }
  const top = Math.max(...curve);
  return {
    bpm: +meta.bpm.toFixed(2), bars: BARS, stepsPerBeat: STEPS_PER_BEAT, steps: count,
    low: enc(0), mid: enc(1), high: enc(2),
    energy: curve.map((v) => Math.round(99 * v / top)),
    phrases: s.w.phrases.filter((p) => p.start_s >= t0).slice(0, 6).map((p) => (p.start_s - t0) / (60 / meta.bpm) | 0).filter((b) => b < BARS * 4),
  };
}

if (ids.length !== 2) {
  for (let i = 31; i <= 40; i++) {
    const s = load(String(i));
    const m = s.w.meta, sum = [0, 0, 0];
    const st = window(s);
    for (let b = 0; b < BARS; b++) { const v = bandsAt(s, s.w.bars[(s.w.bars.findIndex((x) => x >= st.t0)) + b], s.w.bars[(s.w.bars.findIndex((x) => x >= st.t0)) + b + 1]); v.forEach((x, k) => { sum[k] += x / BARS; }); }
    console.log(i, m.bpm, m.camelot, s.w.bars.length, 'bars; window bands', sum.map((x) => x.toFixed(2)).join(' '), s.w.band_order.join(','));
  }
  process.exit(0);
}
const out = { note: 'Derived numbers from two CC-licensed test tracks. No audio.', a: song(load(ids[0])), b: song(load(ids[1])) };
writeFileSync(join(here, '../data/songs.json'), JSON.stringify(out));
console.log('wrote data/songs.json', JSON.stringify(out).length, 'bytes', out.a.bpm, out.b.bpm);
