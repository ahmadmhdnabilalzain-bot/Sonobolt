// The app pages' world: one canvas behind the words, in the home page's language, driven by what the customer is doing.
// Nothing here is invented: where a value is not known, the picture says less. It is atmosphere, never a progress meter:
// the owner keeps how a mix is made private, so no stage, step or percent of the mix appears here (owner, 9 Nov 2026).
//
//   Lanes (lanes.js)      one lane per song the customer picked, its waveform read in this browser (peaks.js). Create,
//                         confirm and the upload: each lane fills as its own bytes go and locks when they are all there; while
//                         the server checks the files one line of light scans every lane; afterwards the locked lanes rest.
//   Range (landscape.js)  on the Ready page, the finished mix itself (GET /api/jobs/{id}/shape); on the calm pages (sign up,
//                         account, My mixes, documents), the home page's measured mix.
import * as THREE from 'three';
import { makeEnv, grainTexture, smooth } from '../../../concepts/lib/core.js';
import { peaks, decodable } from './peaks.js';
import { idle } from '../../ui/idle.js';
import { createLanes, MAXL, PITCH, S } from './lanes.js';
import { createLandscape, mixTexture, referenceTexture, NOW } from './landscape.js';
import { createCut, CUT } from './cut.js';

const ZIP_BPS = 40000;          // bytes per second used to draw a sealed .zip's length from its size
const keyOf = (f) => `${f.name}\u0000${f.size}\u0000${f.lastModified}`;

function softwareGl(gl) {
  try {
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    return /swiftshader|llvmpipe|softpipe|software/i.test(String(gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER)));
  } catch { return false; }
}

export default function live(canvas, q) {
  const root = document.documentElement, scrim = document.querySelector('.world-scrim'), capture = q.has('capture');
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, stencil: false, powerPreference: 'high-performance', preserveDrawingBuffer: capture }); } catch { return; }
  // No GPU (the browser draws WebGL on the CPU: SwiftShader, llvmpipe): an animated world would take the whole processor
  // from the page and its answers, so it is drawn as one still, as for reduced motion.
  const still = (matchMedia('(prefers-reduced-motion: reduce)').matches || softwareGl(renderer.getContext())) && !capture;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.setClearColor(0x0B0B0C, 1); renderer.info.autoReset = false;
  const rtl = root.dir === 'rtl';
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(38, 1, 1, 900);
  scene.environment = makeEnv(renderer, [{ at: [0, 30, -70], w: 90, h: 6, i: 1.5 }, { at: [-50, 16, 10], w: 4, h: 60, i: .6 }, { at: [46, 12, 30], w: 8, h: 50, i: 2.2, c: 0xdfe6ff }, { at: [0, 55, 45], w: 70, h: 26, i: .55 }]).texture;
  const grain = grainTexture(256, 30);
  const lanesView = createLanes(grain, rtl), landscape = createLandscape(grain), cut = createCut();
  const key = new THREE.DirectionalLight(0xe8ecff, 1.6); key.position.set(-20, 40, 60);
  scene.add(lanesView.group, landscape.group, key);
  const groups = { lanes: lanesView.group, range: landscape.group };
  const T = { t: 0, dt: 1 / 60, px: 0 };

  // ------------------------------------------------------------ what the page says (window.__sbw)
  const lanes = [];          // { key, file, kind 1 being read | 2 read | 3 sealed, dur, pk, readyAt, lockAt }
  const cache = new Map();   // key -> peaks, for this page's life: the upload and "your songs are in" reuse what create read
  let queue = Promise.resolve(), view = 'calm', job = null, sent = [], checking = false;
  let refTex = null, mixTex = null, mixFor = '';

  function sync() {
    const s = window.__sbw || {};
    view = s.view || 'calm'; job = s.job || null; sent = s.sent || []; checking = !!s.checking && view === 'upload';
    // On the scrim itself, not on <html>: a class change on the root restyles the whole page, which cost a long frame on Ready
    scrim?.classList.toggle('hero', view === 'upload' || (view === 'job' && job?.state !== 'ready'));          // a lighter scrim: the world is the subject
    if (s.files) lanes.splice(0, lanes.length, ...s.files.slice(0, MAXL).map(laneFor));
    if (view !== 'upload') for (const l of lanes) l.lockAt = view === 'job' ? -9 : -1;          // after the upload every lane stays locked
    else lanes.forEach((l, i) => { if ((sent[i] ?? 0) >= 1 && l.lockAt === -1) l.lockAt = T.t; });
    paint(); want(); if (still) draw();
  }
  function laneFor(f) {
    const key = keyOf(f), old = lanes.find((l) => l.key === key);
    if (old) return old;
    const pk = cache.get(key);
    const l = { key, file: f, kind: pk ? 2 : decodable(f) ? 1 : 3, dur: pk ? pk.dur : f.size / ZIP_BPS, pk, readyAt: pk ? -9 : 0, lockAt: -1 };
    if (l.kind === 1) queue = queue.then(() => read(l));
    return l;
  }
  async function read(l) {
    if (!lanes.includes(l)) return;
    try { l.pk = await peaks(l.file); l.dur = l.pk.dur; l.kind = 2; cache.set(l.key, l.pk); } catch { l.kind = 3; }
    l.readyAt = T.t; paint(); if (still) draw();
  }
  let painted = null;
  function paint() {          // the waveform texture is redrawn only when the lanes themselves change, not on every upload tick
    const sig = lanes.map((l) => `${l.key}:${l.kind}`).join('|');
    if (sig !== painted) { painted = sig; lanesView.paint(lanes); }
  }
  async function loadMix(id) {          // once per mix; a 204 (the shape could not be read) keeps the reference landscape
    mixFor = id;
    try {
      const r = await fetch(`/api/jobs/${id}/shape`, { credentials: 'same-origin' });
      if (r.status !== 200) return;
      mixTex = mixTexture(await r.json()); renderer.initTexture(mixTex);
      if (still) draw();
    } catch { /* the reference landscape stays: says less */ }
  }
  async function loadRef() {
    if (refTex) return;
    refTex = await referenceTexture(); renderer.initTexture(refTex);
    if (still) draw();
  }

  // Which scene: lanes while there are songs on this page (create, confirm, upload, "your songs are in"); a landscape
  // otherwise. Ready: the mix itself.
  const ready = () => view === 'job' && job?.state === 'ready' && !job.expired;
  let station = '', cutFrom = '', cutAt = -1;
  function want() {
    const s = (view === 'create' || view === 'confirm' || view === 'upload' || (view === 'job' && lanes.length && !ready())) ? 'lanes' : 'range';
    if (s === 'range') { loadRef(); if (ready() && mixFor !== job.id) loadMix(job.id); }
    else if (view === 'job') idle(loadRef);          // made while idle, not in the frames that open Ready
    if (s !== station) { if (station && !still) { cutFrom = station; cutAt = T.t; } station = s; }
  }

  // ------------------------------------------------------------ camera: a pose per moment, eased
  const P = new THREE.Vector3(0, 30, 60), Tg = new THREE.Vector3(), wantP = new THREE.Vector3(), wantT = new THREE.Vector3();
  let fov = 40, portrait = true, upP = 0;
  function pose() {
    const n = Math.max(1, lanes.length), wid = n * PITCH, len = Math.max(30, ...lanes.map((l) => l.dur * S)), k = portrait ? 1.55 : 1;
    if (station === 'lanes') {
      // Desktop, while songs are added: low over the glass, the lanes running to the horizon (the home page's Lock hero).
      if (!portrait && view === 'create') { const D = Math.max(44, wid * 1.5), h = D / 3.6; return [[-wid * .15, h, D], [0, 0, D - h * 6.5], 42]; }
      // Otherwise above the whole set (on a phone the low view would sit under the form). The upload moves in on the set with
      // the share of bytes sent (real), so the lanes grow as they fill; "your songs are in" rests there.
      const g = view === 'upload' ? upP : view === 'job' ? 1 : 0;
      return [[0, (14 + wid * .5 + len * .25) * k * (1 - .22 * g), 34 + wid * .5 * k - len * .12 * g], [0, 0, -len * .45], 36 - 4 * g];
    }
    if (view === 'calm' || !mixTex) return portrait ? [[0, 24, 36], [0, 0, NOW - 4], 42] : [[-20, 20, 34], [2, 0, NOW - 8], 36];
    return portrait ? [[10, 17, 34], [0, 1, NOW - 22], 42] : [[-26, 24, 40], [6, 2, NOW - 12], 34];
  }
  // Where the picture's centre sits. Desktop: on the side away from the words. Phone: full screen behind the words; the lanes
  // below the title (the upload's subject), a landscape up behind the title, where the page above the long form is open.
  let W_ = 0, H_ = 0, framed = null, level = +(q.get('level') ?? 0), baseDpr = 1;
  const DPR = [1, .8, .66];
  function frameFor(s) {
    const y = portrait ? (s === 'lanes' ? -.2 : .2) : 0, key = `${W_}x${H_}:${y}`;
    if (key === framed) return; framed = key;
    camera.setViewOffset(W_, H_, portrait ? 0 : (rtl ? 1 : -1) * W_ * .2, y * H_, W_, H_); camera.updateProjectionMatrix();
    cut.centre(portrait ? .5 : rtl ? .3 : .7, .5 - y);
  }
  function resize() {
    const w = innerWidth, h = canvas.clientHeight || innerHeight;
    if (w === W_ && h === H_) return; W_ = w; H_ = h;
    baseDpr = Math.min(devicePixelRatio || 1, 2, Math.sqrt((w < 900 ? 1.6e6 : 2.6e6) / (w * h)));
    renderer.setPixelRatio(baseDpr * DPR[level]); renderer.setSize(w, h, false);
    portrait = w < h; camera.aspect = w / h; framed = null; frameFor(station); cut.size(w, h);
    if (still) draw();
  }

  // ------------------------------------------------------------ one frame
  let shown = false, calls = 0, tris = 0, lastShown = '';
  function update(snap) {
    const t = T.t, dt = T.dt, a = snap ? 1 : 1 - Math.exp(-dt * 7), u = lanesView.u;
    lanes.forEach((l, i) => {
      const lit = l.kind === 2 ? (still || l.readyAt < 0 ? 1 : smooth((t - l.readyAt) / .45)) : 0;
      const locked = l.lockAt !== -1, flash = locked && l.lockAt >= 0 && !still ? Math.exp(-(t - l.lockAt) * 5) : 0;
      u.uL.value[i].set(l.dur * S, lit, l.kind, view === 'upload' ? sent[i] ?? 0 : 0); u.uB.value[i].set(flash, locked ? 1 : 0, 0, 0);
    });
    u.uT.value = still ? 3 : t;
    u.uGain.value = !portrait ? 1 : view === 'upload' || view === 'job' ? .85 : .5;          // phone: quieter behind a form
    u.uCheck.value += ((checking ? 1 : 0) - u.uCheck.value) * (still ? 1 : 1 - Math.exp(-dt * 10));
    const total = lanes.reduce((x, l) => x + (l.file?.size || 0), 0), got = lanes.reduce((x, l, i) => x + (l.file?.size || 0) * Math.min(1, sent[i] ?? 0), 0);
    upP += ((checking ? 1 : total ? got / total : 0) - upP) * (snap ? 1 : 1 - Math.exp(-dt * 3));
    const mix = view !== 'calm' && mixTex;
    landscape.show(mix || refTex, !!mix, t, still);
    const [p, tg, f] = pose(); wantP.set(...p); wantT.set(...tg);
    P.lerp(wantP, a); Tg.lerp(wantT, a); fov += (f - fov) * a;
    const sway = still ? 0 : 1;
    camera.position.copy(P); camera.position.x += (T.px * .8 + Math.sin(t * .21) * .5) * sway; camera.position.y += Math.sin(t * .17) * .3 * sway;
    camera.lookAt(Tg); if (camera.fov !== fov) { camera.fov = fov; camera.updateProjectionMatrix(); }
  }
  function draw(snap = still) {
    renderer.info.reset();
    const k = cutAt >= 0 ? (T.t - cutAt) / CUT : 2, showing = k < .5 ? cutFrom : station;
    for (const [name, g] of Object.entries(groups)) g.visible = name === showing;
    update(snap || showing !== lastShown);          // a new scene opens on its own pose, not on a flight from the last one
    lastShown = showing; frameFor(showing);
    renderer.toneMappingExposure = view === 'calm' ? 1 : 1.05;
    renderer.render(scene, camera); calls = renderer.info.render.calls; tris = renderer.info.render.triangles;
    if (k < 1) cut.draw(renderer, k); else cutAt = -1;
    if (!shown) { shown = true; root.classList.add('w-live'); dimmed = -1; dim(); }
  }

  // ------------------------------------------------------------ loop and quality ladder
  const log = new Float32Array(240); let logN = 0, last = 0, settle = 0, lastScroll = 0, probe = null;
  // Phone: the world quietens as the page scrolls into the reading. Set on the canvas itself, and only when it changes:
  // a custom property on <html> would restyle the whole page on every scroll.
  let dimmed = -1;
  const dim = () => { const v = portrait ? Math.round(Math.min(1, scrollY / (innerHeight * .35)) * 40) / 40 : 0; if (v !== dimmed) { dimmed = v; canvas.style.opacity = shown ? String(1 - v * .55) : ''; } };
  addEventListener('scroll', () => { lastScroll = performance.now(); dim(); }, { passive: true });
  addEventListener('pointermove', (e) => { T.px = e.clientX / innerWidth * 2 - 1; }, { passive: true });
  function govern(now) {          // only at rest, one step at a time: a smaller canvas. A steady 30 Hz (Low Power Mode) is left alone.
    if (now < settle || now - lastScroll < 300 || level >= 2 || q.has('level') || logN < log.length) return;
    const s = [...log].sort((x, y) => x - y), p50 = s[120], p90 = s[216];
    if (!(p50 > 30 && p50 < 36 && p90 < 40) && p90 > 18.5) { level++; W_ = 0; resize(); logN = 0; settle = now + 1500; }
  }
  function frame(now) {
    requestAnimationFrame(frame);
    const ms = last ? now - last : 0;
    if (ms) { log[logN++ % log.length] = ms; if (logN > log.length * 2) logN = log.length; }
    last = now; T.dt = ms ? Math.min(.1, ms / 1000) : 1 / 60; T.t += T.dt;
    const t0 = performance.now(); draw(false);
    if (probe && ms) probe.frame(ms, performance.now() - t0);
    govern(now);
  }
  document.addEventListener('visibilitychange', () => { last = 0; });
  canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); root.classList.remove('w-live'); }, { once: true });

  addEventListener('sbworld', sync);
  addEventListener('resize', resize);
  resize(); dim();
  for (const t of [grain, lanesView.texture]) renderer.initTexture(t);
  renderer.compile(scene, camera); renderer.compile(cut.scene, cut.camera);          // every program now, not at its first use
  sync();
  if (q.has('hud') || q.has('stats') || capture) {          // measuring and recording tools, only when the address asks
    import('./debug.js').then((m) => {
      probe = m.install({ q, renderer, canvas, T, draw, read: () => queue.then(() => true), info: () => ({ calls, tris, level, station, mix: !!mixTex }) });
    });
  }
  if (capture) return;          // the clock is set from outside (debug.js), one frame per call
  if (still) draw(true); else requestAnimationFrame(frame);
}
