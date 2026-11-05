import songs from '../data/songs.json';
import { VERT, SCENE, RESOLVE, DOWN, COMPOSITE } from './shaders.js';

const params = new URLSearchParams(location.search);
const root = document.documentElement;
const film = document.getElementById('film');
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
const sections = [...document.querySelectorAll('.beat')];
const says = sections.map((s) => s.querySelector('.say'));
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const soft = (t) => t * t * t * (t * (t * 6 - 15) + 10);

const BLOB = 0, WORD = 1, LATHE = 2, PLATTER = 3, PLATES = 4, STRING = 5, BALL = 6, SYMBOL = 7;

// One key per moment on the page: where the metal is, what it is, how much the music still moves it.
// shift and zoom are lens moves, so nothing is ever skewed by perspective. P is the phone's own composition.
const K = (id, o) => ({ id, shift: [0, 0], shiftP: [0, .95], zoom: 1, zoomP: 1, fluid: 1, rot: [0, 0, 0], sway: .05, key: 8, type: 0, box: [1.3, 1.3, 1.3], bloom: .5, sep: 0, k: .3, r1: .7, r2: .7, neck: 0, dim: .86, front: 0, room: 1.3, topFade: 1, flags: 1, lights: 1, fill: 0, ...o });
const blobBox = { box: [2.7, 1.5, 1.2], boxP: [1.2, 2.4, 1.2] };
const KEYS = [
  /* 0 hero      */ K(BLOB, { ...blobBox, shift: [.74, .4], shiftP: [0, .96], sep: .74, sepP: .9, k: .05, r1: .52, r1P: .6, r2: .4, r2P: .44 }),
  /* 1 statement */ K(BLOB, { ...blobBox, shift: [1.5, .02], shiftP: [.5, .9], sep: .82, k: .05, r1: .72, r2: .5 }),
  /* 2 phone     */ K(BLOB, { ...blobBox, shift: [.0, .42], shiftP: [0, .95], zoom: 1.04, sep: 1.42, k: .05, r1: .5, r2: .58, fluid: .22 }),
  /* 3 party     */ K(BLOB, { ...blobBox, shift: [-1, 0], shiftP: [0, .98], sep: .62, k: .05, r1: .56, r2: .54, fluid: 1.5 }),
  /* 4 nothing   */ K(BLOB, { ...blobBox, shift: [.64, .34], shiftP: [0, 1], zoom: 1.06, sep: .96, k: .05, r1: .62, r2: .62, fluid: .05, sway: .012, type: .9 }),
  /* 5 opening   */ K(BLOB, { ...blobBox, shift: [.56, 0], shiftP: [0, -.75], sep: 1.5, sepP: 2.4, k: .05, r1: .82, r2: .2 }),
  /* 6 hard part */ K(BLOB, { ...blobBox, shift: [0, .42], shiftP: [0, .95], zoom: 1.1, zoomP: 1.1, sep: .8, k: .05, r1: .64, r2: .56, merge: true }),
  /* 7 never     */ K(BLOB, { ...blobBox, shift: [0, .42], shiftP: [0, 1], sep: 1.3, k: .1, r1: .4, r2: .38, neck: .05, fluid: .5 }),
  /* 8 heard all */ K(LATHE, { shift: [0, .3], shiftP: [0, 1.22], zoomP: .96, box: [2.2, .8, .8], boxP: [.8, 2.2, .8], rotP: [0, 0, 1.5708], sway: .03, key: 9, fluid: .6 }),
  /* 9 one file  */ K(WORD, { shift: [0, .28], shiftP: [0, .85], box: [2, 1.1, .5], rot: [-.08, .14, 0], sway: .06, key: 8.5, fluid: .55, front: 1.1 }),
  /* 10 everyone */ K(BALL, { shift: [.82, -.2], shiftP: [.3, 1.2], zoom: 1.2, zoomP: .92, box: [1.2, 1.2, 1.2], sway: 0, key: 7, type: 1 }),
  /* 11 DJs      */ K(PLATTER, { shift: [-.98, 0], shiftP: [.1, 1.32], zoom: 1, zoomP: .78, box: [1.2, 1.2, 1.2], rot: [.9, .3, .16], key: 8, bloom: .45, room: 1.7 }),
  /* 12 later    */ K(PLATES, { shift: [.8, 0], shiftP: [0, 1], zoomP: .86, box: [1.1, 1.1, 1.1], rot: [.42, .3, 0], sway: .06, bloom: .45 }),
  /* 13 steps    */ K(STRING, { shift: [0, .62], shiftP: [0, 1.5], box: [3.3, .5, .3], sway: .012, key: 10, bloom: .9, room: 3 }),
  /* 14 price    */ K(BLOB, { ...blobBox, shift: [1.02, .05], shiftP: [0, 1.05], sep: 0, k: .3, r1: .62, r2: .62, room: 1.3 }),
  /* 15 closing  */ K(SYMBOL, { shift: [0, .18], shiftP: [0, .62], box: [1, 1, .2], fluid: 0, sway: 0, key: 7.5, bloom: 0, dim: 0, front: 1.5, room: 0, topFade: 0, flags: 0, lights: 0, fill: 1.1 }),
];
const MERGE = KEYS.findIndex((k) => k.merge);

// ---------- the songs ----------
class Player {
  constructor(s) {
    this.s = s; this.pos = 0; this.phase = 0; this.low = this.mid = this.high = 0; this.lastBeat = -1;
    this.rings = [[9, 0], [9, 0], [9, 0]]; this.bpm = s.bpm;
  }
  read(arr, pos) {
    const n = arr.length, i = Math.floor(pos) % n, f = pos - Math.floor(pos);
    return lerp(arr[i], arr[(i + 1) % n], f) / 99;
  }
  step(dt, t) {
    const spb = this.s.stepsPerBeat;
    this.pos = (this.pos + dt * this.bpm / 60 * spb) % this.s.steps;
    const slew = (v, tgt, up, dn) => v + (tgt - v) * (1 - Math.exp(-dt * (tgt > v ? up : dn)));
    // Heavy metal: quick to take the hit, slow to let it go.
    this.low = slew(this.low, this.read(this.s.low, this.pos), 14, 2.6);
    this.mid = slew(this.mid, this.read(this.s.mid, this.pos), 5, 1.6);
    this.high = slew(this.high, this.read(this.s.high, this.pos), 18, 5);
    const song = this.read(this.s.energy, t / 180 * this.s.energy.length);
    this.phase += dt * (.16 + .6 * this.mid) * (.7 + .5 * song);
    for (const r of this.rings) r[0] += dt;
    const beat = Math.floor(this.pos / spb);
    if (beat !== this.lastBeat) {
      this.lastBeat = beat;
      const hit = this.s.low[beat * spb] / 99;
      this.rings.pop();
      this.rings.unshift([0, hit * (beat % 4 === 0 ? 1 : .55)]);
    }
  }
  vec() { return [this.low, this.mid, this.high, this.phase]; }
  flat() { return this.rings.flat(); }
}
const A = new Player(songs.a), B = new Player(songs.b);
B.pos = songs.b.steps / 2 + 1.5;
for (let n = 0; n < 240; n++) { A.step(1 / 30, n / 30); B.step(1 / 30, n / 30); }

// The whole of one song handing to the whole of the next, as one radius along an axis.
function profile() {
  const N = 256, out = new Float32Array(N), en = (s, x) => {
    const a = s.energy, p = clamp(x) * (a.length - 1), i = Math.floor(p), f = p - i;
    return lerp(a[i], a[Math.min(i + 1, a.length - 1)], f) / 99;
  };
  for (let i = 0; i < N; i++) {
    const x = i / (N - 1), w = smooth(.42, .58, x);
    const e = lerp(en(songs.a, x / .58), en(songs.b, (x - .42) / .58), w);
    out[i] = (.06 + .5 * Math.pow(e, 1.7)) * smooth(0, .012, x) * smooth(1, .988, x);
  }
  const blur = new Float32Array(N);
  for (let pass = 0; pass < 4; pass++) {
    for (let i = 0; i < N; i++) blur[i] = (out[Math.max(i - 1, 0)] + 2 * out[i] + out[Math.min(i + 1, N - 1)]) / 4;
    out.set(blur);
  }
  return out;
}

// ---------- the word's distance field ----------
function edt1d(g, n, off, step, d, v, z) {
  v[0] = 0; z[0] = -1e20; z[1] = 1e20;
  for (let q = 0; q < n; q++) d[q] = g[off + q * step];
  for (let q = 1, k = 0; q < n; q++) {
    let s;
    do { const r = v[k]; s = (d[q] - d[r] + q * q - r * r) / (q - r) / 2; } while (s <= z[k] && --k > -1);
    k++; v[k] = q; z[k] = s; z[k + 1] = 1e20;
  }
  for (let q = 0, k = 0; q < n; q++) {
    while (z[k + 1] < q) k++;
    const r = v[k], t = q - r;
    g[off + q * step] = d[r] + t * t;
  }
}
function wordField(text, W, H) {
  const c = document.createElement('canvas'); c.width = W; c.height = H;
  const x = c.getContext('2d', { willReadFrequently: true });
  x.font = `700 ${H * .92}px "Host Grotesk", sans-serif`;
  try { x.letterSpacing = `${-H * .036}px`; } catch { /* older browsers set it wider */ }
  x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillStyle = '#fff';
  x.fillText(text, W / 2, H * .47);
  const a = x.getImageData(0, 0, W, H).data, n = W * H;
  const outer = new Float64Array(n), inner = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const v = a[i * 4 + 3] / 255;
    outer[i] = v >= 1 ? 0 : v <= 0 ? 1e20 : Math.pow(Math.max(0, .5 - v), 2);
    inner[i] = v >= 1 ? 1e20 : v <= 0 ? 0 : Math.pow(Math.max(0, v - .5), 2);
  }
  const m = Math.max(W, H), d = new Float64Array(m), v = new Uint16Array(m), z = new Float64Array(m + 1);
  for (const g of [outer, inner]) {
    for (let cx = 0; cx < W; cx++) edt1d(g, H, cx, W, d, v, z);
    for (let cy = 0; cy < H; cy++) edt1d(g, W, cy * W, 1, d, v, z);
  }
  let f = new Float32Array(n);
  for (let y = 0; y < H; y++) for (let i = 0; i < W; i++) {
    const s = y * W + i;
    f[(H - 1 - y) * W + i] = (Math.sqrt(outer[s]) - Math.sqrt(inner[s])) / W;
  }
  // A small blur takes the pixel grid out of the mirror.
  for (let pass = 0; pass < 6; pass++) {
    const g = new Float32Array(n);
    for (let y = 0; y < H; y++) for (let i = 0; i < W; i++) {
      const u = Math.max(y - 1, 0) * W, b = Math.min(y + 1, H - 1) * W, l = Math.max(i - 1, 0), r = Math.min(i + 1, W - 1);
      g[y * W + i] = (f[u + i] + f[b + i] + f[y * W + l] + f[y * W + r] + 4 * f[y * W + i]) / 8;
    }
    f = g;
  }
  return f;
}

// ---------- GL plumbing ----------
function makeRenderer(canvas) {
  const gl = canvas.getContext('webgl2', { antialias: false, alpha: false, depth: false, stencil: false, powerPreference: 'high-performance', preserveDrawingBuffer: params.has('bake') });
  if (!gl) return null;
  const float = gl.getExtension('EXT_color_buffer_float') || gl.getExtension('EXT_color_buffer_half_float');
  gl.getExtension('OES_texture_float_linear');
  const timer = gl.getExtension('EXT_disjoint_timer_query_webgl2');
  const IF = float ? gl.RG16F : gl.RG8, TY = float ? gl.HALF_FLOAT : gl.UNSIGNED_BYTE;
  const asyncCompile = gl.getExtension('KHR_parallel_shader_compile');

  function program(fs) {
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s);
      p._sh = (p._sh || []).concat(s);
    }
    gl.linkProgram(p);
    return p;
  }
  function ready(p) {
    if (asyncCompile && !gl.getProgramParameter(p, asyncCompile.COMPLETION_STATUS_KHR)) return false;
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
      console.error(gl.getProgramInfoLog(p), ...p._sh.map((s) => gl.getShaderInfoLog(s)));
      throw new Error('shader failed');
    }
    p.u = {};
    const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const a = gl.getActiveUniform(p, i); const name = a.name.replace('[0]', ''); p.u[name] = gl.getUniformLocation(p, a.name); }
    return true;
  }
  function rt(w, h) {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, IF, w, h, 0, gl.RG, TY, null);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    const f = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, f);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT);
    return { t, f, w, h };
  }
  function freeRt(r) { gl.deleteTexture(r.t); gl.deleteFramebuffer(r.f); }
  function data(unit, internal, w, h, format, type, px, wrap = gl.CLAMP_TO_EDGE) {
    const t = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, internal, w, h, 0, format, type, px);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, wrap], [gl.TEXTURE_WRAP_T, wrap]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    return t;
  }

  const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
  const progs = { scene: program(SCENE(72, 16)), resolve: program(RESOLVE), down: program(DOWN), comp: program(COMPOSITE) };
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);

  const R = { gl, progs, ready, rt, freeRt, data, timer, buffers: null, scale: 0 };
  const isPhone = () => innerHeight > innerWidth;

  R.resize = (scale) => {
    const dpr = Math.min(devicePixelRatio || 1, 2);
    const b = film.getBoundingClientRect();
    const cw = Math.round(b.width * dpr), ch = Math.round(b.height * dpr);
    if (canvas.width !== cw || canvas.height !== ch) { canvas.width = cw; canvas.height = ch; }
    const w = Math.max(160, Math.round(cw * scale)), h = Math.max(160, Math.round(ch * scale));
    if (R.buffers && R.buffers.w === w && R.buffers.h === h) return;
    if (R.buffers) { const o = R.buffers; [o.scene, o.h0, o.h1, ...o.down, ...o.up].forEach(freeRt); }
    const sizes = [2, 4, 8].map((d) => [Math.max(2, w >> Math.log2(d)), Math.max(2, h >> Math.log2(d))]);
    R.buffers = { w, h, scene: rt(w, h), h0: rt(w, h), h1: rt(w, h), down: sizes.map(([a, c]) => rt(a, c)), up: sizes.map(([a, c]) => rt(a, c)), fresh: true };
    R.scale = scale;
  };
  R.isPhone = isPhone;
  return R;
}

function use(gl, p, tex = {}) {
  gl.useProgram(p);
  let unit = 8;
  for (const [name, t] of Object.entries(tex)) {
    if (p.u[name] === undefined) continue;
    gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(p.u[name], unit); unit++;
  }
}
const mat = ([x, y, z]) => {
  const cx = Math.cos(x), sx = Math.sin(x), cy = Math.cos(y), sy = Math.sin(y), cz = Math.cos(z), sz = Math.sin(z);
  // Rx * Ry * Rz, written column by column for GL.
  return [cy * cz, sx * sy * cz + cx * sz, -cx * sy * cz + sx * sz, -cy * sz, -sx * sy * sz + cx * cz, cx * sy * sz + sx * cz, sy, -sx * cy, cx * cy];
};

// ---------- the page's scroll ----------
let tops = [], heights = [], vh = innerHeight;
function measure() {
  vh = innerHeight;
  tops = sections.map((s) => s.getBoundingClientRect().top + scrollY);
  heights = sections.map((s) => s.offsetHeight);
}
function scrollToU(y) {
  for (let i = sections.length - 1; i >= 0; i--) {
    if (y >= tops[i] - 1) return i + clamp((y - tops[i]) / Math.max(1, heights[i] - vh));
  }
  return 0;
}

// Every headline has its own window. They can't overlap: one is gone before the next starts.
function placeText(u) {
  const active = Math.min(Math.floor(u), says.length - 1);
  says.forEach((el, i) => {
    const p = u - i;
    if (p < -.2 || p > 1.2) { if (el._o !== 0) { el.style.opacity = 0; el._o = 0; el.style.visibility = 'hidden'; } return; }
    const first = i === 0, last = i === says.length - 1;
    const inn = first ? 1 : smooth(.14, .26, p), out = last ? 1 : 1 - smooth(.6, .7, p);
    const o = Math.min(inn, out);
    const y = (1 - soft(inn)) * 28 - (1 - out) * 16;
    if (el._o !== o || el._y !== y) {
      el.style.opacity = o; el.style.transform = `translate3d(0,${y.toFixed(2)}px,0)`;
      el.style.visibility = o > 0 ? 'visible' : 'hidden';
      el._o = o; el._y = y;
    }
  });
  return says[active];
}

// The headline, hung in the room for the metal to reflect.
function typeCanvas() {
  const c = document.createElement('canvas'); c.width = 1024; c.height = 512;
  const x = c.getContext('2d');
  return (el) => {
    x.fillStyle = '#000'; x.fillRect(0, 0, 1024, 512);
    x.fillStyle = '#fff'; x.textAlign = 'center'; x.textBaseline = 'middle';
    const words = el.querySelector('h1,h2').textContent.split(/\s+/), lines = [];
    const size = 124;
    x.font = `600 ${size}px "Host Grotesk", sans-serif`;
    try { x.letterSpacing = '-4px'; } catch { /* fine */ }
    let line = '';
    for (const w of words) { const n = line ? `${line} ${w}` : w; if (x.measureText(n).width > 900 && line) { lines.push(line); line = w; } else line = n; }
    lines.push(line);
    lines.forEach((l, i) => x.fillText(l, 512, 256 + (i - (lines.length - 1) / 2) * size * 1.02));
    return c;
  };
}

// ---------- stills ----------
// Each moment becomes one composed frame that scrolls with its words. Nothing moves, nothing is missing.
function stillsMode(reason) {
  root.classList.add('stills');
  film.remove();
  const prefix = innerHeight > innerWidth ? 'p' : 'd';
  const frames = sections.map((s) => s.querySelector('.frame'));
  const paint = (el) => { el.style.backgroundImage = `url(stills/${prefix}-${frames.indexOf(el)}.webp)`; };
  paint(frames[0]);
  const io = new IntersectionObserver((es) => {
    for (const e of es) if (e.isIntersecting) { paint(e.target); io.unobserve(e.target); }
  }, { rootMargin: '100% 0px' });
  frames.forEach((f) => io.observe(f));
  says.forEach((el) => { el.style.opacity = ''; el.style.transform = ''; el.style.visibility = ''; });
  window.__stats = { ...(window.__stats || {}), mode: 'stills', reason };
}

// ---------- the film ----------
function start() {
  const canvas = document.createElement('canvas');
  film.appendChild(canvas);
  const R = makeRenderer(canvas);
  if (!R) return stillsMode('no webgl2');
  const { gl, progs } = R;
  const bake = params.has('bake');
  const manual = bake || params.has('capture');
  if (bake) root.classList.add('bake');
  if (params.has('notext')) root.classList.add('notext');

  const profTex = R.data(1, gl.R16F, 256, 1, gl.RED, gl.FLOAT, profile());
  const typeTex = R.data(2, gl.RGBA, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([0, 0, 0, 255]));
  const makeType = typeCanvas();
  let wordTex = R.data(0, gl.R16F, 1, 1, gl.RED, gl.FLOAT, new Float32Array([1]));
  document.fonts.load('700 100px "Host Grotesk"').catch(() => {}).then(() => {
    const W = 1024, H = 512, f = wordField('one', W, H);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, wordTex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R16F, W, H, 0, gl.RED, gl.FLOAT, f);
  });

  let scale = +(params.get('scale') || (R.isPhone() ? .62 : .68));
  const MAXS = 1, MINS = .36;
  R.resize(scale);

  // state
  const halton = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
  let fr = 0, t = 0, ySmooth = scrollY, last = performance.now(), typeFor = -1, typeLevel = 0;
  let pointerX = 0, envPointer = 0, queries = [], gpuMs = 0, dtAvg = 16.7, sinceChange = 0, slowFrames = 0, started = false;
  addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse') pointerX = e.clientX / innerWidth - .5; }, { passive: true });

  const st = window.__stats = { mode: 'live', dts: [], gpu: [], scale, renderer: (() => { const e = gl.getExtension('WEBGL_debug_renderer_info'); return e ? gl.getParameter(e.UNMASKED_RENDERER_WEBGL) : '?'; })() };

  measure();
  addEventListener('resize', () => { measure(); R.resize(scale); });

  function render(dt) {
    const portrait = R.isPhone();
    const u = scrollToU(ySmooth);
    t += dt;
    const active = placeText(u);

    // which two moments are we between?
    let i = Math.min(Math.floor(u), KEYS.length - 1), p = u - i, j = i, f = 0;
    if (p > .7 && i < KEYS.length - 1) { j = i + 1; f = soft((p - .7) / .45); }
    else if (p < .15 && i > 0) { j = i; i -= 1; f = soft((p + .3) / .45); }
    const a = KEYS[i], b = KEYS[j];
    const pick = (k, name) => (portrait && k[`${name}P`] !== undefined ? k[`${name}P`] : k[name]);

    // the handover itself: tempos meet, then the bodies do
    const lock = smooth(MERGE - .8, MERGE + .1, u);
    const w = smooth(MERGE + .1, MERGE + .9, u);
    A.bpm = songs.a.bpm;
    B.bpm = lerp(songs.b.bpm, songs.a.bpm, lock);
    if (lock > 0) {
      const period = songs.a.stepsPerBeat;
      let e = ((A.pos - B.pos) % period + period) % period;
      if (e > period / 2) e -= period;
      B.pos += e * lock * Math.min(1, dt * 1.2);
    }
    A.step(dt, t); B.step(dt, t + 40);
    const SA = A.vec(), SB = B.vec();
    const SM = SA.map((v, n) => lerp(v, SB[n], w));

    const num = (name) => lerp(pick(a, name), pick(b, name), f);
    let sep = num('sep'), k = num('k'), r1 = num('r1'), r2 = num('r2');
    if (u >= MERGE && u < MERGE + 1.15) {
      // The handover. Two bodies, then a neck, then one.
      const q = clamp(u - MERGE);
      const touch = soft(smooth(.08, .34, q)), join = soft(smooth(.3, .92, q));
      sep = lerp(.8, .58, touch) * (1 - join);
      k = lerp(.05, .2, touch) + join * .7;
      r1 = lerp(.64, .7, q); r2 = lerp(.56, .7, q);
      const next = KEYS[MERGE + 1], out = smooth(MERGE + .92, MERGE + 1.15, u);
      sep = lerp(sep, next.sep, out * out); k = lerp(k, next.k, out); r1 = lerp(r1, next.r1, out); r2 = lerp(r2, next.r2, out);
    }
    const neck = num('neck');
    if (portrait) { sep *= .8; r1 *= .96; r2 *= .96; }
    const dr = (1 - w) * (portrait ? .04 : .06);
    const ax = portrait ? [0, 1, 0] : [1, 0, 0];
    const drift = [dr * Math.sin(t * .23), dr * Math.cos(t * .19), dr * .6 * Math.sin(t * .17 + 1)];
    const c1 = [-ax[0] * sep * (portrait ? -1 : 1) + drift[0], -ax[1] * sep * (portrait ? -1 : 1) + drift[1], drift[2]];
    const c2 = [ax[0] * sep * (portrait ? -1 : 1) - drift[1], ax[1] * sep * (portrait ? -1 : 1) - drift[0], -drift[2]];

    const shift = [0, 1].map((n) => lerp(pick(a, 'shift')[n], pick(b, 'shift')[n], f) * .5);
    const zoom = lerp(pick(a, 'zoom'), pick(b, 'zoom'), f);
    const sw = lerp(a.sway, b.sway, f);
    const rA = pick(a, 'rot'), rB = pick(b, 'rot');
    const rot = [0, 1, 2].map((n) => lerp(rA[n], rB[n], f));
    rot[0] += sw * Math.sin(t * .31);
    rot[1] += sw * 1.5 * Math.sin(t * .23 + .7);
    rot[2] += sw * .4 * Math.sin(t * .19);
    const fluid = lerp(a.fluid, b.fluid, f) + (a.id !== b.id ? Math.sin(f * Math.PI) * .9 : 0);
    const boxA = pick(a, 'box'), boxB = pick(b, 'box');
    const box = f > 0 ? boxA.map((v, n) => Math.max(v, boxB[n])) : boxA;
    const stepF = (a.id === LATHE || b.id === LATHE || a.id === STRING || b.id === STRING) ? .8 : .95;
    envPointer += (pointerX - envPointer) * (1 - Math.exp(-dt * 2));
    const endStill = smooth(KEYS.length - 1.7, KEYS.length - 1, u);
    const envA = lerp(i, j, f) * .62 + .3 + (1 - endStill) * .035 * Math.sin(t * .2) + envPointer * .22 + (endStill) * .32 * Math.sin(t * .28);

    // what the metal is reflecting
    const activeIdx = says.indexOf(active);
    const keyType = lerp(a.type, b.type, f);
    if (typeFor !== activeIdx && keyType > 0 && typeLevel < .02) {
      typeFor = activeIdx;
      gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, typeTex);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, makeType(active));
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    }
    typeLevel = typeFor === activeIdx ? keyType * (active._o === undefined ? 1 : active._o) : Math.max(0, typeLevel - dt * 3);

    const B_ = R.buffers;
    const q = R.timer && queries.length < 3 ? gl.createQuery() : null;
    if (q) gl.beginQuery(R.timer.TIME_ELAPSED_EXT, q);

    // scene
    gl.bindFramebuffer(gl.FRAMEBUFFER, B_.scene.f);
    gl.viewport(0, 0, B_.w, B_.h);
    const s = progs.scene;
    use(gl, s, { uWord: wordTex, uProfile: profTex, uType: typeTex });
    const u_ = s.u;
    fr++;
    gl.uniform2f(u_.uRes, B_.w, B_.h);
    gl.uniform2f(u_.uJit, halton(fr % 16 + 1, 2) - .5, halton(fr % 16 + 1, 3) - .5);
    gl.uniform2fv(u_.uShift, shift);
    gl.uniform1f(u_.uZoom, zoom);
    gl.uniform1f(u_.uEnvA, envA);
    gl.uniform1f(u_.uKey, lerp(a.key, b.key, f));
    gl.uniform1f(u_.uRoom, num('room'));
    gl.uniform1f(u_.uFlags, num('flags'));
    gl.uniform1f(u_.uLights, num('lights'));
    gl.uniform1f(u_.uFill, num('fill'));
    gl.uniform1f(u_.uFront, num('front'));
    gl.uniform1f(u_.uSweep, -.34 + .1 * Math.sin(t * .27) + .24 * (smooth(KEYS.length - 1.2, KEYS.length - .4, u) - .5));
    gl.uniform1f(u_.uEps, a.id === WORD || b.id === WORD ? .006 : .0016);
    gl.uniform1f(u_.uPortrait, portrait ? 1 : 0);
    gl.uniform1f(u_.uStep, stepF);
    gl.uniform1i(u_.uA, a.id); gl.uniform1i(u_.uB, b.id);
    gl.uniform1f(u_.uMorph, a.id === b.id ? 0 : f);
    gl.uniform1f(u_.uFluid, fluid);
    gl.uniformMatrix3fv(u_.uRot, false, mat(rot));
    gl.uniform3fv(u_.uBox, box);
    gl.uniform3fv(u_.uC1, c1); gl.uniform3fv(u_.uC2, c2);
    gl.uniform1f(u_.uR1, r1); gl.uniform1f(u_.uR2, r2); gl.uniform1f(u_.uK, k); gl.uniform1f(u_.uNeck, neck); gl.uniform1f(u_.uBounce, 1);
    gl.uniform4fv(u_.uSA, SA); gl.uniform4fv(u_.uSB, SB); gl.uniform4fv(u_.uSM, SM);
    gl.uniform2fv(u_.uRA, A.flat()); gl.uniform2fv(u_.uRB, B.flat()); gl.uniform2fv(u_.uRM, (w < .5 ? A : B).flat());
    gl.uniform2fv(u_.uWordSize, portrait ? [2.3, 1.15] : [3.1, 1.55]);
    gl.uniform1f(u_.uTypeFade, typeLevel);
    gl.drawArrays(gl.TRIANGLES, 0, 3);

    // history
    const hist = fr % 2 ? B_.h0 : B_.h1, next = fr % 2 ? B_.h1 : B_.h0;
    gl.bindFramebuffer(gl.FRAMEBUFFER, next.f);
    use(gl, progs.resolve, { uCur: B_.scene.t, uHist: hist.t });
    gl.uniform1f(progs.resolve.u.uAlpha, B_.fresh ? 1 : (bake ? 1 / Math.min(fr % 1e6 + 1, 40) : .14));
    B_.fresh = false;
    gl.drawArrays(gl.TRIANGLES, 0, 3);

    // bloom
    const bloom = lerp(a.bloom, b.bloom, f);
    if (bloom > .01) {
      let src = next.t, px = [1 / B_.down[0].w, 1 / B_.down[0].h];
      B_.down.forEach((d, n) => {
        gl.bindFramebuffer(gl.FRAMEBUFFER, d.f); gl.viewport(0, 0, d.w, d.h);
        use(gl, progs.down, { uTex: src });
        gl.uniform2f(progs.down.u.uPx, 1 / d.w, 1 / d.h);
        gl.uniform1f(progs.down.u.uPass, n);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
        src = d.t;
      });
    }

    // to the screen
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, canvas.width, canvas.height);
    const c = progs.comp;
    const fb = film.getBoundingClientRect();
    use(gl, c, { uTex: next.t, uB0: B_.down[0].t, uB1: B_.down[1].t, uB2: B_.down[2].t });
    gl.uniform2f(c.u.uRes, canvas.width, canvas.height);
    gl.uniform2f(c.u.uSrc, B_.w, B_.h);
    gl.uniform1f(c.u.uBloom, bloom);
    gl.uniform1f(c.u.uTopPx, num('topFade') * (portrait ? 64 : 76) * canvas.height / fb.height);
    gl.uniform1f(c.u.uExposure, 1);
    gl.uniform1f(c.u.uSeed, fr % 64);
    // A pool of shadow under the words, so type is always readable over the metal.
    const rect = active.getBoundingClientRect();
    gl.uniform4f(c.u.uDim, (rect.left + rect.width / 2) / fb.width, 1 - (rect.top + rect.height / 2) / fb.height, rect.width / 2 / fb.width, rect.height / 2 / fb.height);
    gl.uniform1f(c.u.uDimAmt, clamp(active._o === undefined ? 1 : active._o) * lerp(a.dim, b.dim, f));
    gl.drawArrays(gl.TRIANGLES, 0, 3);

    if (q) { gl.endQuery(R.timer.TIME_ELAPSED_EXT); queries.push(q); }
    if (queries.length && gl.getQueryParameter(queries[0], gl.QUERY_RESULT_AVAILABLE)) {
      const ms = gl.getQueryParameter(queries[0], gl.QUERY_RESULT) / 1e6;
      gl.deleteQuery(queries.shift());
      if (!gl.getParameter(R.timer.GPU_DISJOINT_EXT)) { gpuMs = gpuMs ? lerp(gpuMs, ms, .1) : ms; st.gpu.push(+ms.toFixed(2)); if (st.gpu.length > 600) st.gpu.shift(); }
    }
    st.u = u; st.scale = scale; st.w = B_.w; st.h = B_.h; st.gpuAvg = gpuMs;
  }

  function adapt(dt) {
    dtAvg = lerp(dtAvg, dt * 1000, .08);
    sinceChange++;
    const load = gpuMs || dtAvg;
    const target = gpuMs ? 11.5 : 16.2;
    if (sinceChange > 45) {
      let want = scale * Math.sqrt(target / Math.max(load, 1));
      want = clamp(want, MINS, MAXS);
      if (Math.abs(want - scale) / scale > .08 && (want < scale || gpuMs || dtAvg < 16.9)) {
        scale = want; R.resize(scale); sinceChange = 0;
      }
    }
    if (scale <= MINS + .01 && dtAvg > 42) { slowFrames++; if (slowFrames > 80) return stop('too slow'); } else slowFrames = 0;
  }
  let raf = 0;
  function stop(why) { cancelAnimationFrame(raf); stillsMode(why); return true; }

  function tick(now) {
    raf = requestAnimationFrame(tick);
    const dt = Math.min((now - last) / 1000, .1); last = now;
    if (!started) {
      if (!Object.values(progs).every((p) => p.u || R.ready(p))) return;
      started = true;
      measure();
      render(.016);
      requestAnimationFrame(() => { film.classList.add('live'); setTimeout(() => film.querySelector('picture')?.remove(), 1200); });
      return;
    }
    st.dts.push(+(dt * 1000).toFixed(1)); if (st.dts.length > 900) st.dts.shift();
    ySmooth += (scrollY - ySmooth) * (1 - Math.exp(-dt * 7.5));
    if (Math.abs(scrollY - ySmooth) < .05) ySmooth = scrollY;
    render(dt);
    if (!params.has('scale')) adapt(dt);
  }

  if (manual) {
    const until = () => new Promise((res) => { const w = () => (Object.values(progs).every((p) => p.u || R.ready(p)) ? res() : setTimeout(w, 50)); w(); });
    window.__film = {
      ready: async () => { await until(); await document.fonts.ready; await new Promise((r) => setTimeout(r, 200)); measure(); film.classList.add('live'); film.querySelector('picture')?.remove(); return true; },
      // Move the film on by dt seconds, exactly as the live loop would.
      step: (dt = 1 / 30) => { ySmooth += (scrollY - ySmooth) * (1 - Math.exp(-dt * 7.5)); render(dt); return st.u; },
      jump: () => { ySmooth = scrollY; },
      settle: (n = 40) => { for (let i = 0; i < n; i++) render(i === 0 ? 3 : .0001); },
      png: () => canvas.toDataURL('image/webp', .86),
      measure,
      tops: () => ({ tops, heights, vh }),
      // Worst-case WCAG contrast of every piece of text against the pixels actually behind it.
      contrast: () => {
        const c2 = document.createElement('canvas'); c2.width = canvas.width; c2.height = canvas.height;
        const x = c2.getContext('2d', { willReadFrequently: true }); x.drawImage(canvas, 0, 0);
        const lin = (v) => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); };
        const lum = (r, g, b) => .2126 * lin(r) + .7152 * lin(g) + .0722 * lin(b);
        const sx = canvas.width / film.clientWidth, sy = canvas.height / film.clientHeight, out = [];
        document.querySelectorAll('h1,h2,p,li,span.fine,.links a,.mark svg').forEach((el) => {
          const say = el.closest('.say');
          if (say && (say.style.visibility === 'hidden' || +say.style.opacity < .5)) return;
          const r = el.getBoundingClientRect();
          if (r.bottom <= 0 || r.top >= innerHeight || !r.width) return;
          const w = Math.max(1, Math.floor(r.width * sx)), h = Math.max(1, Math.floor(r.height * sy));
          const d = x.getImageData(Math.floor(r.left * sx), Math.floor(r.top * sy), w, h).data, ls = [];
          for (let i = 0; i < d.length; i += 4) ls.push(lum(d[i], d[i + 1], d[i + 2]));
          ls.sort((a, b) => a - b);
          const bg = ls[Math.floor(ls.length * .998)];
          const cs = getComputedStyle(el), col = (cs.fill !== 'none' && el.tagName === 'svg' ? cs.fill : cs.color).match(/[\d.]+/g).map(Number);
          const big = parseFloat(cs.fontSize) >= 24;
          const ratio = (lum(...col) + .05) / (bg + .05);
          out.push({ t: (el.textContent || el.tagName).trim().slice(0, 24), ratio: +ratio.toFixed(2), need: big ? 3 : 4.5 });
        });
        return out;
      },
    };
    return;
  }
  raf = requestAnimationFrame(tick);
}

function boot() {
  measure();
  addEventListener('resize', measure);
  if (params.has('stills') || reduced || navigator.connection?.saveData || (navigator.deviceMemory && navigator.deviceMemory < 2)) return stillsMode('asked for stills');
  // The poster paints first; the metal arrives once the browser is idle.
  const go = () => { try { start(); } catch (e) { console.error(e); stillsMode('error'); } };
  if (params.has('bake') || params.has('capture')) return go();
  if ('requestIdleCallback' in window) requestIdleCallback(go, { timeout: 900 }); else setTimeout(go, 200);
}
boot();
