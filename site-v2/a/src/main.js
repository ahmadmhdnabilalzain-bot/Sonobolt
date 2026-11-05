// First-paint script: scroll position, copy timing, and the choice between live film and stills.
const q = new URLSearchParams(location.search);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const root = document.documentElement;
root.classList.add('film');

const beats = [...document.querySelectorAll('.beat')];
const lines = [...document.querySelectorAll('[data-t]')].map((el) => {
  const [i, a, b, c, d] = el.dataset.t.split(' ').map(Number);
  return { el, i, a, b, c, d, slide: el.hasAttribute('data-slide'), btn: !!el.querySelector('.btn') };
});
const stage = document.querySelector('.stage');
const canvas = document.querySelector('canvas');
// Stills exist only if this device ends up needing them.
const STILL_FROM = [0, 1, 2, 3, 3.55, 4, 4.7, 5, 6, 7, 8, 8.5, 9, 9.55, 10];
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
  // The desktop links slide over into the space the pinned price and button leave.
  const links = document.querySelector('.nav-links').getBoundingClientRect();
  if (links.width) root.style.setProperty('--buy', document.querySelector('.nav-cta').getBoundingClientRect().right - links.right + 'px');
  // Where each block of type sits on screen, as fractions: the film keeps its light away from these boxes.
  for (const l of lines) {
    if (l.el.closest('.end-cta, .hub')) continue;
    const parts = [...l.el.querySelectorAll('h1,h2,p,li,.btn')].filter((x) => !x.closest('.hero-cta'));
    if (!parts.length) parts.push(l.el);
    const rs = parts.map((x) => x.getBoundingClientRect());
    l.box = { x0: Math.min(...rs.map((r) => r.left)) / innerWidth, y0: Math.min(...rs.map((r) => r.top)) / vh, x1: Math.max(...rs.map((r) => r.right)) / innerWidth, y1: Math.max(...rs.map((r) => r.bottom)) / vh };
  }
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

const clear = { x0: 0, y0: 0, x1: 0, y1: 0, a: 0 };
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
  // The light leaves before the words arrive and returns after they have gone; boxes blend so it never jumps.
  let sum = 0;
  clear.a = clear.x0 = clear.y0 = clear.x1 = clear.y1 = 0;
  for (const l of lines) {
    if (!l.box) continue;
    const x = p - l.i;
    const w = l.a === l.b ? 0.04 : l.b - l.a;
    const k = ease((x - l.a + 0.05) / (w * 0.7)) * (1 - (l.c >= 99 ? 0 : ease((x - l.c - 0.5 * (l.d - l.c)) / (0.5 * (l.d - l.c) + 0.05))));
    if (k <= 0) continue;
    sum += k;
    clear.a = Math.max(clear.a, k);
    clear.x0 += l.box.x0 * k; clear.y0 += l.box.y0 * k; clear.x1 += l.box.x1 * k; clear.y1 += l.box.y1 * k;
  }
  if (sum) { clear.x0 /= sum; clear.y0 /= sum; clear.x1 /= sum; clear.y1 /= sum; }
  root.classList.toggle('at-end', p > 10.6);
  // Two identical buttons never share a screen: the header's price and button step aside for the page's own.
  root.classList.toggle('cta-off', lines.some((l) => l.btn && l.o > 0.35));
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
  // While the film runs, the copy follows the same smoothed value as the picture, so words and picture never disagree.
  if (mode !== 'live') paintCopy(p);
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
    getReveal: (now) => (freeze || q.has('p') ? 1 : Math.min(1, (now - t0) / 1600)),
    onFrame: (s) => { if (mode === 'live') paintCopy(s); },
    getClear: () => clear,
    startTier: navigator.deviceMemory && navigator.deviceMemory <= 4 ? 2 : 0,
    onFirstFrame: () => { mode = 'live'; root.classList.add('live'); stills.forEach((s) => s.remove()); stills = []; },
    onGiveUp: () => { mode = 'stills'; root.classList.remove('live'); root.classList.add('stills'); stillOn = -1; tick(); },
  });
  window.__sb = {
    engine,
    seek(p) { forced = p; paintCopy(p); engine.renderAt(); return p; },
    release() { forced = null; tick(); },
  };
}

if (weakDevice()) { mode = 'stills'; root.classList.add('stills'); tick(); }
else {
  const begin = () => goLive().catch((e) => { console.error(e); mode = 'stills'; root.classList.add('stills'); tick(); });
  // Never compete with the first paint: wait for the page, for a painted frame, then for an idle moment.
  const idle = () => requestAnimationFrame(() => requestAnimationFrame(() => (window.requestIdleCallback ? requestIdleCallback(begin, { timeout: 800 }) : setTimeout(begin, 200))));
  if (q.has('gl')) begin();
  else if (document.readyState === 'complete') idle();
  else addEventListener('load', idle);
}

/* Phone menu: native <details>. Closes on a choice, on Escape, and on a tap outside. */
const menu = document.querySelector('.menu');
const closeMenu = () => { menu.open = false; };
menu.addEventListener('click', (e) => { if (e.target.closest('a')) closeMenu(); });
addEventListener('keydown', (e) => { if (e.key === 'Escape' && menu.open) { closeMenu(); menu.querySelector('summary').focus(); } });
document.addEventListener('click', (e) => { if (menu.open && !menu.contains(e.target)) closeMenu(); });
