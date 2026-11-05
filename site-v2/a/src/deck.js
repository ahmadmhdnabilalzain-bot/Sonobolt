// The object: an obsidian and machined-metal deck. All geometry and materials are procedural.
// Every line of light on it is read from real analysis data (film-data.json), not noise.
import * as THREE from 'three';
import data from './film-data.json';

const TAU = Math.PI * 2;
const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

function tex(w, h, rgba) {
  const t = new THREE.DataTexture(rgba, w, h, THREE.RGBAFormat, THREE.UnsignedByteType);
  t.magFilter = t.minFilter = THREE.LinearFilter;
  t.wrapS = THREE.RepeatWrapping;
  t.wrapT = THREE.ClampToEdgeWrapping;
  t.needsUpdate = true;
  return t;
}

function setTexture() {
  const { n, seps } = data.set;
  const [l, m, h] = [bytes(data.set.low), bytes(data.set.mid), bytes(data.set.high)];
  const a = new Uint8Array(n * 4);
  for (let i = 0; i < n; i++) {
    const x = i / n;
    const gap = seps.some((s) => Math.abs(s - x) < 3 / n) ? 255 : 0;
    a.set([l[i], m[i], h[i], gap], i * 4);
  }
  return tex(n, 1, a);
}

function pairTexture() {
  const { n, a, b } = data.pair;
  const px = new Uint8Array(n * 2 * 4);
  [a, b].forEach((song, row) => {
    const [l, m, h] = [bytes(song.low), bytes(song.mid), bytes(song.high)];
    for (let i = 0; i < n; i++) px.set([l[i], m[i], h[i], 255], (row * n + i) * 4);
  });
  return tex(n, 2, px);
}

function layerTexture() {
  const { n } = data.layers;
  const [v, o, b, d] = ['vocals', 'other', 'bass', 'drums'].map((k) => bytes(data.layers[k]));
  const px = new Uint8Array(n * 4);
  for (let i = 0; i < n; i++) px.set([v[i], o[i], b[i], d[i]], i * 4);
  return tex(n, 1, px);
}

export const beatsPerRev = data.pair.a.beats.length;
const pulseSteps = bytes(data.pulse.steps);
const stepDur = (60 / data.pulse.bpm) * 0.25;
const slipRate = ((data.pair.a.bpm - data.pair.b.bpm) / 60) / beatsPerRev; // real tempo gap, in revolutions a second

/** Level of the real drum part at time t, 0 to 1. */
export function drumLevel(t) {
  const n = pulseSteps.length;
  const f = t / stepDur;
  const i = Math.floor(f);
  const a = pulseSteps[((i % n) + n) % n] / 255;
  return a * (1 - 0.35 * (f - i));
}

/* ---------- geometry ---------- */

// A closed outline: base point, outward normal. Lathe outlines sit at the origin with radial normals.
function circleOutline(n) {
  const o = [];
  for (let i = 0; i < n; i++) {
    const t = (i / n) * TAU;
    o.push({ x: 0, z: 0, nx: Math.cos(t), nz: Math.sin(t) });
  }
  return o;
}

// Superellipse, resampled by arc length: continuous-curvature corners catch highlights without a break.
function squircleOutline(half, e, n) {
  const raw = [];
  const M = n * 8;
  for (let i = 0; i < M; i++) {
    const t = (i / M) * TAU;
    const c = Math.cos(t);
    const s = Math.sin(t);
    raw.push([half * Math.sign(c) * Math.abs(c) ** (2 / e), half * Math.sign(s) * Math.abs(s) ** (2 / e)]);
  }
  const lens = [0];
  for (let i = 1; i <= M; i++) {
    const [a, b] = [raw[i - 1], raw[i % M]];
    lens.push(lens[i - 1] + Math.hypot(b[0] - a[0], b[1] - a[1]));
  }
  const pts = [];
  let k = 0;
  for (let i = 0; i < n; i++) {
    const d = (i / n) * lens[M];
    while (lens[k + 1] < d) k++;
    const f = (d - lens[k]) / (lens[k + 1] - lens[k]);
    const [a, b] = [raw[k], raw[(k + 1) % M]];
    pts.push([a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]);
  }
  return pts.map((p, i) => {
    const [a, b] = [pts[(i - 1 + n) % n], pts[(i + 1) % n]];
    const tx = b[0] - a[0];
    const tz = b[1] - a[1];
    const l = Math.hypot(tx, tz);
    return { x: p[0], z: p[1], nx: tz / l, nz: -tx / l };
  });
}

// Sweeps polylines of [offset, y] along an outline. Normals are smooth inside a polyline, hard between them.
function sweep(outline, polylines) {
  const pos = [];
  const nor = [];
  const tan = [];
  const idx = [];
  const N = outline.length;
  let base = 0;
  for (const line of polylines) {
    const prof = [];
    for (let j = 0; j < line.length; j++) {
      const [a, b] = [line[Math.max(0, j - 1)], line[Math.min(line.length - 1, j + 1)]];
      const dr = b[0] - a[0];
      const dy = b[1] - a[1];
      const l = Math.hypot(dr, dy) || 1;
      prof.push({ o: line[j][0], y: line[j][1], nr: dy / l, ny: -dr / l });
    }
    for (let i = 0; i <= N; i++) {
      const p = outline[i % N];
      for (const q of prof) {
        pos.push(p.x + p.nx * q.o, q.y, p.z + p.nz * q.o);
        nor.push(p.nx * q.nr, q.ny, p.nz * q.nr);
        tan.push(-p.nz, 0, p.nx, 1);
      }
    }
    const m = line.length;
    for (let i = 0; i < N; i++) {
      for (let j = 0; j < m - 1; j++) {
        const a = base + i * m + j;
        const b = base + (i + 1) * m + j;
        const c = a + 1;
        const d = b + 1;
        idx.push(a, c, d, a, d, b);
      }
    }
    base += (N + 1) * m;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('tangent', new THREE.Float32BufferAttribute(tan, 4));
  g.setIndex(idx);
  return g;
}

const lathe = (lines, n = 192) => sweep(circleOutline(n), lines);

/* ---------- shader patching ---------- */

export const F = {
  uSig: { value: 0 },
  uLock: { value: 0 },
  uSlip: { value: 0 },
  uScan: { value: 1.78 },
  uScanA: { value: 0 },
  uPick: { value: 0 },
  uLayers: { value: 0 },
  uHeadA: { value: 0 },
  uHeadB: { value: 0 },
  tSet: { value: null },
  tPair: { value: null },
  tLayers: { value: null },
};

const COMMON = /* glsl */ `
  #define TAU 6.28318530718
  varying vec3 vObj;
  varying vec3 vRadV;
  uniform float uSig, uLock, uSlip, uScan, uScanA, uPick, uLayers, uHeadA, uHeadB;
  const float FIRST_END = ${data.set.seps[0].toFixed(4)};
  uniform sampler2D tSet, tPair, tLayers;
  float aaBand(float x, float a, float b, float w) { return smoothstep(a - w, a + w, x) * (1.0 - smoothstep(b - w, b + w, x)); }
`;

const R0 = 1.76; // outer edge of the grooves
const R1 = 0.72; // inner edge

// Spun-metal platter top. Its rings are the real loudness of a ten-track set, cut like a record.
const CAP = /* glsl */ `
  float r = length(vObj.xz);
  float u = atan(vObj.z, vObj.x) / TAU + 0.5;
  float pw = max(fwidth(r), 1e-5);
  float gt = clamp((r - ${R1.toFixed(3)}) / ${(R0 - R1).toFixed(3)}, 0.0, 1.0);
  float inBand = aaBand(r, ${R1.toFixed(3)}, ${R0.toFixed(3)}, pw);
  vec4 setv = texture2D(tSet, vec2(1.0 - gt, 0.5));
  float loud = dot(setv.rgb, vec3(0.5, 0.35, 0.15));
  float land = setv.a;
  float sp = 0.0088;
  float gph = r / sp;
  float lod = 1.0 - smoothstep(0.2, 0.55, pw / sp);
  float s = sin(TAU * gph);
  float tilt = 0.3 * lod * inBand * (1.0 - land) * (0.35 + 0.65 * loud) * s;
  float rough = mix(0.3, mix(0.26, 0.5, loud), inBand);
  rough = mix(rough, 0.16, land * inBand);
  float tone = 1.0 - inBand * (1.0 - land) * 0.62 * loud;
  // Index marks around the edge: they show the rotation.
  float tick = aaBand(r, 1.805, 1.835, pw) * smoothstep(0.42, 0.40, abs(fract(u * 180.0) - 0.5));
  tone *= 1.0 - 0.85 * tick;

  // Two rings of light: eight real bars of each of two songs, as a circular waveform of fine bars.
  vec3 sig = vec3(0.0);
  if (uSig > 0.001 || uScanA > 0.001 || uPick > 0.001) {
    float lineFull = smoothstep(0.46, 0.12, abs(fract(gph) - 0.5));
    float line = mix(0.34, lineFull, lod);
    if (uSig > 0.001) {
      float wr = 0.0;
      float beats = ${beatsPerRev.toFixed(1)};
      float aw = max(fwidth(u * beats), 1e-4);
      for (int k = 0; k < 2; k++) {
        float ra = k == 0 ? 1.34 : 0.96;
        float rb = k == 0 ? 1.70 : 1.28;
        float x = (r - ra) / (rb - ra);
        if (x < 0.0 || x > 1.0) continue;
        float uu = k == 0 ? u : u + uSlip;
        float slats = 720.0;
        float sc = uu * slats;
        float scw = max(fwidth(sc), 1e-4);
        float slat = mix(smoothstep(0.1 + scw, 0.1, abs(fract(sc) - 0.5)), 0.2, smoothstep(0.11, 0.28, scw));
        vec3 w = texture2D(tPair, vec2((floor(sc) + 0.5) / slats, k == 0 ? 0.25 : 0.75)).rgb;
        float c = abs(x - 0.5) * 2.0;
        float pwc = pw / (rb - ra) * 2.0;
        float env = smoothstep(w.r + pwc, w.r - pwc, c) * 0.9 + smoothstep(w.g * 0.82 + pwc, w.g * 0.82 - pwc, c) * 0.36 + smoothstep(w.b * 0.5 + pwc, w.b * 0.5 - pwc, c) * 0.16;
        float ph = fract(uu * beats + 0.5) - 0.5;
        float toBar = abs(fract(uu * beats * 0.25 + 0.5) - 0.5);
        float down = 1.0 - smoothstep(0.03, 0.05, toBar);
        float beat = smoothstep(aw * 1.4 + 0.016, 0.0, abs(ph));
        float head = k == 0 ? uHeadA : uHeadB;
        float comet = pow(fract((uu - head) * 4.0), 6.0);
        wr += env * slat * (0.16 + 3.4 * comet);
        wr += beat * (0.18 + 0.5 * down) * (0.45 + 0.55 * comet);
      }
      sig += vec3(wr) * uSig;
      // Locked: spokes run across both rings on every real downbeat.
      float toBar0 = abs(fract(u * beats * 0.25 + 0.5) - 0.5);
      float spokes = smoothstep(aw * 0.28 + 0.0045, 0.0, toBar0);
      sig += vec3(spokes * aaBand(r, 0.96, 1.70, pw) * uLock * uLock * uLock * 1.7 * uSig);
    }
    // Listening: one front crosses the whole record and leaves the real loudness of the set lit behind it.
    if (uScanA > 0.001) {
      float d = r - uScan;
      float front = exp(-d * d / 0.00022);
      float lit = smoothstep(0.0, -0.01, -d) * (0.03 + 0.5 * pow(loud, 3.0)) * inBand * (1.0 - land);
      sig += vec3(front * 3.2 * inBand + lit * line * 1.2) * uScanA;
    }
    // The opening: only the first song's rings.
    if (uPick > 0.001) {
      float inFirst = 1.0 - smoothstep(FIRST_END - 0.002, FIRST_END + 0.002, 1.0 - gt);
      sig += vec3(inBand * inFirst * (0.03 + 0.85 * pow(loud, 2.0)) * line * uPick * 1.5);
    }
  }
`;

// The four layers of one real song. Each is a different cut of light, each a different finish.
const PLATE = /* glsl */ `
  float r = length(vObj.xz);
  float u = atan(vObj.z, vObj.x) / TAU + 0.5;
  float pw = max(fwidth(r), 1e-5);
  vec4 lay = texture2D(tLayers, vec2(u, 0.5));
  float tilt = 0.0;
  float rough = roughnessFactor;
  float tone = 1.0;
  vec3 sig = vec3(0.0);
  if (uLayers > 0.001 && r > 0.3) {
    float v = lay[KIND];
    float val = 0.0;
    #if KIND == 3
      // Radial cuts, one per sixteenth step.
      float st = u * 256.0;
      float vs = texture2D(tLayers, vec2((floor(st) + 0.5) / 256.0, 0.5)).a;
      float aw = max(fwidth(st), 1e-4);
      float cut = smoothstep(0.1 + aw, 0.1, abs(fract(st) - 0.5));
      float len = 1.72 - 0.92 * pow(vs, 0.8);
      val = cut * aaBand(r, len, 1.74, pw) * (0.1 + 1.25 * vs);
    #else
      // Concentric lines clipped by the part's real envelope.
      float lines = KIND == 2 ? 11.0 : 34.0;
      float x = (r - 0.62) / 1.14;
      float lg = x * lines;
      float lw = max(fwidth(lg), 1e-4);
      float width = KIND == 2 ? 0.26 : 0.12;
      float lit = smoothstep(width + lw, width, abs(fract(lg) - 0.5));
      lit = mix(lit, width * 2.0, smoothstep(0.3, 0.7, lw));
      float e = 0.5 + (KIND == 0 ? 0.0 : 0.0);
      float c = abs(x - e) * 2.0;
      float amp = KIND == 2 ? pow(v, 0.7) : v;
      val = lit * smoothstep(amp + 0.012, amp - 0.012, c) * step(0.0, x) * step(x, 1.0) * (0.3 + 1.1 * v);
    #endif
    sig = vec3(val) * uLayers * 0.95;
    tone = 1.0 - 0.5 * min(val, 1.0);
  }
`;

function patch(mat, block, defines) {
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, F);
    if (defines) sh.fragmentShader = defines + sh.fragmentShader;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vObj;\nvarying vec3 vRadV;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvObj = position;\nvRadV = normalMatrix * normalize(vec3(position.x, 1e-5, position.z));');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\n' + COMMON)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>\n${block}\nroughnessFactor = rough;\ndiffuseColor.rgb *= tone;`)
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(normal + normalize(vRadV) * tilt);')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += sig;');
  };
  mat.customProgramCacheKey = () => block.length + (defines || '');
  return mat;
}

const std = (o) => new THREE.MeshPhysicalMaterial({ side: THREE.FrontSide, ...o });

/* ---------- the deck ---------- */

export function buildDeck() {
  F.tSet.value = setTexture();
  F.tPair.value = pairTexture();
  F.tLayers.value = layerTexture();

  const M = {
    anodized: std({ color: 0x0e0e10, metalness: 1, roughness: 0.46, anisotropy: 0.5 }),
    polished: std({ color: 0x55555a, metalness: 1, roughness: 0.16 }),
    darkPolish: std({ color: 0x1c1c1f, metalness: 1, roughness: 0.18 }),
    obsidian: std({ color: 0x030304, metalness: 0, roughness: 0.09, ior: 1.65, clearcoat: 0.6, clearcoatRoughness: 0.035 }),
    well: std({ color: 0x030304, metalness: 0.2, roughness: 0.8 }),
    label: std({ color: 0x020203, metalness: 0, roughness: 0.05, ior: 1.6, clearcoat: 0.4, clearcoatRoughness: 0.02 }),
    spindle: std({ color: 0x8a8a8e, metalness: 1, roughness: 0.12 }),
    cap: patch(std({ color: 0x232326, metalness: 1, roughness: 0.32, anisotropy: 0.92, anisotropyRotation: Math.PI / 2 }), CAP),
    glow: new THREE.MeshBasicMaterial({ color: new THREE.Color(1, 1, 1), toneMapped: false }),
  };
  const plateMat = [
    patch(std({ color: 0x040405, metalness: 0, roughness: 0.07, ior: 1.5, clearcoat: 0.4, clearcoatRoughness: 0.03 }), PLATE, '#define KIND 0\n'),
    patch(std({ color: 0x28282b, metalness: 1, roughness: 0.34, anisotropy: 0.9, anisotropyRotation: Math.PI / 2 }), PLATE, '#define KIND 1\n'),
    patch(std({ color: 0x131315, metalness: 1, roughness: 0.2, anisotropy: 0.75, anisotropyRotation: Math.PI / 2 }), PLATE, '#define KIND 2\n'),
    patch(std({ color: 0x0a0a0b, metalness: 1, roughness: 0.56 }), PLATE, '#define KIND 3\n'),
  ];

  const rig = new THREE.Group();
  const add = (parent, g, m, name) => {
    const mesh = new THREE.Mesh(g, m);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    if (name) mesh.name = name;
    parent.add(mesh);
    return mesh;
  };

  /* Chassis */
  const HALF = 2.1;
  const TOP = 0.43;
  const CH = 0.026;
  const SEAM = 0.13;
  const outline = squircleOutline(HALF, 5.2, 420);
  add(rig, sweep(outline, [
    [[-0.05, 0.0], [0, 0.03]],
    [[0, 0.03], [0, SEAM - 0.006]],
    [[0, SEAM + 0.006], [0, TOP - CH]],
  ]), M.anodized);
  add(rig, sweep(outline, [[[0, SEAM - 0.006], [-0.008, SEAM - 0.004]], [[-0.008, SEAM - 0.004], [-0.008, SEAM + 0.004]], [[-0.008, SEAM + 0.004], [0, SEAM + 0.006]]]), M.well);
  add(rig, sweep(outline, [[[0, TOP - CH], [-CH, TOP]]]), M.polished);

  const WELL = 1.895;
  const shape = new THREE.Shape();
  outline.forEach((p, i) => {
    const x = p.x - p.nx * CH;
    const y = p.z - p.nz * CH;
    if (i) shape.lineTo(x, y); else shape.moveTo(x, y);
  });
  shape.closePath();
  const hole = new THREE.Path();
  hole.absarc(0, 0, WELL + 0.012, 0, TAU, true);
  shape.holes.push(hole);
  const top = new THREE.ShapeGeometry(shape, 96);
  top.rotateX(-Math.PI / 2);
  top.translate(0, TOP, 0);
  add(rig, top, M.obsidian);

  /* Well: a chamfer, a wall, a floor. It only shows when the platter lifts. */
  add(rig, lathe([[[WELL + 0.012, TOP], [WELL, TOP - 0.012]]], 256), M.polished);
  add(rig, lathe([[[WELL, TOP - 0.012], [WELL, 0.06]], [[WELL, 0.06], [0.2, 0.06]]], 192), M.well);

  /* A hairline of light in the gap around the platter. It moves with a real drum part. */
  const glowRing = new THREE.Mesh(lathe([[[WELL - 0.006, TOP - 0.03], [1.866, TOP - 0.03]]], 256), M.glow);
  rig.add(glowRing);

  /* The one control: a knurled dial, a pinprick of light */
  const dial = new THREE.Group();
  dial.position.set(1.62, TOP, -1.62);
  dial.scale.setScalar(0.72);
  const knurl = [];
  const teeth = 64;
  const NK = teeth * 4;
  for (let i = 0; i < NK; i++) {
    const t = (i / NK) * TAU;
    const w = 1 + 0.035 * Math.sign(Math.sin(t * teeth)) * Math.abs(Math.sin(t * teeth)) ** 0.5;
    const n0 = Math.cos(t);
    const n1 = Math.sin(t);
    knurl.push({ x: n0 * 0.155 * w, z: n1 * 0.155 * w, nx: n0, nz: n1 });
  }
  add(dial, sweep(knurl, [[[0, 0.012], [0, 0.11]]]), M.darkPolish);
  add(dial, lathe([[[0.165, 0.11], [0.15, 0.124]], [[0.15, 0.124], [0.0, 0.124]]], 96), M.polished);
  add(dial, lathe([[[0.19, 0.0], [0.19, 0.008]], [[0.19, 0.008], [0.1, 0.008]]], 96), M.well);
  const notch = new THREE.Mesh(new THREE.BoxGeometry(0.008, 0.002, 0.09), new THREE.MeshBasicMaterial({ color: new THREE.Color(3, 3, 3), toneMapped: false }));
  notch.position.set(0, 0.1252, -0.085);
  dial.add(notch);
  rig.add(dial);
  const led = new THREE.Mesh(new THREE.CircleGeometry(0.014, 24), new THREE.MeshBasicMaterial({ color: new THREE.Color(6, 6, 6), toneMapped: false }));
  led.rotation.x = -Math.PI / 2;
  led.position.set(-1.62, TOP + 0.001, 1.62);
  rig.add(led);

  /* The platter: a cap and four plates threaded on one spindle */
  const R = 1.862;
  const plates = [];
  const makeDisc = (y0, h, topMat, edgeMat, rEdge = R) => {
    const g = new THREE.Group();
    const e = 0.012;
    add(g, lathe([
      [[rEdge - e, 0], [rEdge, e]],
      [[rEdge, e], [rEdge, h - e]],
      [[rEdge, h - e], [rEdge - e, h]],
    ], 256), edgeMat);
    add(g, lathe([[[rEdge - e, h], [0.07, h]]], 256), topMat);
    add(g, lathe([[[rEdge - e, 0], [0.07, 0]].reverse()], 128), M.well);
    g.userData.y0 = y0;
    g.position.y = y0;
    return g;
  };
  // Assembled bottom to top. Thickness carries weight: the bass plate is the heavy one.
  const stack = [
    { h: 0.07, mat: plateMat[3], edge: M.anodized }, // part 3
    { h: 0.095, mat: plateMat[2], edge: M.darkPolish }, // part 2
    { h: 0.05, mat: plateMat[1], edge: M.polished }, // part 1
    { h: 0.05, mat: plateMat[0], edge: M.darkPolish }, // part 0
  ];
  let y = 0.07;
  for (const s of stack) {
    const d = makeDisc(y, s.h, s.mat, s.edge);
    rig.add(d);
    plates.push(d);
    y += s.h + 0.004;
  }
  // The cap: spun metal and grooves. Its top sits just proud of the obsidian.
  const CAPTOP = TOP + 0.016;
  const cap = new THREE.Group();
  cap.userData.y0 = y;
  cap.position.y = y;
  const capH = CAPTOP - y;
  add(cap, lathe([
    [[R - 0.014, 0], [R, 0.012]],
    [[R, 0.012], [R, capH - 0.01]],
    [[R, capH - 0.01], [R - 0.01, capH]],
  ], 256), M.polished);
  const capTop = lathe([[[R - 0.01, capH], [0.615, capH]]], 256);
  add(cap, capTop, M.cap);
  add(cap, lathe([[[0.615, capH], [0.6, capH + 0.004]]], 192), M.polished);
  add(cap, lathe([[[0.6, capH + 0.004], [0.0, capH + 0.004]]], 192), M.label);
  add(cap, lathe([[[R - 0.014, 0], [0.04, 0]].reverse()], 128), M.well);
  rig.add(cap);
  plates.push(cap);

  // Spindle: stays hidden under the cap until the plates lift.
  const spindle = add(rig, lathe([
    [[0.034, 0.06], [0.034, 1.0]],
    [[0.034, 1.0], [0.0, 1.0]],
  ], 48), M.spindle);
  spindle.name = 'spindle';

  /* A mirror image for the black floor */
  const mirror = rig.clone(true);
  mirror.scale.y = -1;
  mirror.traverse((o) => { o.castShadow = false; o.receiveShadow = false; });

  return { rig, mirror, plates, mirrorPlates: plates.map((p) => mirror.children[rig.children.indexOf(p)]), spindle, mirrorSpindle: mirror.children[rig.children.indexOf(spindle)], glow: M.glow, led, HALF, CAPTOP };
}

export function updateStack(deck, explode, angle) {
  // Cap leaves first and keeps going, out of frame. Then the plates part, lowest last.
  const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * t * (t * (t * 6 - 15) + 10); };
  const lifts = [0.62, 1.32, 2.02, 2.72, 9.5];
  const starts = [0.42, 0.34, 0.26, 0.18, 0.0];
  let topY = 0.5;
  deck.plates.forEach((p, i) => {
    const e = ss(starts[i], starts[i] + 0.58, explode);
    const y = p.userData.y0 + lifts[i] * e;
    p.position.y = y;
    p.rotation.y = angle;
    const m = deck.mirrorPlates[i];
    m.position.y = y;
    m.rotation.y = angle;
    if (i === 3) topY = y;
  });
  const h = Math.max(0.3, topY + 0.2);
  deck.spindle.scale.y = h;
  deck.mirrorSpindle.scale.y = h;
}

// Time-varying slip between the two rings: the real tempo gap between the two songs.
export const headRate = [data.pair.a.bpm / 60 / beatsPerRev, data.pair.b.bpm / 60 / beatsPerRev];
export function ringSlip(t, lock) {
  const free = 0.0413 + t * slipRate;
  return free * (1 - lock);
}
