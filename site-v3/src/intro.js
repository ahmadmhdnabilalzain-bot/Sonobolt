// Who sees the home page's intro, and which place a fragment opens (docs/brand/SITE-INTRO-HUB.md).
// Pure functions, tested in test/intro.test.mjs; gate() runs in the page's head before the first paint.

export const SEEN_KEY = 'sb-entered';
// The places of the hub, in order. '#how' is the five steps; the others are panels.
export const PLACES = ['how', 'who', 'pricing', 'questions', 'contact'];
const SEARCH = /(^|\.)(google|bing|duckduckgo|yahoo|yandex|baidu|ecosia|search\.brave|brave)\.[a-z.]+$/i;

// Reads and writes never throw: storage can be blocked, full or missing.
export function hasEntered(store) { try { return store?.getItem(SEEN_KEY) === '1'; } catch { return false; } }
export function markEntered(store) { if (!store) return false; try { store.setItem(SEEN_KEY, '1'); return true; } catch { return false; } }

const hostOf = (u) => { try { return new URL(u).host; } catch { return ''; } };

// env: { path, hash, search, referrer, host, entered }
export function shouldIntro({ path = '/', hash = '', search = '', referrer = '', host = '', entered = false } = {}) {
  const q = new URLSearchParams(search);
  if (path !== '/' && path !== '/index.html') return false;
  if (q.has('nointro')) return false;
  if (q.has('intro')) return true;
  if (hash && hash !== '#') return false;            // a deep link to a place goes straight in
  if (entered) return false;                         // a returning visitor
  const from = hostOf(referrer);
  if (from && from === host) return false;           // already on the site
  if (from && SEARCH.test(from)) return false;       // from a search result: they came for the answer
  return true;
}

// '#pricing' -> 'pricing'; '#how' -> 'how'; anything else -> null.
export function placeFromHash(hash) {
  const id = String(hash || '').replace(/^#/, '');
  return PLACES.includes(id) ? id : null;
}

// In the head: 'hub' whenever scripts run (the page becomes the hub), 'ix' when the intro plays.
// If the page's module never arrives, both come off at load, so the page falls back to the plain single page.
export function gate(w = window) {
  const d = w.document, root = d.documentElement, L = w.location;
  let store = null; try { store = w.localStorage; } catch { /* blocked */ }
  root.classList.add('hub');
  const on = shouldIntro({ path: L.pathname, hash: L.hash, search: L.search, referrer: d.referrer, host: L.host, entered: hasEntered(store) });
  if (on) root.classList.add('ix');
  // Enter or Skip before the module has run: let the visitor in at once.
  d.addEventListener('click', (e) => {
    if (w.__sbHub || !root.classList.contains('ix') || !e.target.closest?.('[data-ix-go]')) return;
    markEntered(store); root.classList.remove('ix');
  });
  w.addEventListener('load', () => { if (!w.__sbHub) root.classList.remove('hub', 'ix'); });
  return on;
}
