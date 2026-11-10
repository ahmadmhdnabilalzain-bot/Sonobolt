// What every app page shares: the language, the CSRF header, one way to call the app, and who is signed in.
// Same origin only: the cookies, the CSRF token and the page's own CSP are the app's (security.py).
import { common } from './copy.mjs';
import { cache } from './ui.js';
import { idle } from '../ui/idle.js';

export const LANG = document.documentElement.lang === 'ar' ? 'ar' : 'en';
export const C = common[LANG];
// The date formatters are made while the browser is idle, not in the frame that first shows a date.
idle(() => C.when(new Date()));
export const $ = (s, r = document) => r.querySelector(s);
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export const to = (p) => (LANG === 'ar' ? '/ar' : '') + p;
export const csrf = () => (document.cookie.match(/(?:^|;\s*)__Host-sb_csrf=([^;]+)/) || [])[1] || '';

// One call, never throws. {ok, status, body}; status 0 = no answer. POSTs carry the CSRF token.
export async function call(path, { json, form, method = json || form ? 'POST' : 'GET', headers = {} } = {}) {
  if (path === '/api/auth/signout') cache.clear();          // nothing of this account stays in the tab (ui.js cache)
  const h = { ...headers };
  if (method === 'POST') h['X-CSRF-Token'] = csrf();
  if (json) h['Content-Type'] = 'application/json';
  try {
    const r = await fetch(path, { method, headers: h, credentials: 'same-origin', cache: 'no-store', body: json ? JSON.stringify(json) : form });
    let body = {};
    try { body = await r.json(); } catch (_) { /* no JSON: keep {} */ }
    return { ok: r.ok, status: r.status, body };
  } catch (_) { return { ok: false, status: 0, body: {} }; }
}

// The words for a refusal. Statuses the page knows are in the page's language; the rest keep the server's sentence.
export function problem({ status, body }) {
  const d = typeof body.detail === 'string' ? body.detail : '';
  if (status === 0) return C.net;
  if (status === 401) return C.signedOut;
  if (status === 403 && /could not be verified/.test(d)) return C.reload;
  if (status === 429) return C.many;
  if (status === 428) return C.terms428;
  if (status === 413) return C.tooBig;
  if (status === 415) return C.type;
  // A fault (5xx): the mixer being busy has its own words in both languages; any other fault keeps the server's English
  // sentence on an English page (it says what to do: try again in a moment) and the general Arabic one on an Arabic page.
  // A bare 500 has no sentence meant for a customer.
  if (status >= 500) return /mixer is busy/i.test(d) ? C.busy : LANG === 'en' && status !== 500 && d ? d : C.fail;
  return d || C.fail;
}

// Who is signed in. The header's "Sign in" becomes "My mixes" for them.
export async function whoami() {
  const r = await call('/api/auth/me');
  const me = r.ok ? r.body : null;
  if (me && me.signed_in) {
    document.querySelectorAll('.signin, .sheet-links a[href$="/sign-in/"]').forEach((a) => { a.textContent = C.myMixes; a.href = to('/my-mixes/'); });
  }
  return me;
}

// The other language remembers: a choice made on one page holds on the next (the older order page uses the same key).
// Returns true when it sent the visitor to the other language, so the page stops.
export function remember() {
  const alt = document.querySelector(`link[rel=alternate][hreflang]:not([hreflang=x-default]):not([hreflang="${LANG}"])`);
  let pref = null;
  try { pref = localStorage.getItem('sonobolt_lang'); } catch (_) { /* private mode */ }
  if (alt && pref === alt.getAttribute('hreflang')) { location.replace(alt.getAttribute('href') + location.search + location.hash); return true; }
  document.querySelectorAll('.ft-base a[hreflang]').forEach((a) => a.addEventListener('click', () => { try { localStorage.setItem('sonobolt_lang', a.getAttribute('hreflang')); } catch (_) { /* private mode */ } }));
  return false;
}
