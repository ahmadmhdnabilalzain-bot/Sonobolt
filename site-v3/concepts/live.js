// The home page: one canvas behind the words, four scenes in a row, Desk, Lock, Driver, Range.
// Only the scene on screen is drawn. Its neighbour is built shortly before its cut and the one left behind is freed after it,
// so at most two scenes are held, for the length of one cut, and one at any other time.
// Words stay in normal page flow; the picture follows the scroll position read each frame, with no smoothing.
// Each cut passes through one point of light: the outgoing scene's shape shrinks into it, the incoming scene's grows out of it.
// Loaded only when the page runs live (journey.js decides), so the still page never fetches three.js.
import * as THREE from 'three';
import { POST_V, POST_F, smooth, breathe } from './lib/core.js';
import { DUR } from './lib/data.js';
import { q, root, canvas, foot, clamp, measure, readScroll, stillMode, hubMode, world } from './lib/page.js';

const LOAD = { desk: () => import('./scenes/desk.js'), lock: () => import('./scenes/lock.js'), driver: () => import('./scenes/driver.js'), range: () => import('./scenes/range.js') };
// Where each scene lives, in section units: 0 is the hero's words, 1 the next section's, and so on. Cuts fall between two sections.
const PLAN = [{ n: 'desk', a: 0, b: 1.5 }, { n: 'lock', a: 1.5, b: 2.5 }, { n: 'driver', a: 2.5, b: 3.5 }, { n: 'range', a: 3.5, b: 5 }];
// The light at each cut: shape before and after. 0 a line (angle in radians), 1 a ring.
const CUTS = [{ at: 1.5, from: [0, Math.PI / 2], to: [0, 0] }, { at: 2.5, from: [0, 0], to: [1, 0] }, { at: 3.5, from: [1, 0], to: [0, 0] }];
const W = .17;        // half width of a cut, in section units
const NEAR = .35;     // build a scene this far before its stretch
const FAR = .4;      // free it this far after (at least NEAR, so nothing is built and freed in turn)
const T0 = 11.2;      // the data clock starts here: the bass swap lands in the hero's first seconds
// The hub (docs/brand/SITE-INTRO-HUB.md): the place the visitor chose sets the section position instead of the scroll.
// Each scene opens out of the point of light into its own shape: the desk's meter column, Lock's now line, Driver's ring,
// Range's slit. CLOSE and OPEN are the two halves of a jump, in ms; STEP is one step of How it works.
const ENTRY = { desk: [0, Math.PI / 2], lock: [0, 0], driver: [1, 0], range: [0, 0] };
const CLOSE = 240, OPEN = 520, STEP = 1100;
const sceneAt = (s) => { let k = 0; while (k < PLAN.length - 1 && s >= PLAN[k].b) k++; return PLAN[k].n; };

export default function live() {
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, stencil: false, powerPreference: 'high-performance', preserveDrawingBuffer: q.has('capture') }); } catch { stillMode(); return; }
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.setClearColor(0x0B0B0C, 1); renderer.info.autoReset = false;
  renderer.debug.checkShaderErrors = q.has('debug'); // reading the program log waits for the compile, which undoes compileAsync
  const state = { t: T0, abs: 0, dt: 1 / 60, px: 0, py: 0, aspect: 1, portrait: true, focus: [10, 10, .006], arrive: 1, dive: 0 };

  // Depth of field target: the scene is tone mapped and encoded inside its own pass, so this stays 8 bit.
  const rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.UnsignedByteType, samples: 4, depthTexture: new THREE.DepthTexture(4, 4, THREE.UnsignedIntType), colorSpace: THREE.SRGBColorSpace });
  rt.texture.internalFormat = 'RGBA8'; rt.isXRRenderTarget = true; rt.texture.minFilter = rt.texture.magFilter = THREE.LinearFilter;
  const tri = () => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 3, -1, -1, 3]), 2)); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e3); return g; };
  const post = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: POST_V, fragmentShader: POST_F, depthTest: false, depthWrite: false, uniforms: { tC: { value: rt.texture }, tD: { value: rt.depthTexture }, uF: { value: new THREE.Vector4(1, 100, 10, 10) }, uP: { value: new THREE.Vector2(.01, 1) }, uV: { value: .7 } } });
  const postScene = new THREE.Scene(); const postMesh = new THREE.Mesh(tri(), post); postMesh.frustumCulled = false; postScene.add(postMesh);
  const flatCam = new THREE.Camera();

  // The cut: ink over the scene, and one shape of light. Premultiplied, one draw, only while a cut is on screen.
  const cutU = { uFade: { value: 0 }, uA: { value: new THREE.Vector4() }, uB: { value: new THREE.Vector4() }, uX: { value: 0 }, uRes: { value: new THREE.Vector2(1, 1) } };
  const cutM = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, depthTest: false, depthWrite: false, transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, uniforms: cutU, vertexShader: POST_V,
    fragmentShader: `precision highp float;in vec2 vU;out vec4 o;uniform float uFade,uX;uniform vec4 uA,uB;uniform vec2 uRes;
// shape: x ring 0..1, y angle, z size (half length or radius, in short-side units)
float sd(vec2 p,vec4 s){float c=cos(s.y),n=sin(s.y);vec2 d=vec2(c,n);float along=dot(p,d);vec2 q=p-d*clamp(along,-s.z,s.z);float line=length(q);float ring=abs(length(p)-s.z);return mix(line,ring,s.x);}
void main(){float m=min(uRes.x,uRes.y);vec2 p=(vU-.5)*uRes/m;float px=1./m;
vec4 s=uX<.5?uA:uB;float k=uX<.5?1.-uX*2.:uX*2.-1.;s.z*=smoothstep(0.,1.,k);
float d=sd(p,s);float core=1.-smoothstep(px*.6,px*2.2,d);float glow=exp(-d*m*.045)*.38+exp(-d*m*.006)*.1;
float pt=exp(-length(p)*m*.05)*(1.-k)*(1.-k);
float e=uFade*(core*.95+glow+pt*1.2);vec3 c=vec3(.96,.965,1.)*e;o=vec4(c+vec3(.043,.043,.047)*uFade*(1.-e),uFade);}
` });
  const cutScene = new THREE.Scene(); const cutMesh = new THREE.Mesh(tri(), cutM); cutMesh.frustumCulled = false; cutScene.add(cutMesh);

  // Quality: one ladder, changed only when the page is at rest. Nothing recompiles; only the pass count and the canvas size change.
  // 0 depth of field, 1 one pass, 2 and 3 a smaller canvas. A steady 30 Hz (Low Power Mode) is left alone.
  let level = +(q.get('level') ?? 0), baseDpr = 1;
  const DPR_SCALE = [1, 1, .8, .66];

  const insts = {};    // name -> { status, inst }
  let W_ = 0, H_ = 0;
  function resize(force) {
    const w = innerWidth, h = Math.max(innerHeight, root.clientHeight);
    if (!force && w === W_) return; W_ = w;
    const lvh = canvas.clientHeight || h, mp = w < 900 ? 1.6e6 : 2.6e6; H_ = lvh;
    baseDpr = Math.min(devicePixelRatio || 1, 2, Math.sqrt(mp / (w * lvh)));
    applySize(); measure();
  }
  function applySize() {
    const dpr = baseDpr * DPR_SCALE[level];
    renderer.setPixelRatio(dpr); renderer.setSize(W_, H_, false);
    state.aspect = W_ / H_; state.portrait = state.aspect < 1;
    rt.setSize(Math.round(W_ * dpr), Math.round(H_ * dpr));
    cutU.uRes.value.set(W_, H_);
    for (const k in insts) { const c = insts[k].inst?.camera; if (c) { c.aspect = state.aspect; c.updateProjectionMatrix(); } }
  }

  // Load and free. One build at a time; shaders compile in parallel where the browser allows it.
  let building = null;
  async function build(n) {
    insts[n] = { status: 'loading' };
    try {
      const mod = await LOAD[n]();
      if (insts[n]?.status !== 'loading') return;
      const inst = await mod.default(renderer);
      for (const x of inst.own) if (x.isTexture) { renderer.initTexture(x); await breathe(); } // upload now, not on the first frame it is seen
      inst.camera.aspect = state.aspect; inst.camera.updateProjectionMatrix();
      if (level === 0) renderer.setRenderTarget(rt);
      await renderer.compileAsync(inst.scene, inst.camera).catch(() => {});
      renderer.setRenderTarget(null);
      if (insts[n]?.status !== 'loading') { inst.dispose(); return; }
      insts[n] = { status: 'ready', inst, since: performance.now() };
    } catch (e) { console.error(e); delete insts[n]; }
  }
  function manage(s, active) {
    for (const p of PLAN) {
      const want = s > p.a - NEAR && s < p.b + NEAR, keep = s > p.a - FAR && s < p.b + FAR;
      const x = insts[p.n];
      if (want && !x && !building) building = build(p.n).finally(() => { building = null; });
      if (x && !keep && p.n !== active) { if (x.status === 'ready') x.inst.dispose(); delete insts[p.n]; }
    }
  }

  // Pointer: a small sway, so the picture answers a hand.
  const ptr = { x: 0, y: 0 };
  addEventListener('pointermove', (e) => { ptr.x = e.clientX / innerWidth * 2 - 1; ptr.y = e.clientY / innerHeight * 2 - 1; }, { passive: true });
  let lastScroll = 0, lastY = -1;
  addEventListener('scroll', () => { lastScroll = performance.now(); }, { passive: true });

  // Frame log for the quality ladder, the HUD and window.__stats.
  const log = new Float32Array(240); let logN = 0; const all = [], js = [];
  const hud = q.has('hud') ? Object.assign(document.body.appendChild(document.createElement('pre')), { className: 'jr-hud' }) : null;
  let lastFrame = 0, shown = false, calls = 0, tris = 0, activeName = '', settleUntil = 0;
  let cutFade = 0; const seen = new Set();

  function draw(s, L) {
    const t0 = performance.now();
    renderer.info.reset();
    let k = 0; while (k < PLAN.length - 1 && s >= PLAN[k].b) k++;
    const p = PLAN[k], x = insts[p.n];
    if (activeName !== p.n) { activeName = p.n; seen.add(p.n); settleUntil = t0 + 1500; }
    manage(s, p.n);
    // The nearest cut sets the ink and the light.
    let fade = 0, cx = 0, cut = CUTS[0];
    for (const c of CUTS) { const d = s - c.at; if (Math.abs(d) < W) { cut = c; fade = smooth(1 - Math.abs(d) / W); cx = (d + W) / (2 * W); } }
    const ready = x?.status === 'ready';
    if (!ready) fade = 1; // the light holds until the next scene is built
    let a = cut.from, b = cut.to;
    if (L) { fade = ready ? L.fade : 1; cx = ready ? L.x : .5; a = L.a; b = L.b; }
    if (ready) {
      const inst = x.inst, u = clamp((s - p.a) / (p.b - p.a));
      inst.update(state, u);
      renderer.toneMappingExposure = inst.exposure;
      if (level === 0) {
        post.uniforms.uV.value = inst.vignette; post.uniforms.uF.value.set(inst.camera.near, inst.camera.far, state.focus[0], state.focus[1]); post.uniforms.uP.value.set(state.focus[2], 1 / state.aspect);
        renderer.setRenderTarget(rt); renderer.clear(); renderer.render(inst.scene, inst.camera); renderer.setRenderTarget(null);
        calls = renderer.info.render.calls; tris = renderer.info.render.triangles;
        renderer.render(postScene, flatCam);
      } else { renderer.render(inst.scene, inst.camera); calls = renderer.info.render.calls; tris = renderer.info.render.triangles; }
    } else { renderer.setRenderTarget(null); renderer.clear(); }
    cutFade = fade;
    if (fade > .002) {
      cutU.uFade.value = fade; cutU.uX.value = ready ? clamp(cx) : .5;
      cutU.uA.value.set(a[0], a[1], a[0] ? .26 : .46, 0); cutU.uB.value.set(b[0], b[1], b[0] ? .26 : .46, 0);
      renderer.autoClear = false; renderer.render(cutScene, flatCam); renderer.autoClear = true;
    }
    js.push(performance.now() - t0); if (js.length > 20000) { js.length = 0; all.length = 0; }
    if (ready && !shown) { shown = true; root.classList.add('jr-live'); }
  }

  function govern(now) {
    if (now < settleUntil || now - lastScroll < 300 || level >= 3 || q.has('level') || light || travel) return;
    if (logN < log.length) return;
    const s = [...log].sort((a, b) => a - b), p50 = s[120], p90 = s[216];
    const lock30 = p50 > 30 && p50 < 36 && p90 < 40;
    if (!lock30 && p90 > 19.5) { level++; applySize(); logN = 0; settleUntil = now + 1500; }
  }

  function frame(now) {
    if (lost) return;
    requestAnimationFrame(frame);
    const dt = lastFrame ? Math.min(.1, (now - lastFrame) / 1000) : 1 / 60;
    if (lastFrame) { const ms = now - lastFrame; log[logN++ % log.length] = ms; if (logN > log.length * 2) logN = log.length; all.push(ms); }
    lastFrame = now;
    if (foot && foot.getBoundingClientRect().top <= 0) return; // the footer covers the canvas: draw nothing
    state.dt = dt; state.abs += dt; state.t = (T0 + state.abs) % DUR;
    if (state.arrive < 1) { state.arrive = Math.min(1, state.arrive + dt / (state.dive ? 1.6 : 1.8)); if (state.arrive >= 1) state.dive = 0; }
    const a = 1 - Math.exp(-dt * 6); state.px += (ptr.x - state.px) * a; state.py += (ptr.y - state.py) * a;
    if (scrollY !== lastY) { lastY = scrollY; if (state.arrive < 1) state.arrive = 1; } // the thumb wins: the arrival finishes at once
    if (hubMode()) {
      if (held) { manage(curS, sceneAt(curS)); return; } // the intro covers the canvas: build, draw nothing
      draw(curS = drive(now), lightNow(now));
      const wait = !!light && light.phase === 'hold' && !light.stay && !isReady(light.target);
      if (wait && !waitAt) waitAt = now; if (!wait) waitAt = 0;
      root.classList.toggle('jr-wait', wait && now - waitAt > 250);
    } else draw(readScroll());
    govern(now);
    if (hud && (now | 0) % 500 < 17) hud.textContent = statsText();
  }
  document.addEventListener('visibilitychange', () => { lastFrame = 0; });
  let lost = false;
  canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); lost = true; stillMode(); }, { once: true });

  // ---- The hub's drive ----
  // curS is the section position on screen. travel eases it along the camera path (and through the page's own cuts);
  // light is a jump: close into the point (CLOSE), hold until the target scene is built, open into its shape (OPEN).
  // Any new request takes over from wherever the picture is, so every move can be interrupted.
  let curS = 0, travel = null, light = null, held = root.classList.contains('ix'), waitAt = 0;
  const isReady = (s) => insts[sceneAt(s)]?.status === 'ready';
  function drive(now) {
    if (travel) {
      const f = smooth((now - travel.t0) / travel.dur), s = travel.from + (travel.to - travel.from) * f;
      if (f >= 1) { travel = null; if (!isReady(s)) light = { phase: 'hold', t0: now, a: ENTRY[sceneAt(s)], b: ENTRY[sceneAt(s)], target: s }; }
      return s;
    }
    return light && light.phase !== 'close' ? light.target : curS;
  }
  function lightNow(now) {
    if (!light) return null;
    const L = light;
    if (L.phase === 'close') {
      const v = (now - L.t0) / CLOSE;
      if (v < 1) return { fade: smooth(v), x: v * .5, a: L.a, b: L.b };
      L.phase = 'hold'; curS = L.target; travel = null;
    }
    if (L.phase === 'hold') {
      if (L.stay || !isReady(L.target)) return { fade: 1, x: .5, a: L.a, b: L.b };
      L.phase = 'open'; L.t0 = now;
      if (L.dive) { state.arrive = 0; state.dive = 1; }
    }
    const v = (now - L.t0) / OPEN;
    if (v >= 1) { light = null; return null; }
    return { fade: 1 - smooth(v), x: .5 + v * .5, a: L.a, b: L.b };
  }
  // The fade a light is at now, so a new jump closes from there and not from black or clear.
  const fadeOf = (now) => { const r = light ? lightNow(now) : null; return r ? r.fade : 0; };
  function jumpTo(s, now = performance.now()) {
    const from = ENTRY[sceneAt(light ? light.target : curS)], to = ENTRY[sceneAt(s)];
    const f = fadeOf(now);
    if (light && light.phase !== 'open') { light.target = s; light.b = to; return; }
    light = { phase: 'close', t0: now - f * CLOSE, a: from, b: to, target: s }; travel = null;
  }
  function travelTo(s, now = performance.now()) {
    if (light) { if (sceneAt(s) === sceneAt(light.target) || Math.abs(s - light.target) <= 1.01) { light.target = s; light.b = ENTRY[sceneAt(s)]; } else jumpTo(s, now); return; }
    const from = travel ? drive(now) : curS;
    travel = { from, to: s, t0: now, dur: Math.max(400, STEP * Math.min(1.4, Math.abs(s - from))) };
  }
  const liveWorld = {
    kind: 'live',
    // Steps next to each other travel, through the page's cuts; anything further, or another scene, jumps.
    travel: (s) => { const cur = light ? light.target : curS; if (Math.abs(s - cur) <= 1.01) travelTo(s); else jumpTo(s); },
    jump: (s) => { const cur = light ? light.target : curS; if (sceneAt(s) === sceneAt(cur) && !light) travelTo(s); else jumpTo(s); },
    // Out of the intro: the canvas starts on the point the intro's line shrank into, then opens into the desk, diving in.
    dive: () => { held = false; curS = 0; travel = null; light = { phase: 'hold', t0: performance.now(), a: [0, Math.PI / 2], b: ENTRY.desk, target: 0, dive: true }; },
    // The Enter dive's landing (concepts/dive.js): the flight is already over the canvas, so no point of light; the desk
    // draws at once and its camera comes in from far back and above, braking into the hub.
    fly: () => { held = false; curS = 0; travel = null; light = isReady(0) ? null : { phase: 'hold', t0: performance.now(), a: [0, Math.PI / 2], b: ENTRY.desk, target: 0, dive: true }; if (!light) { state.arrive = 0; state.dive = 1; } },
    hold: (on) => { held = !!on; },
    // Skip, or a returning visitor: the desk settles in as it always has.
    settle: () => { held = false; state.arrive = 0; state.dive = 0; },
    // A deep link: straight to that place, opening out of the point once its scene is built.
    place: (s) => { held = false; travel = null; curS = s; light = { phase: 'hold', t0: performance.now(), a: ENTRY[sceneAt(s)], b: ENTRY[sceneAt(s)], target: s }; },
    // Leaving the page (Start a mix): close into the point and stay there; resume() if the page comes back from the cache.
    leave: () => { const now = performance.now(); light = { phase: 'close', t0: now - fadeOf(now) * CLOSE, a: ENTRY[sceneAt(curS)], b: ENTRY[sceneAt(curS)], target: curS, stay: true }; travel = null; },
    resume: () => { if (light?.stay) light = null; },
    ready: () => isReady(light ? light.target : curS),
  };

  const pct = (a, x) => +(a[Math.floor(a.length * x)] ?? 0).toFixed(1);
  window.__stats = () => { const s = [...all].sort((a, b) => a - b), j = [...js].sort((a, b) => a - b); return { frames: s.length, rafHz: s.length ? Math.round(1000 / pct(s, .5)) : 0, p50: pct(s, .5), p95: pct(s, .95), p99: pct(s, .99), worst: +(s[s.length - 1] ?? 0).toFixed(1), over25pct: +(100 * s.filter((v) => v > 25).length / (s.length || 1)).toFixed(2), jsP50: pct(j, .5), jsP95: pct(j, .95), calls, tris, level, dpr: +renderer.getPixelRatio().toFixed(2), canvas: [canvas.width, canvas.height], scene: activeName, held: Object.keys(insts), seen: [...seen] }; };
  window.__reset = () => { all.length = 0; js.length = 0; seen.clear(); };
  const statsText = () => { const r = window.__stats(); return `${r.rafHz} Hz  p50 ${r.p50}  p95 ${r.p95}  worst ${r.worst} ms\nover 25 ms ${r.over25pct}%  js p95 ${r.jsP95} ms\n${r.scene} · held ${r.held.join(',')}\nlevel ${r.level}  dpr ${r.dpr}  ${r.canvas.join('x')}\ndraws ${r.calls}  tris ${r.tris}`; };

  (async () => {
    await document.fonts.load('500 40px "Host Grotesk"').catch(() => {});
    resize(true);
    addEventListener('resize', () => resize(false));
    new ResizeObserver(() => measure()).observe(document.body);
    if (scrollY < 4 && !q.has('capture') && !held) state.arrive = 0;
    if (q.has('capture')) {
      // Deterministic stepping for stills and measurements: time and scroll are set from outside.
      root.classList.add('jr-capture');
      // place: a section position to draw instead of the scroll's (the hub shows places, not a scroll).
      window.__seek = async (t, y, arrive = 1, place = null) => {
        if (y != null) scrollTo(0, y); const s = place ?? (hubMode() ? 0 : readScroll(y ?? scrollY));
        for (let i = 0; i < 400; i++) { manage(s, ''); const need = PLAN.filter((p) => s >= p.a - .001 && s <= p.b + .001); if (need.every((p) => insts[p.n]?.status === 'ready') && !building) break; await new Promise((r) => setTimeout(r, 25)); }
        state.dt = 1 / 60; state.abs = t; state.t = (T0 + t) % DUR; state.arrive = arrive; draw(s); renderer.getContext().finish();
        return { calls, tris, scene: activeName, held: Object.keys(insts), cut: +cutFade.toFixed(2) };
      };
      window.__measure = () => measure();
      window.__still = (type, quality) => canvas.toDataURL(type, quality); // read in the same task as the draw
      window.__ready = true;
    } else { requestAnimationFrame(frame); world.set(liveWorld); window.__ready = true; }
  })();
}
