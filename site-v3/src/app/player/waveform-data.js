// The analysis record's waveform, decoded for drawing. The picture never touches the audio bytes (it comes from the
// record), so it paints before the audio has loaded and a stream that reports no length still has one.
//
// Today's format is the JSON of waveform.py `to_json`: per level, `columns` x 6 uint8 interleaved as
// [low_rms, low_peak, mid_rms, mid_peak, high_rms, high_peak], value = 255 * (amp / scale) ** gamma.
// A binary container (PR-5, #341) will arrive as bytes: `registerBinaryDecoder` is the one place it plugs in.

export const CHANNELS = 6;          // low/mid/high x (rms, peak)
export const BANDS = ['low', 'mid', 'high'];

let binaryDecoder = null;
/** The binary container's decoder: (Uint8Array) -> the same plain record object the JSON gives. */
export function registerBinaryDecoder(fn) { binaryDecoder = typeof fn === 'function' ? fn : null; }

/** JSON object or container bytes in; the same decoded shape out. */
export function parseWaveform(input) {
  if (input instanceof ArrayBuffer || ArrayBuffer.isView(input)) {
    if (!binaryDecoder) throw new Error('binary waveform container is not supported yet');
    const bytes = input instanceof ArrayBuffer ? new Uint8Array(input) : new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
    return decodeRecord(binaryDecoder(bytes));
  }
  return decodeRecord(input);
}

function unbase64(b64) {
  const bin = atob(b64), out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

/** Record -> { durationS, levels: {name: {name, n, colsPerS, cols: Float32Array(n*6)}}, finest, beats, bars, phrases }. Linear amplitude, 0..scale. */
export function decodeRecord(rec) {
  if (!rec || typeof rec !== 'object' || !rec.levels) throw new Error('not a waveform record');
  const gamma = rec.gamma > 0 ? rec.gamma : 1, scale = rec.scale > 0 ? rec.scale : 1;
  const lut = new Float32Array(256);
  for (let q = 0; q < 256; q++) lut[q] = Math.pow(q / 255, 1 / gamma) * scale;
  const levels = {};
  for (const [name, l] of Object.entries(rec.levels)) {
    const q = l.data instanceof Uint8Array ? l.data : unbase64(l.data);
    const n = Math.floor(q.length / CHANNELS), cols = new Float32Array(n * CHANNELS);
    for (let i = 0; i < cols.length; i++) cols[i] = lut[q[i]];
    levels[name] = { name, n, cols, colsPerS: l.cols_per_s > 0 ? l.cols_per_s : n / rec.duration_s };
  }
  const list = Object.values(levels);
  if (!list.length) throw new Error('waveform record has no levels');
  const finest = list.reduce((a, b) => (b.colsPerS > a.colsPerS ? b : a));
  const lead = Number(rec.playback_lead_ms);          // analysis.timeline: how much later a decoder that does not trim plays every event
  return { durationS: Number(rec.duration_s) || 0, leadS: Number.isFinite(lead) && lead > 0 ? lead / 1000 : 0, levels, finest, scale, gamma, beats: rec.beats || [], bars: rec.bars || [], phrases: rec.phrases || [] };
}
