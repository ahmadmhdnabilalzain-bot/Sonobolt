// First-paint script: scroll position, copy timing, and the choice between live film and stills.
const q = new URLSearchParams(location.search);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const root = document.documentElement;
root.classList.add('film');

const beats = [...document.querySelectorAll('.beat')];
const lines = [...document.querySelectorAll('[data-t]')].map((el) => {
  const [i, a, b, c, d] = el.dataset.t.split(' ').map(Number);
  return { el, i, a, b, c, d, slide: el.hasAttribute('data-slide') };
});
const stage = document.querySelector('.stage');
const canvas = document.querySelector('canvas');
// Stills exist only if this device ends up needing them.
const STILL_FROM = [0, 1, 2, 3, 3.55, 4, 4.7, 5, 6, 7, 8, 8.36, 8.72, 9, 10];
let stills = [];
function makeStills() {
  if (stills.length) return;
  const f = innerWidth / stage.clientHeight < 0.8 ? 'm' : 'd';
  stills = STILL_FROM.map((from, i) => {
    const im = new Image();
    im.className = 'still';
    im.alt = '';
    im.dataset.from = from;
    im.dataset.src = 'assets/stills/' + f + i + '.webp';
    stage.insertBefore(im, canvas);
    return im;
  });
}

let tops = [];
let vh = innerHeight;
function measure() {
  vh = stage.clientHeight || innerHeight;
  tops = beats.map((b) => ({ top: b.offsetTop, h: b.offsetHeight }));
}
function progress() {
  const y = forced !== null ? null : scrollY;
  if (y === null) return forced;
  for (let i = tops.length - 1; i >= 0; i--) {
    if (y >= tops[i].top) {
      const h = i === tops.length - 1 ? Math.max(1, tops[i].h - innerHeight) : tops[i].h;
      return i + Math.min(1, (y - tops[i].top) / h);
    }
  }
  return 0;
}
let forced = null;

const ease = (x) => { const k = Math.min(1, Math.max(0, x)); return k * k * (3 - 2 * k); };

function paintCopy(p) {
  for (const l of lines) {
    const x = p - l.i;
    const inn = l.a === l.b ? (x >= l.a ? 1 : 0) : ease((x - l.a) / (l.b - l.a));
    const out = l.c >= 99 ? 0 : ease((x - l.c) / (l.d - l.c));
    const o = inn * (1 - out);
    if (o === l.o && p > 0.001) continue;
    l.o = o;
    l.el.style.opacity = o.toFixed(3);
    l.el.style.pointerEvents = o > 0.6 ? 'auto' : 'none';
    if (!reduce && l.slide) l.el.style.transform = `translate3d(0, ${((1 - inn) * 26 - out * 18).toFixed(1)}px, 0)`;
  }
  root.classList.toggle('at-end', p > 10.72);
}

let stillOn = -1;
function paintStill(p) {
  makeStills();
  let best = 0;
  stills.forEach((s, i) => { if (p >= +s.dataset.from) best = i; });
  if (best === stillOn) return;
  stillOn = best;
  stills.forEach((s, i) => {
    if (Math.abs(i - best) <= 1 && !s.src) s.src = s.dataset.src;
    s.classList.toggle('on', i === best);
  });
}

let mode = 'pending';
function tick() {
  const p = progress();
  paintCopy(p);
  if (mode === 'stills') paintStill(p);
}
addEventListener('scroll', tick, { passive: true });
addEventListener('resize', () => { measure(); tick(); });
// Keyboard users land on a control in a scene that may not be showing yet: bring the scene to them.
document.addEventListener('focusin', (e) => {
  const line = e.target.closest?.('.copy [data-t]');
  if (!line) return;
  const [i, a, , c] = line.dataset.t.split(' ').map(Number);
  const mid = c >= 99 ? 1 : (Math.max(a, 0) + c) / 2;
  scrollTo({ top: tops[i].top + (i === tops.length - 1 ? Math.max(1, tops[i].h - innerHeight) : tops[i].h) * mid, behavior: 'auto' });
});

measure();
tick();
if (document.fonts?.ready) document.fonts.ready.then(() => { measure(); tick(); });

/* Live film, if this device should run it. */
function weakDevice() {
  if (q.has('gl')) return false;
  if (q.has('still')) return true;
  if (reduce) return true;
  const c = navigator.connection;
  if (c && (c.saveData || /(^|-)2g/.test(c.effectiveType || ''))) return true;
  if (navigator.deviceMemory && navigator.deviceMemory <= 2) return true;
  if (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 2) return true;
  try {
    const gl = document.createElement('canvas').getContext('webgl2');
    if (!gl || !gl.getExtension('EXT_color_buffer_half_float') && !gl.getExtension('EXT_color_buffer_float')) return true;
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    const name = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : '';
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    if (/swiftshader|llvmpipe|software|basic render/i.test(name)) return true;
  } catch { return true; }
  return false;
}

const tall = () => innerWidth / stage.clientHeight < 0.8;
const t0 = performance.now();

async function goLive() {
  const freeze = q.has('freeze');
  if (q.has('p')) forced = parseFloat(q.get('p'));
  const { startEngine } = await import('./engine.js');
  const engine = await startEngine({
    canvas,
    tall: tall(),
    freeze,
    getP: progress,
    // The reveal runs on the clock from first paint, so the poster and the live frame stay in step.
    getReveal: (now) => (freeze || q.has('p') ? 1 : Math.min(1, (now - t0) / 2800)),
    onFirstFrame: () => { mode = 'live'; root.classList.add('live'); stills.forEach((s) => s.remove()); stills = []; },
    onGiveUp: () => { mode = 'stills'; root.classList.remove('live'); stillOn = -1; tick(); },
  });
  window.__sb = {
    engine,
    seek(p) { forced = p; paintCopy(p); engine.renderAt(); return p; },
    release() { forced = null; tick(); },
  };
}

if (weakDevice()) { mode = 'stills'; tick(); }
else {
  const begin = () => goLive().catch((e) => { console.error(e); mode = 'stills'; tick(); });
  if (q.has('gl')) begin();
  else if (document.readyState === 'complete') requestIdleCallback ? requestIdleCallback(begin, { timeout: 800 }) : setTimeout(begin, 200);
  else addEventListener('load', () => (window.requestIdleCallback ? requestIdleCallback(begin, { timeout: 800 }) : setTimeout(begin, 200)));
}
