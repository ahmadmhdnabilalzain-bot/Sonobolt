// What may leave a page for PostHog (CODE-CHANGES B12). Pure, so test/consent.test.mjs can run it.
// Closed by default: only two events, only the properties named here, each only if its value has the expected
// type and shape, only from a page of this site. Everything else is dropped, so nothing typed, clicked, linked or
// tokened can ride along. Session replay is off (consent.js) until a staging check shows its $snapshot events
// pass through this filter; $snapshot is not on the list, so they would be dropped anyway.
const EVENTS = new Set(['$pageview', '$pageleave']);
const id = (v) => typeof v === 'string' && /^[A-Za-z0-9-]{1,64}$/.test(v);
const num = (v) => typeof v === 'number' && Number.isFinite(v);
const bool = (v) => typeof v === 'boolean';
// Enumerations: PostHog's own names for browsers, systems and devices. Anything else (a bare word a script typed,
// a new browser we have not listed) is dropped, never passed on.
const oneOf = (...names) => { const set = new Set(names); return (v) => typeof v === 'string' && set.has(v); };
const browser = oneOf('Chrome', 'Chrome iOS', 'Firefox', 'Firefox iOS', 'Safari', 'Mobile Safari', 'Microsoft Edge', 'Edge',
  'Edge iOS', 'Opera', 'Opera Mini', 'Samsung Internet', 'Android Mobile', 'Internet Explorer', 'UC Browser',
  'Facebook Mobile', 'Konqueror', 'BlackBerry', 'Mozilla', 'Brave', 'DuckDuckGo', 'Vivaldi');
const os = oneOf('Windows', 'Mac OS X', 'macOS', 'Linux', 'Android', 'iOS', 'Chrome OS', 'Windows Phone', 'BlackBerry');
const device = oneOf('Desktop', 'Mobile', 'Tablet', 'Watch', 'Console', 'Wearable');
// An IANA zone: a known area and one or two place names ('Asia/Dubai', 'America/Argentina/Buenos_Aires'), or UTC,
// that the runtime itself knows. The shape alone lets a token ride in a place name; the zone must be real.
// (Not compared with resolvedOptions().timeZone: engines rewrite some names, which are still real.)
const zoneKnown = (v) => { try { new Intl.DateTimeFormat('en', { timeZone: v }); return true; } catch { return false; } };
const zone = (v) => typeof v === 'string' && v.length <= 40 && (v === 'UTC' ||
  /^(Africa|America|Antarctica|Arctic|Asia|Atlantic|Australia|Europe|Indian|Pacific|Etc)(\/[A-Za-z0-9_+-]{1,30}){1,2}$/.test(v)) &&
  zoneKnown(v);
const ver = (v) => num(v) || (typeof v === 'string' && /^[0-9][0-9.]{0,19}$/.test(v));
const KEEP = {
  token: (v) => typeof v === 'string' && /^phc_[A-Za-z0-9]{1,64}$/.test(v),
  distinct_id: id, $device_id: id, $session_id: id, $window_id: id, $insert_id: id, $pageview_id: id,
  $time: num,
  $lib: (v) => typeof v === 'string' && /^[a-z-]{1,20}$/.test(v),
  $lib_version: (v) => typeof v === 'string' && /^\d+\.\d+\.\d+(-[A-Za-z0-9.]{1,20})?$/.test(v),
  $browser: browser, $os: os, $device_type: device, $browser_version: ver, $os_version: ver, $timezone: zone,
  $browser_language: (v) => typeof v === 'string' && /^[a-z]{2,3}(-[A-Z]{2})?$/.test(v),
  $screen_width: num, $screen_height: num, $viewport_width: num, $viewport_height: num,
  $is_identified: bool, $process_person_profile: bool, $configured_session_timeout_ms: num,
  $prev_pageview_duration: num, $prev_pageview_max_scroll_percentage: num, $prev_pageview_last_scroll_percentage: num,
};

// pages: the site's own paths, e.g. ['/', '/pricing/']; origin: this site's origin.
// Returns PostHog's before_send. `href` is the page the event comes from when the event does not say.
export function makeBeforeSend(pages, origin = location.origin) {
  const allow = new Set(pages);
  const slash = (p) => (p.endsWith('/') ? p : p + '/');
  // A URL of this site, cut to origin + path, only if the path is one of the pages; otherwise null.
  const page = (u) => {
    try {
      const x = new URL(u);
      return x.origin === origin && allow.has(slash(x.pathname)) ? x.origin + slash(x.pathname) : null;
    } catch { return null; }
  };
  const ours = (h) => h === new URL(origin).hostname || h === 'sonobolt.com' || h.endsWith('.sonobolt.com');

  return (event, href = location.href) => {
    if (!event || !EVENTS.has(event.event)) return null;
    const p = event.properties || {};
    const here = page(p.$current_url || href);
    if (!here) return null;
    const out = {};
    for (const [k, ok] of Object.entries(KEEP)) if (ok(p[k])) out[k] = p[k];
    const u = new URL(here);
    out.$current_url = here;
    out.$host = u.host;
    out.$pathname = u.pathname;
    const ref = p.$referrer;
    if (ref === '$direct') {
      out.$referrer = out.$referring_domain = '$direct';
    } else if (ref != null) {
      let r;
      try { r = new URL(ref); } catch { return null; }
      if (ours(r.hostname)) {
        // Our own pages only; anything else of ours (the app, a download, a job) drops the event.
        out.$referrer = page(ref);
        if (!out.$referrer) return null;
      } else out.$referrer = r.origin;
      out.$referring_domain = r.hostname;
    }
    return { uuid: event.uuid, event: event.event, timestamp: event.timestamp, properties: out };
  };
}
