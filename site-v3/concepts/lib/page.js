// What the home page needs before, and without, the engine: the scroll read, the still page, and the world handle the hub
// drives. No three.js here.
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const q = new URLSearchParams(location.search);
export const root = document.documentElement;
export const canvas = document.getElementById('gl');
const sections = [...document.querySelectorAll('[data-s]')];
export const foot = document.querySelector('.ft');
// The hub (src/intro.js sets the class in the head): the scene follows the place the visitor chose, not the scroll.
export const hubMode = () => root.classList.contains('hub');

let tops = [];
export function measure() { tops = sections.map((s, i) => s.getBoundingClientRect().top + scrollY + (i === 0 ? 0 : (s.offsetHeight - innerHeight) * .5)); return tops; }
export function readScroll(y = scrollY) { let i = 0; while (i < tops.length - 2 && y > tops[i + 1]) i++; const a = tops[i], b = tops[i + 1] ?? a + 1; return i + clamp((y - a) / (b - a)); }

// ---- The world handle ----
// The hub asks for a place in section units (0 the hub, 1 to 5 the steps) and never waits for the picture: live.js or the
// still page answers. travel moves the camera along the page's path; jump cuts through the point of light; dive opens the
// world out of the intro's point; hold keeps the canvas from drawing while the intro covers it.
let impl = null; const waiting = [];
export const world = {
  set(i) { impl = i; waiting.splice(0).forEach((r) => r(i)); },
  get: () => (impl ? Promise.resolve(impl) : new Promise((r) => waiting.push(r))),
  now: () => impl,
};

// ---- Stills ----
const stills = [...document.querySelectorAll('.jr-still')];
let stillOn = -1;
function showStill(i) {
  if (i === stillOn) return; stillOn = i;
  stills.forEach((el, k) => { const near = Math.abs(k - i) <= 1; if (near) for (const s of el.querySelectorAll('[data-src],[data-srcset]')) { if (s.dataset.srcset) { s.srcset = s.dataset.srcset; delete s.dataset.srcset; } if (s.dataset.src) { s.src = s.dataset.src; delete s.dataset.src; } } el.classList.toggle('on', k === i); });
}
let stillWired = false, place = 0;
export function stillMode() {
  root.classList.add('jr-still-mode'); root.classList.remove('jr-live');
  // One still per section: 0 the hub's desk, 1 the meter, 2 Lock, 3 Driver, 4 Range, 5 the close.
  const at = (s) => showStill(clamp(Math.round(s), 0, stills.length - 1));
  const go = (s) => { place = s; at(s); };
  const none = () => {};
  world.set({ kind: 'still', travel: go, jump: go, place: go, dive: none, hold: none, settle: none, leave: none, resume: none, ready: () => true });
  measure();
  const tick = () => { if (!hubMode()) at(readScroll()); };
  if (hubMode()) at(place); else tick();
  if (stillWired) return;
  stillWired = true;
  addEventListener('scroll', tick, { passive: true }); addEventListener('resize', () => { measure(); tick(); });
}
