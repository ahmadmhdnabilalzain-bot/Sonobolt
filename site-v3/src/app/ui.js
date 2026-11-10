// Interface pieces the app pages share: the view change, the toast with an undo, and the phone bottom sheet a dialog
// becomes. Styles: `polish` in css.mjs. Every motion here gives way to prefers-reduced-motion and can be interrupted.
import { reduced } from '../ui/parts.js';

// One screen of the page replaced by the next. A view transition where the browser has one (a cross-fade the browser
// draws, which a new change interrupts), else the old 160 ms fade, whose pending swap a newer change cancels.
let pending = 0;
export function swapView(el, swap, { instant = false } = {}) {
  clearTimeout(pending);
  if (instant || reduced()) { swap(); el.style.opacity = 1; return; }
  if (document.startViewTransition) {
    // A transition the browser skips (another one is running, such as the page's own arrival) still runs `swap`; its
    // promises are settled here so a skip is not reported as an error.
    const t = document.startViewTransition(swap);
    [t.ready, t.finished].forEach((x) => x.catch(() => {}));
    return;
  }
  el.style.opacity = 0;
  pending = setTimeout(() => { swap(); el.style.opacity = 1; }, 160);
}

// A short message at the bottom of the screen, above the home indicator, with one action (Undo). It goes after `ms`, or
// at once when its action is pressed. One at a time: a new one replaces the old, and the old one's action is dropped.
let box = null, timer = 0;
export function toast(text, action, onAction, ms = 6000) {
  if (!box) {
    box = Object.assign(document.createElement('div'), { className: 'toast', role: 'status' });
    box.setAttribute('aria-live', 'polite');
    box.innerHTML = '<p></p><button class="btn btn-sm btn-line" type="button"></button>';
    document.body.append(box);
  }
  const [p, b] = box.children;
  clearTimeout(timer);
  p.textContent = text;
  b.textContent = action;
  b.hidden = !action;
  b.onclick = () => { hide(); onAction && onAction(); };
  box.inert = false;
  // Above the order page's bottom bar while that bar is on screen, so the toast never hides its button.
  const bar = document.querySelector('[data-stick]:not([hidden])'), r = bar && bar.getBoundingClientRect();
  box.style.bottom = r && r.top < innerHeight && r.bottom > 0 ? `${Math.round(innerHeight - r.top + 12)}px` : '';
  requestAnimationFrame(() => box.classList.add('on'));
  timer = setTimeout(hide, ms);
}
function hide() { clearTimeout(timer); if (box) { box.classList.remove('on'); box.inert = true; } }

// A <dialog> as a bottom sheet on phones (css.mjs), closed by a downward swipe. The sheet follows the finger; let go past a
// third of its height, or with a quick flick, and it slides away; otherwise it springs back from wherever it is. A tap on
// the dim area around it closes it too, as Escape does.
export function sheet(dlg) {
  const phone = matchMedia('(max-width: 599px)');
  let y0 = 0, t0 = 0, dy = 0, drag = false;
  const settle = (to, then) => {
    dlg.style.transition = reduced() ? 'none' : 'transform 240ms cubic-bezier(.16,1,.3,1)';
    dlg.style.transform = to ? `translateY(${to}px)` : '';
    const done = () => { dlg.style.transition = ''; then && then(); };
    if (reduced() || !to) { setTimeout(done, reduced() ? 0 : 240); } else dlg.addEventListener('transitionend', done, { once: true });
  };
  dlg.addEventListener('pointerdown', (e) => {
    if (!phone.matches || e.pointerType === 'mouse' || e.target.closest('button,a,input,textarea')) return;
    drag = true; y0 = e.clientY; t0 = e.timeStamp; dy = 0;
    dlg.style.transition = 'none';
    dlg.setPointerCapture(e.pointerId);
  });
  dlg.addEventListener('pointermove', (e) => {
    if (!drag) return;
    dy = Math.max(0, e.clientY - y0);
    dlg.style.transform = `translateY(${dy}px)`;
  });
  const end = (e) => {
    if (!drag) return;
    drag = false;
    const v = dy / Math.max(1, e.timeStamp - t0);
    if (dy > dlg.offsetHeight / 3 || v > 0.6) settle(dlg.offsetHeight + 24, () => { dlg.close(); dlg.style.transform = ''; });
    else settle(0);
  };
  dlg.addEventListener('pointerup', end);
  dlg.addEventListener('pointercancel', end);
  dlg.addEventListener('click', (e) => {          // a click on the backdrop reaches the dialog itself, outside its box
    const r = dlg.getBoundingClientRect();
    if (e.target === dlg && !dy && (e.clientY < r.top || e.clientY > r.bottom || e.clientX < r.left || e.clientX > r.right)) dlg.close();
  });
}

// The page's short-lived copies of what the server last said (stale-while-revalidate): shown at once on the next visit in
// this tab, then replaced by the fresh answer. sessionStorage only, so they end with the tab, and signing out clears them
// (api.js). Never used for anything that decides a payment.
export const cache = {
  get(k) { try { return JSON.parse(sessionStorage.getItem(`sb_${k}`)); } catch (_) { return null; } },
  set(k, v) { try { sessionStorage.setItem(`sb_${k}`, JSON.stringify(v)); } catch (_) { /* full or private mode */ } },
  clear() { try { Object.keys(sessionStorage).filter((k) => k.startsWith('sb_')).forEach((k) => sessionStorage.removeItem(k)); } catch (_) { /* private mode */ } },
};
