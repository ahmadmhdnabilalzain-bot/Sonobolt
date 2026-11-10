// Shared interface part: the range / progress line. Canvas 2D, no WebGL: these pages stay open for a long time.
// One shared rAF, which runs only while something changes.
export const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const outCubic = (t) => 1 - (1 - t) ** 3;

const active = new Set();
let raf = 0;
const loop = (now) => {
  raf = 0;
  for (const a of active) if (!a.frame(now)) active.delete(a);
  if (active.size && !document.hidden) raf = requestAnimationFrame(loop);
};
export function run(a) { active.add(a); if (!raf) raf = requestAnimationFrame(loop); }
document.addEventListener('visibilitychange', () => { if (!document.hidden && active.size && !raf) raf = requestAnimationFrame(loop); });

const sizes = new WeakMap(), meters = new WeakMap();          // canvas -> its CSS size, kept by the observer below; -> its Meter
const watch = new ResizeObserver((entries) => {
  for (const { target, contentRect } of entries) {
    if (!target.isConnected) { watch.unobserve(target); continue; }          // the screen it was on has been replaced
    sizes.set(target, contentRect);
    const m = meters.get(target); if (m) run(m);
  }
});
function fit(canvas) {
  const r = sizes.get(canvas) || { width: 0, height: 0 }, d = Math.min(devicePixelRatio || 1, 2);
  const w = Math.max(1, Math.round(r.width * d)), h = Math.max(1, Math.round(r.height * d));
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  return { w: r.width, h: r.height, d };
}

// A plain range/progress line. p: 0..1. knob: draw a handle (the length slider). part: 0..1 dims the
// whole line (withdrawn, failed). Call shape: to(p, ms), set(p), partTo_(v, ms).
export class Meter {
  constructor(canvas, opts = {}) {
    this.c = canvas; this.g = canvas.getContext('2d');
    this.p = opts.p ?? 0; this.part = 0; this.target = this.p; this.from = this.p; this.at = -1e9; this.dur = 0; this.partAt = -1e9; this.partTo = 0; this.partFrom = 0;
    this.pad = opts.pad ?? 0; this.knob = !!opts.knob;
    meters.set(canvas, this); watch.observe(canvas);          // its first size, and every change of size, redraws it
    run(this);
  }
  to(p, dur = 240) {
    this.from = this.p; this.target = p; this.at = performance.now(); this.dur = reduced() ? 0 : dur; run(this);
  }
  set(p) { this.p = this.target = p; this.dur = 0; run(this); }
  partTo_(v, dur = 400) { this.partFrom = this.part; this.partTo = v; this.partAt = performance.now(); this.partDur = reduced() ? 1 : dur; run(this); }
  frame(now) {
    let busy = false;
    if (this.dur > 0) {
      const k = clamp((now - this.at) / this.dur);
      this.p = this.from + (this.target - this.from) * outCubic(k);
      if (k < 1) busy = true;
    } else this.p = this.target;
    if (this.partDur) {
      const k = clamp((now - this.partAt) / this.partDur);
      this.part = this.partFrom + (this.partTo - this.partFrom) * outCubic(k);
      if (k < 1) busy = true;
    }
    const { w, h, d } = fit(this.c);
    const g = this.g;
    g.setTransform(d, 0, 0, d, 0, 0);
    g.clearRect(0, 0, w, h);
    const cy = h / 2, x0 = this.pad, x1 = w - this.pad, x = x0 + clamp(this.p, 0, 1) * (x1 - x0);
    g.lineCap = 'round'; g.lineWidth = 3;
    g.strokeStyle = '#232325';
    g.beginPath(); g.moveTo(x0, cy); g.lineTo(x1, cy); g.stroke();
    g.strokeStyle = '#F4F4F2'; g.globalAlpha = 1 - 0.7 * this.part;
    g.beginPath(); g.moveTo(x0, cy); g.lineTo(x, cy); g.stroke();
    if (this.knob) { g.fillStyle = '#F4F4F2'; g.beginPath(); g.arc(x, cy, 9, 0, Math.PI * 2); g.fill(); }
    g.globalAlpha = 1;
    return busy;
  }
}

// The living canvas behind the page (src/app/world/, a separate module). Page scripts tell it what the customer is doing;
// it may not be there at all (no WebGL, Save-Data, a blocked module), so this never waits and never throws.
export function world(patch) {
  window.__sbw = Object.assign(window.__sbw || {}, patch);
  dispatchEvent(new Event('sbworld'));
}
