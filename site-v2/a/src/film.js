// The film: one table of keyframes per format. p is scene index + local progress in that scene.
// Channels missing from a key inherit the previous key. Interpolation is monotone cubic per channel,
// so nothing overshoots and nothing stops dead unless the table holds it.
//
// Scenes: 0 hero, 1 statement, 2 phone and party, 3 listening and the opening, 4 the hard part,
// 5 never going to meet, 6 heard all of it, 7 put the phone down, 8 downbeat, stage and founder, 9 how and price, 10 close.
//
// The object appears in the hero, the macro and the exploded stack only. Everywhere else the picture is the data:
// a tube of lit points along one straight line (thread.js). Its channels: tA light, un off the surface, lx ly position,
// span spanA half length (spanA is in half widths), amp radius, chop gap order pick closed, head headA scanK dim the scan,
// mark mX mY mS mL the end frame, a3 a6 a7 take its box from the layout. h* are the two hairline ribbons.

const DEFAULT = {
  az: 0, el: 10, d: 12, tx: 0, ty: 0.3, tz: 0, fov: 20, fo: 1, ap: 0, sx: 0, sy: 0,
  env: 1, envR: 0, key: 1, rim: 1, kick: 1,
  sig: 0, lock: 0, exp: 0, lay: 0, spin: 0.09, floor: 1, pulse: 1, bloom: 0.016, ex: 1, field: 0, body: 1,
  tA: 0, un: 1, lx: 0, ly: 0, span: 0, spanA: 0.95, amp: 0.2, yaw: 0, pitch: 0, roll: 0, zoom: 1, persp: 0.45, tSpin: 0.12, twist: 0,
  gap: 0.012, closed: 0, order: 0, pick: 0, chop: 0, scanK: 0, head: 0, headA: 0, dim: 1, gain: 1, px: 1.35,
  mark: 0, mX: 0, mY: 0, mS: 0.4, mL: 0.07, a3: 0, a6: 0, a7: 0,
  hA: 0, hLock: 0, hFuse: 0, hTip: 0.7, hLam: 0.2, hSlip: 0, hShock: 0, hShockA: 0, hTwist: 1.4, hAmp: 0.3, hX: 0, hY: 0, hYaw: 0, hPitch: 0, hRoll: 0, hZoom: 1, hGain: 0.035,
};

const WIDE = [
  // Hero: the surface itself, lit by real music. A horizon of sound, no object yet.
  { p: 0.0, az: 186, el: 24, d: 3.05, tx: 0.1, ty: 0.45, tz: 0.95, fov: 36, sy: -0.2, ap: 0.25, env: 0.14, envR: 10, key: 0.15, rim: 0.3, kick: 0.04, sig: 1, field: 1, spin: 0.03, pulse: 0.7, floor: 0, bloom: 0.04, un: 0, ly: -0.56, amp: 0.2, pitch: 16 },
  { p: 0.8, az: 174, el: 26, d: 3.5, tz: 0.85, envR: 34, tA: 0, un: 0, ap: 0.25 },
  // Statement: the light leaves the surface, ring by ring, and pulls out into one straight line. From the first bar to the last.
  { p: 1.0, tA: 1, un: 0.02, sig: 0.6, field: 0.6, body: 0.8, ap: 0 },
  { p: 1.2, az: 170, el: 27, d: 3.7, sig: 0, field: 0, body: 0.2, un: 0.34 },
  { p: 1.42, body: 0, un: 1, gain: 1.1 },
  { p: 1.9, pitch: 10, yaw: -3 },
  // The phone, the party: the same line from the side, a long way off, cut wherever somebody reached for the phone.
  { p: 2.14, yaw: -62, pitch: 10, roll: 5, lx: 0.5, ly: -0.06, span: 1.3, spanA: 0, amp: 0.27, persp: 0.42, chop: 1, gain: 1.15, tSpin: 0.06 },
  { p: 2.9, yaw: -56, pitch: 13, roll: 7, lx: 0.52, ly: -0.08 },
  // Nothing happens: the line lies flat and dark. A hoop crosses it and leaves the music lit behind.
  { p: 3.08, yaw: -3, pitch: 12, roll: 0, a3: 1, chop: 0, scanK: 1, dim: 0.07, head: 0, headA: 0, gain: 1.2 },
  { p: 3.14, headA: 1, head: 0.01 },
  { p: 3.47, head: 1, headA: 1, yaw: 3 },
  // Then it chooses: the opening lights, the segments cross into their running order, each on its own arc.
  { p: 3.53, head: 1, headA: 0, order: 0, pick: 0 },
  { p: 3.62, pick: 1, order: 0.02 },
  { p: 3.9, order: 1, pick: 1, yaw: 0 },
  { p: 3.98, tA: 0, a3: 1, az: 96, el: 8, d: 2.2, tx: 0.95, ty: 0.45, tz: 0.72, fov: 26, sy: -0.2, ap: 0, env: 0, key: 0, kick: 0, rim: 0, sig: 0, lock: 0, spin: 0.018, floor: 0, pulse: 0.4, body: 0 },
  // The hard part: down into the surface. Two rings of real music slip, then lock.
  { p: 4.12, az: 96, el: 8, d: 1.9, ap: 1.15, env: 0.32, envR: 236, key: 0.3, kick: 0.5, rim: 0.3, sig: 1, lock: 0, body: 1 },
  { p: 4.42, az: 108, el: 8.5, d: 1.6, envR: 252, lock: 0 },
  { p: 4.74, az: 120, el: 9, d: 1.45, envR: 266, lock: 1 },
  { p: 4.96, az: 128, el: 9.5, d: 1.4, envR: 276, lock: 1, bloom: 0.03 },
  // Never going to meet: out, and apart.
  { p: 5.24, az: 36, el: 13, d: 21, tx: 0, ty: 1.55, tz: 0, fov: 19, ap: 0, sx: 0.2, sy: 0, env: 0.42, envR: 300, key: 0.9, kick: 0.7, rim: 0.42, sig: 0, lock: 1, exp: 0.3, lay: 0.2, spin: 0.03, floor: 0.9, pulse: 0.6, bloom: 0.018 },
  { p: 5.58, az: 30, el: 15, d: 20, exp: 1, lay: 1, envR: 322 },
  { p: 5.9, az: 22, el: 18, d: 19.4, exp: 1, lay: 1, envR: 346, body: 1, tA: 0, a3: 0, closed: 1, gap: 0, order: 1, pick: 0, scanK: 1, head: 0, dim: 0.07, a6: 1, yaw: 4, pitch: 9 },
  // Heard all of it: gone from the object. The finished mix as one unbroken line, and the hoop crossing all of it.
  { p: 6.08, body: 0, tA: 1, exp: 0.6 },
  { p: 6.14, headA: 1, head: 0.004, exp: 0, lay: 0 },
  { p: 6.86, head: 1, headA: 1, yaw: -3 },
  { p: 6.94, headA: 0, head: 1 },
  // Put the phone down: the whole mix, flat, the brightest it gets, on top of its real numbers.
  { p: 7.08, a6: 0, a7: 1, yaw: 0, pitch: 0, gain: 1.5, scanK: 0, tSpin: 0.05, bloom: 0.02, persp: 0.16 },
  { p: 7.9, gain: 1.5, tA: 1 },
  // A downbeat, shown: two ribbons of real bars, their tempos apart, come together and fuse on one.
  { p: 8.04, tA: 0, a7: 1, hA: 0, hRoll: -90, hX: -0.5, hAmp: 0.34, hLam: 0.24, hTip: 0.78, hSlip: 0, bloom: 0.03 },
  { p: 8.08, hA: 1, hSlip: 2 },
  { p: 8.26, hLock: 0.85, hTip: 0.2, hSlip: 7 },
  { p: 8.31, hLock: 1, hTip: -0.1, hFuse: 0.2, hShock: 0, hShockA: 0, hSlip: 7 },
  { p: 8.33, hFuse: 1, hShockA: 1.4, hShock: 0.02 },
  { p: 8.46, hShock: 1, hShockA: 0, hX: -0.5, hAmp: 0.34, hPitch: 0, hTwist: 1.4 },
  // The stage: the one ribbon, quieter, the music now one thing.
  { p: 8.56, hAmp: 0.4, hTwist: 2.2, hGain: 0.03 },
  { p: 8.68, hGain: 0.03, hAmp: 0.42 },
  // The founder: almost nothing but his name.
  { p: 8.74, hGain: 0.012, hAmp: 0.3 },
  { p: 8.96, hA: 1, hGain: 0.008 },
  // How it works and the price: the mix stands on its end, a long way back, quiet.
  { p: 9.08, hA: 0, tA: 0, persp: 0.45, roll: 90, yaw: 0, pitch: 18, lx: 0.54, ly: 0, span: 0.86, spanA: 0, amp: 0.3, a7: 0, gain: 0.8, tSpin: 0.04, bloom: 0.016 },
  { p: 9.16, tA: 1 },
  { p: 9.86, pitch: 26, lx: 0.5 },
  // The close: every point goes home. The mark, made of the mix.
  { p: 10.02, mark: 0, mX: 0, mY: 0.06, mS: 0.46, gain: 0.9, bloom: 0.004 },
  { p: 10.34, mark: 1, tSpin: 0.02 },
  { p: 11.0, mark: 1 },
];

const TALL = [
  // Hero: a horizon of real music rising from the bottom of the phone.
  { p: 0.0, az: 188, el: 40, d: 1.62, tx: 0.08, ty: 0.45, tz: 0.82, fov: 66, sy: -0.19, ap: 0.2, env: 0.14, envR: 10, key: 0.15, rim: 0.3, kick: 0.04, sig: 1.15, field: 1.2, spin: 0.03, pulse: 0.7, floor: 0, bloom: 0.045, un: 0, roll: -90, ly: -0.5, lx: 0, span: 0.42, spanA: 0, amp: 0.3, persp: 0.5 },
  { p: 0.8, az: 176, el: 42, d: 2.1, tz: 0.72, envR: 34, tA: 0, un: 0, ap: 0.2 },
  // Statement: pulls out into one straight line, top to bottom.
  { p: 1.0, tA: 1, un: 0.02, sig: 0.6, field: 0.6, body: 0.8, ap: 0 },
  { p: 1.2, az: 172, el: 43, d: 2.3, sig: 0, field: 0, body: 0.2, un: 0.34 },
  { p: 1.42, body: 0, un: 1, gain: 0.7 },
  { p: 1.9, pitch: 8, yaw: 0 },
  // Phone and party: the line runs away from you up the screen, cut wherever somebody reached for the phone.
  { p: 2.14, pitch: -58, yaw: 0, roll: -90, ly: -0.82, lx: 0, span: 0.95, amp: 0.17, chop: 1, persp: 0.5, gain: 0.8, tSpin: 0.06 },
  { p: 2.9, pitch: -54, ly: -0.82 },
  // Listening: flat and dark, the hoop comes down it.
  { p: 3.08, pitch: 0, yaw: 8, a3: 1, chop: 0, scanK: 1, dim: 0.07, head: 0, headA: 0, gain: 0.7 },
  { p: 3.14, headA: 1, head: 0.01 },
  { p: 3.47, head: 1, headA: 1 },
  { p: 3.53, head: 1, headA: 0, order: 0, pick: 0 },
  { p: 3.62, pick: 1, order: 0.02 },
  { p: 3.9, order: 1, pick: 1 },
  { p: 3.98, tA: 0, a3: 1, az: 96, el: 12, d: 2.2, tx: 0.95, ty: 0.45, tz: 0.72, fov: 40, sy: -0.2, ap: 0, env: 0, key: 0, kick: 0, rim: 0, sig: 0, lock: 0, spin: 0.018, floor: 0, pulse: 0.4, body: 0 },
  // The hard part.
  { p: 4.12, az: 96, el: 12, d: 1.9, ap: 1.2, env: 0.32, envR: 236, key: 0.3, kick: 0.5, rim: 0.3, sig: 1, lock: 0, body: 1 },
  { p: 4.42, az: 108, el: 14, d: 1.6, envR: 252 },
  { p: 4.74, az: 120, el: 15, d: 1.45, envR: 266, lock: 1 },
  { p: 4.96, az: 128, el: 16, d: 1.4, envR: 276, lock: 1, bloom: 0.03 },
  // Apart: the portrait frame was made for a tower.
  { p: 5.24, az: 36, el: 13, d: 18, tx: 0, ty: 1.55, tz: 0, fov: 28, ap: 0, sy: -0.15, env: 0.42, envR: 300, key: 0.9, kick: 0.7, rim: 0.42, sig: 0, lock: 1, exp: 0.3, lay: 0.2, spin: 0.03, floor: 0.9, pulse: 0.6, bloom: 0.018 },
  { p: 5.58, az: 30, el: 15, d: 17, exp: 1, lay: 1, envR: 322 },
  { p: 5.9, az: 22, el: 18, d: 16.6, exp: 1, lay: 1, envR: 346, body: 1, tA: 0, a3: 0, closed: 1, gap: 0, order: 1, pick: 0, scanK: 1, head: 0, dim: 0.07, a6: 1, yaw: 6 },
  // Heard all of it.
  { p: 6.08, body: 0, tA: 1, exp: 0.6 },
  { p: 6.14, headA: 1, head: 0.004, exp: 0, lay: 0 },
  { p: 6.86, head: 1, headA: 1, yaw: -6 },
  { p: 6.94, headA: 0, head: 1 },
  // Put the phone down: the whole mix, beside its real numbers.
  { p: 7.08, a6: 0, a7: 1, yaw: 0, pitch: 0, gain: 0.62, scanK: 0, tSpin: 0.05, bloom: 0.014, persp: 0.16 },
  { p: 7.9, gain: 0.62, tA: 1 },
  // A downbeat: two ribbons meet across the foot of the screen.
  { p: 8.04, tA: 0, a7: 1, hA: 0, hRoll: 0, hX: 0, hY: -0.74, hAmp: 0.15, hLam: 0.13, hTip: 0.42, hSlip: 0, bloom: 0.03, hGain: 0.045 },
  { p: 8.08, hA: 1, hSlip: 2 },
  { p: 8.26, hLock: 0.85, hTip: 0.1, hSlip: 7 },
  { p: 8.31, hLock: 1, hTip: -0.06, hFuse: 0.2, hSlip: 7 },
  { p: 8.33, hFuse: 1, hShockA: 1.4, hShock: 0.02 },
  { p: 8.46, hShock: 1, hShockA: 0 },
  { p: 8.62, hGain: 0.035 },
  { p: 8.74, hGain: 0.018, hY: -0.8, hAmp: 0.1 },
  { p: 8.96, hA: 1 },
  // How and price: the mix, low and quiet, across the foot.
  { p: 9.08, hA: 0, tA: 0, persp: 0.45, roll: 0, yaw: 0, pitch: 40, lx: 0, ly: -0.84, span: 0.6, amp: 0.08, a7: 0, gain: 0.4, tSpin: 0.04, bloom: 0.016 },
  { p: 9.16, tA: 1 },
  { p: 9.86, pitch: 46 },
  // The close.
  { p: 10.02, mark: 0, mX: 0, mY: -0.02, mS: 0.33, gain: 0.9, bloom: 0.004 },
  { p: 10.34, mark: 1, tSpin: 0.02 },
  { p: 11.0, mark: 1 },
];

function compile(table) {
  const P = table.map((k) => k.p);
  const out = {};
  const chans = Object.keys(DEFAULT);
  for (const c of chans) {
    let last = DEFAULT[c];
    const v = table.map((k) => (last = k[c] !== undefined ? k[c] : last));
    // Fritsch-Carlson tangents.
    const n = P.length;
    const dx = [];
    const m = [];
    for (let i = 0; i < n - 1; i++) { dx[i] = P[i + 1] - P[i]; m[i] = (v[i + 1] - v[i]) / dx[i]; }
    const t = [m[0]];
    for (let i = 1; i < n - 1; i++) {
      if (m[i - 1] * m[i] <= 0) t[i] = 0;
      else { const w1 = 2 * dx[i] + dx[i - 1]; const w2 = dx[i] + 2 * dx[i - 1]; t[i] = (w1 + w2) / (w1 / m[i - 1] + w2 / m[i]); }
    }
    t[n - 1] = m[n - 2];
    out[c] = { v, t };
  }
  return { P, out, chans };
}

const compiled = { wide: compile(WIDE), tall: compile(TALL) };

export function poseAt(p, tall, into = {}) {
  const { P, out, chans } = tall ? compiled.tall : compiled.wide;
  const x = Math.min(P[P.length - 1], Math.max(P[0], p));
  let i = 0;
  while (i < P.length - 2 && x > P[i + 1]) i++;
  const h = P[i + 1] - P[i];
  const s = (x - P[i]) / h;
  const s2 = s * s;
  const s3 = s2 * s;
  for (const c of chans) {
    const { v, t } = out[c];
    into[c] = (2 * s3 - 3 * s2 + 1) * v[i] + (s3 - 2 * s2 + s) * h * t[i] + (-2 * s3 + 3 * s2) * v[i + 1] + (s3 - s2) * h * t[i + 1];
  }
  return into;
}
