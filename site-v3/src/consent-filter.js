// What may leave a page for PostHog (CODE-CHANGES B12). Pure, so test/consent.test.mjs can run it.
// Closed by default: only three events, only the properties named here, only from a page of this site.
// Every other event and property is dropped, so nothing typed, clicked, linked or tokened can ride along.
const EVENTS = new Set(['$pageview', '$pageleave', '$snapshot']);
const KEEP = [
  'token', 'distinct_id', '$device_id', '$session_id', '$window_id', '$insert_id', '$time', '$pageview_id',
  '$lib', '$lib_version', '$browser', '$browser_version', '$os', '$os_version', '$device_type', '$timezone', '$browser_language',
  '$screen_width', '$screen_height', '$viewport_width', '$viewport_height',
  '$is_identified', '$process_person_profile', '$configured_session_timeout_ms',
  '$prev_pageview_duration', '$prev_pageview_max_scroll_percentage', '$prev_pageview_last_scroll_percentage',
  '$snapshot_data', '$snapshot_bytes', '$snapshot_source',
];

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
    for (const k of KEEP) if (k in p) out[k] = p[k];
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
