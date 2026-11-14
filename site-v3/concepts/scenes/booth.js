// The booth around the Desk (docs/brand/SITE-10.md): two turntables either side of the mixer, two speakers behind them,
// and the score every one of them plays. Nothing here is measured or random: the desk performs a written routine on the
// site's one clock (lib/tempo.js, 124 BPM), so each move starts on a beat and lands on one.
//
// The routine, 16 bars, then mirrored (deck A hands over to B, then B back to A), about 31 s a cycle:
//   bars 1-2   the incoming deck is cued: its cue button blinks on the beat, its platter starts on bar 2
//   bar 3      its fader rises (two beats)
//   bars 2-8   a filter sweep: its HI and MID open steadily from fully cut to the centre
//   bars 5-6   the crossfader glides to the middle
//   bar 7      the bass swap: on the downbeat the outgoing LOW is cut and the incoming LOW comes in
//   bar 8      the crossfader lands on the new side; the outgoing fader drops and its platter brakes to a stop
// The speakers' cones pump on every kick; the analyser wall shows both decks through their EQ and the sweep.
import * as THREE from 'three';
import { beats, kick, hat, ease } from '../lib/tempo.js';
import { lerp, clamp } from '../lib/core.js';

const SLIT = 'M60 0A48 48 0 0 0 12 48L36 44L60 46ZM36 96A48 48 0 0 0 84 48L60 52L36 50Z';
const RPM = 33.333 / 60 * Math.PI * 2;      // platter speed, radians a second
const span = (x, a, b) => ease((x - a) / (b - a));

// The state of the routine at time t (seconds). Deck 0 is A (left), deck 1 is B (right).
export function score(t) {
  const b = beats(t) % 64, out = b < 32 ? 0 : 1, inn = 1 - out, p = b % 32;
  const fader = [0, 0], hi = [0, 0], mid = [0, 0], low = [0, 0], spin = [0, 0], cue = [0, 0];
  // The deck that is playing out.
  fader[out] = 0.84 * (1 - span(p, 30, 31));
  low[out] = -span(p, 24, 24.5);
  spin[out] = 1 - span(p, 31, 32);
  cue[out] = 0.35;
  // The deck coming in.
  fader[inn] = 0.84 * span(p, 8, 10);
  const sweep = clamp((p - 4) / 28);           // the filter sweep: linear, from bar 2 to the end of bar 8
  hi[inn] = -1 + sweep;
  mid[inn] = -0.6 + 0.6 * span(p, 4, 28);
  low[inn] = -1 + span(p, 24, 24.5);
  // A deck that has just been handed over is set up again while it is silent: its HI goes down to the cut over the first
  // two beats, ready for the sweep that starts on beat 4.
  if (p < 4) hi[inn] = lerp(0, -1, span(p, 0, 2));
  spin[inn] = span(p, 4, 4.25) * (1 + 0.035 * (p > 6 && p < 8 ? Math.sin((p - 6) * Math.PI) : 0)); // a nudge into place
  cue[inn] = p < 8 ? (kick(t) > 0.5 ? 1 : 0.15) : 0.35;
  // Crossfader, -1 for A and +1 for B.
  const from = out ? 1 : -1, to = -from;
  const xf = lerp(from, 0, span(p, 16, 20)) * (1 - span(p, 28, 30)) + to * span(p, 28, 30);
  return { out, inn, p, fader, hi, mid, low, spin, cue, xf, sweep };
}

// Level of each deck now, 0..1: its fader, the kick, and what its EQ lets through.
export function levels(s, t) {
  const k = kick(t, 6), h = hat(t);
  return [0, 1].map((d) => {
    if (s.spin[d] < 0.5 || s.fader[d] < 0.02) return 0;
    const eq = 0.55 + 0.25 * (1 + s.low[d]) * k + 0.12 * (1 + s.hi[d]) * h + 0.08 * (1 + s.mid[d]);
    return clamp(s.fader[d] * eq * 1.05);
  });
}

// The analyser wall, 40 bands from low to high, 0..1: both decks through their EQ and the incoming deck's sweep.
export function spectrum(s, t, out) {
  const k = kick(t, 5), h = hat(t), bar = (beats(t) % 4) / 4;
  for (let c = 0; c < out.length; c++) {
    const u = c / (out.length - 1);
    const shape = 0.78 - 0.42 * u + 0.07 * Math.sin(c * 0.9) + 0.05 * Math.sin(c * 0.37 + 1.3);
    const lowP = Math.max(0, 1 - u * 5) * 0.42 * k, hiP = Math.max(0, u * 1.6 - 0.7) * 0.5 * h, midP = Math.exp(-((u - 0.45) ** 2) / 0.03) * 0.12 * (0.5 + 0.5 * Math.sin(bar * Math.PI * 2));
    let v = 0;
    for (const d of [0, 1]) {
      const g = s.fader[d] * (s.spin[d] > 0.5 ? 1 : 0);
      if (g < 0.02) continue;
      const eq = u < 0.15 ? 1 + s.low[d] : u < 0.55 ? 1 + 0.6 * s.mid[d] : 1 + s.hi[d];
      v += g * eq * (shape + lowP + hiP + midP);
    }
    out[c] = clamp(v * 0.9);
  }
  return out;
}

function labelTexture(color) {
  const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d');
  g.fillStyle = color; g.beginPath(); g.arc(128, 128, 128, 0, Math.PI * 2); g.fill();
  g.strokeStyle = 'rgba(11,11,12,.55)'; g.lineWidth = 2; g.beginPath(); g.arc(128, 128, 104, 0, Math.PI * 2); g.stroke();
  g.save(); g.translate(128, 128); g.scale(0.95, 0.95); g.translate(-48, -48); g.fillStyle = '#0B0B0C'; g.fill(new Path2D(SLIT)); g.restore();
  g.fillStyle = '#0B0B0C'; g.beginPath(); g.arc(128, 128, 6, 0, Math.PI * 2); g.fill();
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}

// A record whose grooves catch the light: concentric ridges in the normal, a little sheen that turns with it, and the
// run-out and the gaps between tracks smooth.
function recordMaterial() {
  const m = new THREE.MeshStandardMaterial({ color: 0x0c0c0e, metalness: 0.25, roughness: 0.3, dithering: true });
  m.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vRec;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvRec=position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vRec;')
      .replace('#include <normal_fragment_maps>', `{float r=length(vRec.xz);float a=atan(vRec.z,vRec.x);
float gap=smoothstep(.0,.15,abs(fract(r/2.6)-.5)-.03);float band=step(5.6,r)*step(r,14.6)*gap;
float ridge=sin(r*48.)*.5+sin(r*131.)*.25;vec2 dir=normalize(vRec.xz+1e-4);
float sheen=.6+.4*sin(a*2.);vec3 nl=vec3(dir.x,0.,dir.y)*ridge*.22*band*sheen;
normal=normalize(normal+(viewMatrix*vec4(nl,0.)).xyz);}`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=roughness;{float r=length(vRec.xz);roughnessFactor=mix(.5,roughness,step(5.6,r)*step(r,14.6));}');
  };
  return m;
}

// Two turntables and two speakers, added to the Desk's scene. Returns the per-frame update and what to free.
export function booth(scene, own) {
  const metal = new THREE.MeshStandardMaterial({ color: 0x1a1a1d, metalness: 0.85, roughness: 0.32, dithering: true });
  const black = new THREE.MeshStandardMaterial({ color: 0x0f0f11, metalness: 0.4, roughness: 0.45, dithering: true });
  const silver = new THREE.MeshStandardMaterial({ color: 0x9a9a9e, metalness: 1, roughness: 0.22 });
  const rec = recordMaterial();
  const decks = [];
  for (const [d, x, col] of [[0, -40.5, '#E0915A'], [1, 40.5, '#6E9BF0']]) {
    const g = new THREE.Group(); g.position.set(x, 0, -3.5); scene.add(g);
    const plinth = new THREE.Mesh(new THREE.BoxGeometry(45, 2.3, 35), metal); plinth.position.y = -0.15; g.add(plinth);
    const platter = new THREE.Group(); platter.position.set(-4, 1, 0); g.add(platter);
    const ring = new THREE.Mesh(new THREE.CylinderGeometry(15.4, 15.4, 0.9, 96, 1, true), silver); ring.position.y = 0.45; platter.add(ring);
    // Strobe dots round the platter's rim: they make the turning plain.
    const sph = new THREE.SphereGeometry(0.14, 6, 4); own.push(sph);
    const dots = new THREE.InstancedMesh(sph, silver, 72); const mt = new THREE.Matrix4();
    for (let i = 0; i < 72; i++) { const a = (i / 72) * Math.PI * 2; dots.setMatrixAt(i, mt.makeTranslation(Math.cos(a) * 15.45, 0.45, Math.sin(a) * 15.45)); }
    platter.add(dots);
    const disc = new THREE.Mesh(new THREE.CylinderGeometry(15, 15, 0.22, 160), rec); disc.position.y = 1; platter.add(disc);
    const labelT = labelTexture(col); own.push(labelT);
    const label = new THREE.Mesh(new THREE.CircleGeometry(4.9, 64), new THREE.MeshStandardMaterial({ map: labelT, roughness: 0.7, metalness: 0 }));
    label.rotation.x = -Math.PI / 2; label.position.y = 1.12; platter.add(label);
    const spindle = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.18, 1.2, 12), silver); spindle.position.y = 1.5; platter.add(spindle);
    // The tonearm: its base at the back right, the arm reaching to the record's outer grooves.
    const base = new THREE.Mesh(new THREE.CylinderGeometry(2.4, 2.6, 1.1, 40), metal); base.position.set(14.5, 1.5, -10); g.add(base);
    const arm = new THREE.Group(); arm.position.set(14.5, 3.1, -10); g.add(arm);
    const tube = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, 23, 16), silver); tube.rotation.z = Math.PI / 2; tube.position.x = -11.5; arm.add(tube);
    const shell = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.5, 1.6), black); shell.position.set(-23.3, -0.4, 0); arm.add(shell);
    const weight = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.1, 2.2, 24), black); weight.rotation.z = Math.PI / 2; weight.position.x = 2.4; arm.add(weight);
    // The pitch fader's slot and the start button.
    const slot = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.1, 14), black); slot.position.set(19, 1.05, 6); g.add(slot);
    const start = new THREE.Mesh(new THREE.BoxGeometry(4, 0.5, 2.6), black); start.position.set(-19, 1.2, 14.5); g.add(start);
    decks.push({ platter, arm, angle: d * 1.7 });
  }

  // Speakers: tall cabinets behind the turntables, each with a woofer and a tweeter facing the room.
  const cab = new THREE.MeshStandardMaterial({ color: 0x1c1c20, metalness: 0.6, roughness: 0.38, envMapIntensity: 2.2, dithering: true });
  // A thin light ring round each driver, brightening on the kick: it shows the cones in the dark.
  const glow = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false });
  const coneM = new THREE.MeshStandardMaterial({ color: 0x34343a, metalness: 0.4, roughness: 0.42, envMapIntensity: 3, dithering: true, side: THREE.DoubleSide });
  const lathe = (pts) => new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(r, y)), 72);
  const coneG = lathe([[0.01, -2.2], [2.2, -2.1], [2.3, -1.9], [7.2, -0.2], [7.6, 0.25], [8.2, 0.3], [8.4, 0]]); coneG.rotateX(Math.PI / 2);
  const capG = new THREE.SphereGeometry(2.3, 32, 12, 0, Math.PI * 2, 0, Math.PI / 2.6); capG.rotateX(Math.PI / 2); capG.translate(0, 0, -3.3);
  const tweG = lathe([[0.01, -0.6], [1.4, -0.4], [2.2, 0.1], [2.6, 0]]); tweG.rotateX(Math.PI / 2);
  const cones = [];
  for (const x of [-72, 72]) {
    const g = new THREE.Group(); g.position.set(x, 16, -22); g.rotation.y = -Math.sign(x) * 0.32; scene.add(g);
    const box = new THREE.Mesh(new THREE.BoxGeometry(22, 36, 18), cab); g.add(box);
    const baffle = new THREE.Mesh(new THREE.BoxGeometry(20.6, 34.6, 0.6), black); baffle.position.z = 9.1; g.add(baffle);
    const woofer = new THREE.Group(); woofer.position.set(0, -6, 9.5); g.add(woofer);
    const cone = new THREE.Mesh(coneG, coneM); woofer.add(cone);
    const cap = new THREE.Mesh(capG, silver); woofer.add(cap);
    const rim = new THREE.Mesh(new THREE.TorusGeometry(8.6, 0.35, 10, 72), metal); woofer.add(rim);
    const tw = new THREE.Mesh(tweG, silver); tw.position.set(0, 9, 9.5); g.add(tw);
    const halo = new THREE.Mesh(new THREE.TorusGeometry(9.3, 0.12, 6, 96), glow); halo.position.set(0, -6, 9.6); g.add(halo);
    const halo2 = new THREE.Mesh(new THREE.TorusGeometry(3.2, 0.08, 6, 64), glow); halo2.position.set(0, 9, 9.6); g.add(halo2);
    cones.push({ cone, cap });
  }
  own.push(coneG, capG, tweG, glow);

  return function update(t, dt, s) {
    for (const [d, k] of decks.entries()) {
      k.angle -= RPM * s.spin[d] * dt;
      k.platter.rotation.y = k.angle;
      // The arm rests on the record while it plays and lifts back to its rest when the deck is stopped.
      const play = s.spin[d] > 0.5 ? 1 : 0;
      k.arm.rotation.y = lerp(k.arm.rotation.y, play ? -0.42 : -0.06, 1 - Math.exp(-dt * 4));
      k.arm.position.y = 3.1 + (1 - play) * 0.25;
    }
    // The cones move out on the kick and settle back before the next one.
    const push = kick(t, 9) * 0.9, hz = Math.sin(t * 2 * Math.PI * 41) * 0.04 * kick(t, 4);
    for (const c of cones) { c.cone.position.z = push + hz; c.cap.position.z = push + hz; }
    glow.opacity = 0.22 + 0.6 * kick(t, 6);
  };
}

// The hub's shots: the desk, deck A's record, the mixer from above, a speaker, the analyser wall. Each holds four bars,
// moving slowly; the move to the next starts on a bar's downbeat and lands two beats later.
const SHOTS = [
  { p: [-16, 6.4, 19], t: [-1, 0, 1.5], fov: 28, drift: [1.2, 0, -0.8], focus: [24, 15, 0.007] },
  { p: [-22, 6.8, 13], t: [-40, 1.4, -2], fov: 30, drift: [-1.4, -0.3, -0.6], focus: [22, 10, 0.009] },
  { p: [-3, 30, 14], t: [-1.5, 0, -3.5], fov: 36, drift: [1.6, -1, 0], focus: [33, 18, 0.006] },
  { p: [-47, 17, 16], t: [-71, 13, -20], fov: 30, drift: [1.5, 0.3, -1.5], focus: [44, 20, 0.007] },
  { p: [9, 2.6, 9], t: [-3, 13, -31], fov: 42, drift: [-2.2, 0.4, 0], focus: [42, 20, 0.006] },
];
const BARS = 4, MOVE = 2; // bars a shot holds; beats a move takes
const T = new THREE.Vector3(), A = new THREE.Vector3(), B = new THREE.Vector3();
const shotAt = (sh, k, portrait, outP, outT) => {
  const pull = portrait ? 1.32 : 1;
  outT.set(...sh.t);
  outP.set(sh.p[0] + sh.drift[0] * k, sh.p[1] + sh.drift[1] * k, sh.p[2] + sh.drift[2] * k);
  outP.sub(outT).multiplyScalar(pull).add(outT);
};
// Camera for the hub at time t: writes the position and target, returns fov and focus.
export function hubShot(t, portrait, outP, outT) {
  const b = beats(t), per = BARS * 4, n = Math.floor(b / per), x = b - n * per;
  const cur = SHOTS[n % SHOTS.length], prev = SHOTS[(n + SHOTS.length - 1) % SHOTS.length];
  const m = ease(x / MOVE);
  shotAt(prev, 1, portrait, A, T); const pt = T.clone();
  shotAt(cur, x / per, portrait, B, T);
  outP.lerpVectors(A, B, m); outT.lerpVectors(pt, T, m);
  const fov = lerp(prev.fov, cur.fov, m) + (portrait ? 8 : 0);
  return { fov, focus: [0, 1, 2].map((i) => lerp(prev.focus[i], cur.focus[i], m)) };
}
