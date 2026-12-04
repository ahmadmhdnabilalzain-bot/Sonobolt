// From aggregated pixels to rectangles. Painter continuity: each pixel's signed range is stretched to touch the previous
// pixel's, so a zoomed-out waveform never turns into dots; every bar is at least 1 device-independent pixel tall.
import { CHANNELS } from './waveform-data.js';

/** Signed ranges [mins[x], maxs[x]] -> the same ranges, each made to overlap or touch its left neighbour. Does not change the input. */
export function joinRanges(mins, maxs) {
  const lo = Float32Array.from(mins), hi = Float32Array.from(maxs);
  for (let x = 1; x < lo.length; x++) {
    if (lo[x] > hi[x - 1]) lo[x] = hi[x - 1];
    if (hi[x] < lo[x - 1]) hi[x] = lo[x - 1];
  }
  return { lo, hi };
}

/** Rectangles (y0 top, y1 bottom, in CSS px from the top of a band `heightPx` tall, centre line in the middle) for one set of ranges. */
export function rangesToRects(lo, hi, heightPx, floorPx = 1) {
  const mid = heightPx / 2, y0 = new Float64Array(lo.length), y1 = new Float64Array(lo.length);
  for (let x = 0; x < lo.length; x++) {
    let a = mid - hi[x] * mid, b = mid - lo[x] * mid;
    if (b - a < floorPx) { const c = (a + b) / 2; a = c - floorPx / 2; b = c + floorPx / 2; }
    y0[x] = a; y1[x] = b;
  }
  return { y0, y1 };
}

/** For one band of an aggregate: 'peak' (ch 1) or 'rms' (ch 0). Our data is an envelope, so the signed range is [-v, +v]. */
export function bandRects(agg, band, kind, heightPx, floorPx = 1) {
  const w = agg.length / CHANNELS, ch = band * 2 + (kind === 'peak' ? 1 : 0), hi = new Float32Array(w), lo = new Float32Array(w);
  for (let x = 0; x < w; x++) { hi[x] = Math.min(1, agg[x * CHANNELS + ch]); lo[x] = -hi[x]; }
  const j = joinRanges(lo, hi);
  return rangesToRects(j.lo, j.hi, heightPx, floorPx);
}

// Back to front: low is the widest body, mid sits on it, high is innermost (waveform.py's own description).
const ORDER = [0, 1, 2];
const FALLBACK = ['#1f6fff', '#ff9a1f', '#ffffff'];

/** Draw one chunk. ctx is already scaled to CSS px (canvas.js). `colours` = {low, mid, high}. Peak tips dim, RMS body solid. */
export function drawChunk(ctx, agg, widthPx, heightPx, colours = {}) {
  ctx.clearRect(0, 0, widthPx, heightPx);
  for (const band of ORDER) {
    const colour = colours[['low', 'mid', 'high'][band]] || FALLBACK[band];
    for (const [kind, alpha] of [['peak', 0.45], ['rms', 1]]) {
      const { y0, y1 } = bandRects(agg, band, kind, heightPx);
      ctx.globalAlpha = alpha; ctx.fillStyle = colour;
      ctx.beginPath();
      for (let x = 0; x < y0.length; x++) ctx.rect(x, y0[x], 1, y1[x] - y0[x]);          // one path, one fill
      ctx.fill();
    }
  }
  ctx.globalAlpha = 1;
}
