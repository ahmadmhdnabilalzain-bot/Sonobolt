// The app pages' living canvas: the entry, a few hundred bytes. It decides whether the page runs the world at all and only
// then fetches three.js (live.js). Without WebGL2, with Save-Data, or with ?still the page stays the plain ink it was and
// three.js is never fetched. Reduced motion runs the world as still frames: drawn once per change, never animated.
// The form never waits for any of this: page scripts post their state to window.__sbw (ui/parts.js `world`) and move on.
const q = new URLSearchParams(location.search);
const canvas = document.getElementById('world');
function gl2() { try { return !!document.createElement('canvas').getContext('webgl2'); } catch { return false; } }
if (canvas && !q.has('still') && navigator.connection?.saveData !== true && gl2()) {
  const start = () => import('./live.js').then((m) => m.default(canvas, q)).catch((e) => { console.error(e); document.documentElement.classList.remove('w-live'); });
  // Booting the world (compiling every program, the first draw) holds the main thread, and on a machine without a GPU that
  // is seconds. So it starts only after the page has said its first words: the job page when its first poll has painted
  // (window.__sbw.job), every other page once it has posted its view; then one frame and an idle moment later. A page that
  // never says (or a poll that fails) still gets the world after 2.5 s. ?capture (recording) starts at once.
  const said = () => { const s = window.__sbw; return !!s && (s.view !== 'job' || s.job !== undefined && s.job !== null); };
  const later = () => requestAnimationFrame(() => setTimeout(() => (window.requestIdleCallback ? requestIdleCallback(start, { timeout: 1000 }) : setTimeout(start, 200)), 0));
  if (q.has('capture')) start();
  else {
    let go = false;
    const check = () => { if (go || !said()) return; go = true; removeEventListener('sbworld', check); clearTimeout(cap); later(); };
    const cap = setTimeout(() => { if (!go) { go = true; removeEventListener('sbworld', check); later(); } }, 2500);
    addEventListener('sbworld', check); check();
  }
}
