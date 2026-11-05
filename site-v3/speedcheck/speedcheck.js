// /speedcheck/: logs real frame times on this device, with the real zip on the real film path.
// Shows and copies the result. It is the only way anyone here can measure a phone.
import { startFilm } from '../src/zip/film.js';
import { recorder, deviceInfo, format } from '../src/hud.js';

const q = (s) => document.querySelector(s);
const rec = recorder();
const out = q('[data-out]'), box = q('[data-result]');
const params = new URLSearchParams(location.search);

const film = startFilm(q('#zip'), {
  skipArrival: true,
  gpuTimer: true,
  onFirstDraw() { q('#stage').classList.add('on'); },
  onFrame: (now, ms, info) => rec.push(now, ms, info),
});
if (!film) out.textContent = 'WebGL2 is not available on this browser.';
window.__film = film;

function endAll(label) {
  const res = { test: label, when: new Date().toISOString(), ...rec.stats(), ...deviceInfo() };
  const pass = res.p95 <= 17.5 && res.over25pct < 1;
  res.verdict60 = res.frames > 60 ? (pass ? 'within budget: p95 at most 17.5 ms, under 1% over 25 ms' : res.lock30 ? 'steady 30 Hz lock: check Low Power Mode is off' : 'over budget') : 'too few frames';
  box.value = JSON.stringify(res, null, 1);
  box.hidden = false;
  out.textContent = `${res.test}\n${format(res)}\n${res.verdict60}`;
  q('[data-copy]').disabled = false;
  scrollTo({ top: 0, behavior: 'instant' });
  document.body.classList.remove('running');
  return res;
}

// Auto: scrolls the film path with real scrollTo, there and back, at about a brisk thumb's speed.
function auto(seconds, label) {
  rec.reset();
  document.body.classList.add('running');
  const t0 = performance.now();
  const max = document.documentElement.scrollHeight - innerHeight;
  const leg = 7000;
  requestAnimationFrame(function f(now) {
    const e = now - t0;
    if (e >= seconds * 1000) { endAll(label); return; }
    const k = (e % (leg * 2)) / leg;
    scrollTo({ top: (k < 1 ? k : 2 - k) * max, behavior: 'instant' });
    requestAnimationFrame(f);
  });
}
q('[data-auto]').addEventListener('click', () => auto(20, 'auto scroll, 20 s'));
q('[data-soak]').addEventListener('click', () => auto(600, 'soak, 10 minutes'));
let manual = 0;
q('[data-manual]').addEventListener('click', () => {
  if (manual) return;
  rec.reset();
  const b = q('[data-manual]');
  let left = 30;
  b.textContent = `Swipe for ${left} s`;
  manual = setInterval(() => {
    left--;
    b.textContent = `Swipe for ${left} s`;
    if (left <= 0) { clearInterval(manual); manual = 0; b.textContent = 'Swipe test, 30 s'; endAll('your thumb, 30 s'); }
  }, 1000);
});
q('[data-copy]').addEventListener('click', async () => {
  const b = q('[data-copy]');
  try { await navigator.clipboard.writeText(box.value); } catch { box.select(); document.execCommand('copy'); }
  b.textContent = 'Copied';
  setTimeout(() => { b.textContent = 'Copy result'; }, 1500);
});
if (params.has('run')) auto(+params.get('run') || 20, `auto scroll, ${params.get('run') || 20} s`);
window.__speed = { rec, auto, stats: () => rec.stats(), result: () => box.value };
