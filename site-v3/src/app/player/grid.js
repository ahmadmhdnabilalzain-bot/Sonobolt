// The beat and bar grid, thinned so it never turns to grey noise. It works from recorded beat and bar TIMES, never from
// a BPM, so a dynamic grid (a drummer who speeds up) keeps its lines on the real beats.

export const MIN_UNIT_PX = 16;          // finest unit drawn: its lines at least this far apart
export const MIN_LINE_PX = 8;           // hard floor: nothing closer than this is drawn
export const MIN_LABEL_PX = 60;         // a label needs this much room
const BAR_STEPS = [1, 2, 4, 8, 16, 32, 64];

const lowerBound = (arr, t) => { let lo = 0, hi = arr.length; while (lo < hi) { const m = (lo + hi) >> 1; if (arr[m] < t) lo = m + 1; else hi = m; } return lo; };

/** Candidate units, finest first: every beat, then every 1, 2, 4 ... bars (counted from the first bar). Each is a list of times. */
function units(beats, bars) {
  const out = [];
  if (beats.length) out.push({ name: 'beat', times: beats });
  for (const n of BAR_STEPS) { const times = bars.filter((_, i) => i % n === 0); if (times.length) out.push({ name: n === 1 ? 'bar' : `bar${n}`, times }); }
  return out;
}

function minGapPx(times, t0, t1, pps) {
  const a = Math.max(0, lowerBound(times, t0) - 1), b = Math.min(times.length, lowerBound(times, t1) + 1);
  let min = Infinity;
  for (let i = a + 1; i < b; i++) min = Math.min(min, (times[i] - times[i - 1]) * pps);
  return min;
}

/**
 * Lines for the visible span [t0, t1] seconds at `pps` px/second.
 * -> [{ t, x (px from track start), tier: 'phrase'|'bar'|'beat', label? }]. `bars` are downbeat times, `phrases` [{start}|number].
 */
export function gridLines({ beats = [], bars = [], phrases = [], pps, t0 = 0, t1 = Infinity }) {
  if (!(pps > 0)) return [];
  const span = Number.isFinite(t1) ? t1 : Math.max(beats[beats.length - 1] || 0, bars[bars.length - 1] || 0);
  // The finest unit whose closest visible lines are still at least MIN_UNIT_PX apart (the coarsest if none is).
  const cand = units(beats, bars);
  if (!cand.length) return [];
  const unit = cand.find((u) => minGapPx(u.times, t0, span, pps) >= MIN_UNIT_PX) || cand[cand.length - 1];
  const barSet = new Set(bars), barIndex = (t) => lowerBound(bars, t);
  const phraseTimes = phrases.map((p) => (typeof p === 'number' ? p : p.start)).filter(Number.isFinite);
  const picked = new Map();
  const add = (t, tier) => { const prev = picked.get(t); if (!prev || rank(tier) > rank(prev)) picked.set(t, tier); };
  for (const t of unit.times) if (t >= t0 && t <= span) add(t, barSet.has(t) ? 'bar' : 'beat');
  for (const t of phraseTimes) if (t >= t0 && t <= span) add(t, 'phrase');
  const times = [...picked.keys()].sort((a, b) => a - b), out = [];
  let lastX = -Infinity;
  for (const t of times) {
    const x = t * pps, tier = picked.get(t);
    if (x - lastX < MIN_LINE_PX && tier === 'beat') continue;          // thin only the lightest tier
    lastX = x;
    out.push({ t, x, tier, label: undefined });
  }
  // Labels: bar numbers when a bar is wide enough; beat numbers (bar.beat) when a beat is.
  const barGap = bars.length > 1 ? minGapPx(bars, t0, span, pps) : Infinity, beatGap = beats.length > 1 ? minGapPx(beats, t0, span, pps) : Infinity;
  for (const l of out) {
    if (barSet.has(l.t) && barGap >= MIN_LABEL_PX) l.label = String(barIndex(l.t) + 1);
    else if (l.tier === 'beat' && beatGap >= MIN_LABEL_PX) {
      const bi = lowerBound(bars, l.t + 1e-9) - 1;
      if (bi >= 0) l.label = `${bi + 1}.${lowerBound(beats, l.t - 1e-9) - lowerBound(beats, bars[bi] - 1e-9) + 1}`;
    }
  }
  return out;
}
const rank = (tier) => (tier === 'phrase' ? 3 : tier === 'bar' ? 2 : 1);

/** Nearest downbeat to t (for snapping a marker to a bar). */
export function snapToBar(t, bars) {
  if (!bars.length) return t;
  const i = lowerBound(bars, t);
  if (i === 0) return bars[0];
  if (i === bars.length) return bars[bars.length - 1];
  return t - bars[i - 1] <= bars[i] - t ? bars[i - 1] : bars[i];
}
