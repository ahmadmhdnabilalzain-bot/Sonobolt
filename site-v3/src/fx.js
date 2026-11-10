// The inner pages' motion (docs/brand/SITE-10.md), loaded as a module after the page has painted. Three things:
// 1. Photos fade in from their blurred placeholder when they arrive (never the page's first photo, which is the LCP).
// 2. Sections below the first screen land as they come into view: their hairline draws, then the words settle, on
//    the site's beat (eighths of a beat apart). What is on screen at load is shown at once, never hidden.
// 3. Each page's instrument: a small live drawing over the top photo, tied to a scene of the home page and played on the
//    site's one clock (124 BPM, concepts/lib/tempo.js). About: the driver's rings. Pricing: the set as a landscape with
//    its playhead. Questions: two waves meeting at the now line. Contact: the meters. The documents: one quiet line.
// Reduced motion: every instrument is drawn once, still, and nothing slides. Hidden or off-screen: nothing is drawn.
import { BEAT, BAR, kick, hat } from '../concepts/lib/tempo.js';

const d = document, root = d.documentElement;
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

// ---- 1. Photos ----
for (const img of d.querySelectorAll('img[data-fade]')) {
  const show = () => img.classList.add('in');
  if (img.complete && img.naturalWidth) show(); else img.addEventListener('load', show, { once: true });
}

// ---- 2. Sections ----
const rv = [...d.querySelectorAll('[data-rv]')];
if (rv.length && 'IntersectionObserver' in window && !reduce) {
  const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { rootMargin: '0px 0px -8% 0px' });
  for (const el of rv) {
    const r = el.getBoundingClientRect();
    if (r.top < innerHeight * 0.95) el.classList.add('in', 'now'); else { el.classList.add('wait'); io.observe(el); }
  }
} else rv.forEach((el) => el.classList.add('in', 'now'));

// ---- 3. Instruments ----
const PAPER = '244,244,242', COPPER = '224,145,90', COBALT = '110,155,240';
const hash = (i) => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

const DRAW = {
  // The driver: a ring breathing on the kick, and one wave leaving it on every beat.
  driver(g, w, h, t) {
    const cx = w * (w > 700 ? 0.72 : 0.62), cy = h * 0.42, R = Math.min(w, h) * (w > 700 ? 0.2 : 0.24), k = kick(t);
    g.lineWidth = 1.5; g.strokeStyle = `rgba(${PAPER},${0.5 + 0.4 * k})`;
    g.beginPath(); g.arc(cx, cy, R * (1 + 0.035 * k), 0, Math.PI * 2); g.stroke();
    g.lineWidth = 1; g.strokeStyle = `rgba(${PAPER},0.18)`; g.beginPath(); g.arc(cx, cy, R * 0.42 * (1 + 0.06 * k), 0, Math.PI * 2); g.stroke();
    for (let n = 0; n < 4; n++) {
      const age = (t / BEAT) % 1 + n, r = R * (1 + age * 0.55), a = Math.max(0, 0.42 * (1 - age / 4));
      g.strokeStyle = `rgba(${n % 2 ? COBALT : COPPER},${a * 0.8})`; g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.stroke();
    }
  },
  // The set as a landscape: its energy over the whole length, a playhead crossing it once every eight bars.
  range(g, w, h, t) {
    // Clear of the title: the right of a wide screen, the top half of a phone.
    const wide = w > 700, x0 = wide ? w * 0.44 : 0, x1 = wide ? w - 48 : w, base = h * (wide ? 0.8 : 0.5), top = h * (wide ? 0.26 : 0.16);
    const n = Math.round((x1 - x0) / 9), play = x0 + ((t / (BAR * 8)) % 1) * (x1 - x0), k = kick(t);
    for (let i = 0; i < n; i++) {
      const x = x0 + (i + 0.5) * ((x1 - x0) / n), u = i / n;
      const e = 0.35 + 0.3 * Math.sin(u * 5.2 + 0.6) * Math.sin(u * 1.7 + 1.1) + 0.25 * u + 0.12 * Math.sin(u * 23 + hash(i));
      const hh = (base - top) * Math.max(0.06, Math.min(1, e)) * (x < play ? 1 : 0.92);
      const past = x < play, near = Math.abs(x - play) < 14;
      g.fillStyle = past ? `rgba(${PAPER},${near ? 0.9 : 0.42 + 0.1 * k})` : `rgba(${PAPER},0.12)`;
      g.fillRect(x - 1.5, base - hh, 3, hh);
    }
    g.fillStyle = `rgba(${PAPER},0.9)`; g.fillRect(play - 1, top - 18, 2, base - top + 26);
    g.fillStyle = `rgba(${PAPER},0.25)`; g.fillRect(x0, base + 8, x1 - x0, 1);
    for (let j = 0; j <= 4; j++) g.fillRect(x0 + ((x1 - x0) * j) / 4 - 0.5, base + 8, 1, j % 4 ? 6 : 10);
  },
  // Two songs meeting: copper from the left, cobalt from the right, one white line where they meet.
  lock(g, w, h, t) {
    const cy = h * (w > 700 ? 0.36 : 0.3), mid = w * 0.5, amp = Math.min(h * 0.13, 80), step = 4, k = kick(t), hh = hat(t);
    for (const side of [-1, 1]) {
      g.beginPath();
      for (let x = side < 0 ? 0 : w; side < 0 ? x <= mid : x >= mid; x -= side * step) {
        const u = Math.abs(x - mid) / mid, ph = (x / w) * 30 - side * t * 6;
        const env = (0.35 + 0.65 * Math.abs(Math.sin(ph * 0.21))) * (0.55 + 0.45 * k) * (1 - Math.pow(1 - u, 6) * 0.85);
        const y = Math.sin(ph) * env * amp * (0.8 + 0.2 * hh);
        g.moveTo(x, cy - Math.abs(y)); g.lineTo(x, cy + Math.abs(y));
      }
      g.lineWidth = 1.5; g.strokeStyle = `rgba(${side < 0 ? COPPER : COBALT},0.55)`; g.stroke();
    }
    g.fillStyle = `rgba(${PAPER},${0.75 + 0.25 * k})`; g.fillRect(mid - 1, cy - amp * 1.5, 2, amp * 3);
  },
  // The meters: four columns, each with its own level, lit to the kick, a peak held for a bar.
  meter(g, w, h, t) {
    const cols = w > 700 ? 6 : 4, cw = 10, gap = 14, seg = 22, sh = Math.min(10, (h * 0.55) / seg - 3);
    const x0 = w - (cols * (cw + gap)) - (w > 700 ? 64 : 24), y0 = h * 0.2;
    for (let c = 0; c < cols; c++) {
      const bar = Math.floor(t / BAR), lift = 0.45 + 0.25 * Math.sin(bar * 1.3 + c * 0.9);
      const lv = Math.min(1, lift + 0.32 * kick(t + c * 0.02) + 0.06 * hat(t)), peak = Math.min(1, lift + 0.34);
      for (let s = 0; s < seg; s++) {
        const u = 1 - s / seg, y = y0 + s * (sh + 3), on = u <= lv, isPeak = Math.abs(u - peak) < 0.5 / seg;
        const col = u > 0.86 ? COPPER : PAPER;
        g.fillStyle = `rgba(${col},${on || isPeak ? (u > 0.86 ? 0.85 : 0.7) : 0.08})`; g.fillRect(x0 + c * (cw + gap), y, cw, sh);
      }
    }
  },
  // The documents: one now line, a light travelling along it once a bar.
  line(g, w, h, t) {
    const y = h - 12, x = ((t / BAR) % 1) * w, k = kick(t);
    g.fillStyle = `rgba(${PAPER},0.16)`; g.fillRect(0, y, w, 1);
    const gr = g.createLinearGradient(x - 220, 0, x + 40, 0);
    gr.addColorStop(0, `rgba(${PAPER},0)`); gr.addColorStop(1, `rgba(${PAPER},${0.55 + 0.3 * k})`);
    g.fillStyle = gr; g.fillRect(x - 220, y - 0.5, 260, 2);
    for (let i = 0; i <= 32; i++) { g.fillStyle = `rgba(${PAPER},${i % 8 ? 0.12 : 0.3})`; g.fillRect((w * i) / 32, y - (i % 8 ? 4 : 9), 1, i % 8 ? 4 : 9); }
  },
};

function instrument(cv) {
  const draw = DRAW[cv.dataset.motif];
  if (!draw) return;
  const g = cv.getContext('2d');
  let w = 0, h = 0, on = false, raf = 0, t0 = performance.now();
  const size = () => {
    const r = cv.getBoundingClientRect(), dpr = Math.min(devicePixelRatio || 1, 2);
    w = r.width; h = r.height; cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  const paint = (now) => { g.clearRect(0, 0, w, h); g.globalCompositeOperation = 'lighter'; draw(g, w, h, (now - t0) / 1000); };
  const loop = (now) => { if (!on) return; paint(now); raf = requestAnimationFrame(loop); };
  const start = () => { if (on || reduce || d.hidden) return; on = true; raf = requestAnimationFrame(loop); };
  const stop = () => { on = false; cancelAnimationFrame(raf); };
  size();
  // Reduced motion: one still frame, on a beat (the rings at rest, the playhead a third of the way along).
  if (reduce) { t0 = performance.now() - BAR * 8 * 1000 / 3; paint(performance.now()); new ResizeObserver(() => { size(); paint(performance.now()); }).observe(cv); cv.classList.add('on'); return; }
  new ResizeObserver(() => { size(); if (!on) paint(performance.now()); }).observe(cv);
  new IntersectionObserver(([e]) => (e.isIntersecting ? start() : stop())).observe(cv);
  d.addEventListener('visibilitychange', () => (d.hidden ? stop() : start()));
  cv.classList.add('on');
}
// After the page's first paint and its photo: the instruments are never in the way of the words.
const go = () => d.querySelectorAll('canvas[data-motif]').forEach(instrument);
if (d.readyState === 'complete') (window.requestIdleCallback || setTimeout)(go); else addEventListener('load', () => (window.requestIdleCallback || setTimeout)(go), { once: true });
root.classList.add('fx-on');
