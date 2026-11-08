// What may leave a page for PostHog (CODE-CHANGES B12). Pure, so test/consent.test.mjs can run it.
// An event is sent only from a page of this site. A URL of ours (this host or *.sonobolt.com) is cut to origin + path,
// anyone else's to its origin. The event is dropped if any string in it names a bearer route of ours: a download token,
// a job, the API, admin, or a short mix link, as a URL, a path or inside an error message, encoded or not.
const ROUTE = '(download|jobs|m|api|admin)';
export const BEARER = new RegExp(`(^|/)${ROUTE}([/;?#]|$)`, 'i');
const BEARER_TEXT = new RegExp(`(^|[\\s"'(=:,])(/${ROUTE}[/;?#]|(download|jobs)/)`, 'i');
const URLS = /https?:\/\/[^\s"'<>]+/gi;
const PATH_KEY = /(url|referrer|pathname|path|href)$/i;
const MAIL = /[^\s@<>"'()]+@[^\s@<>"'()]+\.[a-z]{2,}/gi;
// ponytail: takes only the last word of a file name ("My Song (final).mp3" leaves "My Song"). The site sends no file
// names today; widen this before the order page is wired to real uploads.
const FILE = /[^\s/\\"'<>]+\.(mp3|wav|flac|m4a|aac|ogg|opus|aiff?|alac|wma)\b/gi;
const decode = (s) => { try { return decodeURIComponent(s); } catch { return s; } };

// pages: the site's own paths, e.g. ['/', '/pricing/']. Returns PostHog's before_send.
export function makeBeforeSend(pages, host = location.hostname) {
  const allow = new Set(pages);
  const slash = (p) => (p.endsWith('/') ? p : p + '/');
  const ours = (h) => h === host || h === 'sonobolt.com' || h.endsWith('.sonobolt.com');
  return (event, here = location.pathname) => {
    if (!event) return event;
    if (!allow.has(slash(here))) return null;
    let drop = false;
    const url = (u) => {
      try {
        const x = new URL(u);
        if (!ours(x.hostname)) return x.origin;
        if (BEARER.test(decode(x.pathname))) drop = true;
        return x.origin + x.pathname;
      } catch { drop = true; return ''; }
    };
    const clean = (v, key, depth) => {
      if (typeof v === 'string') {
        v = v.replace(URLS, url);
        if (PATH_KEY.test(key)) v = v.split(/[?#]/)[0];
        const d = decode(v);
        if (BEARER_TEXT.test(d) || (PATH_KEY.test(key) && BEARER.test(d))) drop = true;
        return v.replace(MAIL, '[email]').replace(FILE, '[file]');
      }
      if (!v || typeof v !== 'object' || depth > 40) return v;
      for (const k of Object.keys(v)) v[k] = clean(v[k], k, depth + 1);
      return v;
    };
    const out = clean(event, '', 0);
    return drop ? null : out;
  };
}
