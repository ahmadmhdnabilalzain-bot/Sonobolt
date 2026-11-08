// What may leave a page for PostHog (CODE-CHANGES B12). Pure, so test/consent.test.mjs can run it.
// An event is sent only from a page of this site, with every URL cut to origin + path, and never if any URL in it
// is a bearer route: a download token, a job, the API, admin, or a short mix link.
export const BEARER = /\/(download|jobs|m|api|admin)(\/|$)/i;
const URLS = /https?:\/\/[^\s"'<>]+/gi;
const PATH_KEY = /(url|referrer|pathname|path|href)$/i;
const MAIL = /[^\s@<>"'()]+@[^\s@<>"'()]+\.[a-z]{2,}/gi;
// ponytail: takes only the last word of a file name ("My Song (final).mp3" leaves "My Song"). The site sends no file
// names today; widen this before the order page is wired to real uploads.
const FILE = /[^\s/\\"'<>]+\.(mp3|wav|flac|m4a|aac|ogg|opus|aiff?|alac|wma)\b/gi;

// pages: the site's own paths, e.g. ['/', '/pricing/']. Returns PostHog's before_send.
export function makeBeforeSend(pages) {
  const allow = new Set(pages);
  const slash = (p) => (p.endsWith('/') ? p : p + '/');
  return (event, here = location.pathname) => {
    if (!event) return event;
    if (!allow.has(slash(here))) return null;
    let drop = false;
    const url = (u) => {
      try { const x = new URL(u); if (BEARER.test(x.pathname)) drop = true; return x.origin + x.pathname; } catch { drop = true; return ''; }
    };
    const path = (p) => { const q = p.split(/[?#]/)[0]; if (BEARER.test(q)) drop = true; return q; };
    const clean = (v, key, depth) => {
      if (typeof v === 'string') {
        v = v.replace(URLS, url);
        if (PATH_KEY.test(key) && v.startsWith('/')) v = path(v);
        return v.replace(MAIL, '[email]').replace(FILE, '[file]');
      }
      if (!v || typeof v !== 'object' || depth > 8) return v;
      for (const k of Object.keys(v)) v[k] = clean(v[k], k, depth + 1);
      return v;
    };
    const out = clean(event, '', 0);
    return drop ? null : out;
  };
}
