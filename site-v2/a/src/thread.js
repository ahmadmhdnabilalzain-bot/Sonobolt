// The data, out of the disc. Lit points that start on the surface, pull out into one straight line,
// move into the running order, close up into the finished mix and end as the mark.
// Two hairline ribbons of real bars do one thing: meet on a real downbeat.
// Everything is positioned from film-data.json; random numbers only choose where a point sits in the shape.
import * as THREE from 'three';
import data from './film-data.json';

const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
const rgba = (n, bands) => {
  const px = new Uint8Array(n * 4);
  const [l, m, h] = bands.map(bytes);
  for (let i = 0; i < n; i++) px.set([l[i], m[i], h[i], 255], i * 4);
  const t = new THREE.DataTexture(px, n, 1, THREE.RGBAFormat, THREE.UnsignedByteType);
  t.magFilter = t.minFilter = THREE.LinearFilter;
  t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
  t.needsUpdate = true;
  return t;
};

/* The real set: ten tracks as delivered, their widths their real lengths. */
const SEPS = [0, ...data.set.seps, 1];
const TRACKS = 10;
const WIDTH = Array.from({ length: TRACKS }, (_, i) => SEPS[i + 1] - SEPS[i]);
const ORDER = data.run.order; // ORDER[rank] = delivered index
const RANK = ORDER.reduce((a, d, r) => { a[d] = r; return a; }, []);
const FILE_ORDER = Array.from({ length: TRACKS }, (_, i) => i);
// Where the phone took over and the track stopped. A picture of skipping, so these are chosen, not measured.
const CUT = [0.62, 0.18, 0.41, 0.27, 0.74, 0.33, 0.52, 0.22, 0.6, 0.38];

function slots(order, gap) {
  const inner = 1 - gap * (TRACKS - 1);
  const x = [];
  let at = 0;
  for (const d of order) { x[d] = at; at += WIDTH[d] * inner + gap; }
  return { x, k: inner };
}

/* The mark as dot sites: the symbol's own geometry (docs/brand/kit/src/symbol.svg), a matrix inside and its true outline. */
const GRID = 92;
function inTop(x, y) {
  if (x > 60 || x < 12 || Math.hypot(x - 60, y - 48) > 48) return false;
  return y <= (x < 36 ? 48 - (x - 12) / 6 : 44 + (x - 36) / 12);
}
function markSites() {
  const sites = [];
  const add = (x, y) => sites.push((x - 48) / 48, (48 - y) / 48);
  const pitch = 96 / GRID;
  for (let y = pitch / 2; y < 96; y += pitch) {
    for (let x = pitch / 2; x < 96; x += pitch) if (inTop(x, y) || inTop(96 - x, 96 - y)) add(x, y);
  }
  // The outline, walked point by point, so the edge is the symbol's edge and never a staircase.
  const arc = [];
  for (let i = 0; i <= 64; i++) { const t = (i / 64) * Math.PI * 0.5; arc.push([60 - 48 * Math.sin(t), 48 - 48 * Math.cos(t)]); }
  const pts = [...arc, [36, 44], [60, 46]];
  for (let i = 0; i < pts.length; i++) {
    const [a, b] = [pts[i], pts[(i + 1) % pts.length]];
    const n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / (pitch * 0.5)));
    for (let k = 0; k < n; k++) {
      const x = a[0] + ((b[0] - a[0]) * k) / n;
      const y = a[1] + ((b[1] - a[1]) * k) / n;
      add(x, y);
      add(96 - x, 96 - y);
    }
  }
  return new Float32Array(sites);
}

const PV = /* glsl */ `
precision highp float; precision highp int;
in vec3 position; in vec2 aMark; in vec2 aTrk;
uniform sampler2D tSet, tRun;
uniform mat4 uDeckVP; uniform mat3 uRot;
uniform float uTrkX[10], uTrkW[10], uTrkL[10], uTrkCut[10], uTrkLift[10], uTrkZ[10];
uniform float uAspect, uAmp, uSpan, uZoom, uPersp, uAngle, uSpin, uTwist, uUnroll, uClosed, uHead, uHeadA, uScanK, uDim, uGain, uPx, uMark, uMarkS, uMarkPx, uMarkL, uNorm;
uniform vec2 uShift, uMarkC;
out float vL;
const float TAU = 6.28318530718;
void main() {
  float col = position.x, v = position.y, b = position.z;
  float head = step(aTrk.x, -0.5);
  int t = int(max(aTrk.x, 0.0));
  float fr = aTrk.y;

  vec3 bands = mix(textureLod(tSet, vec2(col, 0.5), 0.0).rgb, textureLod(tRun, vec2(col, 0.5), 0.0).rgb, uClosed);
  float e = b < 0.5 ? bands.r : b < 0.8 ? bands.g : bands.b;
  float scale = b < 0.5 ? 1.0 : b < 0.8 ? 0.66 : 0.4;

  float x = mix(uTrkX[t] + fr * uTrkW[t], col, uClosed);
  if (head > 0.5) x = uHead;
  float r = head > 0.5 ? uAmp * 1.12 : uAmp * (0.018 + e * scale);
  float th = v * TAU + uSpin + x * uTwist;
  vec3 p = vec3((x - 0.5) * 2.0 * uSpan, r * sin(th), r * cos(th));
  if (head < 0.5) { p.y += uTrkLift[t] * (1.0 - uClosed); p.z += uTrkZ[t] * (1.0 - uClosed); }

  vec3 q = uRot * p;
  float w = max(0.15, 1.0 - q.z * uPersp);
  vec2 ndc = vec2(q.x / uAspect, q.y) * uZoom / w + uShift;

  // From the surface: each ring of the set slides off along its own moment in time.
  float stag = col * 0.55 + fract(v * 7.0) * 0.08;
  float kOut = smoothstep(stag, stag + 0.45, uUnroll);
  float th0 = v * TAU + uAngle;
  float rad = 0.72 + (1.0 - col) * 1.04;
  vec4 w0 = uDeckVP * vec4(rad * cos(th0), 0.446, rad * sin(th0), 1.0);
  vec2 nd0 = w0.xy / max(w0.w, 0.01);
  if (head < 0.5) ndc = mix(nd0, ndc, kOut);

  // Light: the music's own loudness, the near side of the tube brighter.
  float light = (0.06 + 1.1 * e * e) * (b < 0.5 ? 0.62 : b < 0.8 ? 0.85 : 1.15);
  light *= 0.42 + 0.58 * (0.5 + 0.5 * cos(th));
  if (head < 0.5) {
    light *= uTrkL[t] * mix(0.1, 1.0, smoothstep(uTrkCut[t], uTrkCut[t] - 0.004, fr));
    float lit = mix(1.0, smoothstep(uHead + 0.002, uHead - 0.002, x), uScanK);
    light *= mix(uDim, 1.0, lit);
    float d = (x - uHead) / 0.006;
    light *= 1.0 + 2.2 * uHeadA * exp(-d * d);
    light *= mix(smoothstep(0.3, 0.7, w0.w), 1.0, kOut);
  } else {
    light = 1.1 * uHeadA * (0.7 + 0.3 * cos(th));
  }
  light *= uGain * uNorm;
  gl_PointSize = clamp(uPx / w, 1.0, 7.0);

  // The mark: every point goes home to a site in the symbol, lit by the mix at that height.
  if (uMark > 0.0) {
    float st = col * 0.5;
    float k = smoothstep(st, st + 0.5, uMark);
    k = k * k * (3.0 - 2.0 * k);
    vec2 sn = uMarkC + aMark * vec2(uMarkS / uAspect, uMarkS);
    ndc = mix(ndc, sn, k);
    // Inside the mark, the finished mix's own shape: its first bar at the left edge, its last at the right.
    vec3 rw = textureLod(tRun, vec2(aMark.x * 0.5 + 0.5, 0.5), 0.0).rgb;
    float inside = smoothstep(0.02, -0.02, abs(aMark.y) - (0.08 + 0.88 * rw.r));
    float lm = uMarkL * uNorm * uNorm * mix(0.6, 1.25, inside);
    light = mix(light, lm * (1.0 - head), k);
    gl_PointSize = mix(gl_PointSize, uMarkPx, k);
  }
  vL = light;
  gl_Position = vec4(ndc, 0.0, 1.0);
}`;

const PF = /* glsl */ `
precision highp float;
in float vL; out vec4 o;
void main() {
  vec2 d = gl_PointCoord - 0.5;
  o = vec4(vec3(vL * smoothstep(0.25, 0.14, dot(d, d))), 1.0);
}`;

/* Two ribbons of hairlines: eight real bars of each of two songs, at their real tempos. */
const HV = /* glsl */ `
precision highp float; precision highp int;
in vec3 position;
uniform sampler2D tPair; uniform mat3 uRot;
uniform float uAspect, uAmp, uFar, uTip, uLamA, uLamB, uPhaseA, uPhaseB, uFuse, uShock, uShockA, uT, uTwist, uGain, uZoom, uPersp;
uniform vec2 uShift;
out float vL;
const float TAU = 6.28318530718;
float R(uint i, uint k) { uint x = i * 1664525u + k * 2654435769u + 1013904223u; x ^= x >> 15; x *= 2246822519u; x ^= x >> 13; x *= 3266489917u; x ^= x >> 16; return float(x) / 4294967295.0; }
void main() {
  uint id = uint(gl_InstanceID);
  float t = position.x;
  float side = (id & 1u) == 0u ? -1.0 : 1.0;
  float r0 = R(id, 0u), r1 = R(id, 1u), r2 = R(id, 2u), r3 = R(id, 3u);
  uint band = (id >> 1) % 3u;
  float s = side * mix(uFar, uTip, t);
  float lam = side < 0.0 ? uLamA : uLamB;
  // Sampled at the music's own place. Column 0 of the data is a real downbeat.
  float beat = s / lam + (side < 0.0 ? uPhaseA : uPhaseB) + (r3 - 0.5) * 0.05;
  vec3 w = textureLod(tPair, vec2(fract(beat / 32.0), side < 0.0 ? 0.25 : 0.75), 2.4).rgb;
  float e = band == 0u ? w.r : band == 1u ? w.g : w.b;
  float scale = band == 0u ? 1.0 : band == 1u ? 0.66 : 0.4;
  float r = uAmp * (0.03 + e * scale);
  float th = fract(float(id >> 1) * 0.61803398875) * TAU + s * uTwist + uT * 0.06 * side;
  vec3 p = vec3(s, r * sin(th), r * cos(th));
  float sd = abs(s) - uShock;
  float shock = uShockA * exp(-sd * sd * 22.0);
  p.yz *= 1.0 + shock * 0.5;
  vec3 q = uRot * p;
  float pw = max(0.15, 1.0 - q.z * uPersp);
  vec2 ndc = vec2(q.x / uAspect, q.y) * uZoom / pw + uShift;
  // Frayed where the song ends, until the two are one.
  float tEnd = 1.0 - 0.34 * r1 * r1 * (1.0 - uFuse);
  float fade = smoothstep(tEnd, tEnd - 0.1, t) * smoothstep(0.0, 0.03, t);
  float toBar = abs(fract(beat / 4.0 + 0.5) - 0.5);
  float down = exp(-toBar * toBar * 900.0);
  float light = (0.1 + 2.0 * e * e * e) * (0.3 + 0.9 * r2 * r2 * r2 * r2);
  light *= 1.0 + 1.4 * down + shock * 2.0;
  light *= 0.4 + 0.6 * (0.5 + 0.5 * cos(th));
  vL = uGain * light * fade;
  gl_Position = vec4(ndc, 0.0, 1.0);
}`;

const HF = /* glsl */ `
precision highp float;
in float vL; out vec4 o;
void main() { o = vec4(vec3(vL), 1.0); }`;

const additive = (o) => new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, transparent: true, depthTest: false, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation, ...o });

const STATIONS = 640;
const RING = 234;
const POINTS = STATIONS * RING;
const SHUFFLE = 98317; // coprime with POINTS: any prefix is an even subset of the lattice, so a weaker device just draws fewer
const HEAD = 3000;
const STRANDS = 1100;
const STRAND_V = 260;
const DEG = Math.PI / 180;

const euler = new THREE.Euler();
const m4 = new THREE.Matrix4();
const rotInto = (m3, yaw, pitch, roll) => { euler.set(pitch * DEG, yaw * DEG, roll * DEG, 'ZXY'); m4.makeRotationFromEuler(euler); m3.setFromMatrix4(m4); };
const clamp01 = (x) => Math.min(1, Math.max(0, x));
const ss = (x) => { const k = clamp01(x); return k * k * (3 - 2 * k); };

export function buildThread() {
  const sites = markSites();
  const nSites = sites.length / 2;
  const total = HEAD + POINTS;
  const pos = new Float32Array(total * 3);
  const mark = new Float32Array(total * 2);
  const trk = new Float32Array(total * 2);
  // The scan's hoop first, then the lattice.
  for (let i = 0; i < HEAD; i++) {
    pos[i * 3 + 1] = i / HEAD;
    trk[i * 2] = -1;
  }
  for (let j = 0; j < POINTS; j++) {
    const i = HEAD + j;
    const n = (j * SHUFFLE) % POINTS;
    const st = Math.floor(n / RING);
    const c = (st + 0.5) / STATIONS;
    pos[i * 3] = c;
    pos[i * 3 + 1] = ((n % RING) + (st % 2) * 0.5) / RING;
    pos[i * 3 + 2] = [0.25, 0.65, 0.9][st % 3]; // the rings take turns: low, mid, high
    let t = 0;
    while (t < TRACKS - 1 && c >= SEPS[t + 1]) t++;
    trk[i * 2] = t;
    trk[i * 2 + 1] = (c - SEPS[t]) / WIDTH[t];
    const s = ((j * 2654435769) >>> 0) % nSites;
    mark[i * 2] = sites[s * 2];
    mark[i * 2 + 1] = sites[s * 2 + 1];
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('aMark', new THREE.BufferAttribute(mark, 2));
  g.setAttribute('aTrk', new THREE.BufferAttribute(trk, 2));

  const U = {
    tSet: { value: rgba(data.set.n, [data.set.low, data.set.mid, data.set.high]) },
    tRun: { value: rgba(data.run.n, [data.run.low, data.run.mid, data.run.high]) },
    uDeckVP: { value: new THREE.Matrix4() }, uRot: { value: new THREE.Matrix3() },
    uTrkX: { value: new Float32Array(TRACKS) }, uTrkW: { value: new Float32Array(TRACKS) }, uTrkL: { value: new Float32Array(TRACKS) }, uTrkCut: { value: new Float32Array(TRACKS) }, uTrkLift: { value: new Float32Array(TRACKS) }, uTrkZ: { value: new Float32Array(TRACKS) },
    uAspect: { value: 1 }, uAmp: { value: 0.2 }, uSpan: { value: 1 }, uZoom: { value: 1 }, uPersp: { value: 0.5 }, uAngle: { value: 0 }, uSpin: { value: 0 }, uTwist: { value: 0 }, uUnroll: { value: 0 }, uClosed: { value: 0 }, uHead: { value: 0 }, uHeadA: { value: 0 }, uScanK: { value: 0 }, uDim: { value: 1 }, uGain: { value: 1 }, uPx: { value: 1.5 }, uMark: { value: 0 }, uMarkS: { value: 0.4 }, uMarkPx: { value: 3 }, uMarkL: { value: 0.2 }, uShift: { value: new THREE.Vector2() }, uMarkC: { value: new THREE.Vector2() }, uNorm: { value: 1 },
  };
  const points = new THREE.Points(g, additive({ vertexShader: PV, fragmentShader: PF, uniforms: U }));
  points.frustumCulled = false;
  points.renderOrder = 5;
  points.visible = false;

  // Hairlines: one strip per strand, every vertex computed from its instance.
  const hg = new THREE.InstancedBufferGeometry();
  const hv = new Float32Array(STRAND_V * 3);
  for (let i = 0; i < STRAND_V; i++) hv[i * 3] = i / (STRAND_V - 1);
  hg.setAttribute('position', new THREE.BufferAttribute(hv, 3));
  hg.instanceCount = STRANDS;
  const pair = new Uint8Array(data.pair.n * 16 * 4);
  [data.pair.a, data.pair.b].forEach((song, row) => {
    const [l, m, h] = [bytes(song.low), bytes(song.mid), bytes(song.high)];
    for (let y = 0; y < 8; y++) for (let i = 0; i < data.pair.n; i++) pair.set([l[i], m[i], h[i], 255], ((row * 8 + y) * data.pair.n + i) * 4);
  });
  const tPair = new THREE.DataTexture(pair, data.pair.n, 16, THREE.RGBAFormat, THREE.UnsignedByteType);
  tPair.magFilter = THREE.LinearFilter;
  tPair.minFilter = THREE.LinearMipmapLinearFilter;
  tPair.generateMipmaps = true;
  tPair.wrapS = THREE.RepeatWrapping;
  tPair.needsUpdate = true;
  const H = {
    tPair: { value: tPair }, uRot: { value: new THREE.Matrix3() }, uAspect: { value: 1 }, uAmp: { value: 0.3 }, uFar: { value: 3 }, uTip: { value: 0.4 }, uLamA: { value: 0.2 }, uLamB: { value: 0.2 }, uPhaseA: { value: 0 }, uPhaseB: { value: 0 }, uFuse: { value: 0 }, uShock: { value: 0 }, uShockA: { value: 0 }, uT: { value: 0 }, uTwist: { value: 1.2 }, uGain: { value: 0.05 }, uZoom: { value: 1 }, uPersp: { value: 0.35 }, uShift: { value: new THREE.Vector2() },
  };
  const hair = new THREE.Line(hg, additive({ vertexShader: HV, fragmentShader: HF, uniforms: H }));
  hair.frustumCulled = false;
  hair.renderOrder = 6;
  hair.visible = false;

  let hairNorm = 1;
  const box = { span: 1, amp: 0.2, x: 0, y: 0 };

  return {
    points,
    hair,
    /** Where the mark sits right now, in fractions of the canvas: centre, and full height. */
    markBox() { return { x: U.uMarkC.value.x * 0.5 + 0.5, y: 0.5 - U.uMarkC.value.y * 0.5, h: U.uMarkS.value }; },
    /** A share of the full count, for a weaker device. */
    density(k) {
      g.setDrawRange(0, HEAD + Math.round(POINTS * k));
      U.uNorm.value = Math.sqrt(1 / k);
      const h = Math.max(k, 0.3);
      hg.instanceCount = Math.round(STRANDS * h);
      hairNorm = 1 / h;
    },
    update(pose, { aspect, camera, angle, t, pxRatio, anchor, devW, devH }) {
      const on = pose.tA > 0.002;
      points.visible = on;
      if (on) {
        // The line's box: from the table, or from the layout's own measured space, so type and line can never meet.
        box.span = pose.span + pose.spanA * aspect; box.amp = pose.amp; box.x = pose.lx; box.y = pose.ly;
        const a = anchor?.(pose);
        if (a) { box.span += (a.span - box.span) * a.w; box.amp += (a.amp - box.amp) * a.w; box.x += (a.x - box.x) * a.w; box.y += (a.y - box.y) * a.w; }
        const dv = slots(FILE_ORDER, pose.gap);
        const rv = slots(ORDER, pose.gap);
        for (let d = 0; d < TRACKS; d++) {
          const rank = RANK[d];
          // The opening goes first and the rest follow it, each on its own arc.
          const o = ss(pose.order * 1.75 - rank * 0.075);
          const arc = Math.sin(o * Math.PI);
          U.uTrkX.value[d] = dv.x[d] + (rv.x[d] - dv.x[d]) * o;
          U.uTrkW.value[d] = WIDTH[d] * dv.k;
          U.uTrkLift.value[d] = arc * box.amp * 1.15 * (rv.x[d] > dv.x[d] ? 1 : -1);
          U.uTrkZ.value[d] = arc * box.amp * 0.5;
          U.uTrkCut.value[d] = 1 - pose.chop * (1 - CUT[d]);
          U.uTrkL.value[d] = 1 + pose.pick * (rank === 0 ? 0.45 : -0.8 * (1 - ss(pose.order * 1.75 - 0.2)));
        }
        U.uDeckVP.value.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
        U.uAspect.value = aspect;
        U.uAmp.value = box.amp;
        U.uSpan.value = box.span;
        U.uShift.value.set(box.x, box.y);
        rotInto(U.uRot.value, pose.yaw, pose.pitch, pose.roll);
        U.uZoom.value = pose.zoom;
        U.uPersp.value = pose.persp;
        U.uAngle.value = angle;
        U.uSpin.value = t * pose.tSpin;
        U.uTwist.value = pose.twist;
        U.uUnroll.value = pose.un * 1.45;
        U.uClosed.value = pose.closed;
        U.uHead.value = pose.head;
        U.uHeadA.value = pose.headA;
        U.uScanK.value = pose.scanK;
        U.uDim.value = pose.dim;
        U.uGain.value = pose.tA * pose.gain;
        U.uPx.value = pose.px * pxRatio;
        U.uMark.value = pose.mark;
        const pitch = Math.max(2, Math.round((pose.mS * devH) / GRID));
        const dot = Math.max(1, pitch - 1);
        const snap = (ndc, size) => { const px = ((ndc * 0.5 + 0.5) * size); const f = (dot % 2 ? 0.5 : 0) - (pitch % 2 ? 0.5 : 0); return ((Math.round(px - f) + f) / size - 0.5) * 2; };
        U.uMarkC.value.set(snap(pose.mX, devW), snap(pose.mY, devH));
        U.uMarkS.value = (pitch * GRID) / devH;
        U.uMarkPx.value = dot;
        U.uMarkL.value = pose.mL * (dot < 3 ? 2 : 1); // one-pixel dots on a short screen need the same total light
      }
      const hOn = pose.hA > 0.002;
      hair.visible = hOn;
      if (hOn) {
        const { a, b } = data.pair;
        const lock = pose.hLock;
        // Each ribbon's beats sit at its real spacing, until both share the real tempo they met at in the run.
        H.uLamA.value = (pose.hLam * data.meet) / (data.meet + (a.bpm - data.meet) * (1 - lock));
        H.uLamB.value = (pose.hLam * data.meet) / (data.meet + (b.bpm - data.meet) * (1 - lock));
        H.uPhaseA.value = (1 - lock) * pose.hSlip * (a.bpm / 60);
        H.uPhaseB.value = (1 - lock) * pose.hSlip * (b.bpm / 60);
        H.uTip.value = pose.hTip;
        H.uFar.value = Math.max(aspect * 1.3, 1.6) / Math.min(1, pose.hZoom);
        H.uFuse.value = pose.hFuse;
        H.uShock.value = pose.hShock * Math.max(aspect, 1) * 1.4;
        H.uShockA.value = pose.hShockA;
        H.uT.value = t;
        H.uTwist.value = pose.hTwist;
        H.uAspect.value = aspect;
        H.uAmp.value = pose.hAmp;
        H.uShift.value.set(pose.hX, pose.hY);
        H.uZoom.value = pose.hZoom;
        rotInto(H.uRot.value, pose.hYaw, pose.hPitch, pose.hRoll);
        H.uGain.value = pose.hA * pose.hGain * hairNorm;
      }
    },
  };
}
