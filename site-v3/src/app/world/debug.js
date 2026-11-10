// Tools for measuring and recording the world, fetched only when the address asks for them: ?hud (a frame readout on
// screen), ?stats (window.__stats for site-v3/tools/world_capture.py perf) or ?capture (the world's clock set from outside,
// one frame per call, for stills and clips). A customer's page never loads this module.
const pct = (a, x) => +(a[Math.floor(a.length * x)] ?? 0).toFixed(1);

// world: { q, renderer, canvas, T, draw, read (resolves when every song has been read), info () => { calls, tris, ... } }
export function install(world) {
  const { q, renderer, canvas, T, draw, read, info } = world;
  const all = [], js = [];
  window.__stats = () => {
    const s = [...all].sort((a, b) => a - b), j = [...js].sort((a, b) => a - b), share = (ms) => +(100 * s.filter((v) => v > ms).length / (s.length || 1)).toFixed(2);
    return { frames: s.length, rafHz: s.length ? Math.round(1000 / pct(s, .5)) : 0, p50: pct(s, .5), p95: pct(s, .95), p99: pct(s, .99), worst: +(s[s.length - 1] ?? 0).toFixed(1),
      over17pct: share(17.5), over25pct: share(25), jsP50: pct(j, .5), jsP95: pct(j, .95), dpr: +renderer.getPixelRatio().toFixed(2), canvas: [canvas.width, canvas.height], ...info() };
  };
  window.__reset = () => { all.length = 0; js.length = 0; };
  const hud = q.has('hud') ? Object.assign(document.body.appendChild(document.createElement('pre')), { style: 'position:fixed;left:8px;bottom:8px;z-index:99;font:11px/1.3 monospace;color:#9f9;background:#000a;padding:6px;pointer-events:none;margin:0' }) : null;
  if (q.has('capture')) {
    window.__wseek = async (t) => { T.dt = 1 / 60; T.t = t; draw(false); renderer.getContext().finish(); return window.__stats(); };
    window.__wready = read;
  }
  window.__world = true;
  return {
    frame(ms, jsMs) {
      all.push(ms); js.push(jsMs);
      if (all.length > 20000) { all.length = 0; js.length = 0; }
      if (hud && all.length % 30 === 0) {
        const r = window.__stats();
        hud.textContent = `${r.rafHz} Hz  p50 ${r.p50}  p95 ${r.p95}  worst ${r.worst} ms\njs p95 ${r.jsP95} ms  ${r.station}\nlevel ${r.level}  dpr ${r.dpr}  ${r.canvas.join('x')}  draws ${r.calls}  tris ${r.tris}`;
      }
    },
  };
}
