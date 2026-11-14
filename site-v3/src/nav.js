// Inlined on every page. Header state, desktop dropdown, phone sheet. Without JS the tabs stay plain links.
(() => {
  const d = document, root = d.documentElement, hd = d.querySelector('.hd');
  const fine = () => innerWidth >= 900;

  // Past 40 px: tint and hairline. On phones the header slides away on scroll down and returns on any scroll up.
  let last = scrollY, ticking = false, heroEnd = 0;
  const onScroll = () => {
    ticking = false;
    const y = scrollY;
    hd.classList.toggle('scrolled', y > 40);
    if (!fine() && !root.classList.contains('menu-open')) {
      if (y > Math.max(64, heroEnd) && y > last + 2) hd.classList.add('away');
      else if (y < last - 2 || y <= 64) hd.classList.remove('away');
    } else hd.classList.remove('away');
    last = y;
  };
  addEventListener('scroll', () => { if (!ticking) { ticking = true; requestAnimationFrame(onScroll); } }, { passive: true });
  // Measured first, then written in the next frame: reading a size after a class change would force a layout.
  const hero = d.querySelector('[data-scene=hero]');
  if (hero) heroEnd = hero.offsetHeight * 0.5;
  requestAnimationFrame(onScroll);

  // The small header button hides while the page's own button is on screen. Two identical buttons never share a screen.
  const cta = d.querySelector('.hd-cta'), own = d.querySelectorAll('[data-own-cta]');
  if (cta && own.length && 'IntersectionObserver' in window) {
    const vis = new Set();
    const io = new IntersectionObserver((es) => {
      es.forEach((e) => (e.isIntersecting ? vis.add(e.target) : vis.delete(e.target)));
      cta.classList.toggle('hide', vis.size > 0);
    });
    own.forEach((e) => io.observe(e));
  }

  // Desktop dropdown.
  const dd = d.querySelector('.dd');
  if (dd) {
    const bg = dd.querySelector('.dd-bg'), sets = [...dd.querySelectorAll('.dd-set')];
    const tabs = [...d.querySelectorAll('.tab[data-panel]')];
    let cur = null, openT = 0, closeT = 0;
    const show = (tab, focusFirst) => {
      clearTimeout(closeT); clearTimeout(openT);
      const set = sets.find((s) => s.dataset.set === tab.dataset.panel);
      const r = tab.getBoundingClientRect();
      const left = root.dir === 'rtl' ? r.right + 8 - set.offsetWidth : r.left - 8;
      dd.classList.toggle('nomorph', !cur);
      dd.style.transform = `translateX(${left}px)`;
      dd.style.transition = cur ? 'transform 220ms cubic-bezier(.16,1,.3,1)' : 'none';
      sets.forEach((s) => s.classList.toggle('on', s === set));
      bg.style.width = set.offsetWidth + 'px';
      bg.style.height = set.offsetHeight + 'px';
      tabs.forEach((t) => t.setAttribute('aria-expanded', t === tab ? 'true' : 'false'));
      dd.classList.add('on');
      root.classList.add('dd-open');
      cur = tab;
      if (focusFirst) { const a = set.querySelector('a'); if (a) a.focus(); }
    };
    const hide = (refocus) => {
      clearTimeout(openT);
      if (!cur) return;
      const t = cur;
      dd.classList.remove('on');
      root.classList.remove('dd-open');
      sets.forEach((s) => s.classList.remove('on'));
      tabs.forEach((x) => x.setAttribute('aria-expanded', 'false'));
      cur = null;
      if (refocus) t.focus();
    };
    // Safe triangle: on its way from a tab down to the open panel the pointer may cross the gap or another tab. While it is
    // still moving inside the triangle between where it left the tab and the panel's two top corners, nothing switches or
    // closes; once it rests (no movement for 150 ms) or leaves the triangle, the usual timings apply.
    let from = null, pt = null;
    d.addEventListener('pointermove', (e) => { if (cur && e.pointerType === 'mouse') pt = { x: e.clientX, y: e.clientY, t: performance.now() }; }, { passive: true });
    const aiming = () => {
      const set = dd.querySelector('.dd-set.on');
      if (!from || !pt || !set || performance.now() - pt.t > 150) return false;
      const r = set.getBoundingClientRect(), b = { x: r.left, y: r.top }, c = { x: r.right, y: r.top };
      const side = (p, q, w) => (p.x - w.x) * (q.y - w.y) - (q.x - w.x) * (p.y - w.y);
      const s1 = side(pt, from, b), s2 = side(pt, b, c), s3 = side(pt, c, from);
      return !((s1 < 0 || s2 < 0 || s3 < 0) && (s1 > 0 || s2 > 0 || s3 > 0));
    };
    const wait = (fn, ms, tries = 6) => setTimeout(function again() { if (tries-- > 0 && aiming()) closeT = openT = setTimeout(again, 100); else fn(); }, ms);
    const later = () => { clearTimeout(closeT); closeT = wait(() => hide(), 120); };
    tabs.forEach((t) => {
      t.setAttribute('role', 'button');
      t.setAttribute('aria-expanded', 'false');
      t.setAttribute('aria-haspopup', 'true');
      t.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse') { clearTimeout(openT); clearTimeout(closeT); openT = cur && cur !== t ? wait(() => show(t), 0) : setTimeout(() => show(t), cur ? 0 : 60); } });
      t.addEventListener('pointerleave', (e) => { clearTimeout(openT); if (e.pointerType === 'mouse') { if (t === cur) from = { x: e.clientX, y: e.clientY }; later(); } });
      t.addEventListener('click', (e) => { e.preventDefault(); cur === t ? hide() : show(t); });
      t.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowDown' || e.key === ' ' || e.key === 'Enter') { e.preventDefault(); show(t, true); }
      });
    });
    dd.addEventListener('pointerenter', () => clearTimeout(closeT));
    dd.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse') later(); });
    d.addEventListener('keydown', (e) => {
      if (!cur) return;
      if (e.key === 'Escape') { hide(true); return; }
      const items = [...dd.querySelectorAll('.dd-set.on a')];
      const i = items.indexOf(d.activeElement);
      if (e.key === 'ArrowDown') { e.preventDefault(); items[(i + 1) % items.length].focus(); }
      if (e.key === 'ArrowUp') { e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); }
      if (e.key === 'Tab' && i >= 0) hide();
    });
    d.addEventListener('pointerdown', (e) => { if (cur && !e.target.closest('.dd,.tab')) hide(); });
    addEventListener('resize', () => hide());
  }

  // Phone sheet: page inert behind it, Esc or choosing a link closes it.
  const burger = d.querySelector('.burger'), sheet = d.querySelector('.sheet'), main = d.querySelector('main'), ft = d.querySelector('.ft');
  if (burger && sheet) {
    const setOpen = (on, refocus) => {
      root.classList.toggle('menu-open', on);
      burger.setAttribute('aria-expanded', on ? 'true' : 'false');
      burger.setAttribute('aria-label', on ? burger.dataset.close : burger.dataset.open);          // in the page's language
      if (main) main.inert = on;
      if (ft) ft.inert = on;
      sheet.inert = !on;
      d.body.style.overflow = on ? 'hidden' : '';
      hd.classList.remove('away');
      dispatchEvent(new CustomEvent('sonobolt:menu', { detail: on }));
      if (!on && refocus) burger.focus();
    };
    sheet.inert = true;
    burger.addEventListener('click', () => setOpen(!root.classList.contains('menu-open'), true));
    d.addEventListener('keydown', (e) => { if (e.key === 'Escape' && root.classList.contains('menu-open')) setOpen(false, true); });
    sheet.querySelectorAll('[data-acc]').forEach((b) => {
      const pane = d.getElementById(b.getAttribute('aria-controls'));
      b.addEventListener('click', () => {
        const on = b.getAttribute('aria-expanded') !== 'true';
        sheet.querySelectorAll('[data-acc]').forEach((o) => {
          o.setAttribute('aria-expanded', 'false');
          d.getElementById(o.getAttribute('aria-controls')).classList.remove('on');
        });
        if (on) { b.setAttribute('aria-expanded', 'true'); pane.classList.add('on'); }
      });
    });
    sheet.querySelectorAll('a').forEach((a) => a.addEventListener('click', (e) => {
      const href = a.getAttribute('href');
      if (!href) return;
      e.preventDefault();
      setOpen(false);
      root.classList.add('ld');
      setTimeout(() => { location.href = href; }, 200);
    }));
    addEventListener('resize', () => { if (fine()) setOpen(false); });
  }

  // Phones: the bottom "Start a mix" bar (chrome.mjs, pages with `sticky`). It rises once the visitor has scrolled past the
  // first screen and no button of the page itself is in view, and drops away over the footer, while the menu is open and
  // while the cookie question is showing. Off screen it is inert, so the keyboard never lands on it.
  const bar = d.querySelector('[data-mcta]');
  if (bar && 'IntersectionObserver' in window) {
    const seen = new Set(), cz = d.querySelector('section.cz');          // the cookie question (chrome.mjs consentBox)
    let past = false;
    const update = () => {
      const on = !fine() && past && !seen.size && !root.classList.contains('menu-open') && !(cz && !cz.hidden);
      bar.classList.toggle('on', on);
      bar.inert = !on;
    };
    const io = new IntersectionObserver((es) => { es.forEach((e) => (e.isIntersecting ? seen.add(e.target) : seen.delete(e.target))); update(); });
    [...own, d.querySelector('.ft')].filter(Boolean).forEach((n) => io.observe(n));
    addEventListener('scroll', () => { const p = scrollY > innerHeight * 0.6; if (p !== past) { past = p; update(); } }, { passive: true });
    addEventListener('sonobolt:menu', update);
    addEventListener('resize', update, { passive: true });
    if (cz) new MutationObserver(update).observe(cz, { attributes: true, attributeFilter: ['hidden'] });
    bar.hidden = false;
    update();
  }

  // Leaving for another page (or the app): two lines run in from the edges towards the middle (site.css .np), so a slow
  // network never looks frozen. A jump within the page, mail and phone links, and new tabs show nothing. Cleared when the
  // page comes back from the back-forward cache.
  d.addEventListener('click', (e) => {
    const a = e.target.closest && e.target.closest('a[href]');
    if (!a || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || a.target === '_blank' || a.hasAttribute('download')) return;
    const u = new URL(a.href, location.href);
    if (!/^https?:$/.test(u.protocol) || (u.origin === location.origin && u.pathname === location.pathname && u.search === location.search)) return;
    root.classList.add('ld');
  });
  addEventListener('pageshow', () => root.classList.remove('ld'));
})();
