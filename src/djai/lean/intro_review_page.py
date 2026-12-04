"""The review page (DJAI-411/419-422): one static, self-contained HTML page per edit, and an index of them.

``write_review_page(data, png, audio, out_html, ...)`` takes what ``intro_review.render_review_png`` returned and writes
``<stem>_review.html`` next to the edit: the audio (a relative path), the review picture (relative), a playhead per panel
that follows playback, click on the picture to seek, and a note box that stamps each note with the playing time and the
``bar.beat`` there and downloads the notes as JSON (owner notes go to the coordinator, then become QA rules). It also writes
``<stem>_review.json`` (title, status, tier, page name) that ``write_index`` collects into ``index.html``.

No server, no CDN, no network call, no tracking: the page loads its audio and picture from the same folder, and notes stay
in the browser (``localStorage``, optional) until downloaded. Reused, not rewritten: the playhead's output-latency
compensation is ``site-v3/src/app/player/clock.js`` (``audibleTime``, ``createLatencyProbe``), inlined from that file when
the repository is present and from a copy of the same four lines otherwise. Time on the page is the audio element's
timeline, which for a WAV or an MP3 without encoder delay is the picture's time.

Limits: the picture's panel boxes come from the figure layout (``geometry``); the page maps a click by that box, so it is
only as exact as the pixels (about 1 pixel = 10-20 ms on the full preview, 5 ms on the zoom). A browser that cannot decode the
file shows the picture and the notes without sound.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

CLOCK_JS = Path(__file__).resolve().parents[3] / "site-v3" / "src" / "app" / "player" / "clock.js"
_CLOCK_FALLBACK = """const clean = (v) => (Number.isFinite(v) && v > 0 ? v : 0);
function audibleTime({ t, playing, startPos = 0, outputLatency = 0 }) {
  if (!Number.isFinite(t)) return 0;
  if (!playing) return t;
  return Math.max(startPos, t - clean(outputLatency));
}
const contextLatency = (ctx) => (ctx ? clean(ctx.outputLatency) + clean(ctx.baseLatency) : 0);
function createLatencyProbe(win = window) {
  let ctx = null, tried = false;
  return { get() { if (!tried) { tried = true; try { const AC = win.AudioContext || win.webkitAudioContext; if (AC) ctx = new AC({ latencyHint: 'playback' }); } catch (_) { ctx = null; } } return contextLatency(ctx); } };
}"""


def clock_js() -> str:
    """The site player's clock module as plain script (``export`` keywords removed)."""
    try:
        src = CLOCK_JS.read_text(encoding="utf-8")
    except OSError:
        return _CLOCK_FALLBACK
    return src.replace("export function", "function").replace("export const", "const")


def _rel(target: str | Path, base: Path) -> str:
    t = Path(target)
    try:
        return t.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return t.name                               # not under the page's folder: the file is expected beside it


def page_payload(data: dict, *, title: str, status: str, tier: str | None, audio: str, png: str, song: str) -> dict:
    """What the page script needs (small: no loudness or correlation arrays)."""
    k = data["kicks"]
    return {"title": title, "song": song, "status": status, "tier": tier, "audio": audio, "png": png,
            "switch_s": data["switch_s"], "bar_s": data["bar_s"], "geometry": data["geometry"],
            "counter": [[c["t"], c["label"]] for c in data["counter"]["labels"]],
            "summary": {"kicks_flagged": k["flagged"], "kicks_found": k["of"], "kick_tol_ms": k["tol_ms"],
                        "kicks_from": k["source"], "clip_ticks": len(data["clipping"]["ticks"]),
                        "effects": [f["name"] for f in data["fx"]], "vocal_lane": data["vocal"]["source"],
                        "phrases_from": data["phrases"]["source"], "silences_s": data["silences"]}}


def write_review_page(data: dict, png: str | Path, audio: str | Path, out_html: str | Path, *, title: str | None = None,
                      status: str = "ok", tier: str | None = None) -> Path:
    """Write ``out_html`` (and ``<stem>_review.json`` beside it). ``png`` and ``audio`` are linked by relative path."""
    out = Path(out_html)
    out.parent.mkdir(parents=True, exist_ok=True)
    song = out.name[:-len("_review.html")] if out.name.endswith("_review.html") else out.stem
    pay = page_payload(data, title=title or song, status=status, tier=tier, audio=_rel(audio, out.parent),
                       png=_rel(png, out.parent), song=song)
    blob = json.dumps(pay, separators=(",", ":")).replace("</", "<\\/")
    out.write_text(PAGE.replace("@@TITLE@@", html.escape(pay["title"])).replace("@@CLOCK@@", clock_js())
                   .replace("@@DATA@@", blob), encoding="utf-8")
    out.with_name(song + "_review.json").write_text(json.dumps({"song": song, "title": pay["title"], "status": status,
                                                                 "tier": tier, "page": out.name}, indent=1))
    return out


def write_index(folder: str | Path, out_name: str = "index.html") -> Path:
    """``index.html`` listing every ``*_review.json`` in ``folder`` (song, status, tier, link), refused songs first."""
    folder = Path(folder)
    rows = []
    for p in sorted(folder.glob("*_review.json")):
        try:
            rows.append(json.loads(p.read_text()))
        except (OSError, ValueError):
            continue
    rows.sort(key=lambda r: (r.get("status") == "ok", r.get("title", "").lower()))
    body = "\n".join(
        f'<tr><td><a href="{html.escape(r["page"], quote=True)}">{html.escape(r.get("title") or r["song"])}</a></td>'
        f'<td class="s-{html.escape(str(r.get("status")), quote=True)}">{html.escape(str(r.get("status")))}</td>'
        f'<td>{html.escape(str(r.get("tier") or "-"))}</td></tr>' for r in rows)
    out = folder / out_name
    out.write_text(INDEX.replace("@@ROWS@@", body or '<tr><td colspan="3">no songs yet</td></tr>')
                   .replace("@@N@@", str(len(rows))), encoding="utf-8")
    return out


STYLE = """:root{--bg:#101014;--fg:#e8e8ee;--mut:#9a9aa6;--card:#1a1a20;--line:#2c2c36;--acc:#ff3b3b}
@media (prefers-color-scheme:light){:root{--bg:#f4f4f7;--fg:#1a1a20;--mut:#5c5c68;--card:#fff;--line:#d6d6de}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,sans-serif}
main{max-width:1500px;margin:0 auto;padding:16px}h1{font-size:20px;margin:0 0 4px}a{color:inherit}
.mut{color:var(--mut);font-size:13px}.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px;margin:12px 0}"""

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>@@TITLE@@ review</title>
<style>""" + STYLE + """
#pic{position:relative;width:100%;line-height:0;cursor:crosshair;user-select:none}#pic img{width:100%;height:auto;display:block;border-radius:6px}
.ph{position:absolute;width:2px;background:var(--acc);pointer-events:none;box-shadow:0 0 4px var(--acc);display:none}
audio{width:100%}.bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:8px 0}
button{background:var(--line);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:8px 12px;font:inherit;cursor:pointer;min-height:40px}
button:hover{border-color:var(--mut)}textarea{width:100%;min-height:70px;background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:8px;font:inherit}
#notes li{margin:4px 0}#notes button{min-height:28px;padding:2px 8px}.t{font-variant-numeric:tabular-nums;cursor:pointer;text-decoration:underline}
.badge{display:inline-block;padding:1px 8px;border-radius:10px;background:var(--line);font-size:12px}
</style></head><body><main>
<h1 id="h"></h1><div class="mut" id="sub"></div>
<div class="card"><audio id="a" controls preload="auto"></audio>
<div class="bar"><button id="play">Play / pause (space)</button><button id="sw">Jump to 2 bars before the switch</button>
<span class="t" id="clock">0.00 s</span><span class="mut" id="bb"></span></div>
<div id="pic"><img id="img" alt="Review picture: waveform, effects, beat grid, kicks, loudness, vocal, original, spectrogram"></div>
<div class="mut">Click the picture to play from that point. Red line: the sound you hear now.</div></div>
<div class="card"><b>What the picture says</b><ul id="sum" class="mut"></ul></div>
<div class="card"><b>Notes</b> <span class="mut">(stamped with the playing time; kept in this browser until you download them)</span>
<textarea id="txt" placeholder="What do you hear here? (Ctrl+Enter adds the note)"></textarea>
<div class="bar"><button id="add">Add note at the playhead</button><button id="dl">Download notes (JSON)</button><button id="clr">Clear</button></div>
<ol id="notes"></ol></div>
</main>
<script id="data" type="application/json">@@DATA@@</script>
<script>
@@CLOCK@@
(function () {
  'use strict';
  var D = JSON.parse(document.getElementById('data').textContent);
  var $ = function (id) { return document.getElementById(id); };
  var a = $('a'), img = $('img'), pic = $('pic'), G = D.geometry, P = G.panels;
  $('h').textContent = D.title; document.title = D.title + ' review';
  $('sub').innerHTML = '<span class="badge">' + esc(D.status) + '</span> ' + (D.tier ? 'tier ' + esc(D.tier) + ' | ' : '') +
    'switch at ' + D.switch_s.toFixed(2) + ' s';
  a.src = D.audio; img.src = D.png;
  var S = D.summary, L = [];
  L.push('Kicks: ' + (S.kicks_found - S.kicks_flagged) + ' of ' + S.kicks_found + ' within ' + S.kick_tol_ms + ' ms of the beat line (' + S.kicks_from + '); red diamonds are the ones further off.');
  L.push('Effects drawn: ' + (S.effects.length ? S.effects.join(', ') : 'none given') + '.');
  L.push('Clipping ticks (true peak over -0.3 dBTP): ' + S.clip_ticks + '. Digital silence marks: ' + S.silences_s.length + '.');
  L.push('Vocal lane: ' + S.vocal_lane + '. Phrase marks from: ' + S.phrases_from + '.');
  $('sum').innerHTML = L.map(function (s) { return '<li>' + esc(s) + '</li>'; }).join('');
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  // one playhead per panel (full, zoom, spectrogram), as a share of the picture
  var heads = P.map(function () { var d = document.createElement('div'); d.className = 'ph'; pic.appendChild(d); return d; });
  function place(t) {
    P.forEach(function (p, i) {
      var h = heads[i];
      if (t < p.t0 || t > p.t1) { h.style.display = 'none'; return; }
      h.style.display = 'block';
      h.style.left = ((p.left_px + (t - p.t0) / (p.t1 - p.t0) * (p.right_px - p.left_px)) / G.width_px * 100) + '%';
      h.style.top = (p.top_px / G.height_px * 100) + '%';
      h.style.height = ((p.bottom_px - p.top_px) / G.height_px * 100) + '%';
    });
  }
  function timeAt(ev) {
    var r = img.getBoundingClientRect(), x = (ev.clientX - r.left) / r.width * G.width_px, y = (ev.clientY - r.top) / r.height * G.height_px;
    for (var i = 0; i < P.length; i++) {
      var p = P[i], next = P[i + 1];
      if (y >= p.top_px - 4 && y <= (next ? next.top_px - 4 : p.bottom_px + 4) && x >= p.left_px && x <= p.right_px)
        return p.t0 + (x - p.left_px) / (p.right_px - p.left_px) * (p.t1 - p.t0);
    }
    return null;
  }
  function label(t) {
    var best = null; D.counter.forEach(function (c) { if (c[0] <= t + 0.02) best = c[1]; }); return best;
  }
  function seek(t) { a.currentTime = Math.max(0, t); tick(); }
  pic.addEventListener('click', function (ev) { var t = timeAt(ev); if (t !== null) { seek(t); if (a.paused) a.play().catch(function () {}); } });
  var probe = createLatencyProbe(), startPos = 0;
  a.addEventListener('play', function () { startPos = a.currentTime; });
  function shown() { return audibleTime({ t: a.currentTime, playing: !a.paused, startPos: startPos, outputLatency: probe.get() }); }
  function tick() {
    var t = shown(); place(t);
    $('clock').textContent = t.toFixed(2) + ' s'; var b = label(t); $('bb').textContent = b ? 'bar.beat ' + b : '';
  }
  (function loop() { tick(); requestAnimationFrame(loop); })();
  $('play').onclick = function () { if (a.paused) a.play().catch(function () {}); else a.pause(); };
  $('sw').onclick = function () { seek(Math.max(0, D.switch_s - 2 * D.bar_s)); a.play().catch(function () {}); };
  document.addEventListener('keydown', function (e) {
    if (e.target.tagName === 'TEXTAREA') { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); add(); } return; }
    if (e.code === 'Space') { e.preventDefault(); $('play').onclick(); }
    else if (e.key === 'ArrowLeft') seek(a.currentTime - 1); else if (e.key === 'ArrowRight') seek(a.currentTime + 1);
  });
  // notes: kept in this browser, downloaded as JSON; nothing is sent anywhere
  var KEY = 'djai-review-notes:' + D.song, notes = [];
  try { notes = JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (_) { notes = []; }
  function save() { try { localStorage.setItem(KEY, JSON.stringify(notes)); } catch (_) { /* private window: notes stay in memory */ } }
  function render() {
    $('notes').innerHTML = notes.map(function (n, i) {
      return '<li><span class="t" data-t="' + n.t_s + '">' + n.t_s.toFixed(2) + ' s' + (n.bar_beat ? ' (' + esc(n.bar_beat) + ')' : '') + '</span> ' + esc(n.text) +
        ' <button data-del="' + i + '" title="Delete this note">x</button></li>';
    }).join('');
  }
  $('notes').addEventListener('click', function (e) {
    if (e.target.dataset.t) { seek(parseFloat(e.target.dataset.t)); a.play().catch(function () {}); }
    if (e.target.dataset.del) { notes.splice(+e.target.dataset.del, 1); save(); render(); }
  });
  function add() {
    var text = $('txt').value.trim(); if (!text) return;
    var t = Math.round(shown() * 1000) / 1000;
    notes.push({ t_s: t, bar_beat: label(t), text: text, at: new Date().toISOString() });
    notes.sort(function (x, y) { return x.t_s - y.t_s; }); $('txt').value = ''; save(); render();
  }
  $('add').onclick = add;
  $('clr').onclick = function () { if (notes.length && confirm('Delete all notes for this song?')) { notes = []; save(); render(); } };
  $('dl').onclick = function () {
    var doc = { song: D.song, title: D.title, status: D.status, tier: D.tier, audio: D.audio, switch_s: D.switch_s, notes: notes };
    var u = URL.createObjectURL(new Blob([JSON.stringify(doc, null, 1)], { type: 'application/json' }));
    var l = document.createElement('a'); l.href = u; l.download = D.song + '_notes.json'; document.body.appendChild(l); l.click(); l.remove();
    setTimeout(function () { URL.revokeObjectURL(u); }, 1000);
  };
  render();
})();
</script></body></html>
"""

INDEX = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Intro review index</title><style>""" + STYLE + """
table{border-collapse:collapse;width:100%}td,th{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left}
.s-ok{color:#35e07a}.s-refused{color:var(--acc)}</style></head><body><main>
<h1>Intro review</h1><div class="mut">@@N@@ songs. Open one, listen, look, leave notes, download them.</div>
<div class="card"><table><thead><tr><th>Song</th><th>Status</th><th>Tier</th></tr></thead><tbody>
@@ROWS@@
</tbody></table></div></main></body></html>
"""
