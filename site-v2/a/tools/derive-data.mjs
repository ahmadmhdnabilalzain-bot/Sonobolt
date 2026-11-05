// Derives src/film-data.json from the analysis of tracks 31-40 (CC-licensed test tracks).
// Only numbers leave this script: no audio, titles, lyrics or labels.
// Run from site-v2/a: node tools/derive-data.mjs [path-to-work/tracks] [path-to-one-run] [ffmpeg]
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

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

// The run: one real finished mix, end to end. Its own loudness, its running order, and the numbers each track comes back with.
const runDir = process.argv[3] || path.join(root, '..', 'out', 'lift_new10_final');
// The mix shown whole, and its tempo arc: the run with a shape a DJ can read. The owner should choose the one he would defend.
const mixDir = process.argv[5] || path.join(root, '..', 'out', 'set28_v1');
const ffmpeg = process.argv[4] || path.join(root, '..', '..', 'bin', 'ffmpeg.exe');
const spans = JSON.parse(fs.readFileSync(path.join(runDir, 'deck_spans.json')));
const report = JSON.parse(fs.readFileSync(path.join(runDir, 'mix_report.json')));
const RUN = 1024;
const pcm = (af) => {
  const b = execFileSync(ffmpeg, ['-v', 'error', '-i', path.join(mixDir, 'mix.mp3'), '-ac', '1', '-ar', '11025', ...(af ? ['-af', af] : []), '-f', 'f32le', '-'], { maxBuffer: 1 << 30 });
  return new Float32Array(b.buffer, b.byteOffset, b.length >> 2);
};
const runBand = (af) => b64(norm(cols(pcm(af), RUN), 1));
const tracks = spans.decks.map((d) => {
  const p = load(d.name, 'profile.json');
  return { i: ids.indexOf(d.name), start: +(d.offset_frames / spans.frames).toFixed(4), s: Math.floor(d.offset_frames / spans.rate), bpm: Math.round(p.bpm), key: p.camelot, energy: Math.max(1, Math.min(10, Math.round(p.energy * 10))) };
});
const meet = report.tempo_frames.find((f) => f.from === '36' && f.to === '37').meet_bpm;
const mixSpans = JSON.parse(fs.readFileSync(path.join(mixDir, 'deck_spans.json')));
const mixReport = JSON.parse(fs.readFileSync(path.join(mixDir, 'mix_report.json')));
const arc = mixSpans.decks.map((d) => ({ s: Math.floor(d.offset_frames / mixSpans.rate), bpm: Math.round(load(d.name, 'profile.json').bpm) }));
const run = { n: RUN, length_s: Math.floor(mixReport.duration_s), arc, bars: mixReport.bar_bounds_s.length - 1, order: tracks.map((t) => t.i), starts: tracks.map((t) => t.start), low: runBand('lowpass=f=160'), mid: runBand('highpass=f=160,lowpass=f=2000'), high: runBand('highpass=f=2000') };

const out = {
  note: 'Derived numbers only. No audio, titles or lyrics.',
  set: { n: SET, seps, low: b64(norm(setBands[0])), mid: b64(norm(setBands[1])), high: b64(norm(setBands[2])) },
  pair: { n: PAIR, a: pairOf('36'), b: pairOf('37') },
  layers: { n: PAIR, ...layers },
  pulse,
  run,
  meet,
};
fs.writeFileSync('src/film-data.json', JSON.stringify(out));
const mmss = (x) => String(Math.floor(x / 60)).padStart(2, '0') + ':' + String(x % 60).padStart(2, '0');
for (const [n, t] of tracks.entries()) console.log(String(n + 1).padStart(2, '0'), mmss(t.s), t.bpm + ' BPM', t.key, 'Energy ' + t.energy);
console.log('length', mmss(run.length_s), 'bars', run.bars, 'order', run.order.join(','), 'meet bpm', meet);
console.log('wrote', fs.statSync('src/film-data.json').size, 'bytes; pair bpm', out.pair.a.bpm, out.pair.b.bpm, '; pulse bpm', pulse.bpm);
