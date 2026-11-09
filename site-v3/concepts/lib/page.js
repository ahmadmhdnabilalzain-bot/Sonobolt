// What the home page needs before, and without, the engine: the scroll read and the still page. No three.js here.
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const q = new URLSearchParams(location.search);
export const root = document.documentElement;
export const canvas = document.getElementById('gl');
const sections = [...document.querySelectorAll('[data-s]')];
export const foot = document.querySelector('.ft');


let tops = [];
export function measure() { tops = sections.map((s, i) => s.getBoundingClientRect().top + scrollY + (i === 0 ? 0 : (s.offsetHeight - innerHeight) * .5)); return tops; }
export function readScroll(y = scrollY) { let i = 0; while (i < tops.length - 2 && y > tops[i + 1]) i++; const a = tops[i], b = tops[i + 1] ?? a + 1; return i + clamp((y - a) / (b - a)); }

// ---- Stills ----
const stills = [...document.querySelectorAll('.jr-still')];
let stillOn = -1;
function showStill(i) {
  if (i === stillOn) return; stillOn = i;
  stills.forEach((el, k) => { const near = Math.abs(k - i) <= 1; if (near) for (const s of el.querySelectorAll('[data-src],[data-srcset]')) { if (s.dataset.srcset) { s.srcset = s.dataset.srcset; delete s.dataset.srcset; } if (s.dataset.src) { s.src = s.dataset.src; delete s.dataset.src; } } el.classList.toggle('on', k === i); });
}
export function stillMode() {
  root.classList.add('jr-still-mode'); root.classList.remove('jr-live');
  measure(); const tick = () => showStill(clamp(Math.round(readScroll()), 0, stills.length - 1));
  tick(); addEventListener('scroll', tick, { passive: true }); addEventListener('resize', () => { measure(); tick(); });
}

