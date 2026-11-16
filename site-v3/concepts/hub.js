// The home page as places (docs/brand/SITE-INTRO-HUB.md): the first-visit intro and its Enter dive, the hub, the five steps
// of How it works, and the four panels. Every word is already in the page; this only shows one place at a time, moves the
// world behind it (lib/page.js `world`), and keeps history, focus and the keyboard right. No three.js here.
import { markEntered, placeFromHash } from '../src/intro.js';
import { root, world } from './lib/page.js';
import { dive } from './dive.js';

// Where each place sits in the world, in section units (0 the hub; 1 to 5 the steps of How it works).
const SCENE = { who: 3, pricing: 4, questions: 2, contact: 1 };
const STEPS = 5;

export default function hub() {
  if (!root.classList.contains('hub')) return;
  window.__sbHub = true;
  if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
  const d = document, $ = (s, el = d) => el.querySelector(s), $$ = (s, el = d) => [...el.querySelectorAll(s)];
  const rm = matchMedia('(prefers-reduced-motion: reduce)');
  let store = null; try { store = localStorage; } catch { /* blocked */ }
  const W = (fn) => world.get().then(fn);

  const hero = $('.jr-hero'), steps = $$('[data-s]').slice(1), bar = $('[data-st]'), count = $('[data-st-n]'), say = $('[data-st-say]');
  const prev = $('[data-prev]'), next = $('[data-next]'), panels = Object.fromEntries($$('[data-panel]').map((p) => [p.id, p]));
  let view = 'hub', step = 1, opener = null, pushed = false;

  // ---- Inert everything but one element (a modal layer) ----
  let inerted = [];
  const isolate = (el) => { release(); for (let n = el; n && n !== d.body; n = n.parentElement) for (const sib of n.parentElement.children) if (sib !== n && !sib.inert && sib.tagName !== 'SCRIPT') { sib.inert = true; inerted.push(sib); } };
  const release = () => { inerted.forEach((e) => { e.inert = false; }); inerted = []; };
  const after = (ms, fn) => setTimeout(fn, rm.matches ? 0 : ms);
  const focusQuiet = (el) => { if (!el) return; if (!el.hasAttribute('tabindex')) el.tabIndex = -1; el.focus({ preventScroll: true }); };

  // ---- Intro ----
  const ix = $('.ix-l');
  if (root.classList.contains('ix') && ix) {
    isolate(ix);
    W((w) => w.hold(true));
    const enter = $('[data-ix-enter]', ix);
    // Focus goes into the dialog (not onto a button, so no ring on a phone); Tab reaches Skip and Enter, and Enter enters.
    ix.focus({ preventScroll: true });
    let gone = false, landed = false;
    const done = (how) => {
      if (gone) return; gone = true;
      markEntered(store); release();
      root.classList.remove('ix', 'ix-dive', 'ix-fade', 'ix-hold');
      ix.remove();
      if (!landed) heroIn(how === 'dive' ? 300 : 0); else if (view === 'hub') focusQuiet($('h1', hero));
    };
    const go = (how) => {
      if (gone || root.classList.contains('ix-dive') || root.classList.contains('ix-fade')) return;
      markEntered(store);
      if (rm.matches || how === 'skip') {
        // Skip, or reduced motion: no flight. A cut for Skip, a short fade otherwise. The fade runs through the Web
        // Animations API, so reduced motion keeps its calm 150 ms (the site's CSS sets every transition to zero then).
        W((w) => w.settle());
        if (how === 'skip') { root.classList.add('ix-cut'); setTimeout(() => done('fade'), 60); return; }
        ix.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 150, easing: 'ease-out', fill: 'forwards' });
        root.classList.add('ix-fade'); setTimeout(() => done('fade'), 150);
        return;
      }
      // The dive (concepts/dive.js): the line folds into its point (CSS), then the camera flies forward through the
      // world on the beat; at the top of its speed the desk starts its own fly-in underneath and the flight fades
      // over it. If the desk is not built yet, the flight cruises on the beat until it is (that is the loader).
      root.classList.add('ix-dive', 'hb-wait');
      const wave = (ix.dataset.wf || '').split('').map((c) => +c / 9);
      setTimeout(() => {
        if (gone) return;
        dive(ix, {
          wave,
          ready: () => { const w = world.now(); return !!w && (w.kind === 'still' || w.ready()); },
          onPeak: () => { W((w) => (w.kind === 'live' ? w.fly() : w.settle())); landed = true; heroIn(520); },
          done: () => done('dive'),
        });
      }, 200);
    };
    enter?.addEventListener('click', () => go('dive'));
    $('[data-ix-skip]', ix)?.addEventListener('click', () => go('skip'));
    ix.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') { e.preventDefault(); go('skip'); }
      if (e.key === 'Enter' && e.target === ix) { e.preventDefault(); go('dive'); }
    });
  } else {
    ix?.remove();
    root.classList.remove('ix');
  }

  // The hub's words arrive (a stagger in CSS) after the dive, or at once.
  function heroIn(delay) {
    if (!delay) { root.classList.remove('hb-wait'); root.classList.add('hb-in'); if (view === 'hub' && d.activeElement === d.body) focusQuiet($('h1', hero)); return; }
    after(delay, () => { root.classList.remove('hb-wait'); root.classList.add('hb-in'); if (view === 'hub') focusQuiet($('h1', hero)); });
  }

  // ---- Views ----
  const setStep = (n, move = true) => {
    step = Math.max(1, Math.min(STEPS, n));
    steps.forEach((s, i) => { const on = i + 1 === step; s.classList.toggle('on', on); s.inert = !on; });
    count.textContent = String(step).padStart(2, '0');
    say.textContent = `Step ${step} of ${STEPS}: ${$('h2', steps[step - 1])?.textContent || ''}`;
    prev.setAttribute('aria-disabled', String(step === 1)); next.setAttribute('aria-disabled', String(step === STEPS));
    if (move) W((w) => w.travel(step));
  };

  function open(place, { push = true, instant = false, from = null } = {}) {
    if (!place) return;
    if (view === place) return;
    closeView();
    view = place; opener = from;
    scrollTo(0, 0);
    root.classList.add('hb-open', place === 'how' ? 'hb-how' : 'hb-panel');
    hero.inert = true;
    if (place === 'how') {
      bar.hidden = false; bar.inert = false;
      setStep(1, false);
      W((w) => (instant ? w.place(1) : w.travel(1)));
      focusQuiet($('h2', steps[0]));
    } else {
      const p = panels[place];
      clearTimeout(p._off); p.classList.remove('off');
      p.classList.add('on'); p.inert = false; p.scrollTop = 0;
      W((w) => (instant ? w.place(SCENE[place]) : w.jump(SCENE[place])));
      focusQuiet($('h2', p));
    }
    if (push) { history.pushState({ place }, '', '#' + place); pushed = true; }
  }
  function closeView() {
    if (view === 'hub') return;
    root.classList.remove('hb-open', 'hb-how', 'hb-panel');
    steps.forEach((s) => { s.classList.remove('on'); s.inert = true; });
    bar.hidden = true;
    // A panel leaves in 120 ms (unless it is opened again first); the hub is usable at once.
    Object.values(panels).forEach((p) => { p.inert = true; if (!p.classList.contains('on')) return; if (rm.matches) { p.classList.remove('on'); return; } p.classList.add('off'); p._off = setTimeout(() => p.classList.remove('on', 'off'), 120); });
    hero.inert = false;
    view = 'hub';
  }
  function back({ fromHistory = false } = {}) {
    if (view === 'hub') return;
    if (!fromHistory && pushed && history.state?.place) { history.back(); return; } // popstate closes it, so Back and the button agree
    if (!fromHistory) history.replaceState(null, '', location.pathname + location.search);
    const was = opener;
    closeView(); pushed = false;
    W((w) => w.jump(0));
    focusQuiet(was && d.contains(was) ? was : $('h1', hero));
  }

  // Every view starts closed; the steps and panels are reachable only through the hub.
  steps.forEach((s) => { s.inert = true; });
  Object.values(panels).forEach((p) => { p.inert = true; });
  bar.hidden = true;

  $$('[data-place]').forEach((a) => a.addEventListener('click', (e) => {
    if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; // a new tab still opens the full page
    e.preventDefault(); open(a.dataset.place, { from: a });
  }));
  $$('[data-back]').forEach((b) => b.addEventListener('click', () => back()));
  prev.addEventListener('click', () => { if (step > 1) setStep(step - 1); });
  next.addEventListener('click', () => { if (step < STEPS) setStep(step + 1); });
  addEventListener('popstate', () => {
    const place = placeFromHash(location.hash);
    if (place) { if (place !== view) { pushed = false; open(place, { push: false }); } } else back({ fromHistory: true });
  });
  // The wordmark on this page goes back to the hub.
  $('.hd .wm')?.addEventListener('click', (e) => { if (view !== 'hub' && !(e.metaKey || e.ctrlKey)) { e.preventDefault(); back(); } });

  // Keyboard: Esc goes back; in How it works the arrows and Page keys step.
  d.addEventListener('keydown', (e) => {
    if (root.classList.contains('ix') || root.classList.contains('menu-open') || e.defaultPrevented) return;
    if (e.key === 'Escape' && view !== 'hub') { e.preventDefault(); back(); return; }
    if (view !== 'how' || e.altKey || e.ctrlKey || e.metaKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return;
    const k = e.key;
    if (k === 'ArrowRight' || k === 'ArrowDown' || k === 'PageDown') { e.preventDefault(); setStep(step + 1); }
    if (k === 'ArrowLeft' || k === 'ArrowUp' || k === 'PageUp') { e.preventDefault(); setStep(step - 1); }
  });
  // A swipe (40 px, either way) or one wheel gesture steps.
  let tx = 0, ty = 0, wheelAt = 0;
  addEventListener('touchstart', (e) => { const t = e.touches[0]; tx = t.clientX; ty = t.clientY; }, { passive: true });
  addEventListener('touchend', (e) => {
    if (view !== 'how' || e.target.closest?.('button,a')) return;
    const t = e.changedTouches[0], dx = t.clientX - tx, dy = t.clientY - ty, m = Math.abs(dx) > Math.abs(dy) ? dx : dy;
    if (Math.abs(m) > 40) setStep(step + (m < 0 ? 1 : -1));
  }, { passive: true });
  addEventListener('wheel', (e) => {
    if (view !== 'how' || Math.abs(e.deltaY) < 12) return;
    const now = performance.now(); if (now - wheelAt < 750) { wheelAt = now; return; } wheelAt = now;
    setStep(step + (e.deltaY > 0 ? 1 : -1));
  }, { passive: true });

  // Start a mix: the world closes into its point, then the app's create page opens.
  $$('[data-go=create]').forEach((a) => a.addEventListener('click', (e) => {
    if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || rm.matches) return;
    e.preventDefault(); root.classList.add('hb-leave', 'ld');
    W((w) => w.leave());
    setTimeout(() => { location.href = a.href; }, 260);
  }));
  addEventListener('pageshow', (e) => { if (e.persisted) { root.classList.remove('hb-leave', 'ld'); W((w) => w.resume()); } });

  // A deep link opens its place at once.
  const first = placeFromHash(location.hash);
  if (first) { history.replaceState({ place: first }, '', location.href); pushed = false; open(first, { push: false, instant: true }); }
  if (!root.classList.contains('ix')) heroIn(0);
}
