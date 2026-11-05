// The zip: one WebGL2 forward pass to the default framebuffer. No post, no shadow map,
// no dynamic lights, no per-tooth JavaScript. Everything moves from one uniform set.
// Raw WebGL2 and not three.js: a tree-shaken three.js renderer alone is over the 110 KB engine budget,
// and this scene needs only instancing, seven draws and four small programs.
import { N as DATA_N, A, B, M } from '../zip-data.js';

const TEETH = 170; // per side
const PITCH = 1;
const b64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

// ---------------------------------------------------------------- shaders

const COMMON_VS = /* glsl */ `#version 300 es
precision highp float;
uniform mat4 uVP;
uniform vec2 uShift;
uniform float uFeed, uSlider, uApart, uLean, uSeamY, uLiftIn, uMScale, uSide, uFlare, uCut, uAmp;
uniform vec3 uTouch;
uniform sampler2D uData;

// The open sides leave the slider along a circular arc, then run straight.
// d is the arc length below the slider. Exact arc length, so teeth keep their spacing.
const float K = 0.058;
void spine(float y, float s, out vec3 p, out vec2 U, out vec2 T, out float d) {
  d = min(uSlider - y, uCut);
  y = uSlider - d;
  float e = max(d + 1.6, 0.0);
  float th0 = uFlare;
  float th = min(K * e, th0);
  float st = sin(th), ct = cos(th);
  float rest = e - th / K;
  float x = (1.0 - ct) / K + rest * sin(th0);
  float yy = -st / K - rest * cos(th0);
  float sep = 0.72 * smoothstep(-1.6, 1.8, d);
  float out_ = sep + x;
  p = vec3(s * out_, uSlider + 1.6 + yy, 0.0);
  if (e <= 0.0) p.y = y;
  // A live ribbon, not a ruler: the sides lift and fall gently as they leave.
  float wave = smoothstep(2.0, 16.0, d);
  p.z = wave * (0.55 * sin(d * 0.21 + s * 1.1) + 0.0035 * d * d);
  p.z -= 0.00035 * max(-d, 0.0) * max(-d, 0.0);
  // Lean with scroll speed. Decoration, may trail.
  float lean = uLean * smoothstep(0.0, 22.0, d) * s;
  p.x += lean * d * 0.035;
  // Arrival: the sides lift in from the bottom corners.
  float lift = uLiftIn * smoothstep(-2.0, 12.0, d);
  p.xy += vec2(s * 0.7, -1.0) * lift;
  U = vec2(-s * ct, -st);
  T = vec2(-s * st, ct);
}
float lookupW(float l, float s, float sym) {
  vec4 t = texture(uData, vec2((l + 0.5) / ${DATA_N}.0, 0.5));
  vec4 m = texture(uData, vec2((l * uMScale + 0.5) / ${DATA_N}.0, 0.5));
  float side = s < 0.0 ? t.r : t.g;
  return mix(side, m.b, sym);
}
`;

const TOOTH_VS = COMMON_VS + /* glsl */ `
in vec3 aPos; in vec3 aNor; in float aAO;
out vec3 vP; out vec3 vN; out float vAO; out float vOpen; out float vBase; out float vSeam;
void main() {
  float i = float(gl_InstanceID) - ${TEETH / 2}.0;
  float f = fract(uFeed);
  float y = i + f + (uSide > 0.0 ? 0.5 : 0.0);
  float l = i - floor(uFeed);
  float dd = uSlider - y;
  // Scene 4: this side arrives out of step until it locks.
  float off = uApart * 0.5 * smoothstep(-0.8, 1.2, dd) * (uSide > 0.0 ? 1.0 : 0.0);
  vec3 p; vec2 U, T; float d;
  spine(y + off, uSide, p, U, T, d);
  // The teeth that hit instead of entering.
  float rattle = uApart * (uSide > 0.0 ? 1.0 : 0.0) * exp(-max(d, 0.0) * 0.32) * 0.34 * (0.5 + 0.5 * sin(6.2832 * (y * 1.0)));
  p.xy += vec2(uSide, 0.0) * rattle;
  // Scene 5: past uSeamY the teeth widen until the gaps close and the seam is gone.
  float seam = smoothstep(uSeamY, uSeamY + 12.0, y);
  vec3 q = aPos;
  q.y = mix(q.y, sign(q.y) * 0.52, seam * smoothstep(0.0, 0.05, abs(q.y)));
  q.x = mix(q.x, q.x < -0.3 ? -0.98 : q.x > 0.1 ? 0.5 : q.x, seam);
  q.z *= 1.0 - 0.0015 * step(0.0, uSide) * seam;
  vec3 n = mix(aNor, normalize(aNor * vec3(0.3, 0.3, 1.0)), seam);
  // Touch: nearby teeth lift, in a short ripple.
  float t = (y - uTouch.x) / uTouch.y;
  float tl = uTouch.z * exp(-t * t);
  vec3 w = p + vec3(U * q.x + T * q.y, q.z + tl);
  vP = w;
  vN = vec3(U * n.x + T * n.y, n.z);
  vAO = aAO;
  vOpen = smoothstep(-1.5, 3.0, d);
  vBase = q.z;
  vSeam = seam;
  gl_Position = uVP * vec4(w, 1.0);
  gl_Position.xy += uShift * gl_Position.w;
}`;

const TAPE_VS = COMMON_VS + /* glsl */ `
in vec3 aR; // row index, across 0..1, lip 0/1
out vec3 vP; out vec3 vN; flat out float vD; out vec3 vTape; out float vOpen;
void main() {
  float f = fract(uFeed);
  float y = (aR.x * 0.5 - ${TEETH / 2}.0) + f + (uSide > 0.0 ? 0.5 : 0.0);
  float l = aR.x * 0.5 - ${TEETH / 2}.0 - floor(uFeed);
  float dd = uSlider - y;
  float off = uApart * 0.5 * smoothstep(-0.8, 1.2, dd) * (uSide > 0.0 ? 1.0 : 0.0);
  vec3 p; vec2 U, T; float d;
  spine(y + off, uSide, p, U, T, d);
  float sym = smoothstep(0.0, 8.0, y - uSlider);
  float loud = lookupW(l, uSide, sym);
  float W = 3.1 + 2.0 * loud * uAmp;
  float a = mix(0.02, W, aR.y);
  vec3 w = p + vec3(-U * a, -0.09 - 0.14 * aR.z);
  // Fabric rises a hair where the teeth grip it.
  w.z += 0.05 * smoothstep(1.5, 1.0, a);
  vP = w;
  vN = normalize(vec3(-U * (0.25 * sin(d * 0.21 + uSide * 1.1) * smoothstep(2.0, 16.0, d)) + vec2(0.0, 0.0), 1.0));
  vN = mix(vN, vec3(-U, 0.0), aR.z);
  vD = d;
  vTape = vec3(l, a, W);
  vOpen = smoothstep(-1.5, 3.0, d);
  gl_Position = uVP * vec4(w, 1.0);
  gl_Position.xy += uShift * gl_Position.w;
}`;

const RIGID_VS = /* glsl */ `#version 300 es
precision highp float;
uniform mat4 uVP; uniform mat4 uModel; uniform vec2 uShift;
in vec3 aPos; in vec3 aNor; in float aAO;
out vec3 vP; out vec3 vN; out float vAO; out float vOpen; out float vBase; out float vSeam;
void main() {
  vSeam = 0.0;
  vec4 w = uModel * vec4(aPos, 1.0);
  vP = w.xyz;
  vN = mat3(uModel) * aNor;
  vAO = aAO; vOpen = 0.0; vBase = 1.0;
  gl_Position = uVP * w;
  gl_Position.xy += uShift * gl_Position.w;
}`;

const LIGHT_FS = /* glsl */ `#version 300 es
precision highp float;
uniform vec3 uEye; uniform vec2 uLightC; uniform float uSweep, uFadeY, uFadeH, uFade, uRes;
uniform vec4 uSlRect; // slider centre, half size, for its contact shadow
uniform vec4 uTabRect; uniform vec2 uTabAxis;
uniform vec3 uSideA, uSideB;
const vec3 GROUND = vec3(0.04314, 0.04314, 0.04706);

float box(vec2 q, vec2 h, float s) {
  vec2 d = abs(q) - h;
  return (1.0 - smoothstep(-s, s, d.x)) * (1.0 - smoothstep(-s, s, d.y));
}
// One dark studio, computed and not sampled. Panels sit on a plane above the focus, so a highlight
// travels along the teeth as they rise, the way light moves on real metal.
vec3 studio(vec3 P, vec3 R, float rough) {
  vec3 c = vec3(0.0035, 0.0036, 0.004) + vec3(0.012) * max(R.y, 0.0);
  if (R.z > 0.02) {
    float t = (24.0 - P.z) / R.z;
    vec2 q = P.xy + R.xy * t - uLightC;
    float s = 0.25 + rough * t * 0.55;
    c += vec3(5.6, 5.55, 5.5) * box(q - vec2(-9.0, 13.0), vec2(13.0, 6.0), s);
    c += vec3(1.5) * box(q - vec2(15.0, 3.0), vec2(2.0, 22.0), s);
    c += vec3(0.5, 0.52, 0.56) * box(q - vec2(-2.0, -18.0), vec2(26.0, 5.0), s * 1.4);
    c += vec3(7.0) * box(q - vec2(uSweep, 6.0), vec2(1.8, 44.0), s);
  }
  // A long low strip, so chamfers and bevels catch one hard line.
  float low = smoothstep(0.62, 0.42, R.z) * smoothstep(0.0, 0.3, R.z);
  c += vec3(1.25) * low * smoothstep(-0.4, 0.5, -R.x * 0.7 + R.y);
  return c;
}
float shadowAt(vec2 p) {
  vec2 d = abs(p - uSlRect.xy) - uSlRect.zw;
  float a = 1.0 - smoothstep(-0.2, 1.3, max(d.x, d.y));
  vec2 q = p - uTabRect.xy - vec2(0.35, -0.5);
  q = vec2(q.x * uTabAxis.x - q.y * uTabAxis.y, q.x * uTabAxis.y + q.y * uTabAxis.x);
  vec2 e = abs(q) - uTabRect.zw;
  float b = 1.0 - smoothstep(-0.5, 1.6, max(e.x, e.y));
  return 1.0 - max(a * 0.86, b * 0.72);
}
vec3 finish(vec3 c, float noise) {
  c = c / (c + 0.72) * 1.42; // soft shoulder, so highlights hold their edge
  c = pow(max(c, vec3(0.0)), vec3(1.0 / 2.2));
  c += (noise - 0.5) / 255.0 * 1.6; // no post pass to dither for us
  float y = gl_FragCoord.y;
  float light = smoothstep(uFadeY - uFadeH, uFadeY, y);
  return mix(GROUND, c, light * uFade);
}
float ign(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
`;

const METAL_FS = LIGHT_FS + /* glsl */ `
uniform vec3 uF0; uniform float uRough, uUseSide, uSideNow, uSat;
in vec3 vP; in vec3 vN; in float vAO; in float vOpen; in float vBase; in float vSeam;
out vec4 o;
void main() {
  vec3 N = normalize(vN);
  vec3 V = normalize(uEye - vP);
  float fw = length(fwidth(N));
  float rough = clamp(mix(uRough, 0.62, vSeam) + fw * 0.55, 0.0, 1.0);
  vec3 R = reflect(-V, N);
  vec3 F0 = uF0;
  if (uUseSide > 0.5) F0 = mix(F0, uSideNow < 0.0 ? uSideA : uSideB, vOpen);
  float NV = max(dot(N, V), 0.0);
  F0 *= 1.0 - 0.35 * vSeam;
  vec3 F = F0 + (1.0 - F0) * pow(1.0 - NV, 5.0) * (1.0 - rough * 0.6);
  vec3 c = F * studio(vP, R, rough);
  // A breath of diffuse so anodised colour reads even out of the highlights.
  float dif = max(dot(N, normalize(vec3(-0.35, 0.5, 0.8))), 0.0);
  c += (uUseSide > 0.5 ? F0 * 0.085 : F0 * 0.05) * dif * dif;
  c *= vAO * mix(1.0, shadowAt(vP.xy), step(vBase, 0.9) * uUseSide);
  o = vec4(finish(c, ign(gl_FragCoord.xy)), 1.0);
}`;

const TAPE_FS = LIGHT_FS + /* glsl */ `
uniform float uSideNow;
in vec3 vP; in vec3 vN; flat in float vD; in vec3 vTape; in float vOpen;
out vec4 o;
void main() {
  float l = vTape.x, a = vTape.y, W = vTape.z;
  vec2 dl = vec2(fwidth(l), fwidth(a));
  float px = max(dl.x, dl.y);
  // Woven: fine warp and weft, fading out before it can alias.
  float wv = 1.0 - smoothstep(0.05, 0.16, px);
  float warp = sin(a * 31.0), weft = sin(l * 37.0);
  float cell = warp * weft;
  vec3 N = normalize(vN + vec3(0.32 * cos(a * 31.0) * weft, 0.32 * cos(l * 37.0) * warp, 0.0) * wv);
  vec3 V = normalize(uEye - vP);
  vec3 L = normalize(vec3(-0.45, 0.55, 0.72));
  float dif = max(dot(N, L), 0.0);
  float sheen = pow(1.0 - max(dot(N, V), 0.0), 3.0);
  vec3 cloth = vec3(0.0042, 0.0042, 0.0047) * (0.75 + 0.5 * cell * wv);
  // Falls off from the focus: the studio light is a pool, not a floodlight.
  float pool = 1.0 / (1.0 + dot(vP.xy - uLightC, vP.xy - uLightC) * 0.0024);
  vec3 c = cloth * (0.3 + 3.3 * dif * pool) + vec3(0.012) * sheen * pool;
  // A soft reflection of the key panel, faint on cloth.
  vec3 R = reflect(-V, N);
  if (R.z > 0.02) { vec2 kq = vP.xy + R.xy * (24.0 - vP.z) / R.z - uLightC; c += 0.024 * box(kq - vec2(-9.0, 13.0), vec2(13.0, 6.0), 9.0); }
  // Contact: the teeth darken the tape they sit on.
  float contact = smoothstep(0.76, 1.3, a);
  float tooth = 0.5 + 0.5 * cos(l * 6.2832);
  c *= mix(0.1 + 0.25 * tooth, 1.0, contact);
  // Outer edge: a cut edge, with one fine lit line of frayed thread.
  float ed = W - a;
  c += vec3(0.018) * (1.0 - smoothstep(0.0, 0.06 + px, ed)) * pool;
  // Stitching along the teeth.
  float st = smoothstep(0.1 + px, 0.05, abs(a - 1.42));
  float dash = smoothstep(0.1, 0.2, abs(fract(l * 2.5) - 0.5));
  float stWv = 1.0 - smoothstep(0.1, 0.34, px);
  c += vec3(0.022, 0.022, 0.024) * st * dash * stWv * pool * (0.55 + dif);
  c *= 1.0 - 0.35 * smoothstep(0.16 + px, 0.06, abs(a - 1.42)) * (1.0 - dash) * stWv;
  // Lit bars: one per beat, inside the tape and never past it. The song's real loudness.
  float b0 = 1.78, b1 = max(W - 0.3, b0 + 0.05);
  float along = abs(fract(l + 0.5) - 0.5);
  float halfW = max(0.024, dl.x * 0.52);
  float bar = 1.0 - smoothstep(halfW - dl.x * 0.5, halfW + dl.x * 0.5, along);
  bar *= smoothstep(b0 - dl.y, b0 + dl.y, a) * (1.0 - smoothstep(b1 - dl.y, b1 + dl.y, a));
  bar *= 0.72 + 0.28 * min(1.0, 0.024 / max(halfW, 0.0001));
  vec3 tint = mix(vec3(0.905), uSideNow < 0.0 ? uSideA : uSideB, vOpen);
  c = mix(c, tint * 1.05, bar * 0.92);
  c *= shadowAt(vP.xy);
  o = vec4(finish(c, ign(gl_FragCoord.xy)), 1.0);
}`;

const FLAT_FS = /* glsl */ `#version 300 es
precision mediump float;
uniform float uFade;
out vec4 o;
void main() { o = vec4(mix(vec3(0.04314, 0.04314, 0.04706), vec3(0.9569, 0.9569, 0.9490), uFade), 1.0); }`;

// ---------------------------------------------------------------- geometry

function grid(rings, closed, out) {
  // rings: array of arrays of [x,y,z,ao]; joined in order with quads.
  const base = out.p.length / 3;
  for (const r of rings) for (const v of r) { out.p.push(v[0], v[1], v[2]); out.a.push(v[3] === undefined ? 1 : v[3]); }
  const n = rings[0].length;
  for (let j = 0; j < rings.length - 1; j++) {
    for (let i = 0; i < (closed ? n : n - 1); i++) {
      const a = base + j * n + i, b = base + j * n + (i + 1) % n, c = a + n, d = b + n;
      out.i.push(a, b, d, a, d, c);
    }
  }
}
function fan(ring, apex, out) {
  const base = out.p.length / 3;
  out.p.push(apex[0], apex[1], apex[2]); out.a.push(apex[3] === undefined ? 1 : apex[3]);
  for (const v of ring) { out.p.push(v[0], v[1], v[2]); out.a.push(v[3] === undefined ? 1 : v[3]); }
  for (let i = 0; i < ring.length; i++) out.i.push(base, base + 1 + i, base + 1 + (i + 1) % ring.length);
}
function finishMesh(out, flip) {
  const p = out.p, idx = flip ? out.i.slice() : out.i, n = new Float32Array(p.length);
  if (flip) for (let i = 0; i < idx.length; i += 3) { const t = idx[i + 1]; idx[i + 1] = idx[i + 2]; idx[i + 2] = t; }
  for (let i = 0; i < idx.length; i += 3) {
    const a = idx[i] * 3, b = idx[i + 1] * 3, c = idx[i + 2] * 3;
    const ux = p[b] - p[a], uy = p[b + 1] - p[a + 1], uz = p[b + 2] - p[a + 2];
    const vx = p[c] - p[a], vy = p[c + 1] - p[a + 1], vz = p[c + 2] - p[a + 2];
    const x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
    for (const v of [a, b, c]) { n[v] += x; n[v + 1] += y; n[v + 2] += z; }
  }
  for (let i = 0; i < n.length; i += 3) {
    const l = Math.hypot(n[i], n[i + 1], n[i + 2]) || 1;
    n[i] /= l; n[i + 1] /= l; n[i + 2] /= l;
  }
  return { p: new Float32Array(p), n, a: new Float32Array(out.a), i: new Uint16Array(idx) };
}
function catmull(pts, per) {
  const out = [], m = pts.length;
  for (let i = 0; i < m; i++) {
    const p0 = pts[(i - 1 + m) % m], p1 = pts[i], p2 = pts[(i + 1) % m], p3 = pts[(i + 2) % m];
    for (let k = 0; k < per; k++) {
      const t = k / per, t2 = t * t, t3 = t2 * t;
      out.push([0, 1].map((j) => 0.5 * (2 * p1[j] + (p2[j] - p0[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (3 * p1[j] - p0[j] - 3 * p2[j] + p3[j]) * t3)));
    }
  }
  return out;
}

// A real metal scoop: wide tail clamped on the tape, a neck, a blunt head. Flat crown with a two-step
// chamfer, so each tooth catches one hard highlight. Short and dense, never a long thin stick.
function toothMesh() {
  const half = [[-0.98, 0.0], [-0.95, 0.27], [-0.82, 0.41], [-0.46, 0.425], [-0.36, 0.29], [-0.14, 0.245], [0.12, 0.24], [0.3, 0.2], [0.38, 0.11], [0.395, 0.0]];
  const closed = half.concat(half.slice(1, -1).reverse().map(([u, v]) => [u, -v]));
  const outline = catmull(closed.reverse(), 1).map((p, i, o) => p); // counter-clockwise in (u,v)
  const n = outline.length;
  const inward = outline.map((p, i) => {
    const q = outline[(i + 1) % n], r = outline[(i - 1 + n) % n];
    const tx = q[0] - r[0], ty = q[1] - r[1], l = Math.hypot(tx, ty) || 1;
    return [-ty / l, tx / l];
  });
  const stage = [[0, 0.0, 0.2], [0, 0.17, 0.6], [0.045, 0.245, 1], [0.115, 0.285, 1]];
  const rings = stage.map(([t, z, ao]) => outline.map((p, i) => [p[0] + inward[i][0] * t, p[1] + inward[i][1] * t, z, ao]));
  const m = { p: [], a: [], i: [] };
  grid(rings, true, m);
  // Crown: a shallow dome over a spine, smooth enough to hold one clean reflection.
  const last = rings[rings.length - 1], top = (rings.length - 1) * n;
  const spineU = [-0.68, -0.34, 0.0, 0.2];
  const base = m.p.length / 3;
  for (const u of spineU) { m.p.push(u, 0, 0.312); m.a.push(1); }
  const nearest = (u) => { let k = 0; for (let j = 1; j < spineU.length; j++) if (Math.abs(spineU[j] - u) < Math.abs(spineU[k] - u)) k = j; return k; };
  for (let i = 0; i < n; i++) {
    const k = nearest(last[i][0]), k2 = nearest(last[(i + 1) % n][0]);
    m.i.push(top + i, top + (i + 1) % n, base + k2);
    if (k !== k2) m.i.push(top + i, base + k2, base + k);
  }
  const mesh = finishMesh(m);
  for (let i = 0; i < mesh.p.length; i += 3) {
    if (mesh.p[i + 2] < 0.27) continue;
    const u = mesh.p[i], v = mesh.p[i + 1];
    const nx = (u + 0.28) * 0.34, ny = v * 0.72, l = Math.hypot(nx, ny, 1);
    mesh.n[i] = nx / l; mesh.n[i + 1] = ny / l; mesh.n[i + 2] = 1 / l;
  }
  return mesh;
}

function superRing(cy, w, h, zBase, n, power, ao) {
  // An arched section: flat underside hidden on the teeth, a soft shoulder on top.
  const r = [];
  for (let i = 0; i <= n; i++) {
    const a = Math.PI * (1 - i / n);
    const c = Math.cos(a), s = Math.sin(a);
    r.push([w * Math.sign(c) * Math.abs(c) ** (2 / power), cy, zBase + h * Math.abs(s) ** (2 / power), ao]);
  }
  return r;
}

// Satin black slider: narrow at the closed end, wide where the two sides enter. Rails, a raised
// spine and a bridge that the pull hangs from. Modelled lofts, no boxes.
function sliderMesh() {
  const m = { p: [], a: [], i: [] };
  const Y0 = -2.2, Y1 = 2.0, S = 18;
  const rings = [];
  for (let j = 0; j <= S; j++) {
    const t = j / S, y = Y0 + (Y1 - Y0) * t;
    const e = t * t * (3 - 2 * t);
    const w = 3.05 + (1.58 - 3.05) * e;
    const dome = 0.9 + 0.34 * Math.sin(Math.PI * Math.min(1, t * 1.15));
    const round = Math.min(1, Math.min(t, 1 - t) * 14);
    const ring = superRing(y, w * (0.965 + 0.035 * round), dome * (0.55 + 0.45 * Math.sqrt(round)), -0.06, 22, 3.2, 1);
    // Raised spine down the middle, the casting's backbone.
    for (const v of ring) {
      const u = v[0] / w;
      v[2] += 0.2 * Math.exp(-u * u * 14) * Math.sin(Math.PI * t) * round;
    }
    rings.push(ring);
  }
  grid(rings, false, m);
  // End caps. The mouth is dark inside.
  const cap = (ring, flip) => {
    const c = ring.reduce((a, v) => [a[0] + v[0], a[1] + v[1], a[2] + v[2]], [0, 0, 0]).map((x) => x / ring.length);
    const base = m.p.length / 3;
    m.p.push(c[0], c[1], -0.06); m.a.push(0.1);
    for (const v of ring) { m.p.push(v[0], v[1], v[2]); m.a.push(0.25); }
    for (let i = 0; i < ring.length - 1; i++) flip ? m.i.push(base, base + 2 + i, base + 1 + i) : m.i.push(base, base + 1 + i, base + 2 + i);
  };
  cap(rings[0], true);
  cap(rings[S], false);
  // The bridge: an arch standing on the spine.
  const B = 12, bridge = [];
  for (let j = 0; j <= B; j++) {
    const t = j / B, y = -1.05 + 2.1 * t;
    const arch = Math.sin(Math.PI * t) ** 0.55;
    const ring = superRing(y, 0.5 - 0.06 * Math.sin(Math.PI * t), 0.26, 1.0 + 1.0 * arch, 10, 3, 1);
    bridge.push(ring);
  }
  grid(bridge, false, m);
  return finishMesh(m);
}

function roundedRectRay(phi, cx, cy, hw, hh, r) {
  // Boundary of a rounded rectangle centred on (cx,cy), along a ray from the origin (inside it).
  let lo = 0, hi = 40;
  const dx = Math.cos(phi), dy = Math.sin(phi);
  for (let i = 0; i < 26; i++) {
    const m = (lo + hi) / 2;
    const qx = Math.abs(m * dx - cx) - hw + r, qy = Math.abs(m * dy - cy) - hh + r;
    const d = Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - r;
    if (d < 0) lo = m; else hi = m;
  }
  return [lo * dx, lo * dy];
}

// Pull tab. Plain, slightly long, a hole at the top as on a real zip pull. The origin is the pivot,
// inside the hole. The face is flat so the inlay can sit flush.
export const TAB = { w: 3.5, h: 8.8, topOver: 1.25 };
function tabMesh() {
  const m = { p: [], a: [], i: [] };
  const { w, h, topOver } = TAB;
  const hw = w / 2, cy = topOver - h / 2, hh = h / 2;
  const N = 64;
  const ring = (inset, z, ao, holeInset) => Array.from({ length: N }, (_, i) => {
    const phi = -((i / N) * Math.PI * 2);
    if (holeInset === undefined) {
      const p = roundedRectRay(phi, 0, cy, hw - inset, hh - inset, 0.58 - inset * 0.6);
      return [p[0], p[1], z, ao];
    }
    const p = roundedRectRay(phi, 0, 0.12, 0.74 + holeInset, 0.56 + holeInset, 0.22 + holeInset * 0.6);
    return [p[0], p[1], z, ao];
  });
  // Outside to face, then face in to the hole, then down the hole wall.
  const rings = [ring(0, -0.3, 0.55), ring(0, -0.06, 1), ring(0.05, 0.0, 1), ring(0.14, 0.05, 1), ring(0.14, 0.05, 1, 0.14), ring(0.0, 0.0, 1, 0.05), ring(0.0, -0.3, 0.3, 0)];
  // ring() with holeInset ignores inset; signature keeps the loft compact.
  grid(rings, true, m);
  return finishMesh(m, true);
}

// The Slit, exact path, solid, flat: M60 0 A48 48 0 0 0 12 48 L36 44 L60 46 Z M36 96 A48 48 0 0 0 84 48 L60 52 L36 50 Z
function slitMesh(scale, cx, cy, z) {
  const m = { p: [], a: [], i: [] };
  const toW = (x, y) => [(x - 48) * scale + cx, -(y - 48) * scale + cy, z];
  const arc = (ox, oy, a0, a1, n) => Array.from({ length: n + 1 }, (_, i) => {
    const a = a0 + (a1 - a0) * (i / n);
    return [ox + 48 * Math.cos(a), oy + 48 * Math.sin(a)];
  });
  const add = (apex, pts) => {
    const base = m.p.length / 3;
    for (const [x, y] of [apex, ...pts]) { const w = toW(x, y); m.p.push(w[0], w[1], w[2]); m.a.push(1); }
    for (let i = 0; i < pts.length - 1; i++) m.i.push(base, base + 1 + i, base + 2 + i);
  };
  // Star-shaped about each arc's start, so a fan is exact. Arc from (60,0) to (12,48), centre (60,48).
  add([60, 0], [...arc(60, 48, -Math.PI / 2, -Math.PI, 48).slice(1), [36, 44], [60, 46]]);
  add([36, 96], [...arc(36, 48, Math.PI / 2, 0, 48).slice(1), [60, 52], [36, 50]]);
  return finishMesh(m);
}

function tapeMesh() {
  const rows = TEETH * 2 + 1, cols = [0, 0.18, 0.4, 1, 1];
  const r = new Float32Array(rows * cols.length * 3), idx = [];
  let k = 0;
  for (let j = 0; j < rows; j++) for (let c = 0; c < cols.length; c++) { r[k++] = j; r[k++] = cols[c]; r[k++] = c === cols.length - 1 ? 1 : 0; }
  for (let j = 0; j < rows - 1; j++) for (let c = 0; c < cols.length - 1; c++) {
    const a = j * cols.length + c, b = a + 1, d = a + cols.length, e = d + 1;
    idx.push(a, d, e, a, e, b);
  }
  return { r, i: new Uint16Array(idx) };
}

// ---------------------------------------------------------------- matrices

const mul = (a, b) => {
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
    o[c * 4 + r] = a[r] * b[c * 4] + a[r + 4] * b[c * 4 + 1] + a[r + 8] * b[c * 4 + 2] + a[r + 12] * b[c * 4 + 3];
  }
  return o;
};
const rotX = (t) => { const c = Math.cos(t), s = Math.sin(t); return [1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]; };
const rotY = (t) => { const c = Math.cos(t), s = Math.sin(t); return [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]; };
const rotZ = (t) => { const c = Math.cos(t), s = Math.sin(t); return [c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]; };
const trans = (x, y, z) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1];
const persp = (fov, asp, n, f) => {
  const t = 1 / Math.tan(fov / 2);
  return [t / asp, 0, 0, 0, 0, t, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, (2 * f * n) / (n - f), 0];
};

// ---------------------------------------------------------------- engine

export function createZip(canvas, opts = {}) {
  const gl = canvas.getContext('webgl2', { antialias: true, alpha: false, depth: true, stencil: false, powerPreference: 'high-performance', preserveDrawingBuffer: !!opts.preserve, desynchronized: false });
  if (!gl) return null;

  const compile = (type, src) => {
    const s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  };
  const program = (vs, fs, attribs) => {
    const p = gl.createProgram();
    gl.attachShader(p, compile(gl.VERTEX_SHADER, vs));
    gl.attachShader(p, compile(gl.FRAGMENT_SHADER, fs));
    attribs.forEach((a, i) => gl.bindAttribLocation(p, i, a));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const u = {};
    const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const name = gl.getActiveUniform(p, i).name; u[name] = gl.getUniformLocation(p, name); }
    return { p, u };
  };
  const ATTRS = ['aPos', 'aNor', 'aAO'];
  const prog = {
    tooth: program(TOOTH_VS, METAL_FS, ATTRS),
    tape: program(TAPE_VS, TAPE_FS, ['aR']),
    rigid: program(RIGID_VS, METAL_FS, ATTRS),
    flat: program(RIGID_VS, FLAT_FS, ATTRS),
  };

  const vaoOf = (mesh) => {
    const v = gl.createVertexArray();
    gl.bindVertexArray(v);
    [[mesh.p, 3], [mesh.n, 3], [mesh.a, 1]].forEach(([d, size], i) => {
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, d, gl.STATIC_DRAW);
      gl.enableVertexAttribArray(i);
      gl.vertexAttribPointer(i, size, gl.FLOAT, false, 0, 0);
    });
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, mesh.i, gl.STATIC_DRAW);
    return { v, count: mesh.i.length };
  };
  const tooth = vaoOf(toothMesh());
  const slider = vaoOf(sliderMesh());
  const tab = vaoOf(tabMesh());
  const SL = 3.1 / 96;
  const slitCy = -TAB.h + TAB.topOver + TAB.w * 0.62 + 0.2;
  const slit = vaoOf(slitMesh(SL, 0, slitCy, 0.062));
  const tapeM = tapeMesh();
  const tapeV = gl.createVertexArray();
  gl.bindVertexArray(tapeV);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, tapeM.r, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, tapeM.i, gl.STATIC_DRAW);
  gl.bindVertexArray(null);

  // Loudness: one RGBA8 row. R side A, G side B, B the finished mix. Filtered, so the cut edge is continuous.
  const a = b64(A), bb = b64(B), mm = b64(M), px = new Uint8Array(DATA_N * 4);
  for (let i = 0; i < DATA_N; i++) { px[i * 4] = a[i]; px[i * 4 + 1] = bb[i]; px[i * 4 + 2] = mm[i]; px[i * 4 + 3] = 255; }
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, DATA_N, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, px);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

  gl.enable(gl.DEPTH_TEST);
  gl.enable(gl.CULL_FACE);
  gl.clearColor(0x0b / 255, 0x0b / 255, 0x0c / 255, 1);

  let w = 1, h = 1;
  const info = { calls: 0, tris: 0, w: 1, h: 1, dpr: 1 };
  const srgb = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  const hex = (c) => [srgb(((c >> 16) & 255) / 255), srgb(((c >> 8) & 255) / 255), srgb((c & 255) / 255)];
  const sideA = hex(opts.sideA ?? 0xe0915a), sideB = hex(opts.sideB ?? 0x6e9bf0);
  const timer = opts.gpuTimer ? gl.getExtension('EXT_disjoint_timer_query_webgl2') : null;
  let timerBusy = null, timerN = 0;

  function resize(cssW, cssH, dpr) {
    const nw = Math.round(cssW * dpr), nh = Math.round(cssH * dpr);
    if (nw === w && nh === h) return;
    w = nw; h = nh;
    canvas.width = w; canvas.height = h;
    info.w = w; info.h = h; info.dpr = dpr;
  }

  // st: dist, yaw, pitch, roll, tx, ty, shx, shy, fov, feed, slider, apart, lean, seamY, liftIn, mScale,
  // fade, fadeY, fadeH, sweep, touch[3], chatter, tabDrop, tabX, tabY, tabOn, fov, flare
  function render(st) {
    const q = timer && !timerBusy && (timerN++ % 20 === 0) ? gl.createQuery() : null;
    if (q) { gl.beginQuery(timer.TIME_ELAPSED_EXT, q); timerBusy = q; }
    const asp = w / h;
    const P = persp(st.fov, asp, 1, 900);
    const R = mul(mul(rotZ(st.roll), rotX(st.pitch)), rotY(st.yaw));
    const Vw = mul(trans(0, 0, -st.dist), mul(R, trans(-st.tx, -st.ty, 0)));
    const VP = mul(P, Vw);
    // Eye = focus + inverse rotation applied to +dist z.
    const eye = [st.tx + R[2] * st.dist, st.ty + R[6] * st.dist, R[10] * st.dist];
        gl.viewport(0, 0, w, h);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    info.calls = 0; info.tris = 0;
    const fadeY = (1 - st.fadeY) * h, fadeH = st.fadeH * h;
    const tabW = [st.chatter + st.tabX + R[1] * st.tabUp, st.slider + R[5] * st.tabUp, 1.72];

    const shared = (pg) => {
      gl.useProgram(pg.p);
      const u = pg.u;
      gl.uniformMatrix4fv(u.uVP, false, VP);
      gl.uniform2f(u.uShift, st.shx, st.shy);
      if (u.uFade) gl.uniform1f(u.uFade, st.fade);
      if (u.uEye) {
        gl.uniform3fv(u.uEye, eye);
        gl.uniform2f(u.uLightC, st.tx, st.ty);
        gl.uniform1f(u.uSweep, st.sweep);
        gl.uniform1f(u.uFadeY, fadeY);
        gl.uniform1f(u.uFadeH, fadeH);
        gl.uniform3fv(u.uSideA, sideA);
        gl.uniform3fv(u.uSideB, sideB);
        gl.uniform4f(u.uSlRect, st.chatter, st.slider, 3.0 * st.slOn, 2.1 * st.slOn);
        const c = R[0], s = R[4];
        const dn = TAB.h / 2 - TAB.topOver;
        gl.uniform4f(u.uTabRect, tabW[0] - R[1] * dn, tabW[1] - R[5] * dn, TAB.w / 2 * st.tabOn, TAB.h / 2 * st.tabOn);
        gl.uniform2f(u.uTabAxis, c, s);
      }
    };
    const dynamic = (pg, side) => {
      const u = pg.u;
      gl.uniform1f(u.uFeed, st.feed);
      gl.uniform1f(u.uSlider, st.slider);
      gl.uniform1f(u.uApart, st.apart);
      gl.uniform1f(u.uLean, st.lean);
      gl.uniform1f(u.uSeamY, st.seamY);
      gl.uniform1f(u.uLiftIn, st.liftIn);
      gl.uniform1f(u.uMScale, st.mScale);
      gl.uniform1f(u.uFlare, st.flare);
      gl.uniform1f(u.uCut, st.cut);
      gl.uniform1f(u.uAmp, st.amp);
      gl.uniform1f(u.uSide, side);
      gl.uniform3f(u.uTouch, st.touch[0], st.touch[1], st.touch[2]);
      if (u.uSideNow) gl.uniform1f(u.uSideNow, side);
    };

    // Front to back, so early depth rejects what the slider and tab hide.
    const rigid = prog.rigid;
    shared(rigid);
    gl.uniform1f(rigid.u.uUseSide, 0);
    gl.uniform1f(rigid.u.uSideNow, 1);
    gl.frontFace(gl.CCW);
    const yl = Math.hypot(R[1], R[5], 0.07), xl = Math.hypot(R[0], R[4]);
    const Yt = [R[1] / yl, R[5] / yl, -0.07 / yl], Xt = [R[0] / xl, R[4] / xl, 0];
    const Zt = [Xt[1] * Yt[2] - Xt[2] * Yt[1], Xt[2] * Yt[0] - Xt[0] * Yt[2], Xt[0] * Yt[1] - Xt[1] * Yt[0]];
    const camInv = [Xt[0], Xt[1], Xt[2], 0, Yt[0], Yt[1], Yt[2], 0, Zt[0], Zt[1], Zt[2], 0, 0, 0, 0, 1];
    const tabModel = st.tabOn > 0 ? mul(trans(tabW[0], tabW[1], tabW[2]), camInv) : null;
    if (tabModel) {
      gl.uniformMatrix4fv(rigid.u.uModel, false, tabModel);
      gl.uniform3f(rigid.u.uF0, 0.05, 0.05, 0.052);
      gl.uniform1f(rigid.u.uRough, 0.36);
      gl.bindVertexArray(tab.v);
      gl.drawElements(gl.TRIANGLES, tab.count, gl.UNSIGNED_SHORT, 0);
      info.calls++; info.tris += tab.count / 3;
    }
    if (st.slOn > 0) {
      gl.uniformMatrix4fv(rigid.u.uModel, false, trans(st.chatter, st.slider, 0.1));
      gl.uniform3f(rigid.u.uF0, 0.3, 0.3, 0.31);
      gl.uniform1f(rigid.u.uRough, 0.34);
      gl.bindVertexArray(slider.v);
      gl.drawElements(gl.TRIANGLES, slider.count, gl.UNSIGNED_SHORT, 0);
      info.calls++; info.tris += slider.count / 3;
    }

    const toothP = prog.tooth;
    shared(toothP);
    gl.uniform1f(toothP.u.uUseSide, 1);
    gl.uniform3f(toothP.u.uF0, 0.82, 0.82, 0.8);
    gl.uniform1f(toothP.u.uRough, 0.17);
    gl.bindVertexArray(tooth.v);
    for (const side of [-1, 1]) {
      dynamic(toothP, side);
      gl.frontFace(side < 0 ? gl.CCW : gl.CW);
      gl.drawElementsInstanced(gl.TRIANGLES, tooth.count, gl.UNSIGNED_SHORT, 0, TEETH);
      info.calls++; info.tris += (tooth.count / 3) * TEETH;
    }

    const tapeP = prog.tape;
    shared(tapeP);
    gl.bindVertexArray(tapeV);
    for (const side of [-1, 1]) {
      dynamic(tapeP, side);
      gl.frontFace(side < 0 ? gl.CCW : gl.CW);
      gl.drawElements(gl.TRIANGLES, tapeM.i.length, gl.UNSIGNED_SHORT, 0);
      info.calls++; info.tris += tapeM.i.length / 3;
    }

    if (tabModel) {
      // The inlay: flush, flat, the only thing here with no light on it.
      gl.frontFace(gl.CCW);
      const fl = prog.flat;
      gl.useProgram(fl.p);
      gl.uniformMatrix4fv(fl.u.uVP, false, VP);
      gl.uniform2f(fl.u.uShift, st.shx, st.shy);
      gl.uniformMatrix4fv(fl.u.uModel, false, tabModel);
      gl.uniform1f(fl.u.uFade, st.fade);
      gl.bindVertexArray(slit.v);
      gl.drawElements(gl.TRIANGLES, slit.count, gl.UNSIGNED_SHORT, 0);
      info.calls++; info.tris += slit.count / 3;
    }
    gl.bindVertexArray(null);
    if (q) gl.endQuery(timer.TIME_ELAPSED_EXT);
    if (timerBusy && gl.getQueryParameter(timerBusy, gl.QUERY_RESULT_AVAILABLE)) {
      if (!gl.getParameter(timer.GPU_DISJOINT_EXT)) info.gpuMs = +(gl.getQueryParameter(timerBusy, gl.QUERY_RESULT) / 1e6).toFixed(2);
      gl.deleteQuery(timerBusy);
      timerBusy = null;
    }
  }

  // Where a screen point meets the zip's plane, in zip space. Pointer events only, never per frame.
  function pick(ndcX, ndcY, st) {
    const asp = w / h, t = Math.tan(st.fov / 2);
    const vx = (ndcX - st.shx) * asp * t, vy = (ndcY - st.shy) * t;
    const R = mul(mul(rotZ(st.roll), rotX(st.pitch)), rotY(st.yaw));
    const dir = [R[0] * vx + R[1] * vy - R[2], R[4] * vx + R[5] * vy - R[6], R[8] * vx + R[9] * vy - R[10]];
    const eye = [st.tx + R[2] * st.dist, st.ty + R[6] * st.dist, R[10] * st.dist];
    const k = -eye[2] / dir[2];
    return [eye[0] + dir[0] * k, eye[1] + dir[1] * k];
  }

  return { gl, render, resize, pick, info, canvas, lost: () => gl.isContextLost() };
}
