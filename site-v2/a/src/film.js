// The film: one table of keyframes per format. p is scene index + local progress in that scene.
// Channels missing from a key inherit the previous key. Interpolation is monotone cubic per channel,
// so nothing overshoots and nothing stops dead unless the table holds it.
//
// Scenes: 0 hero, 1 statement, 2 phone and party, 3 listening and the opening, 4 the hard part,
// 5 never going to meet, 6 heard all of it, 7 put the phone down, 8 who it is for, 9 how and price, 10 close.

const DEFAULT = {
  az: 0, el: 10, d: 12, tx: 0, ty: 0.3, tz: 0, fov: 20, fo: 1, ap: 0, sx: 0, sy: 0,
  env: 1, envR: 0, key: 1, rim: 1, kick: 1,
  sig: 0, lock: 0, exp: 0, scan: 1.78, scanA: 0, pick: 0, lay: 0, spin: 0.09, floor: 1, pulse: 1, bloom: 0.016, ex: 1,
};

const WIDE = [
  // Hero: low, long lens, an object in the dark.
  { p: 0.0, az: -34, el: 6.5, d: 13.2, ty: 0.25, fov: 17, sy: -0.2, env: 0.95, envR: 10, key: 0.8, rim: 0.5, kick: 0.45 },
  { p: 0.8, az: -26, el: 8.5, d: 12.2, envR: 34 },
  // Statement: lower, further, almost only a line of light under the words.
  { p: 1.18, az: -14, el: 5.5, d: 15, sy: -0.33, envR: 58, key: 0.55, rim: 0.34, kick: 0.25 },
  { p: 1.82, az: -2, el: 6.5, d: 14.2, envR: 86 },
  // The phone, the party: over the platter, highlights gliding.
  { p: 2.18, az: -14, el: 56, d: 12, tx: 0, ty: 0.4, tz: 0, fov: 22, sx: 0.27, sy: 0, envR: 110, env: 0.55, key: 0.9, kick: 2.1, rim: 0.9 },
  { p: 2.88, az: 10, el: 63, d: 11.2, sx: 0.27, envR: 170 },
  // Nothing happens, then it listens. The first song's rings light.
  { p: 3.14, az: 26, el: 62, d: 11.8, sx: -0.27, envR: 190, env: 0.4, key: 0.6, kick: 1.1, spin: 0.03, scan: 1.78, scanA: 0 },
  { p: 3.22, scan: 1.78, scanA: 1 },
  { p: 3.5, az: 20, el: 64, d: 11.5, envR: 200, scan: 0.72, scanA: 1, pick: 0 },
  { p: 3.58, scanA: 0, scan: 0.72, pick: 0 },
  { p: 3.68, pick: 1 },
  { p: 3.92, az: 14, el: 66, d: 11.2, envR: 214, pick: 1 },
  // The hard part: down into the grooves. Two rings of real music slip, then lock.
  { p: 4.12, az: 96, el: 8, d: 1.9, tx: 0.95, ty: 0.45, tz: 0.72, fov: 26, sx: 0, sy: -0.2, ap: 1.15, env: 0.42, envR: 236, key: 0.45, kick: 0.9, rim: 0.3, sig: 1, lock: 0, pick: 0, spin: 0.018, floor: 0, pulse: 0.4 },
  { p: 4.42, az: 108, el: 8.5, d: 1.6, envR: 252, lock: 0 },
  { p: 4.74, az: 120, el: 9, d: 1.45, envR: 266, lock: 1 },
  { p: 4.96, az: 128, el: 9.5, d: 1.4, envR: 276, lock: 1, bloom: 0.03 },
  // Never going to meet: out, and apart.
  { p: 5.24, az: 36, el: 13, d: 21, tx: 0, ty: 1.55, tz: 0, fov: 19, ap: 0, sx: 0.2, sy: 0, env: 0.42, envR: 300, key: 0.9, kick: 0.7, rim: 0.42, sig: 0, lock: 1, exp: 0.3, lay: 0.2, spin: 0.03, floor: 0.9, pulse: 0.6, bloom: 0.018 },
  { p: 5.58, az: 30, el: 15, d: 20, exp: 1, lay: 1, envR: 322 },
  { p: 5.92, az: 22, el: 18, d: 19.4, exp: 1, lay: 1, envR: 346 },
  // Heard all of it: back together, one front across the whole record.
  { p: 6.24, az: 14, el: 46, d: 12.6, ty: 0.42, fov: 21, sx: -0.27, sy: 0, env: 0.5, exp: 0, lay: 0, envR: 372, scan: 1.78, scanA: 0, spin: 0.05 },
  { p: 6.3, scan: 1.78, scanA: 1 },
  { p: 6.84, az: 2, el: 52, d: 12.2, scan: 0.72, scanA: 1, envR: 402 },
  { p: 6.96, az: 0, el: 54, d: 12, scan: 0.72, scanA: 1 },
  // Put the phone down: only the silhouette.
  { p: 7.26, az: 158, el: 4.5, d: 17, tx: 0, ty: 0.32, fov: 15, sx: 0, sy: -0.32, env: 0.1, envR: 470, key: 0, kick: 0, rim: 2.6, scan: 0.72, scanA: 0, spin: 0.06, floor: 1 },
  { p: 7.88, az: 186, el: 5.5, d: 15.6, envR: 500 },
  // Everyone: the front corner, its pinprick of light.
  { p: 8.1, az: -68, el: 14, d: 4.6, tx: -1.5, ty: 0.42, tz: 1.5, fov: 24, sx: -0.31, sy: 0, ap: 0.45, env: 0.7, envR: 540, key: 0.5, kick: 0.5, rim: 0.8, floor: 0.7, spin: 0.04 },
  { p: 8.3, az: -56, el: 15, d: 4.2, envR: 556 },
  // DJs: the one control, from the back corner, with nothing behind it on the copy side.
  { p: 8.44, az: 204, el: 22, d: 3.2, tx: 1.62, ty: 0.46, tz: -1.62, fov: 24, sx: 0.2, sy: 0.02, ap: 0.7, envR: 590, key: 0.7, kick: 1.0, rim: 1 },
  { p: 8.63, az: 222, el: 20, d: 2.9, envR: 610 },
  // Coming later: quiet, far away.
  { p: 8.78, az: 118, el: 5, d: 16, tx: 0, ty: 0.3, tz: 0, fov: 15, sx: 0.2, sy: -0.2, ap: 0, env: 0.2, envR: 640, key: 0.1, kick: 0.2, rim: 1.8, floor: 1 },
  { p: 8.97, az: 128, el: 6, d: 15.4, envR: 656 },
  // How it works and the price: a plain view from above, large and off to one side.
  { p: 9.14, az: 18, el: 70, d: 14, tx: 0, ty: 0.42, fov: 21, sx: 0.29, sy: 0, env: 0.5, envR: 690, key: 0.7, kick: 1.5, rim: 0.6, pulse: 0.7, spin: 0.05 },
  { p: 9.86, az: -6, el: 76, d: 13, sx: 0.29, envR: 740 },
  // The close: dead above, at rest.
  { p: 10.36, az: 0, el: 89.6, d: 17, tx: 0, ty: 0.44, fov: 20, sx: 0, sy: 0.075, env: 0.6, envR: 780, key: 0.6, kick: 1.15, rim: 0.6, spin: 0, pulse: 0.5, floor: 0 },
  { p: 11.0, envR: 788, d: 16.9 },
];

const TALL = [
  // Hero: the corner of the object fills the bottom of the phone, close and heavy.
  { p: 0.0, az: -40, el: 15, d: 13.6, ty: 0.2, fov: 25, sy: -0.27, env: 0.95, envR: 10, key: 0.8, rim: 0.5, kick: 0.45 },
  { p: 0.8, az: -30, el: 19, d: 12.8, envR: 34 },
  // Statement.
  { p: 1.18, az: -18, el: 8, d: 16, sy: -0.36, envR: 58, key: 0.55, rim: 0.34, kick: 0.25 },
  { p: 1.82, az: -6, el: 9, d: 15, envR: 86 },
  // Phone and party: bigger than the screen, sliding out of the bottom edge.
  { p: 2.18, az: -10, el: 58, d: 8.2, tx: 0.2, ty: 0.42, tz: 0.15, fov: 30, sy: -0.31, envR: 110, env: 0.55, key: 0.9, kick: 2.1, rim: 0.9 },
  { p: 2.88, az: 12, el: 66, d: 7.6, tx: 0.3, sy: -0.34, envR: 170 },
  // Listening.
  { p: 3.14, az: 22, el: 62, d: 9, tx: 0, tz: 0, sy: -0.24, envR: 190, env: 0.4, key: 0.6, kick: 1.1, spin: 0.03, scan: 1.78, scanA: 0 },
  { p: 3.22, scan: 1.78, scanA: 1 },
  { p: 3.5, az: 18, el: 64, d: 8.8, envR: 200, scan: 0.72, scanA: 1, pick: 0 },
  { p: 3.58, scanA: 0, scan: 0.72, pick: 0 },
  { p: 3.68, pick: 1 },
  { p: 3.92, az: 12, el: 66, d: 8.6, envR: 214, pick: 1 },
  // The hard part.
  { p: 4.12, az: 96, el: 12, d: 1.9, tx: 0.95, ty: 0.45, tz: 0.72, fov: 40, sy: -0.2, ap: 1.2, env: 0.42, envR: 236, key: 0.45, kick: 0.9, rim: 0.3, sig: 1, lock: 0, pick: 0, spin: 0.018, floor: 0, pulse: 0.4 },
  { p: 4.42, az: 108, el: 14, d: 1.6, envR: 252 },
  { p: 4.74, az: 120, el: 15, d: 1.45, envR: 266, lock: 1 },
  { p: 4.96, az: 128, el: 16, d: 1.4, envR: 276, lock: 1, bloom: 0.03 },
  // Apart: the portrait frame was made for a tower.
  { p: 5.24, az: 36, el: 13, d: 18, tx: 0, ty: 1.55, tz: 0, fov: 28, ap: 0, sy: -0.15, env: 0.42, envR: 300, key: 0.9, kick: 0.7, rim: 0.42, sig: 0, lock: 1, exp: 0.3, lay: 0.2, spin: 0.03, floor: 0.9, pulse: 0.6, bloom: 0.018 },
  { p: 5.58, az: 30, el: 15, d: 17, exp: 1, lay: 1, envR: 322 },
  { p: 5.92, az: 22, el: 18, d: 16.6, exp: 1, lay: 1, envR: 346 },
  // Heard all of it.
  { p: 6.24, az: 14, el: 54, d: 11.4, ty: 0.42, fov: 26, sy: -0.2, env: 0.5, exp: 0, lay: 0, envR: 372, scan: 1.78, scanA: 0, spin: 0.05 },
  { p: 6.3, scan: 1.78, scanA: 1 },
  { p: 6.84, az: 2, el: 60, d: 10.8, scan: 0.72, scanA: 1, envR: 402 },
  { p: 6.96, az: 0, el: 62, d: 10.6, scan: 0.72, scanA: 1 },
  // The silhouette.
  { p: 7.26, az: 158, el: 4.5, d: 15, tx: 0, ty: 0.32, fov: 24, sy: -0.36, env: 0.1, envR: 470, key: 0, kick: 0, rim: 2.6, scan: 0.72, scanA: 0, spin: 0.06, floor: 1 },
  { p: 7.88, az: 186, el: 6, d: 14, envR: 500 },
  // Everyone: the corner.
  { p: 8.1, az: -68, el: 15, d: 4.2, tx: -1.36, ty: 0.42, tz: 1.36, fov: 30, sy: -0.3, ap: 0.5, env: 0.7, envR: 540, key: 0.5, kick: 0.5, rim: 0.8, floor: 0.7, spin: 0.04 },
  { p: 8.3, az: -56, el: 16, d: 3.9, envR: 556 },
  // DJs: the one control.
  { p: 8.44, az: 22, el: 26, d: 2.8, tx: 1.5, ty: 0.46, tz: -1.5, fov: 30, sy: -0.26, ap: 0.8, envR: 590, key: 0.7, kick: 1.0, rim: 1 },
  { p: 8.63, az: 40, el: 24, d: 2.6, envR: 610 },
  // Coming later.
  { p: 8.78, az: 118, el: 5, d: 15, tx: 0, ty: 0.3, tz: 0, fov: 24, sy: -0.34, ap: 0, env: 0.2, envR: 640, key: 0.1, kick: 0.2, rim: 1.8, floor: 1 },
  { p: 8.97, az: 128, el: 6, d: 14.4, envR: 656 },
  // How and price: the top of the object rises from the bottom edge.
  { p: 9.14, az: 12, el: 72, d: 12, tx: 0, ty: 0.42, fov: 26, sy: -0.46, env: 0.5, envR: 690, key: 0.7, kick: 1.5, rim: 0.6, pulse: 0.7, spin: 0.05 },
  { p: 9.86, az: -6, el: 76, d: 11.4, envR: 740 },
  // The close.
  { p: 10.36, az: 0, el: 89.6, d: 22.5, tx: 0, ty: 0.44, fov: 26, sy: -0.02, env: 0.6, envR: 780, key: 0.6, kick: 1.15, rim: 0.6, spin: 0, pulse: 0.5, floor: 0 },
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
