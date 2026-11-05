// Decides live zip or stills, before anything heavy loads. Words are already on screen.
const root = document.documentElement;
const params = new URLSearchParams(location.search);
const stage = document.getElementById('stage'), canvas = document.getElementById('zip');

function softwareOrNone() {
  try {
    const c = document.createElement('canvas');
    const g = c.getContext('webgl2');
    if (!g) return true;
    const x = g.getExtension('WEBGL_debug_renderer_info');
    const r = x ? g.getParameter(x.UNMASKED_RENDERER_WEBGL) : '';
    const out = /swiftshader|llvmpipe|software/i.test(r);
    const lose = g.getExtension('WEBGL_lose_context');
    if (lose) lose.loseContext();
    return out;
  } catch { return true; }
}
function goStills() {
  root.classList.add('stills');
  const w = innerWidth < 900 ? 'p' : 'd';
  document.querySelectorAll('[data-still]').forEach((i) => { i.loading = 'lazy'; i.decoding = 'async'; i.src = `/assets/stills/${i.dataset.still}-${w}.webp`; });
  const word = document.querySelector('[data-lockword]');
  if (word) word.textContent = 'Locked';
  document.querySelector('[data-lockui]')?.remove();
}

const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
const save = navigator.connection && navigator.connection.saveData;
const force = params.has('force');
const lazy = () => import('./rest.js');
if ('requestIdleCallback' in window) requestIdleCallback(lazy, { timeout: 1500 }); else setTimeout(lazy, 500);

if (!force && (reduced || save || softwareOrNone())) {
  goStills();
} else {
  let drawn = false;
  const budget = setTimeout(() => { if (!drawn) goStills(); }, 3000);
  const hudOn = params.has('hud') || params.has('soak');
  const start = async () => {
    const [{ startFilm }, hud] = await Promise.all([import('../zip/film.js'), hudOn ? import('../hud.js') : null]);
    const rec = hud ? hud.recorder() : null;
    const film = startFilm(canvas, {
      skipArrival: params.has('noarrival'),
      preserve: params.has('grab'),
      alwaysOn: params.has('soak'),
      onFirstDraw() { drawn = true; clearTimeout(budget); stage.classList.add('on'); },
      onFrame: rec ? (now, ms, info) => rec.push(now, ms, info) : undefined,
      onLost() { goStills(); },
    });
    if (!film) { clearTimeout(budget); goStills(); return; }
    if (rec) hud.overlay(rec, film);
    // Quality is canvas size only, changed only at rest. A steady 33 ms frame is a 30 Hz lock and left alone.
    const q = await import('../zip/quality.js');
    q.watch(film, goStills);
    addEventListener('sonobolt:menu', (e) => { canvas.style.visibility = e.detail ? 'hidden' : ''; });
    window.__film = film;
  };
  requestAnimationFrame(() => setTimeout(start, 0));
}
