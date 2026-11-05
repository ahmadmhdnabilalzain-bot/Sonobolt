// The page without WebGL: type, poster, scroll. The light arrives later and is never required.
const q = new URLSearchParams(location.search);
const root = document.documentElement;
root.classList.add('js');

const scenes = [...document.querySelectorAll('.scene')];
const blocks = [...document.querySelectorAll('.t')].map((el) => ({
  el,
  scene: scenes.indexOf(el.closest('.scene')),
  win: el.dataset.win.split(' ').map(Number),
  o: -1,
}));
const canvas = document.getElementById('light');
const poster = document.getElementById('poster');
const stillsBox = document.getElementById('stills');
const nav = document.querySelector('.top');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');

const ease = (t) => 1 - (1 - t) ** 4; // ease-out-quart: arrives firmly, with no settling
const ramp = (a, b, x) => Math.min(1, Math.max(0, (x - a) / (b - a)));

let tops = [], vh = innerHeight;
function measure() {
  vh = innerHeight;
  tops = scenes.map((s) => ({ top: s.offsetTop, span: Math.max(1, s.offsetHeight - vh) }));
}
function scrollToS(y) {
  // Scene index + progress through that scene, from the real scroll position.
  let i = 0;
  while (i < tops.length - 1 && y >= tops[i + 1].top) i++;
  return i + Math.min(1, Math.max(0, (y - tops[i].top) / tops[i].span));
}
function sToScroll(s) {
  const i = Math.min(tops.length - 1, Math.floor(s));
  return tops[i].top + (s - i) * tops[i].span;
}

// Text is written first, measured after: nothing here fights the browser for layout on a scroll frame.
let scrim = [0, 0, 0, 0], scrimK = 0;
function placeText(s) {
  let best = null, bestO = 0;
  for (const b of blocks) {
    const local = s - b.scene;
    const [a0, a1, b0, b1] = b.win;
    const fadeIn = a1 <= a0 ? (local >= a0 ? 1 : 0) : ramp(a0, a1, local);
    const fadeOut = b1 <= b0 ? 0 : ramp(b0, b1, local);
    const live = local >= -0.001 && local <= 1.001 ? 1 : 0;
    const o = live * ease(fadeIn) * (1 - fadeOut * fadeOut);
    const y = (1 - ease(fadeIn)) * 26 - fadeOut * fadeOut * 18;
    if (Math.abs(o - b.o) > 0.002 || o === 0 || o === 1) {
      if (o !== b.o) {
        b.el.style.opacity = o.toFixed(3);
        b.el.style.transform = `translate3d(0,${y.toFixed(1)}px,0)`;
        b.el.style.visibility = o < 0.004 ? 'hidden' : 'visible';
        b.o = o;
      }
    }
    if (o > bestO) { bestO = o; best = b; }
  }
  if (best) {
    const r = best.el.getBoundingClientRect();
    // The light falls away behind type, all the way to any edge the type sits near, so no scrap is left beyond it.
    const portrait = vh > innerWidth * 1.05;
    const out = 400;
    scrim = [
      portrait || r.left < 120 ? -out : r.left - 8,
      r.top < 170 ? -out : r.top - 8,
      best.el.classList.contains('read') ? r.right + 8 : portrait || r.right > innerWidth - 120 ? innerWidth + out : r.right + 8,
      r.bottom > vh - 120 ? vh + out : r.bottom + 8,
    ];
  }
  scrimK = Math.min(1, bestO * 4); // the light clears before the type arrives and returns only after it has gone
  nav.classList.toggle('quiet', s > 8.05 && s < 9.6);
}

// ---- Designed stills, for reduced motion and weak devices. Each scene gets a frame rendered by the engine itself.
let stillsOn = false;
const STILL_COUNT = scenes.length;
function showStills() {
  stillsOn = true;
  root.classList.add('stills');
  const kind = innerHeight > innerWidth * 1.05 ? 'p' : 'd';
  stillsBox.replaceChildren(...Array.from({ length: STILL_COUNT }, (_, i) => {
    const img = new Image();
    img.alt = ''; img.decoding = 'async'; img.loading = i === 0 ? 'eager' : 'lazy';
    img.src = `stills/${kind}-${i}.webp`;
    return img;
  }));
}
function placeStill(s) {
  const n = s > 8.72 ? -1 : Math.min(STILL_COUNT - 1, Math.floor(s));
  [...stillsBox.children].forEach((img, i) => img.classList.toggle('on', i === n));
}

// ---- The loop
let engine = null, engineFailed = false;
let target = 0, shown = 0, last = performance.now(), T = 0, running = false;
let paused = false;
const frames = [];
let tierClock = 0, warm = 0;
const held = q.has('s') ? Number(q.get('s')) : null;

function dropQuality() {
  if (engine.tier < 3) { engine.setTier(engine.tier + 1); return true; }
  return false;
}

function tick(now) {
  running = true;
  const dt = Math.min(.1, (now - last) / 1000);
  last = now;
  target = window.__sonoHold ?? scrollToS(scrollY);
  // A short exponential follow: the native scroll stays in charge, the picture just refuses to jolt.
  shown = (held !== null || reduced.matches || window.__sonoHold !== undefined) ? target : shown + (target - shown) * (1 - Math.exp(-dt / .11));
  if (Math.abs(target - shown) < .0002) shown = target;
  placeText(shown);

  if (poster) poster.style.opacity = engine && !paused ? '' : String(1 - ramp(.15, .5, shown));
  if (stillsOn) placeStill(shown);

  if (engine) {
    if (!paused && !reduced.matches && held === null) T += dt;
    try {
      engine.render({ s: shown, time: T, dt, scrim, scrimK, frozen: paused || reduced.matches || held !== null });
    } catch (e) { fail(e); }
    if (!canvas.classList.contains('on')) { canvas.classList.add('on'); poster?.classList.add('gone'); }
    // Adaptive quality. Median frame over one second; a median does not punish a single scroll hitch.
    frames.push(dt * 1000);
    if (frames.length > 600) frames.shift();
    if (document.visibilityState === 'visible' && held === null && !q.has('tier')) {
      warm += dt; tierClock += dt;
      if (warm > 1.2 && tierClock > 1) {
        tierClock = 0;
        const recent = frames.slice(-50).sort((a, b) => a - b);
        const med = recent[recent.length >> 1];
        if (med > 21) {
          warm = 0;
          if (!dropQuality() && med > 40) fail(new Error('Too slow'));
        }
      }
    }
  }
  requestAnimationFrame(tick);
}

function fail(e) {
  if (engineFailed) return;
  engineFailed = true;
  console.warn('Sonobolt light is off:', e.message);
  engine = null;
  root.classList.remove('has-light');
  canvas.classList.remove('on');
  showStills();
}

function deviceTier() {
  if (q.has('tier')) return Number(q.get('tier'));
  const mobile = matchMedia('(pointer: coarse)').matches && Math.min(screen.width, screen.height) < 700;
  const mem = navigator.deviceMemory ?? 8, cores = navigator.hardwareConcurrency ?? 8;
  if (mobile) return mem <= 4 ? 3 : 2;
  return mem <= 4 || cores <= 4 ? 2 : cores >= 8 && mem >= 8 ? 0 : 1;
}

function canRun() {
  if (q.has('stills')) return false;
  if (q.has('gl')) return true;
  if (reduced.matches) return false;
  if (navigator.connection?.saveData) return false;
  if ((navigator.deviceMemory ?? 8) <= 2 || (navigator.hardwareConcurrency ?? 8) <= 2) return false;
  return true;
}

async function loadLight() {
  try {
    const { createEngine } = await import('./engine.js');
    const e = await createEngine(canvas, { tier: deviceTier() });
    const r = e.renderer();
    if (!q.has('gl') && /swiftshader|llvmpipe|software|basic render/i.test(r)) throw new Error(`Software renderer: ${r}`);
    canvas.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); fail(new Error('Context lost')); });
    e.resize(innerWidth, canvasHeight(), devicePixelRatio);
    engine = e;
    root.classList.add('has-light');
    window.__sono.engine = e;
  } catch (e) { fail(e); }
}

// The URL bar on a phone changes innerHeight; the canvas uses the tall size and does not resize for it.
const canvasHeight = () => Math.max(innerHeight, canvas.clientHeight || 0);

let lastW = innerWidth;
addEventListener('resize', () => {
  measure();
  if (engine && (innerWidth !== lastW || !matchMedia('(pointer: coarse)').matches)) engine.resize(innerWidth, canvasHeight(), devicePixelRatio);
  lastW = innerWidth;
});

const pauseBtn = document.getElementById('pause');
pauseBtn?.addEventListener('click', () => {
  paused = !paused;
  pauseBtn.setAttribute('aria-pressed', String(paused));
  pauseBtn.setAttribute('aria-label', paused ? 'Play the light' : 'Pause the light');
});

measure();
// Test handle: jump to a pose. Used by the capture and contrast tools.
window.__sono = {
  go(s) { window.__sonoHold = s; scrollTo({ top: sToScroll(s), behavior: 'instant' }); shown = s; },
  release() { delete window.__sonoHold; },
  frames,
  engine: null,
  get scrim() { return [scrim, scrimK]; },
  get s() { return shown; },
  get tops() { return tops; },
  get mode() { return engine ? 'light' : stillsOn ? 'stills' : 'poster'; },
};
if (held !== null) window.__sono.go(held);
shown = target = window.__sonoHold ?? scrollToS(scrollY);
requestAnimationFrame(tick);

if (canRun()) {
  const idle = () => (window.requestIdleCallback ? requestIdleCallback(loadLight, { timeout: 1200 }) : setTimeout(loadLight, 200));
  if (document.readyState === 'complete') idle();
  else addEventListener('load', idle, { once: true });
} else {
  showStills();
}
