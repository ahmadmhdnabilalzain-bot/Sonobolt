// First-paint script: scroll position, copy timing, and the choice between live film and stills.
const q = new URLSearchParams(location.search);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const root = document.documentElement;
root.classList.add('film');

const beats = [...document.querySelectorAll('.beat')];
const lines = [...document.querySelectorAll('[data-t]')].map((el) => {
  const [i, a, b, c, d] = el.dataset.t.split(' ').map(Number);
  return { el, i, a, b, c, d, slide: el.hasAttribute('data-slide'), land: el.hasAttribute('data-land'), btn: !!(el.matches('.btn') || el.querySelector('.btn')) };
});
const stage = document.querySelector('.stage');
const canvas = document.querySelector('canvas');
const edge = document.querySelector('.mark-edge');
// Stills exist only if this device ends up needing them.
const STILL_FROM = [0, 1, 2, 3, 3.5, 4, 4.7, 5, 6, 7, 8, 8.55, 9, 9.55, 10];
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
const anchors = {};
function measure() {
  vh = stage.clientHeight || innerHeight;
  tops = beats.map((b) => ({ top: b.offsetTop, h: b.offsetHeight }));
  // The desktop links slide over into the space the pinned price and button leave. Read without any transform.
  const links = document.querySelector('.nav-links');
  if (links.offsetWidth) root.style.setProperty('--buy', document.querySelector('.nav-cta').getBoundingClientRect().right - (links.offsetLeft + links.offsetWidth) + 'px');
  // Where the layout leaves room for the line: the film puts it there, so type and line can never meet.
  const isTall = tall();
  const seen = {};
  for (const el of document.querySelectorAll('[data-line]')) {
    const r = el.getBoundingClientRect();
    const id = el.dataset.line;
    const s = seen[id];
    const top = s ? Math.max(s.top, r.top) : r.top;
    const bottom = s ? Math.min(s.bottom, r.bottom) : r.bottom;
    seen[id] = { top, bottom, left: r.left, right: r.right };
  }
  for (const [id, r] of Object.entries(seen)) {
    const w = r.right - r.left;
    const h = Math.max(1, r.bottom - r.top);
    // The finished mix lies level on every screen, directly over its arc.
    const upright = isTall && id !== '7';
    anchors[id] = {
      x: ((r.left + r.right) / innerWidth) - 1,
      y: 1 - (r.top + r.bottom) / vh,
      span: (upright ? h : w) / vh,
      amp: (upright ? w : h) / vh,
    };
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

const ease = (x) => { const k = Math.min(1, Math.max(0, x)); return k * k * (3 - 2 * k); };

// The readouts: real numbers from one real run. The two tempos are real, and so is the one they met at.
const rd = {
  a: document.querySelector('[data-rd="a"]'),
  b: document.querySelector('[data-rd="b"]'),
  state: document.querySelector('[data-rd="state"]'),
  time: document.querySelector('[data-rd="time"]'),
};
const BPM_A = 99.995;
const BPM_B = 96.997;
const MEET = 98.496;
const LENGTH = 2443;
const mmss = (s) => String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(Math.floor(s % 60)).padStart(2, '0');
function paintReadouts(p) {
  if (p > 3.9 && p < 5.2) {
    const k = ease((p - 4.42) / 0.32);
    rd.a.textContent = (BPM_A + (MEET - BPM_A) * k).toFixed(3);
    rd.b.textContent = (BPM_B + (MEET - BPM_B) * k).toFixed(3);
    const locked = k > 0.995;
    rd.state.textContent = locked ? 'Locked' : 'Apart';
    rd.state.parentElement.classList.toggle('locked', locked);
  }
  if (p > 5.9 && p < 7.2) rd.time.textContent = mmss(LENGTH * Math.min(1, Math.max(0, (p - 6.14) / 0.72)));
}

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
    if (!reduce && l.land) l.el.style.transform = `scale(${(1.07 - 0.07 * inn).toFixed(4)})`;
  }
  paintReadouts(p);
  edge.style.opacity = ease((p - 10.3) / 0.05).toFixed(3);
  // Two identical buttons never share a screen: the header's price and button step aside for the page's own.
  root.classList.toggle('cta-off', lines.some((l) => l.btn && l.o > 0.35));
}

let stillOn = -1;
function paintStill(p) {
  makeStills();
  let best = 0;
  stills.forEach((s, i) => { if (p >= +s.dataset.from) best = i; });
  if (best === stillOn) return;
  const prev = stills[stillOn];
  stillOn = best;
  stills.forEach((s, i) => {
    if (Math.abs(i - best) <= 1 && !s.src) s.src = s.dataset.src;
    s.classList.toggle('under', s === prev);
    s.classList.toggle('on', i === best);
  });
}

// As the footer rises, the words go first. Then the mark takes whatever room is left between the logo and the button,
// moving up and, on a short screen, scaling down, so it can never touch either. Tested by rectangle in tools/shots.mjs close.
let markNow = null;
const foot = document.querySelector('.foot');
const endCopy = document.querySelector('.copy--end');
const endBtn = document.querySelector('.end-cta .btn');
const logo = document.querySelector('.logo');
function clearForFooter() {
  const over = Math.max(0, innerHeight - foot.getBoundingClientRect().top);
  const flanks = !tall() && innerHeight > 520; // words beside the mark, never above it
  if (!over) {
    if (stage.style.transform) { stage.style.transform = endCopy.style.transform = endCopy.style.opacity = stage.style.opacity = stage.style.maskImage = ''; }
    return;
  }
  // The film snaps the mark to whole-pixel dots, so once it has run its true size is the one to use.
  const h = markNow ? markNow.h * vh : (tall() ? 0.33 : 0.46) * vh;
  const cy = markNow ? markNow.y * vh : (tall() ? 0.51 : 0.47) * vh;
  const top = logo.getBoundingClientRect().bottom + 12;
  const btnTop = endBtn.getBoundingClientRect().top;
  const room = Math.max(1, btnTop - 14 - top);
  const k = Math.min(1, room / h);
  const y = Math.min(0, btnTop - 14 - (k * h) / 2 - cy);
  stage.style.transformOrigin = '50% ' + cy.toFixed(1) + 'px';
  stage.style.transform = 'translate3d(0, ' + y.toFixed(1) + 'px, 0) scale(' + k.toFixed(4) + ')';
  // Scaled down, the canvas's own edge would show as a faint frame: the picture falls away before it.
  stage.style.maskImage = k < 0.999 ? 'radial-gradient(ellipse closest-side at 50% ' + cy.toFixed(1) + 'px, #000 82%, transparent)' : '';
  stage.style.opacity = k < 0.42 ? ease((k - 0.28) / 0.14).toFixed(3) : '1';
  if (flanks) endCopy.style.transform = 'translate3d(0, ' + y.toFixed(1) + 'px, 0)';
  else endCopy.style.opacity = (1 - ease(over / 56)).toFixed(3);
}

let mode = 'pending';
function tick() {
  const p = progress();
  clearForFooter();
  // While the film runs, the copy follows the same smoothed value as the picture, so words and picture never disagree.
  if (mode !== 'live') paintCopy(p);
  if (mode === 'stills') paintStill(p);
}
addEventListener('scroll', tick, { passive: true });
addEventListener('resize', () => { measure(); tick(); });
// Keyboard users land on a control in a scene that may not be showing yet: bring the scene to them.
document.addEventListener('focusin', (e) => {
  const line = e.target.closest?.('[data-t]');
  if (!line) return;
  const [i, a, , c] = line.dataset.t.split(' ').map(Number);
  const mid = c >= 99 ? 1 : (Math.max(a, 0) + c) / 2;
  scrollTo({ top: tops[i].top + (i === tops.length - 1 ? Math.max(1, tops[i].h - innerHeight) : tops[i].h) * mid, behavior: 'auto' });
});

const tall = () => innerWidth / stage.clientHeight < 0.8;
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

const t0 = performance.now();
const toStills = () => { mode = 'stills'; root.classList.remove('live'); root.classList.add('stills'); stillOn = -1; tick(); };

// Starting the film gets one budget, from the moment its code has arrived. Past it, stills stay for this visit.
const START_BUDGET = 4000;
async function goLive(chunk) {
  const freeze = q.has('freeze');
  if (q.has('p')) forced = parseFloat(q.get('p'));
  const { startEngine } = await chunk;
  let late = false;
  const watchdog = q.has('freeze') ? 0 : setTimeout(() => { late = true; toStills(); }, START_BUDGET);
  const engine = await startEngine({
    canvas,
    tall: tall(),
    freeze,
    cancelled: () => late,
    getP: progress,
    // The reveal runs on the clock from first paint, so the poster and the live frame stay in step.
    getReveal: (now) => (freeze || q.has('p') ? 1 : Math.min(1, (now - t0) / 1600)),
    onFrame: (s, box) => {
      if (mode !== 'live') return;
      paintCopy(s);
      if (s > 10) { markNow = box; edge.style.left = (box.x * 100).toFixed(4) + '%'; edge.style.top = (box.y * 100).toFixed(4) + '%'; edge.style.height = edge.style.width = box.h * stage.clientHeight + 'px'; }
    },
    getAnchors: () => anchors,
    startTier: navigator.deviceMemory && navigator.deviceMemory <= 4 ? 2 : 0,
    onFirstFrame: () => { clearTimeout(watchdog); mode = 'live'; root.classList.add('live'); stills.forEach((s) => s.remove()); stills = []; },
    onGiveUp: () => { if (!late) toStills(); },
  });
  if (!engine) return;
  clearTimeout(watchdog);
  window.__sb = {
    engine,
    seek(p) { forced = p; paintCopy(p); engine.renderAt(); return p; },
    release() { forced = null; tick(); },
  };
}

if (weakDevice()) { mode = 'stills'; root.classList.add('stills'); tick(); }
else {
  // Fetch at once, in parallel with everything else. Build after one painted frame, never later: the poster is already up.
  const chunk = import('./engine.js');
  const begin = () => goLive(chunk).catch((e) => { console.error(e); toStills(); });
  requestAnimationFrame(() => setTimeout(begin));
}

/* Phone menu: native <details>. Closes on a choice, on Escape, and on a tap outside. */
const menu = document.querySelector('.menu');
const closeMenu = () => { menu.open = false; };
menu.addEventListener('click', (e) => { if (e.target.closest('a')) closeMenu(); });
addEventListener('keydown', (e) => { if (e.key === 'Escape' && menu.open) { closeMenu(); menu.querySelector('summary').focus(); } });
document.addEventListener('click', (e) => { if (menu.open && !menu.contains(e.target)) closeMenu(); });
