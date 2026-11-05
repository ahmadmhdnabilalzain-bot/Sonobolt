// Shared interface parts: the small zip and the track row's teeth. Canvas 2D, no WebGL: these pages stay
// open for a long time. One shared rAF, which runs only while something changes.
export const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const outCubic = (t) => 1 - (1 - t) ** 3;
// Slightly underdamped, for the teeth that spring to shape. No bounce past a few percent.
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
// One song's row of teeth. States: rise, bytes (26% to 100% opacity, left to right), shape (flat to real), light.
export class Teeth {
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

// Metal sprites for the small zip, drawn once per colour.
const sprites = new Map();
function tooth(col, d) {
  const k = col.mid + d;
  if (sprites.has(k)) return sprites.get(k);
  const s = document.createElement('canvas'), W = 7, H = 12;
  s.width = W * d; s.height = H * d;
  const g = s.getContext('2d');
  g.scale(d, d);
  const l = g.createLinearGradient(0, 0, 0, H);
  l.addColorStop(0, col.hi); l.addColorStop(0.3, col.mid); l.addColorStop(0.62, col.lo); l.addColorStop(1, col.mid);
  g.fillStyle = l;
  g.beginPath(); g.roundRect(0.5, 0.5, W - 1, H - 1, 1.6); g.fill();
  // Crown and one hard highlight, as on the real tooth.
  const c = g.createLinearGradient(0, 2, 0, H - 2);
  c.addColorStop(0, 'rgba(255,255,255,.75)'); c.addColorStop(0.45, 'rgba(255,255,255,.05)'); c.addColorStop(1, 'rgba(0,0,0,.25)');
  g.fillStyle = c;
  g.beginPath(); g.roundRect(1.6, 1.8, W - 3.2, H - 3.6, 1); g.fill();
  sprites.set(k, s);
  return s;
}
const NICKEL = { hi: '#FFFFFF', mid: '#D4D4D0', lo: '#6E6E6B' };
const COPPER = { hi: '#F6C49A', mid: '#E0915A', lo: '#7A4522' };
const COBALT = { hi: '#BBD0FA', mid: '#6E9BF0', lo: '#2F4A86' };
export const WHITE_ONLY = new URLSearchParams(location.search).has('mono');

// The small zip lies across the screen. p: slider position 0..1. Closed and white to its left,
// copper and cobalt apart to its right. part: 0..1 opens the whole thing (failed, cancelled).
export class SmallZip {
  constructor(canvas, opts = {}) {
    this.c = canvas; this.g = canvas.getContext('2d');
    this.p = opts.p ?? 0; this.part = 0; this.target = this.p; this.from = this.p; this.at = -1e9; this.dur = 0; this.partAt = -1e9; this.partTo = 0; this.partFrom = 0;
    this.pad = opts.pad ?? 0;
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
    const pitch = 7.5, cy = h / 2, sx = this.pad + this.p * (w - this.pad * 2), tapeH = Math.min(17, h * 0.3);
    const open = (x) => {
      const u = Math.max(0, x - sx) + this.part * x;
      return (h * 0.5 - tapeH * 0.5 - 4) * (1 - Math.exp(-u / 64));
    };
    const hasColour = !WHITE_ONLY;
    // Tape, one strip each side.
    const strip = (sign) => {
      g.beginPath();
      g.moveTo(0, cy + sign * open(0));
      for (let x = 0; x <= w; x += 8) g.lineTo(x, cy + sign * open(x));
      g.lineTo(w, cy + sign * (open(w) + tapeH));
      for (let x = w; x >= 0; x -= 8) g.lineTo(x, cy + sign * (open(x) + tapeH));
      g.closePath();
    };
    g.fillStyle = '#17171A';
    strip(-1); g.fill(); strip(1); g.fill();
    // Lit bars inside the tape, as on the real one.
    for (let side = -1; side <= 1; side += 2) {
      for (let i = 0, x = side > 0 ? pitch / 2 : 0; x < w; i++, x += pitch) {
        const apart = x > sx || this.part > 0.02;
        const y = cy + side * open(x);
        const len = (tapeH - 8) * (0.4 + 0.6 * Math.abs(Math.sin(i * 0.63 + side) * Math.sin(i * 0.17)));
        g.fillStyle = apart && hasColour ? (side < 0 ? '#E0915A' : '#6E9BF0') : 'rgba(244,244,242,.85)';
        g.globalAlpha = 0.72;
        g.fillRect(x - 0.4, side < 0 ? y - 6 - len : y + 6, 0.8, len);
      }
    }
    g.globalAlpha = 1;
    // Teeth.
    for (let side = -1; side <= 1; side += 2) {
      for (let x = (side > 0 ? pitch / 2 : 0); x < w + pitch; x += pitch) {
        const apart = x > sx || this.part > 0.02;
        const y = cy + side * open(x);
        const col = apart && hasColour ? (side < 0 ? COPPER : COBALT) : NICKEL;
        const s = tooth(col, d);
        const dy = apart ? side * 2.5 : side * 1.5;
        g.drawImage(s, x - 3.5, y + dy - 6, 7, 12);
      }
    }
    // Slider: satin black, one fine highlight.
    if (this.part < 0.5) {
      const sw = 30, sh = Math.min(38, h * 0.7);
      const l = g.createLinearGradient(0, cy - sh / 2, 0, cy + sh / 2);
      l.addColorStop(0, '#7A7A80'); l.addColorStop(0.28, '#2C2C31'); l.addColorStop(0.7, '#101012'); l.addColorStop(1, '#232327');
      g.fillStyle = l;
      g.beginPath();
      g.moveTo(sx - sw / 2, cy - sh * 0.26);
      g.quadraticCurveTo(sx - sw * 0.1, cy - sh * 0.3, sx + sw / 2 - 2, cy - sh / 2);
      g.quadraticCurveTo(sx + sw / 2 + 3, cy, sx + sw / 2 - 2, cy + sh / 2);
      g.quadraticCurveTo(sx - sw * 0.1, cy + sh * 0.3, sx - sw / 2, cy + sh * 0.26);
      g.closePath();
      g.fill();
      g.strokeStyle = 'rgba(255,255,255,.3)'; g.lineWidth = 0.75; g.stroke();
      // Bridge.
      const b = g.createLinearGradient(0, cy - 5, 0, cy + 5);
      b.addColorStop(0, '#B4B4BA'); b.addColorStop(0.5, '#3A3A40'); b.addColorStop(1, '#141417');
      g.fillStyle = b;
      g.beginPath(); g.roundRect(sx - 8, cy - 4, 14, 8, 3); g.fill();
    }
    return busy;
  }
}

export const STYLE = `
.mz{position:relative;height:84px;max-width:560px;touch-action:pan-y}
.mz canvas{position:absolute;inset:0;width:100%;height:100%;-webkit-mask-image:linear-gradient(90deg,transparent,#000 4%,#000 96%,transparent);mask-image:linear-gradient(90deg,transparent,#000 4%,#000 96%,transparent)}
.mz input{position:absolute;inset:0;width:100%;height:100%;margin:0;appearance:none;-webkit-appearance:none;background:none;cursor:grab;touch-action:pan-y}
.mz input:active{cursor:grabbing}
.mz input::-webkit-slider-runnable-track{background:none;height:84px}
.mz input::-moz-range-track{background:none;height:84px}
.mz input::-webkit-slider-thumb{-webkit-appearance:none;width:44px;height:84px;background:none;border:0}
.mz input::-moz-range-thumb{width:44px;height:84px;background:none;border:0}
.mz input:focus-visible{outline:2px solid var(--paper);outline-offset:3px;border-radius:8px}
.mz-out{font-size:24px;font-weight:500;font-variant-numeric:tabular-nums;letter-spacing:-.01em;margin-top:6px}
`;
