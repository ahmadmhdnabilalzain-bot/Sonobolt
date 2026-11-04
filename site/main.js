// Everything here is enhancement. The page reads and works without it.
const $ = (id) => document.getElementById(id);

// Length calculator: same rule as src/djai/lean/web/pricing.py (US$50 per hour, per minute).
const len = $('calc-len');
const show = () => {
  const m = +len.value, h = Math.floor(m / 60), r = m % 60;
  $('calc-time').textContent = (h ? h + ' h' : '') + (h && r ? ' ' : '') + (r ? r + ' min' : '');
  $('calc-cost').textContent = 'US$' + (m * 50 / 60).toFixed(2);
  len.style.setProperty('--at', (m - +len.min) / (+len.max - +len.min));
};
len.addEventListener('input', show);
show();

// The set plan: one graphic, three states, driven by whichever step is in the middle of the screen.
// Songs as [row in upload order, length, energy]; planned order is the array order.
const songs = [[2, .17, .34], [0, .15, .48], [4, .18, .6], [3, .16, .72], [1, .15, .88], [5, .19, 1]];
const blocks = [...document.querySelectorAll('.plan-stage i')];
const caps = { 1: '6 songs, in upload order', 2: 'Order and energy planned', 3: 'One continuous mix, checked' };
const plan = $('plan');
const setStep = (step) => {
  plan.dataset.step = step;
  $('plan-cap').textContent = caps[step];
  let x = 0;
  songs.forEach(([row, w, e], i) => {
    const gap = step === 2 ? .012 : 0;
    const [tx, ty, tw, th] = step === 1 ? [0, (5 - row) / 6, w * 5, .1] : [x, 0, w - gap, e];
    x += w;
    const s = blocks[i].style;
    s.setProperty('--x', tx);
    s.setProperty('--y', ty);
    s.setProperty('--w', tw);
    s.setProperty('--h', th);
    s.setProperty('--i', i);
  });
};
setStep(1);
const stepIO = new IntersectionObserver((es) => {
  for (const e of es) if (e.isIntersecting) setStep(+e.target.dataset.step);
}, { rootMargin: '-40% 0px -55% 0px' });
document.querySelectorAll('.steps li').forEach((li) => stepIO.observe(li));

// One-shot diagrams run each time they come into view, then stop.
const once = new IntersectionObserver((es) => {
  for (const e of es) e.target.classList.toggle('run', e.isIntersecting);
}, { threshold: .35 });
once.observe($('parts'));
once.observe($('check'));

// Phone dock: appears once the hero has left the screen.
new IntersectionObserver(([e]) => $('dock').classList.toggle('on', !e.isIntersecting))
  .observe(document.querySelector('.hero'));

// A menu link closes the menu.
document.querySelector('.menu-sheet').addEventListener('click', (e) => {
  if (e.target.closest('a')) document.querySelector('.menu').open = false;
});

// 3D loads last, and only if the visitor and the device want it. ?gl forces it for testing.
const q = new URLSearchParams(location.search);
const allowed = q.has('gl') || !(
  matchMedia('(prefers-reduced-motion: reduce)').matches ||
  navigator.connection?.saveData ||
  (navigator.deviceMemory ?? 8) <= 2 ||
  (navigator.hardwareConcurrency ?? 8) <= 2
);
if (allowed) {
  const go = () => {
    const io = new IntersectionObserver(([e]) => {
      if (!e.isIntersecting) return;
      io.disconnect();
      import('./lock.js').then((m) => m.start($('stage'), $('poster'), q));
    });
    io.observe($('stage'));
  };
  const idle = window.requestIdleCallback || ((f) => setTimeout(f, 300));
  const after = () => idle(go, { timeout: 2000 });
  if (document.readyState === 'complete') after();
  else addEventListener('load', after, { once: true });
}
