// Zoom without asking the server for more: coarser levels are merged client-side from the data we have.
// Peak merges by max. RMS merges as the root of the mean of squares (exact when the merged columns are equally long).
import { CHANNELS } from './waveform-data.js';

/** Merge every `factor` neighbouring columns of an interleaved [rms, peak] x 3 array. */
export function mergeColumns(cols, n, factor) {
  if (!(factor >= 1) || factor !== Math.floor(factor)) throw new RangeError('factor must be a whole number >= 1');
  if (factor === 1) return { cols, n };
  const outN = Math.ceil(n / factor), out = new Float32Array(outN * CHANNELS);
  for (let o = 0; o < outN; o++) {
    const a = o * factor, b = Math.min(n, a + factor), count = b - a;
    for (let c = 0; c < CHANNELS; c++) {
      if (c % 2 === 0) { let s = 0; for (let i = a; i < b; i++) { const v = cols[i * CHANNELS + c]; s += v * v; } out[o * CHANNELS + c] = Math.sqrt(s / count); }
      else { let m = 0; for (let i = a; i < b; i++) { const v = cols[i * CHANNELS + c]; if (v > m) m = v; } out[o * CHANNELS + c] = m; }
    }
  }
  return { cols: out, n: outN };
}

/**
 * The level to draw at `pxPerSecond`: the coarsest stored level that still has a column per pixel, merged by a
 * power of two for the remainder. Never finer than the data (the zoom floor keeps callers there). Cached by (level, factor).
 */
export function createPyramid(decoded) {
  const stored = Object.values(decoded.levels).sort((a, b) => a.colsPerS - b.colsPerS), cache = new Map();
  return {
    decoded,
    levelFor(pxPerSecond) {
      const base = stored.find((l) => l.colsPerS >= pxPerSecond) || stored[stored.length - 1];
      const factor = base.colsPerS > pxPerSecond && pxPerSecond > 0 ? 2 ** Math.max(0, Math.floor(Math.log2(base.colsPerS / pxPerSecond))) : 1;
      const key = base.name + '*' + factor;
      let lvl = cache.get(key);
      if (!lvl) {
        const m = mergeColumns(base.cols, base.n, factor);
        lvl = { name: base.name, factor, cols: m.cols, n: m.n, colsPerS: base.colsPerS / factor };
        cache.set(key, lvl);
      }
      return lvl;
    },
    cached: () => cache.size,
  };
}
