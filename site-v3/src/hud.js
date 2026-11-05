// Frame log, shared by the homepage ?hud overlay and /speedcheck/. Real rAF intervals on the real device.
export function recorder() {
  const d = [], js = [], ys = [];
  let last = 0, info = {}, restCount = 0;
  const r = {
    push(now, ms, i) {
      if (last) {
        const dt = now - last;
        if (dt < 250) { d.push(dt); js.push(ms); ys.push(scrollY); } else restCount++;
      }
      last = now; info = i;
    },
    reset() { d.length = 0; js.length = 0; ys.length = 0; last = 0; restCount = 0; },
    stats() {
      if (d.length < 2) return { frames: d.length };
      const s = [...d].sort((a, b) => a - b), j = [...js].sort((a, b) => a - b);
      const at = (a, p) => +a[Math.min(a.length - 1, Math.floor(a.length * p))].toFixed(2);
      const p50 = at(s, 0.5);
      const wi = d.indexOf(Math.max(...d));
      const tight = at(s, 0.9) - at(s, 0.1) < 6;
      return {
        frames: s.length, p50, p95: at(s, 0.95), p99: at(s, 0.99), worst: at(s, 1),
        over25pct: +((s.filter((x) => x > 25).length / s.length) * 100).toFixed(2),
        rafHz: Math.round(1000 / p50), lock30: p50 > 28 && p50 < 38 && tight,
        jsP50: at(j, 0.5), jsP95: at(j, 0.95), jsWorst: at(j, 1),
        worstAtScreens: +(ys[wi] / (innerHeight || 1)).toFixed(2), gpuMs: info.gpuMs, draws: info.calls, tris: info.tris, canvas: `${info.w}x${info.h}`, dpr: +(info.dpr || 0).toFixed(2), restGaps: restCount,
      };
    },
  };
  return r;
}

export function deviceInfo() {
  let gpu = 'n/a';
  try {
    const g = document.createElement('canvas').getContext('webgl2');
    const x = g && g.getExtension('WEBGL_debug_renderer_info');
    if (x) gpu = g.getParameter(x.UNMASKED_RENDERER_WEBGL);
    const lose = g && g.getExtension('WEBGL_lose_context');
    if (lose) lose.loseContext();
  } catch { /* report n/a */ }
  return { ua: navigator.userAgent, screen: `${screen.width}x${screen.height}@${devicePixelRatio}`, view: `${innerWidth}x${innerHeight}`, gpu, cores: navigator.hardwareConcurrency || 'n/a' };
}

export function format(s) {
  if (!s.p50) return 'frames ' + (s.frames || 0);
  return `frames ${s.frames}  raf ${s.rafHz} Hz${s.lock30 ? '  30 Hz LOCK' : ''}
p50 ${s.p50}  p95 ${s.p95}  p99 ${s.p99}  worst ${s.worst} ms
over 25 ms ${s.over25pct}%
js p50 ${s.jsP50}  p95 ${s.jsP95} ms
${s.gpuMs ? `gpu ${s.gpuMs} ms  ` : ''}${s.draws} draws  ${s.tris} tris  ${s.canvas}  dpr ${s.dpr}`;
}

export function overlay(rec) {
  const el = document.createElement('div');
  el.className = 'hud';
  document.body.append(el);
  setInterval(() => { el.textContent = format(rec.stats()); }, 500);
}
