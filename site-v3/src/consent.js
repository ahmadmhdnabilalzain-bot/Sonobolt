// Inlined on every page, only when the build has a PostHog key (CODE-CHANGES B11, B12).
// Nothing from PostHog loads, and no PostHog cookie is set, until the visitor presses Accept.
// No answer, Reject, Do Not Track or Global Privacy Control: nothing is sent. The build fills in the key, host and policy version.
(() => {
  const C = __CZ__, d = document, KEY = 'sb-consent';
  const box = d.querySelector('[data-cz]');
  if (!box) return;
  const signal = navigator.globalPrivacyControl === true || [navigator.doNotTrack, window.doNotTrack, navigator.msDoNotTrack].some((v) => v === '1' || v === 'yes');
  const read = () => { try { const s = JSON.parse(localStorage.getItem(KEY)); return s && s.v === C.v ? s.choice : null; } catch { return null; } };
  const write = (choice) => { try { localStorage.setItem(KEY, JSON.stringify({ choice, v: C.v, at: new Date().toISOString() })); } catch {} };

  // Bearer links and anything that names a person or a file never leave the page.
  const MAIL = /[^\s@<>"'()]+@[^\s@<>"'()]+\.[a-z]{2,}/gi;
  // ponytail: takes only the last word of a file name ("My Song (final).mp3" leaves "My Song"). The site sends no file names
  // today; widen this before the order page is wired to real uploads.
  const FILE = /[^\s/\\"'<>]+\.(mp3|wav|flac|m4a|aac|ogg|opus|aiff?|alac|wma)\b/gi;
  const BEARER = /\/(download|jobs)\//;
  const clean = (v, depth) => {
    if (typeof v === 'string') {
      if (/^https?:\/\//.test(v)) v = v.replace(/#.*$/, '');
      return v.replace(MAIL, '[email]').replace(FILE, '[file]');
    }
    if (!v || typeof v !== 'object' || depth > 8) return v;
    for (const k of Object.keys(v)) v[k] = clean(v[k], depth + 1);
    return v;
  };
  const beforeSend = (e) => {
    if (!e) return e;
    const p = e.properties || {};
    if ([p.$current_url, p.$pathname, location.pathname].some((u) => typeof u === 'string' && BEARER.test(u))) return null;
    return clean(e, 0);
  };
  // Order, job and form pages carry names, emails and file names: no session replay there.
  const NO_REPLAY = /^\/(ar\/)?(create|my-mixes|sign-in|sign-up|contact|jobs|download)(\/|$)/;

  const load = () => {
    if (window.posthog) return;
    // The standard PostHog loader, reduced to the calls this page makes. Runs only after Accept.
    const ph = window.posthog = [];
    ph._i = [];
    ph.init = (k, cfg) => {
      const s = d.createElement('script');
      s.async = true; s.crossOrigin = 'anonymous';
      s.src = cfg.api_host.replace('.i.posthog.com', '-assets.i.posthog.com') + '/static/array.js';
      d.head.append(s);
      ['capture', 'opt_out_capturing', 'reset'].forEach((m) => { ph[m] = (...a) => ph.push([m, ...a]); });
      ph._i.push([k, cfg]);
    };
    ph.__SV = 1;
    ph.init(C.key, {
      api_host: C.host,
      person_profiles: 'identified_only',
      persistence: 'localStorage+cookie',
      respect_dnt: true,
      mask_all_text: true,
      mask_all_element_attributes: true,
      session_recording: { maskAllInputs: true, maskTextSelector: '*' },
      disable_session_recording: NO_REPLAY.test(location.pathname),
      before_send: beforeSend,
    });
  };
  const forget = () => {
    try { window.posthog && window.posthog.opt_out_capturing && window.posthog.opt_out_capturing(); } catch {}
    const host = location.hostname, parts = host.split('.');
    d.cookie.split(';').map((c) => c.split('=')[0].trim()).filter((n) => /^(ph_|__ph)/.test(n)).forEach((n) => {
      for (let i = 0; i < parts.length; i++) {
        const dom = parts.slice(i).join('.');
        d.cookie = `${n}=; Max-Age=0; path=/; domain=${dom}`;
      }
      d.cookie = `${n}=; Max-Age=0; path=/`;
    });
    for (const st of [localStorage, sessionStorage]) {
      try { Object.keys(st).filter((k) => /^(ph_|__ph)/.test(k)).forEach((k) => st.removeItem(k)); } catch {}
    }
  };

  const $ = (s) => box.querySelector(s);
  const show = (focus) => {
    const now = read();
    $('[data-cz-ask]').hidden = signal;
    $('[data-cz-gpc]').hidden = !signal;
    $('[data-cz-btns]').hidden = signal;
    $('[data-cz-close]').hidden = !signal && !focus;
    const st = $('[data-cz-now]');
    st.hidden = signal || !now;
    if (now) st.textContent = now === 'accept' ? box.dataset.on : box.dataset.off;
    box.hidden = false;
    if (focus) box.focus();
  };
  const hide = () => { box.hidden = true; };

  box.addEventListener('click', (e) => {
    const b = e.target.closest('[data-cz-choice]');
    if (b) {
      const choice = b.dataset.czChoice, was = read();
      write(choice);
      hide();
      if (choice === 'accept') load();
      else if (was === 'accept') { forget(); location.reload(); }
      else forget();
    } else if (e.target.closest('[data-cz-close]')) hide();
  });
  box.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('[data-cz-close]').hidden) hide(); });
  d.querySelectorAll('[data-cz-open]').forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); show(true); }));

  const now = read();
  if (now === 'accept' && !signal) { load(); return; }
  // PostHog writes its cookie again as the page unloads, so a withdrawal is finished here, on the next page, where PostHog never loads.
  forget();
  if (signal) return;
  // Ask after the page has loaded, so the question never competes with the first screen.
  if (!now) addEventListener('load', () => setTimeout(() => show(false), 600), { once: true });
})();
