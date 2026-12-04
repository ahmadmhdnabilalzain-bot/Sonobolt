// Per-pixel aggregation: every output pixel takes the columns that fall inside it (peak = max, rms = root mean square),
// per band. Pixels are indexed on the whole track (x = global pixel), so any way of cutting the view into chunks
// gives the same picture. The painter then draws a signed range per pixel and keeps neighbours joined (paint.js).
import { CHANNELS } from './waveform-data.js';

/** -> Float32Array(width * 6) [low_rms, low_peak, mid_rms, mid_peak, high_rms, high_peak] for pixels x0 .. x0+width-1. */
export function aggregate(level, pxPerSecond, x0, width) {
  const out = new Float32Array(Math.max(0, width) * CHANNELS);
  if (!(pxPerSecond > 0) || !level || !level.n) return out;
  const { cols, n, colsPerS } = level, ratio = colsPerS / pxPerSecond;          // columns per pixel
  for (let x = 0; x < width; x++) {
    const a = Math.floor((x0 + x) * ratio), b = Math.max(a + 1, Math.ceil((x0 + x + 1) * ratio));
    if (a >= n) break;                                                          // past the end: silence
    const end = Math.min(n, b), count = end - a;
    for (let c = 0; c < CHANNELS; c++) {
      if (c % 2 === 0) { let s = 0; for (let i = a; i < end; i++) { const v = cols[i * CHANNELS + c]; s += v * v; } out[x * CHANNELS + c] = Math.sqrt(s / count); }
      else { let m = 0; for (let i = a; i < end; i++) { const v = cols[i * CHANNELS + c]; if (v > m) m = v; } out[x * CHANNELS + c] = m; }
    }
  }
  return out;
}

/** View-only gain with the clamp on both sides; NaN or 0 gain leaves the data alone. Returns the input at unity. */
export function withGain(agg, gain) {
  const g = Math.abs(gain);
  if (!Number.isFinite(g) || g === 0 || g === 1) return agg;
  const out = new Float32Array(agg.length);
  for (let i = 0; i < agg.length; i++) out[i] = Math.min(1, agg[i] * g);
  return out;
}
