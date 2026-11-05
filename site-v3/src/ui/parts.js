// Shared interface parts: the range line and the track row's loudness bars. Canvas 2D, no WebGL: these pages stay
// open for a long time. One shared rAF, which runs only while something changes.
export const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const outCubic = (t) => 1 - (1 - t) ** 3;
// Slightly underdamped, for the bars that spring to shape. No bounce past a few percent.
const springy = (t) => (t >= 1 ? 1 : 1 - Math.exp(-7 * t) * Math.cos(9 * t));

const active = new Set();
let raf = 0;
const loop = (now) => {
  raf = 0;
  for (const a of active) if (!a.frame(now)) active.delete(a);
  if (active.size && !document.hidden) raf = requestAnimationFrame(loop);
};
export function run(a) { active.add(a); if (!raf) raf = requestAnimationFrame(loop); }
document.addEventListener('visibilitychange', () => { if (!document.hidden && active.size && !raf) raf = requestAnimationFrame(loop); });

function fit(canvas) {
  const r = canvas.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, 2);
  const w = Math.max(1, Math.round(r.width * d)), h = Math.max(1, Math.round(r.height * d));
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  return { w: r.width, h: r.height, d };
}

// A seeded loudness shape for sample songs: mock data, labelled as such on screen.
export function mockShape(seed, n = 64) {
  let x = 0;
  for (const c of String(seed)) x = (x * 31 + c.charCodeAt(0)) >>> 0;
  const rnd = () => ((x = (x * 1664525 + 1013904223) >>> 0) / 4294967296);
  const a = rnd() * 6, b = 0.35 + rnd() * 0.5, out = [];
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1);
    const arc = Math.sin(Math.PI * Math.min(1, t * 1.05)) ** 0.5;
    const swell = 0.6 + 0.4 * Math.sin(t * (6 + b * 8) + a);
    const beat = i % 4 === 0 ? 1 : i % 2 === 0 ? 0.86 : 0.72;
    out.push(clamp(0.22 + 0.95 * arc * swell * beat * (0.85 + rnd() * 0.3), 0.18, 1));
  }
  return out;
}

const LOW = 0.2;
// One song's row of loudness bars. States: rise, bytes (26% to 100% opacity, left to right), shape (flat to real), light.
export class Bars {
  constructor(canvas, shape) {
    this.c = canvas; this.g = canvas.getContext('2d'); this.shape = shape;
    this.n = shape.length;
    this.bornAt = -1e9; this.shapeAt = -1e9; this.progress = 0; this.lightOn = false; this.fixed = false;
    this.alpha = 1; this.dirty = true;
  }
  born(now = performance.now()) { this.bornAt = reduced() ? -1e9 : now; run(this); }
  bytes(p) { this.progress = p; run(this); }
  toShape(now = performance.now()) { this.shapeAt = reduced() ? -1e9 : now; this.hasShape = true; run(this); }
  light(on) { this.lightOn = on && !reduced(); run(this); }
  paint() { run(this); }
  frame(now) {
    const { w, h, d } = fit(this.c);
    const g = this.g;
    g.setTransform(d, 0, 0, d, 0, 0);
    g.clearRect(0, 0, w, h);
    const n = this.n, step = w / n, bw = Math.max(1.5, Math.min(step * 0.62, 3)), mid = h - 1;
    let busy = false;
    g.fillStyle = '#F4F4F2';
    for (let i = 0; i < n; i++) {
      const rise = outCubic(clamp((now - this.bornAt - i * 3) / 180));
      if (rise < 1) busy = true;
      const sk = this.hasShape ? springy(clamp((now - this.shapeAt - i * 3) / 420)) : 0;
      if (this.hasShape && now - this.shapeAt - i * 3 < 420) busy = true;
      const target = LOW + (this.shape[i] - LOW) * sk;
      const tall = Math.max(2, target * (h - 2)) * rise;
      const byte = clamp(this.progress * n - i);
      let a = 0.26 + 0.74 * byte;
      if (this.lightOn) {
        const pos = ((now % 1600) / 1600) * 1.5 - 0.25;
        const dist = Math.abs(i / n - pos);
        a = Math.min(1, a * (0.6 + 0.9 * Math.exp(-dist * dist * 60)));
        busy = true;
      }
      g.globalAlpha = a * this.alpha;
      const x = i * step + (step - bw) / 2;
      g.beginPath();
      g.roundRect(x, mid - tall, bw, tall, 1);
      g.fill();
    }
    g.globalAlpha = 1;
    return busy;
  }
}

// A plain range/progress line. p: 0..1. knob: draw a handle (the length slider). part: 0..1 dims the
// whole line (withdrawn, failed). Call shape: to(p, ms), set(p), partTo_(v, ms).
export class Meter {
  constructor(canvas, opts = {}) {
    this.c = canvas; this.g = canvas.getContext('2d');
    this.p = opts.p ?? 0; this.part = 0; this.target = this.p; this.from = this.p; this.at = -1e9; this.dur = 0; this.partAt = -1e9; this.partTo = 0; this.partFrom = 0;
    this.pad = opts.pad ?? 0; this.knob = !!opts.knob;
    addEventListener('resize', () => run(this), { passive: true });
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

export const STYLE = `
.mz{position:relative;height:44px;max-width:560px;touch-action:pan-y}
.mz canvas{position:absolute;inset:0;width:100%;height:100%}
.mz input{position:absolute;inset:0;width:100%;height:100%;margin:0;appearance:none;-webkit-appearance:none;background:none;cursor:grab;touch-action:pan-y}
.mz input:active{cursor:grabbing}
.mz input::-webkit-slider-runnable-track{background:none;height:44px}
.mz input::-moz-range-track{background:none;height:44px}
.mz input::-webkit-slider-thumb{-webkit-appearance:none;width:44px;height:44px;background:none;border:0}
.mz input::-moz-range-thumb{width:44px;height:44px;background:none;border:0}
.mz input:focus-visible{outline:2px solid var(--paper);outline-offset:3px;border-radius:8px}
.mz-out{font-size:24px;font-weight:500;font-variant-numeric:tabular-nums;letter-spacing:-.01em;margin-top:6px}
`;
