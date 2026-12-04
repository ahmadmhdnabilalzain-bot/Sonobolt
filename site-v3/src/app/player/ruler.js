// The time ruler. Ticks are counted in whole milliseconds and placed with one division, so no tick lands a pixel early
// from rounding twice.

// Step in seconds -> labelled steps (major) and unlabelled (minor). First row whose major step is >= MIN_MAJOR_PX wide wins.
const STEPS = [[0.1, 0.02], [0.2, 0.05], [0.5, 0.1], [1, 0.2], [2, 0.5], [5, 1], [10, 2], [15, 5], [30, 5], [60, 10], [120, 30], [300, 60], [600, 120], [900, 300], [1800, 300], [3600, 600]];
export const MIN_MAJOR_PX = 70;

export function formatTime(sec, stepSec) {
  const t = Math.max(0, sec), h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), s = t % 60;
  const body = stepSec < 1 ? s.toFixed(1).padStart(4, '0') : String(Math.floor(s)).padStart(2, '0');
  return h ? `${h}:${String(m).padStart(2, '0')}:${body}` : `${m}:${body}`;
}

/** -> [{ ms, x, major, label? }] for the span [t0, t1] seconds. Empty for a non-finite duration or zoom (never loops). */
export function rulerTicks({ durationS, pps, t0 = 0, t1 = durationS }) {
  if (!Number.isFinite(durationS) || durationS <= 0 || !Number.isFinite(pps) || pps <= 0) return [];
  const row = STEPS.find(([major]) => major * pps >= MIN_MAJOR_PX) || STEPS[STEPS.length - 1];
  const [major, minor] = row, minorMs = Math.round(minor * 1000), majorMs = Math.round(major * 1000);
  const endMs = Math.min(Math.ceil(Math.min(t1, durationS) * 1000), Math.ceil(durationS * 1000)) + minorMs;
  const out = [], seen = new Set();
  for (let ms = Math.max(0, Math.floor((t0 * 1000) / minorMs) * minorMs); ms <= endMs; ms += minorMs) {
    const x = Math.floor((ms * pps) / 1000), isMajor = ms % majorMs === 0;
    if (seen.has(x)) continue;
    seen.add(x);
    out.push({ ms, x, major: isMajor, label: isMajor ? formatTime(ms / 1000, major) : undefined });
  }
  return out;
}
