// The film: one table of keyframes per format. p is scene index + local progress in that scene.
// Channels missing from a key inherit the previous key. Interpolation is monotone cubic per channel,
// so nothing overshoots and nothing stops dead unless the table holds it.
//
// Scenes: 0 hero, 1 statement, 2 phone and party, 3 listening and the opening, 4 the hard part,
// 5 never going to meet, 6 heard all of it, 7 put the phone down, 8 who it is for, 9 how and price, 10 close.

const DEFAULT = {
  az: 0, el: 10, d: 12, tx: 0, ty: 0.3, tz: 0, fov: 20, fo: 1, ap: 0, sx: 0, sy: 0,
  env: 1, envR: 0, key: 1, rim: 1, kick: 1,
  sig: 0, lock: 0, exp: 0, scan: 1.78, scanA: 0, pick: 0, lay: 0, spin: 0.09, floor: 1, pulse: 1, bloom: 0.016, ex: 1, field: 0,
};

const WIDE = [
  // Hero: the surface itself, lit by real music. A horizon of sound, no object yet.
  { p: 0.0, az: 186, el: 24, d: 3.05, tx: 0.1, ty: 0.45, tz: 0.95, fov: 36, sy: -0.2, ap: 0.25, env: 0.14, envR: 10, key: 0.15, rim: 0.3, kick: 0.04, sig: 1, field: 1, spin: 0.03, pulse: 0.7, floor: 0, bloom: 0.04 },
  { p: 0.8, az: 174, el: 26, d: 3.5, tz: 0.85, envR: 34 },
  // Statement: lower, further. Only now is it an object, dark, and its light is the music.
  { p: 1.18, az: -14, el: 15, d: 12.5, tx: 0, tz: 0, fov: 20, ap: 0, sy: -0.3, env: 0.03, envR: 58, key: 0.08, rim: 0.3, kick: 0.05, sig: 0.35, field: 0.28, spin: 0.09, pulse: 1, floor: 1, bloom: 0.016 },
  { p: 1.82, az: -2, el: 17, d: 11.8, envR: 86 },
  // The phone, the party: arcs coming in from the side, the rest off frame.
  { p: 2.18, az: -14, el: 56, d: 6.8, tx: 0, ty: 0.4, tz: 0, fov: 22, sx: 0.5, sy: 0.06, envR: 110, env: 0.1, key: 0.12, kick: 0.1, rim: 0.6, sig: 0.55, field: 0.5, floor: 0.6 },
  { p: 2.88, az: 10, el: 63, d: 6.3, sx: 0.5, sy: 0.06, envR: 170 },
  // Nothing happens, then it listens. Dark, until the first song lights.
  { p: 3.14, az: 26, el: 62, d: 7.4, sx: -0.44, sy: 0, envR: 190, env: 0.12, key: 0.16, kick: 0.12, spin: 0.03, sig: 0, field: 0, scan: 1.78, scanA: 0 },
  { p: 3.22, scan: 1.78, scanA: 1 },
  { p: 3.5, az: 20, el: 64, d: 7.1, envR: 200, scan: 0.72, scanA: 1, pick: 0 },
  { p: 3.58, scanA: 0, scan: 0.72, pick: 0 },
  { p: 3.68, pick: 1 },
  { p: 3.92, az: 14, el: 66, d: 6.9, envR: 214, pick: 1 },
  // The hard part: down into the grooves. Two rings of real music slip, then lock.
  { p: 4.12, az: 96, el: 8, d: 1.9, tx: 0.95, ty: 0.45, tz: 0.72, fov: 26, sx: 0, sy: -0.2, ap: 1.15, env: 0.32, envR: 236, key: 0.3, kick: 0.5, rim: 0.3, sig: 1, lock: 0, pick: 0, spin: 0.018, floor: 0, pulse: 0.4 },
  { p: 4.42, az: 108, el: 8.5, d: 1.6, envR: 252, lock: 0 },
  { p: 4.74, az: 120, el: 9, d: 1.45, envR: 266, lock: 1 },
  { p: 4.96, az: 128, el: 9.5, d: 1.4, envR: 276, lock: 1, bloom: 0.03 },
  // Never going to meet: out, and apart.
  { p: 5.24, az: 36, el: 13, d: 21, tx: 0, ty: 1.55, tz: 0, fov: 19, ap: 0, sx: 0.2, sy: 0, env: 0.42, envR: 300, key: 0.9, kick: 0.7, rim: 0.42, sig: 0, lock: 1, exp: 0.3, lay: 0.2, spin: 0.03, floor: 0.9, pulse: 0.6, bloom: 0.018 },
  { p: 5.58, az: 30, el: 15, d: 20, exp: 1, lay: 1, envR: 322 },
  { p: 5.92, az: 22, el: 18, d: 19.4, exp: 1, lay: 1, envR: 346 },
  // Heard all of it: back together, one front across the whole record, everything lit behind it.
  { p: 6.24, az: 14, el: 46, d: 7.4, ty: 0.42, fov: 21, sx: -0.44, sy: 0, env: 0.08, key: 0.1, kick: 0.08, rim: 0.5, exp: 0, lay: 0, envR: 372, scan: 1.78, scanA: 0, spin: 0.05 },
  { p: 6.3, scan: 1.78, scanA: 1 },
  { p: 6.84, az: 2, el: 52, d: 7, scan: 0.72, scanA: 1, envR: 402 },
  { p: 6.96, az: 0, el: 54, d: 6.9, scan: 0.72, scanA: 1 },
  // Put the phone down: only the silhouette.
  { p: 7.26, az: 158, el: 4.5, d: 17, tx: 0, ty: 0.32, fov: 15, sx: 0, sy: -0.32, env: 0.02, envR: 470, key: 0, kick: 0, rim: 1.5, scan: 0.72, scanA: 0, spin: 0.06, floor: 1, field: 0.3 },
  { p: 7.88, az: 186, el: 5.5, d: 15.6, envR: 500 },
  // Everyone: the rings, locked, with a spoke on every real downbeat.
  { p: 8.1, az: 30, el: 34, d: 5.2, tx: -0.5, ty: 0.45, tz: 0.55, fov: 24, sx: -0.28, sy: -0.06, ap: 0.3, env: 0.14, envR: 540, key: 0.15, kick: 0.2, rim: 0.4, floor: 0, spin: 0.03, sig: 0.85, field: 0.3, pulse: 0.5 },
  { p: 8.4, az: 42, el: 36, d: 4.8, envR: 556 },
  // DJs: down in the grooves again, on the side away from the copy.
  { p: 8.56, az: 150, el: 11, d: 2.1, tx: 0.55, ty: 0.45, tz: -1.05, fov: 26, sx: 0.22, sy: -0.1, ap: 0.9, env: 0.14, envR: 590, key: 0.12, kick: 0.15, rim: 0.2, sig: 0.9, field: 0, spin: 0.018, floor: 0, pulse: 0.4 },
  { p: 8.94, az: 164, el: 12, d: 1.8, envR: 620 },
  // How it works and the price: arcs from the side, quiet.
  { p: 9.14, az: 18, el: 66, d: 6.8, tx: 0, ty: 0.42, tz: 0, fov: 21, ap: 0, sx: 0.5, sy: 0, env: 0.1, envR: 690, key: 0.12, kick: 0.1, rim: 0.5, pulse: 0.6, spin: 0.05, sig: 0.4, field: 0.45, floor: 0.6 },
  { p: 9.86, az: -6, el: 72, d: 6.3, sx: 0.5, envR: 740 },
  // The close: dead above, at rest. The body is the app icon, the music still moving in it.
  { p: 10.36, az: 0, el: 89.6, d: 17, tx: 0, ty: 0.44, fov: 20, sx: 0, sy: 0.075, env: 0.34, envR: 780, key: 0.4, kick: 0.3, rim: 0.5, spin: 0, pulse: 0.45, floor: 0, sig: 0, field: 0.6 },
  { p: 11.0, envR: 788, d: 16.9 },
];

const TALL = [
  // Hero: a horizon of real music rising from the bottom of the phone.
  { p: 0.0, az: 188, el: 40, d: 1.62, tx: 0.08, ty: 0.45, tz: 0.82, fov: 66, sy: -0.09, ap: 0.2, env: 0.14, envR: 10, key: 0.15, rim: 0.3, kick: 0.04, sig: 1.15, field: 1.2, spin: 0.03, pulse: 0.7, floor: 0, bloom: 0.045 },
  { p: 0.8, az: 176, el: 42, d: 2.1, tz: 0.72, envR: 34 },
  // Statement: only now is it an object.
  { p: 1.18, az: -18, el: 22, d: 9.6, tx: 0, tz: 0, fov: 30, ap: 0, sy: -0.27, env: 0.03, envR: 58, key: 0.08, rim: 0.3, kick: 0.05, sig: 0.38, field: 0.3, spin: 0.09, pulse: 1, floor: 1, bloom: 0.016 },
  { p: 1.82, az: -6, el: 24, d: 9, envR: 86 },
  // Phone and party: arcs rising from the corner, the centre off frame.
  { p: 2.18, az: -10, el: 58, d: 6, tx: -0.5, ty: 0.42, tz: -0.3, fov: 30, sy: -0.28, envR: 110, env: 0.1, key: 0.12, kick: 0.1, rim: 0.6, sig: 0.55, field: 0.5, floor: 0.6 },
  { p: 2.88, az: 12, el: 66, d: 5.6, tx: -0.4, tz: -0.4, envR: 170 },
  // Listening: dark, until the rings light.
  { p: 3.14, az: 22, el: 62, d: 7, tx: 0, tz: 0, sy: -0.27, envR: 190, env: 0.12, key: 0.16, kick: 0.12, spin: 0.03, sig: 0, field: 0, scan: 1.78, scanA: 0 },
  { p: 3.22, scan: 1.78, scanA: 1 },
  { p: 3.5, az: 18, el: 64, d: 6.8, envR: 200, scan: 0.72, scanA: 1, pick: 0 },
  { p: 3.58, scanA: 0, scan: 0.72, pick: 0 },
  { p: 3.68, pick: 1 },
  { p: 3.92, az: 12, el: 66, d: 6.6, envR: 214, pick: 1 },
  // The hard part.
  { p: 4.12, az: 96, el: 12, d: 1.9, tx: 0.95, ty: 0.45, tz: 0.72, fov: 40, sy: -0.2, ap: 1.2, env: 0.32, envR: 236, key: 0.3, kick: 0.5, rim: 0.3, sig: 1, lock: 0, pick: 0, spin: 0.018, floor: 0, pulse: 0.4 },
  { p: 4.42, az: 108, el: 14, d: 1.6, envR: 252 },
  { p: 4.74, az: 120, el: 15, d: 1.45, envR: 266, lock: 1 },
  { p: 4.96, az: 128, el: 16, d: 1.4, envR: 276, lock: 1, bloom: 0.03 },
  // Apart: the portrait frame was made for a tower.
  { p: 5.24, az: 36, el: 13, d: 18, tx: 0, ty: 1.55, tz: 0, fov: 28, ap: 0, sy: -0.15, env: 0.42, envR: 300, key: 0.9, kick: 0.7, rim: 0.42, sig: 0, lock: 1, exp: 0.3, lay: 0.2, spin: 0.03, floor: 0.9, pulse: 0.6, bloom: 0.018 },
  { p: 5.58, az: 30, el: 15, d: 17, exp: 1, lay: 1, envR: 322 },
  { p: 5.92, az: 22, el: 18, d: 16.6, exp: 1, lay: 1, envR: 346 },
  // Heard all of it.
  { p: 6.24, az: 14, el: 54, d: 7.6, ty: 0.42, fov: 26, sy: -0.24, env: 0.08, key: 0.1, kick: 0.08, rim: 0.5, exp: 0, lay: 0, envR: 372, scan: 1.78, scanA: 0, spin: 0.05 },
  { p: 6.3, scan: 1.78, scanA: 1 },
  { p: 6.84, az: 2, el: 60, d: 7.2, scan: 0.72, scanA: 1, envR: 402 },
  { p: 6.96, az: 0, el: 62, d: 7.1, scan: 0.72, scanA: 1 },
  // The silhouette.
  { p: 7.26, az: 158, el: 4.5, d: 15, tx: 0, ty: 0.32, fov: 24, sy: -0.42, env: 0.02, envR: 470, key: 0, kick: 0, rim: 1.5, scan: 0.72, scanA: 0, spin: 0.06, floor: 1, field: 0.3 },
  { p: 7.88, az: 186, el: 6, d: 14, envR: 500 },
  // Everyone: the rings, locked, a spoke on every real downbeat.
  { p: 8.1, az: 30, el: 40, d: 3.4, tx: -0.2, ty: 0.45, tz: 0.7, fov: 40, sy: -0.3, ap: 0.3, env: 0.14, envR: 540, key: 0.15, kick: 0.2, rim: 0.4, floor: 0, spin: 0.03, sig: 0.9, field: 0.3, pulse: 0.5 },
  { p: 8.4, az: 42, el: 42, d: 3.1, envR: 556 },
  // DJs: the grooves.
  { p: 8.56, az: 150, el: 16, d: 2.1, tx: 0.55, ty: 0.45, tz: -1.05, fov: 40, sy: -0.34, ap: 0.9, env: 0.14, envR: 590, key: 0.12, kick: 0.15, rim: 0.2, sig: 0.9, field: 0, spin: 0.018, floor: 0, pulse: 0.4 },
  { p: 8.94, az: 164, el: 17, d: 1.8, envR: 620 },
  // How and price: arcs rising from the bottom edge.
  { p: 9.14, az: 12, el: 68, d: 6, tx: -0.2, ty: 0.42, tz: -0.5, fov: 28, ap: 0, sy: -0.42, env: 0.1, envR: 690, key: 0.12, kick: 0.1, rim: 0.5, pulse: 0.6, spin: 0.05, sig: 0.4, field: 0.45, floor: 0.6 },
  { p: 9.86, az: -6, el: 74, d: 5.6, envR: 740 },
  // The close.
  { p: 10.36, az: 0, el: 89.6, d: 22.5, tx: 0, ty: 0.44, tz: 0, fov: 26, sy: -0.02, env: 0.34, envR: 780, key: 0.4, kick: 0.3, rim: 0.5, spin: 0, pulse: 0.45, floor: 0, sig: 0, field: 0.6 },
  { p: 11.0, envR: 788, d: 22.4 },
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
