// The app pages' living canvas: the entry, a few hundred bytes. It decides whether the page runs the world at all and only
// then fetches three.js (live.js). Without WebGL2, with Save-Data, or with ?still the page stays the plain ink it was and
// three.js is never fetched. Reduced motion runs the world as still frames: drawn once per change, never animated.
// The form never waits for any of this: page scripts post their state to window.__sbw (ui/parts.js `world`) and move on.
const q = new URLSearchParams(location.search);
const canvas = document.getElementById('world');
function gl2() { try { return !!document.createElement('canvas').getContext('webgl2'); } catch { return false; } }
if (canvas && !q.has('still') && navigator.connection?.saveData !== true && gl2()) {
  import('./live.js').then((m) => m.default(canvas, q)).catch((e) => { console.error(e); document.documentElement.classList.remove('w-live'); });
}
