// Writes public/sound.json: numbers measured from two CC-licensed test tracks (corpus ids 31 and 40).
// No audio, lyrics, titles or artist names leave this script. Only envelopes, measured on the beat grid.
//
//   DJ=/c/Users/Opera/Projects/DJAI-lean node tools/derive-sound.mjs
//
// A 64-beat window (16 columns per beat) starting on a real chorus bar, so column 0, 64, 128... are real downbeats
// and two tracks line up column for column once they share a tempo.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const DJ = process.env.DJ || 'C:/Users/Opera/Projects/DJAI-lean';
const out = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'public', 'sound.json');
const PER_BEAT = 16, BEATS = 64, COLS = PER_BEAT * BEATS, OVER = 1024;

function wavReader(file) {
  const fd = fs.openSync(file, 'r');
  const head = Buffer.alloc(4096);
  fs.readSync(fd, head, 0, 4096, 0);
  let p = 12, fmt, data;
  while (p < 4088) {
    const id = head.toString('latin1', p, p + 4), size = head.readUInt32LE(p + 4);
    if (id === 'fmt ') fmt = { tag: head.readUInt16LE(p + 8), ch: head.readUInt16LE(p + 10), rate: head.readUInt32LE(p + 12), bits: head.readUInt16LE(p + 22) };
    if (id === 'data') { data = p + 8; break; }
    p += 8 + size + (size & 1);
  }
  if (!fmt || !data) throw new Error(`Cannot read WAV header: ${file}`);
  const bytes = fmt.bits / 8, frame = bytes * fmt.ch;
  const read = fmt.bits === 32 && fmt.tag !== 1 ? (b, i) => b.readFloatLE(i)
    : fmt.bits === 16 ? (b, i) => b.readInt16LE(i) / 32768
    : fmt.bits === 24 ? (b, i) => b.readIntLE(i, 3) / 8388608
    : fmt.bits === 32 ? (b, i) => b.readInt32LE(i) / 2147483648
    : null;
  if (!read) throw new Error(`Unsupported WAV format in ${file}: ${JSON.stringify(fmt)}`);
  return (t0, t1) => { // mono samples between two times
    const a = Math.round(t0 * fmt.rate), n = Math.max(1, Math.round((t1 - t0) * fmt.rate));
    const b = Buffer.alloc(n * frame);
    fs.readSync(fd, b, 0, b.length, data + a * frame);
    const s = new Float32Array(n);
    for (let i = 0; i < n; i++) { let v = 0; for (let c = 0; c < fmt.ch; c++) v += read(b, i * frame + c * bytes); s[i] = v / fmt.ch; }
    return s;
  };
}

const rms = (s) => { let e = 0; for (const v of s) e += v * v; return Math.sqrt(e / s.length); };
const zcr = (s) => { let z = 0; for (let i = 1; i < s.length; i++) if ((s[i] >= 0) !== (s[i - 1] >= 0)) z++; return z / s.length; };

// Scale to the 99th percentile, gamma 0.6 like the product's own waveform, then one byte.
function toBytes(a, gamma = 0.6) {
  const sorted = Float32Array.from(a).sort();
  const top = sorted[Math.floor(sorted.length * 0.99)] || 1;
  return Uint8Array.from(a, (v) => Math.round(255 * Math.min(1, v / top) ** gamma));
}

function track(id, chorusIndex) {
  const dir = path.join(DJ, 'work', 'tracks', id);
  const w = JSON.parse(fs.readFileSync(path.join(dir, 'waveform_v2.json'), 'utf8'));
  const a = JSON.parse(fs.readFileSync(path.join(dir, 'analysis.json'), 'utf8'));
  const beats = a.grid.beats, bars = a.grid.bars;
  const chorus = w.phrases.filter((p) => p.label === 'Chorus')[chorusIndex];
  if (!chorus) throw new Error(`Track ${id} has no chorus ${chorusIndex}`);
  // The first beat at this bar's start.
  const first = beats.findIndex((t) => t >= bars[chorus.start_bar] - 0.02);
  if (first + BEATS + 1 >= beats.length) throw new Error(`Track ${id}: not enough beats after chorus`);

  const d = w.levels.detail, raw = Buffer.from(d.data, 'base64');
  const cps = d.cols_per_s;
  const order = w.band_order; // low_rms, low_peak, mid_rms, mid_peak, high_rms, high_peak
  const at = (name) => order.indexOf(name);
  const band = (name, t0, t1) => {
    let m = 0;
    const i0 = Math.floor(t0 * cps), i1 = Math.max(i0 + 1, Math.ceil(t1 * cps));
    for (let i = i0; i < i1 && i < d.columns; i++) m = Math.max(m, raw[i * order.length + at(name)]);
    return m;
  };

  const stems = {};
  for (const s of ['drums', 'vocals', 'other']) stems[s] = wavReader(path.join(dir, 'stems', 'aligned', `${s}.wav`));

  const ch = { low: [], mid: [], high: [], drums: [], voice: [], other: [], contour: [], bar: [] };
  for (let b = 0; b < BEATS; b++) {
    const t0 = beats[first + b], t1 = beats[first + b + 1], step = (t1 - t0) / PER_BEAT;
    for (let c = 0; c < PER_BEAT; c++) {
      const a0 = t0 + c * step, a1 = a0 + step;
      ch.low.push(band('low_peak', a0, a1));
      ch.mid.push(band('mid_peak', a0, a1));
      ch.high.push(band('high_peak', a0, a1));
      ch.drums.push(rms(stems.drums(a0, a1)));
      ch.voice.push(rms(stems.vocals(a0, a1)));
      const o = stems.other(a0, a1);
      ch.other.push(rms(o));
      ch.contour.push(zcr(o)); // how high the melodic part sits, from its zero-crossing rate
      ch.bar.push(b % 4 === 0 ? 255 : b % 2 === 0 ? 150 : 90); // measured beat grid: downbeat, backbeat, beat
    }
  }
  // Smooth the contour over a beat, so it reads as a line rather than as chatter. Then scale it 0..1 by range.
  const cont = ch.contour.map((_, i, all) => {
    let s = 0, n = 0;
    for (let k = Math.max(0, i - PER_BEAT); k <= Math.min(all.length - 1, i + PER_BEAT); k++) { s += all[k]; n++; }
    return s / n;
  });
  const lo = Math.min(...cont), hi = Math.max(...cont);
  const contour = Uint8Array.from(cont, (v) => Math.round(255 * (v - lo) / (hi - lo || 1)));

  // The whole song's shape: overview columns of the same 3-band waveform.
  const ov = w.levels.overview, ovRaw = Buffer.from(ov.data, 'base64');
  const whole = { low: [], mid: [], high: [] };
  for (let i = 0; i < ov.columns; i++) {
    whole.low.push(ovRaw[i * order.length + at('low_rms')]);
    whole.mid.push(ovRaw[i * order.length + at('mid_rms')]);
    whole.high.push(ovRaw[i * order.length + at('high_rms')]);
  }

  return {
    id,
    bpm: Number(a.grid.bpm.toFixed(3)),
    beatsPerBar: a.grid.beats_per_bar,
    window: { firstBeat: first, startS: Number(beats[first].toFixed(3)), bar: chorus.start_bar },
    durationS: Number(w.duration_s.toFixed(2)),
    rows: [[toBytes(ch.low), toBytes(ch.mid), toBytes(ch.high), Uint8Array.from(ch.bar)], [toBytes(ch.drums), toBytes(ch.voice), toBytes(ch.other), contour]],
    whole,
  };
}

function interleave(ch) {
  const out = new Uint8Array(ch[0].length * 4);
  for (let i = 0; i < ch[0].length; i++) for (let c = 0; c < 4; c++) out[i * 4 + c] = ch[c][i];
  return out;
}

const [A, B] = [track('31', 0), track('40', 0)];

// The set's shape: A's whole song running into B's, in proportion to their lengths.
const total = A.durationS + B.durationS, setRow = [[], [], [], []];
for (let i = 0; i < OVER; i++) {
  const u = i / (OVER - 1), split = A.durationS / total;
  const t = u < split ? A : B, local = u < split ? u / split : (u - split) / (1 - split);
  const k = Math.min(t.whole.low.length - 1, Math.floor(local * t.whole.low.length));
  setRow[0].push(t.whole.low[k]); setRow[1].push(t.whole.mid[k]); setRow[2].push(t.whole.high[k]);
  setRow[3].push(Math.round(Math.abs(u - split) < 0.004 ? 255 : 0)); // where one song hands to the next
}
const asB64 = (ch) => Buffer.from(interleave(ch)).toString('base64');

const doc = {
  note: 'Derived numbers only, from CC-licensed test tracks 31 and 40: 3-band waveform peaks, part envelopes and the beat grid. No audio.',
  perBeat: PER_BEAT,
  beats: BEATS,
  cols: COLS,
  bpm: [A.bpm, B.bpm],
  // Texture rows, RGBA bytes: A low/mid/high/grid, A drums/voice/other/contour, B the same two, then the set's shape.
  rows: [asB64(A.rows[0]), asB64(A.rows[1]), asB64(B.rows[0]), asB64(B.rows[1]), asB64(setRow.map((c) => Uint8Array.from(c)))],
  source: [A, B].map((t) => ({ id: t.id, bpm: t.bpm, window: t.window, durationS: t.durationS })),
};
fs.writeFileSync(out, JSON.stringify(doc));
console.log(`${out}: ${(fs.statSync(out).size / 1024).toFixed(1)} KB`, doc.source);
