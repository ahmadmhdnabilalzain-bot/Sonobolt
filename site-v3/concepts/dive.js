// The Enter dive (docs/brand/SITE-10.md): a camera flight forward through the brand's world, drawn on one 2D canvas over
// the intro's ink, while the desk is built and starts its own fly-in underneath. Light streaks and the world's layers (the
// measured waveform as a ring, the mark, the meter columns, a driver's ring, the frame of a scale) rush past; each layer
// crosses the camera on a beat of the site's one clock (lib/tempo.js), so the flight feels played rather than random.
// Fast, then a soft landing: the canvas fades as the desk arrives. Any tap or key finishes it at once.
// No three.js here, so the still page can fly too. Nothing in it is random: positions come from a fixed sequence.
import { BEAT, kick } from './lib/tempo.js';

const SLIT = 'M60 0A48 48 0 0 0 12 48L36 44L60 46ZM36 96A48 48 0 0 0 84 48L60 52L36 50Z';
const PAPER = [244, 244, 242], COPPER = [224, 145, 90], COBALT = [110, 155, 240];
const PEAK = 0.82, LAND = 1.62;          // seconds: top speed, then the landing
const HAND = 0.98;                        // the desk starts its fly-in here (just past the peak)
// Speed profile, 0..1: builds to the peak, then settles (ease-out), so the camera brakes into the hub.
const speed = (t) => (t <= PEAK ? Math.pow(t / PEAK, 2.2) : Math.pow(Math.max(0, 1 - (t - PEAK) / (LAND - PEAK)), 1.8));
// A fixed scramble: the same 'random' numbers on every visit and every device.
const hash = (i) => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const rgba = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;

export function dive(host, { wave = [], onPeak = () => {}, ready = () => true, done = () => {} } = {}) {
  const cv = document.createElement('canvas');
  cv.className = 'ix-fly'; cv.setAttribute('aria-hidden', 'true');
  host.appendChild(cv);
  const g = cv.getContext('2d', { alpha: false });
  const W = innerWidth, H = host.clientHeight || innerHeight;
  const dpr = Math.min(devicePixelRatio || 1, W < 700 ? 1.5 : 2, Math.sqrt(2.4e6 / (W * H))); // streaks need no more on a phone
  cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const cx = W / 2, cy = H / 2, f = Math.min(W, H) * 0.9, phone = W < 700;

  // Distance flown by time t (integrated once), so each layer can be placed where the camera is on a beat.
  const VMAX = 46, STEP = 1 / 500, zt = [0];
  for (let t = STEP; t <= 4; t += STEP) zt.push(zt[zt.length - 1] + VMAX * speed(Math.min(t, LAND)) * STEP);
  const zAt = (t) => zt[Math.min(zt.length - 1, Math.max(0, Math.round(t / STEP)))];

  // Streaks: a cylinder of points around the axis of flight, left side warm, right side cool, the middle white.
  const N = phone ? 240 : 420, P = [];
  for (let i = 0; i < N; i++) {
    const a = hash(i) * Math.PI * 2, r = 0.7 + Math.pow(hash(i + 500), 0.6) * 7, x = Math.cos(a) * r, y = Math.sin(a) * r * 0.8;
    const side = x < -2.2 && hash(i + 900) < 0.45 ? COPPER : x > 2.2 && hash(i + 900) < 0.45 ? COBALT : PAPER;
    P.push({ x, y, z: 2 + hash(i + 1300) * 46, c: side, w: 0.5 + hash(i + 1700) * 1.3 });
  }
  // The world's layers, each crossing the camera on a beat or a half beat.
  const KINDS = ['wave', 'frame', 'slit', 'meters', 'ring', 'wave', 'frame', 'ring'];
  const L = [1, 1.5, 2, 2.5, 3, 3.25, 3.5, 4].map((b, i) => ({ kind: KINDS[i], z: zAt(b * BEAT * 0.62) + 3.2, beat: b, rot: i * 0.4 }));

  let t0 = 0, raf = 0, handed = false, finishing = 0, ended = false, cam = 0, last = 0;
  const end = () => { if (ended) return; ended = true; cancelAnimationFrame(raf); removeEventListener('pointerdown', cut, true); removeEventListener('keydown', cut, true); done(); };
  // A tap or a key: land now. A short fade, not a cut, so it still reads as arriving.
  const cut = () => { if (!finishing) { if (!handed) { handed = true; onPeak(); } finishing = performance.now(); } };
  addEventListener('pointerdown', cut, true); addEventListener('keydown', cut, true);

  const proj = (x, y, dz) => [cx + (x * f) / dz, cy + (y * f) / dz];
  function layer(l, dz, pulse) {
    const s = f / dz, fadeIn = Math.min(1, (40 - dz) / 18), fadeOut = Math.min(1, (dz - 0.6) / 2.4);
    const a = Math.max(0, Math.min(fadeIn, fadeOut)) * (0.55 + 0.45 * pulse);
    if (a <= 0.01) return;
    g.lineWidth = Math.min(3, 0.6 + s * 0.012);
    if (l.kind === 'wave' && wave.length) {
      // The measured waveform, wrapped round the axis as a ring of bars.
      const n = wave.length, R = 3.4;
      g.strokeStyle = rgba(PAPER, a * 0.9); g.beginPath();
      for (let i = 0; i < n * 2; i++) {
        const v = wave[i % n], ang = (i / (n * 2)) * Math.PI * 2 + l.rot, c = Math.cos(ang), sn = Math.sin(ang), h = 0.25 + v * 1.5;
        const [x0, y0] = proj(c * R, sn * R, dz), [x1, y1] = proj(c * (R + h), sn * (R + h), dz);
        g.moveTo(x0, y0); g.lineTo(x1, y1);
      }
      g.stroke();
    } else if (l.kind === 'frame') {
      // The frame of a meter's scale: a rectangle with its ticks.
      const w = 6.2, h = 4.2;
      const [x0, y0] = proj(-w, -h, dz), [x1, y1] = proj(w, h, dz);
      g.strokeStyle = rgba(PAPER, a * 0.5); g.strokeRect(x0, y0, x1 - x0, y1 - y0);
      g.beginPath();
      for (let k = 0; k <= 16; k++) { const x = x0 + ((x1 - x0) * k) / 16, len = k % 4 ? 6 : 14; g.moveTo(x, y0); g.lineTo(x, y0 + len); g.moveTo(x, y1); g.lineTo(x, y1 - len); }
      g.stroke();
    } else if (l.kind === 'slit') {
      // The mark, large, as a thin outline the camera flies through.
      const k = (s * 6) / 96;
      g.save(); g.translate(cx, cy); g.rotate(l.rot * 0.2); g.scale(k, k); g.translate(-48, -48);
      g.lineWidth = Math.min(3, 1.2 / k + 0.6 / k); g.strokeStyle = rgba(PAPER, a * 0.75); g.stroke(new Path2D(SLIT)); g.restore();
    } else if (l.kind === 'meters') {
      // Two meter columns, the two sides: copper on the left, cobalt on the right, lit to the beat.
      for (const [side, c] of [[-1, COPPER], [1, COBALT]]) {
        for (let k = 0; k < 14; k++) {
          const lit = k / 14 < 0.35 + pulse * 0.6, y = -3 + k * 0.46;
          const [x0, y0] = proj(side * 5.2 - 0.32, -y, dz), [x1, y1] = proj(side * 5.2 + 0.32, -y - 0.3, dz);
          g.fillStyle = rgba(lit ? c : PAPER, a * (lit ? 0.9 : 0.12)); g.fillRect(x0, y1, x1 - x0, y0 - y1);
        }
      }
    } else if (l.kind === 'ring') {
      // A driver's ring, swelling on the kick.
      const [, ry] = proj(0, 4.4 + pulse * 0.4, dz);
      g.strokeStyle = rgba(PAPER, a * 0.8); g.beginPath(); g.arc(cx, cy, Math.abs(ry - cy), 0, Math.PI * 2); g.stroke();
      g.strokeStyle = rgba(PAPER, a * 0.25); g.beginPath(); g.arc(cx, cy, Math.abs(ry - cy) * 0.82, 0, Math.PI * 2); g.stroke();
    }
  }

  function frame(now) {
    raf = requestAnimationFrame(frame);
    if (!t0) { t0 = now; last = now; }
    let t = (now - t0) / 1000;
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    // Waiting for the desk: cruise slowly on the beat instead of stopping (it is also the loader).
    const waiting = t > HAND && !ready() && !finishing;
    if (waiting && t > 4.5) cut();
    const v = waiting ? 0.18 : speed(Math.min(t, LAND));
    cam += VMAX * v * dt;
    if (!handed && t >= HAND && ready()) { handed = true; onPeak(); }
    const pulse = kick(t), fade = finishing ? Math.max(0, 1 - (now - finishing) / 220) : t > HAND + 0.12 && handed ? Math.max(0, 1 - (t - HAND - 0.12) / 0.5) : 1;
    host.style.opacity = String(fade);
    if (fade <= 0) { end(); return; }

    // Ink, not cleared: what was drawn lingers for a frame or two, longer the faster we fly (the motion blur).
    g.globalCompositeOperation = 'source-over';
    g.fillStyle = rgba([11, 11, 12], 0.34 + 0.5 * (1 - v)); g.fillRect(0, 0, W, H);
    g.globalCompositeOperation = 'lighter';
    // The light ahead: grows with speed and breathes on the kick.
    const glowR = Math.min(W, H) * (0.12 + 0.5 * v + 0.05 * pulse);
    const gr = g.createRadialGradient(cx, cy, 0, cx, cy, glowR);
    gr.addColorStop(0, rgba(PAPER, 0.5 * v + 0.12 * pulse)); gr.addColorStop(0.25, rgba(PAPER, 0.12 * v)); gr.addColorStop(1, rgba(PAPER, 0));
    g.fillStyle = gr; g.fillRect(cx - glowR, cy - glowR, glowR * 2, glowR * 2);
    // Layers, far to near.
    for (let i = L.length - 1; i >= 0; i--) { const dz = L[i].z - cam; if (dz > 0.4 && dz < 40) layer(L[i], dz, kick(t - (L[i].beat - 1) * BEAT * 0.05)); }
    // Streaks: from where a point is to where it was, so the faster, the longer.
    const trail = 0.25 + v * 3.2;
    for (const p of P) {
      let dz = p.z - cam;
      if (dz < 0.5) { p.z += 46; dz += 46; }
      if (dz > 44) continue;
      const [x0, y0] = proj(p.x, p.y, dz), [x1, y1] = proj(p.x, p.y, dz + trail);
      const a = Math.min(1, (44 - dz) / 14) * (0.35 + 0.65 * v) * (0.7 + 0.3 * pulse);
      g.strokeStyle = rgba(p.c, a); g.lineWidth = Math.min(3.2, p.w * (1 + 6 / dz));
      g.beginPath(); g.moveTo(x1, y1); g.lineTo(x0, y0); g.stroke();
    }
    // The landing: a white ring opens from the centre as we arrive.
    if (t > PEAK && t < PEAK + 0.6) {
      const k = (t - PEAK) / 0.6, r = Math.min(W, H) * (0.05 + k * 0.9);
      g.strokeStyle = rgba(PAPER, 0.5 * (1 - k)); g.lineWidth = 1 + 3 * (1 - k); g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.stroke();
    }
  }
  raf = requestAnimationFrame(frame);
  return { stop: end };
}
