// One renderer, one clock, one scroll read, one pointer, one stats log. Every concept starts here.
// The canvas never resizes on URL-bar moves and nothing allocates inside a frame.
import * as THREE from 'three';
import { DUR } from './data.js';

export const q = new URLSearchParams(location.search);
export const lerp = (a, b, t) => a + (b - a) * t;
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const smooth = (x) => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };

// A tiled streak noise: R and G across the grain, B fine speckle. Made once, no file to fetch.
export function grainTexture(size = 256, streak = 24) {
  const n = size * size, d = new Uint8Array(n * 4);
  let seed = 7; const r = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const a = new Float32Array(n), b = new Float32Array(n), c = new Float32Array(n);
  for (let i = 0; i < n; i++) { a[i] = r(); b[i] = r(); c[i] = r(); }
  const blur = (s) => { const o = new Float32Array(n); for (let y = 0; y < size; y++) { let acc = 0; for (let k = 0; k < streak; k++) acc += s[y * size + k]; for (let x = 0; x < size; x++) { o[y * size + x] = acc / streak; acc += s[y * size + (x + streak) % size] - s[y * size + x]; } } return o; };
  const A = blur(a), B = blur(b);
  const norm = (v) => clamp(.5 + (v - .5) * Math.sqrt(streak) * 1.7);
  for (let i = 0; i < n; i++) { d[i * 4] = norm(A[i]) * 255; d[i * 4 + 1] = norm(B[i]) * 255; d[i * 4 + 2] = c[i] * 255; d[i * 4 + 3] = 255; }
  const t = new THREE.DataTexture(d, size, size, THREE.RGBAFormat); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true; return t;
}

// A studio of light panels, baked once into one prefiltered environment.
export function makeEnv(renderer, panels, ambient = 0x000000) {
  const s = new THREE.Scene(); s.background = new THREE.Color(ambient);
  for (const p of panels) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(p.w, p.h), new THREE.MeshBasicMaterial({ color: new THREE.Color(p.c ?? 0xffffff).multiplyScalar(p.i), side: THREE.DoubleSide }));
    m.position.set(...p.at); m.lookAt(0, 0, 0); s.add(m);
  }
  const g = new THREE.PMREMGenerator(renderer); const rt = g.fromScene(s, 0, .1, 100); g.dispose(); return rt.texture;
}

const POST_V = 'in vec2 position;out vec2 vU;void main(){vU=position*.5+.5;gl_Position=vec4(position,0.,1.);}';
const POST_F = `precision highp float;in vec2 vU;out vec4 o;uniform sampler2D tC,tD;uniform vec4 uF;uniform vec2 uP;uniform float uV;
const int N=12;
float lin(float d){float z=d*2.-1.;return 2.*uF.x*uF.y/(uF.y+uF.x-z*(uF.y-uF.x));}
void main(){float z=lin(texture(tD,vU).r);float c=(z-uF.z)/uF.w;c=clamp(c,-1.,1.)*uP.x;float a=abs(c);vec3 col=texture(tC,vU).rgb;
if(a>.0012){vec3 s=col;float w=1.;for(int i=1;i<=N;i++){float t=float(i)*2.39996;float r=sqrt(float(i)/float(N))*a;vec2 d=vec2(cos(t),sin(t))*r*vec2(uP.y,1.);s+=texture(tC,vU+d).rgb;w+=1.;}col=s/w;}
vec2 q=vU-.5;col*=1.-uV*dot(q,q)*1.6;float g=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));col+=(g-.5)/170.;o=vec4(col,1.);}`;

export function app(setup, opts = {}) {
  const canvas = document.getElementById('gl');
  const dof = opts.dof && !q.has('nodof');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: !dof, alpha: false, stencil: false, powerPreference: 'high-performance' });
  renderer.toneMapping = opts.tone ?? THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = opts.exposure ?? 1;
  renderer.setClearColor(0x0B0B0C, 1); renderer.info.autoReset = false;
  const scene = new THREE.Scene(); const camera = new THREE.PerspectiveCamera(30, 1, opts.near ?? 1, opts.far ?? 400);
  const state = { t: 0, abs: 0, dt: 1 / 60, scroll: 0, px: 0, py: 0, aspect: 1, portrait: true };

  let rt = null, post = null, postScene = null, postCam = null;
  if (dof) {
    rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.UnsignedByteType, samples: 4, depthTexture: new THREE.DepthTexture(4, 4, THREE.UnsignedIntType), colorSpace: THREE.SRGBColorSpace });
    rt.texture.internalFormat = 'RGBA8'; rt.isXRRenderTarget = true; // tone map and sRGB inside the material pass, so the target stays 8 bit
    rt.texture.minFilter = rt.texture.magFilter = THREE.LinearFilter;
    post = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: POST_V, fragmentShader: POST_F, depthTest: false, depthWrite: false, uniforms: { tC: { value: rt.texture }, tD: { value: rt.depthTexture }, uF: { value: new THREE.Vector4(1, 100, 10, 10) }, uP: { value: new THREE.Vector2(.01, 1) }, uV: { value: opts.vignette ?? .5 } } });
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 3, -1, -1, 3]), 2));
    postScene = new THREE.Scene(); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e3); const tri = new THREE.Mesh(g, post); tri.frustumCulled = false; postScene.add(tri); postCam = new THREE.Camera();
  }

  let W = 0;
  function resize(force) {
    const w = innerWidth, h = Math.max(innerHeight, document.documentElement.clientHeight);
    if (!force && w === W) return; W = w;
    const lvh = canvas.clientHeight || h, mp = w < 900 ? 1.6e6 : 2.6e6;
    const dpr = Math.min(devicePixelRatio || 1, 2, Math.sqrt(mp / (w * lvh)));
    renderer.setPixelRatio(dpr); renderer.setSize(w, lvh, false);
    camera.aspect = w / lvh; camera.updateProjectionMatrix();
    state.aspect = camera.aspect; state.portrait = camera.aspect < 1;
    if (rt) rt.setSize(Math.round(w * dpr), Math.round(lvh * dpr));
    measure();
  }

  // Scroll, read directly each frame with no smoothing: picture and words stay under the thumb.
  let tops = [];
  function measure() { tops = [...document.querySelectorAll('[data-screen]')].map((s, i) => s.offsetTop + (i === 0 ? 0 : s.offsetHeight - innerHeight) * .5); }
  const readScroll = () => { const y = scrollY; let i = 0; while (i < tops.length - 2 && y > tops[i + 1]) i++; const a = tops[i], b = tops[i + 1] ?? a + 1; return i + clamp((y - a) / (b - a)); };

  const ptr = { x: 0, y: 0 };
  addEventListener('pointermove', (e) => { ptr.x = e.clientX / innerWidth * 2 - 1; ptr.y = e.clientY / innerHeight * 2 - 1; }, { passive: true });
  addEventListener('touchmove', (e) => { const t = e.touches[0]; if (t) { ptr.x = t.clientX / innerWidth * 2 - 1; ptr.y = t.clientY / innerHeight * 2 - 1; } }, { passive: true });

  const still = matchMedia('(prefers-reduced-motion:reduce)').matches;
  const log = [], js = []; let last = 0, running = true;
  let update = null;

  function draw() {
    const t0 = performance.now();
    renderer.info.reset();
    update(state);
    if (dof) {
      const f = state.focus ?? [10, 10, .006];
      post.uniforms.uF.value.set(camera.near, camera.far, f[0], f[1]); post.uniforms.uP.value.set(f[2], 1 / camera.aspect);
      renderer.setRenderTarget(rt); renderer.clear(); renderer.render(scene, camera); renderer.setRenderTarget(null);
      state.calls = renderer.info.render.calls; state.tris = renderer.info.render.triangles; renderer.render(postScene, postCam);
    } else { renderer.render(scene, camera); state.calls = renderer.info.render.calls; state.tris = renderer.info.render.triangles; }
    js.push(performance.now() - t0);
    if (log.length > 20000) { log.length = 0; js.length = 0; }
  }
  function frame(now) {
    if (!running) return;
    requestAnimationFrame(frame);
    const dt = last ? Math.min(.1, (now - last) / 1000) : 1 / 60; if (last) log.push(now - last); last = now;
    state.dt = dt; if (!still) { state.abs += dt; state.t = state.abs % DUR; }
    state.scroll = readScroll();
    const a = 1 - Math.exp(-dt * 6); state.px += (ptr.x - state.px) * a; state.py += (ptr.y - state.py) * a;
    draw();
  }
  document.addEventListener('visibilitychange', () => { last = 0; });

  (async () => {
    await document.fonts.load('500 40px "Host Grotesk"').catch(() => {});
    update = await setup({ renderer, scene, camera, state });
    resize(true);
    addEventListener('resize', () => resize(false));
    if (q.has('capture')) {
      running = false; document.documentElement.style.scrollBehavior = 'auto';
      // Deterministic stepping for stills and clips: time and scroll are set from outside.
      window.__seek = (t, y) => { if (y != null) scrollTo(0, y); state.dt = 1 / 60; state.abs = t; state.t = t % DUR; state.scroll = readScroll(); draw(); renderer.getContext().finish(); return { calls: state.calls, tris: state.tris }; };
      window.__measure = () => { measure(); return tops; };
      window.__seek(0, 0); window.__ready = true;
    } else {
      requestAnimationFrame(frame); window.__ready = true;
    }
    window.__tops = () => { measure(); return tops; };
    window.__stats = () => { const s = [...log].sort((a, b) => a - b), j = [...js].sort((a, b) => a - b), p = (a, x) => +(a[Math.floor(a.length * x)] ?? 0).toFixed(1); return { frames: s.length, rafHz: s.length ? Math.round(1000 / p(s, .5)) : 0, p50: p(s, .5), p95: p(s, .95), p99: p(s, .99), worst: +(s[s.length - 1] ?? 0).toFixed(1), over25pct: +(100 * s.filter((v) => v > 25).length / (s.length || 1)).toFixed(2), jsP50: p(j, .5), jsP95: p(j, .95), calls: state.calls, tris: state.tris, dpr: renderer.getPixelRatio(), passes: dof ? 2 : 1, canvas: [canvas.width, canvas.height] }; };
    window.__reset = () => { log.length = 0; js.length = 0; };
  })();
}

// Camera path: keys per screen, per layout. Each key: p position, t target, fov, focus [dist, range, blur].
const V = new THREE.Vector3(), T = new THREE.Vector3();
export function cameraPath(keys) {
  return (camera, state, sway = .4) => {
    const set = state.portrait ? keys.phone : keys.wide;
    const i = Math.min(set.length - 2, Math.floor(state.scroll)), f = smooth((state.scroll - i - .12) / .76);
    const a = set[i], b = set[i + 1];
    V.set(lerp(a.p[0], b.p[0], f), lerp(a.p[1], b.p[1], f), lerp(a.p[2], b.p[2], f));
    T.set(lerp(a.t[0], b.t[0], f), lerp(a.t[1], b.t[1], f), lerp(a.t[2], b.t[2], f));
    V.x += state.px * sway + Math.sin(state.abs * .21) * sway * .5; V.y -= state.py * sway * .5 - Math.sin(state.abs * .17) * sway * .25;
    camera.position.copy(V); camera.lookAt(T);
    const fov = lerp(a.fov, b.fov, f); if (fov !== camera.fov) { camera.fov = fov; camera.updateProjectionMatrix(); }
    if (a.focus) state.focus = [lerp(a.focus[0], b.focus[0], f), lerp(a.focus[1], b.focus[1], f), lerp(a.focus[2], b.focus[2], f)];
  };
}
