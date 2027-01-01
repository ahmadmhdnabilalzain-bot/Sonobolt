"""The listening page: the owner judges a remix by ear, against the original, on a phone (DJAI-683).

    python -m djai.lean.producer.listen_page RUN_FOLDER SONG_FOLDER [--out page.html] [--kbps 192]

``RUN_FOLDER`` is a finished run of the producer (``remix.flac``, ``best_score.json``, ``turns/``), ``SONG_FOLDER`` the song's
booth folder. The page is ONE file with both recordings inside as MP3, at the same loudness (the louder one turned down). It
asks nothing of any network. One tap switches between remix and original at the same musical place: a remix bar is turned into
a song bar through the score's takes, the singer's first. Where nobody sings, it says so and plays from the nearest sung
place. The sections can be tapped, what the checks and the ears found is marked, and "I hear a fault here" collects time and
bar into a text to copy.

Both recordings are decoded whole and played by one audio clock (Web Audio), so the switch is placed to the sample. The page
holds song audio: it is never written inside a Git work tree. Only the song's number is shown.

Limits: a take that the producer placed as a whole is mapped linearly; where ``take`` moved single phrases or syllables (a
tempo change over 15 %) the switch can be off by that much inside the phrase. "The original" is the recording as the song
folder holds it (one steady tempo). A phone decodes the two recordings into memory: about 180 MB for four minutes.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import tempfile
from pathlib import Path

from .. import audio_io
from ..intro_review_page import STYLE, clock_js
from . import material

VOICE_PARTS = ("voice", "lead", "backing")
KINDS = {"pre": "Pre-chorus"}
TITLES = {"ears": "Not listened to", "studio": "Studio warning", "ears_voice_in_front": "Singer in front", "ears_in_tune": "In tune", "ears_in_time": "In time",
          "ears_natural": "Natural voice", "ears_problem": "An ugly place", "ears_drop_hits": "Does the drop hit", "ears_recognised": "Song recognised",
          "ears_style": "Style", "kick_bass": "Kick and bass", "low_mono": "Bass in mono", "true_peak": "Peaks", "voice_present": "Singer present",
          "voice_masked": "Singer covered", "voice_time": "Singer in time", "drums_time": "Drums in time", "breaks_lower": "Breaks under the drops"}


def _json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _best_turn(run: Path, score: dict) -> dict:
    """The record of the turn whose score ``best_score.json`` is; {} when there is none."""
    turns = {int(p.parent.name): p for p in run.glob("turns/*/turn.json") if p.parent.name.isdigit()}
    said = run / "result.json"
    if said.is_file() and (best := _json(said).get("best")) in turns:
        return _json(turns[best])
    return next((turn for turn in (_json(turns[n]) for n in sorted(turns)) if turn.get("score") == score), {})


def _maps(score: dict) -> list[dict]:
    """Where the remix takes the song from: ``at``..``end`` remix bars play song bars from ``a``, ``s`` remix bars a song bar."""
    out = []
    for track in score.get("tracks") or []:
        if "part" not in track:
            continue
        for play in track.get("play") or []:
            if "take" in play:
                (a, b), s = play["take"], play.get("stretch", 1)
                out.append({"at": play["at"], "end": play["at"] + (b - a) * s, "a": a, "s": s, "voice": track["part"] in VOICE_PARTS})
    return sorted(out, key=lambda m: (m["at"], not m["voice"]))


def _sections(score: dict) -> list[dict]:
    """By kind and count, never by the names the score gave them."""
    rows = [(KINDS.get(s["kind"], s["kind"].capitalize()), s) for s in score.get("sections") or []]
    seen: dict[str, int] = {}
    out = []
    for label, s in rows:
        seen[label] = seen.get(label, 0) + 1
        several = sum(other == label for other, _ in rows) > 1
        out.append({"label": f"{label} {seen[label]}" if several else label, "kind": s["kind"], "from": s["from"], "to": s["to"]})
    return out


def _findings(lines: list[dict]) -> list[dict]:
    out = [{"state": x["state"], "bar": x.get("bar"), "text": str(x.get("text", "")),
            "title": TITLES.get(x["name"]) or x["name"].replace("_", " ").capitalize(),
            "who": "listening model" if x["name"].startswith(("ears", "heard")) else "measured"}
           for x in lines if x.get("state") in ("fault", "unsure")]
    return sorted(out, key=lambda f: (f["bar"] is not None, f["bar"] or 0, f["state"] != "fault"))


def page_data(run: str | Path, song_folder: str | Path) -> dict:
    """What the page shows, without the audio."""
    run = Path(run)
    score = _json(run / "best_score.json")
    song = material.song_of(song_folder)[0]             # the grid everything else counts on
    lines = _best_turn(run, score).get("lines") or []
    return {"song": str(song.no) if str(song.no).isdigit() else "",          # a number or nothing: never a title
            "style": str(score.get("style", "")).replace("_", " ").capitalize(), "bpm": score["bpm"], "bars": score["bars"], "bar_s": 240.0 / score["bpm"],
            "song_bar_s": 240.0 / song.bpm, "beat0_s": song.beat0 / song.rate, "sections": _sections(score), "maps": _maps(score),
            "findings": _findings(lines), "passed": sum(x.get("state") == "ok" for x in lines),
            "unmeasured": sum(x.get("state") == "not measured" for x in lines)}


def _inside_git(path: Path) -> bool:
    return any((p / ".git").exists() for p in path.resolve().parents)


def _before_and_after(clips: list, facts: list, picture: str) -> tuple[str, str]:
    """The card of pieces to play before and after, and their audio. ``clips``: ``(label, before MP3 or None, after MP3 or None)``."""
    if not (clips or facts or picture):
        return "", ""
    rows, audio = [], []
    for k, (label, before, after) in enumerate(clips):
        cells = []
        for side, data in (("before", before), ("after", after)):
            name = f"{side}: {label}"
            if data is None:
                cells.append("<span></span>")
                continue
            cells.append(f'<button type="button" data-clip="c{k}{side}" aria-label="Play {html.escape(name, quote=True)}" disabled>'
                         f'&#9654; {side.capitalize()}</button>')
            audio.append(f'<script id="c{k}{side}" type="application/octet-stream">{base64.b64encode(data).decode()}</script>')
        rows.append(f'<div class="pair"><span>{html.escape(label)}</span>{"".join(cells)}</div>')
    said = "".join(f"<div>{html.escape(line)}</div>" for line in facts)
    return f'<div class="card"><b>Before and after</b>{said}{"".join(rows)}{picture}</div>', "\n".join(audio)


def make(run: str | Path, song_folder: str | Path, out: str | Path | None = None, kbps: int = 192, *, clips: list = (), facts: list = (),
         picture: str = "") -> dict:
    """Write the page; ``{"page", "bytes", "remix_bytes", "original_bytes"}``, the last two as MP3 before they are put inside.
    ``clips``, ``facts``, ``picture`` (SVG): the card of before and after (``delivery``)."""
    run = Path(run)
    out = Path(out) if out else run / "listen.html"
    if _inside_git(out):
        raise ValueError(f"{out} lies inside a Git work tree: the page holds song audio")
    remix = run / "remix.flac"
    if not remix.is_file():
        raise FileNotFoundError(f"no remix.flac in {run}: the run has no finished remix")
    data = page_data(run, song_folder)
    song = material.song_of(song_folder)[0]             # the grid everything else counts on
    audio, loud = {}, {}
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        audio_io.save_wav(work / "original.wav", song.read("mix", 0, len(song.audio["mix"])), song.rate)
        for name, source in (("remix", remix), ("original", work / "original.wav")):
            audio_io.encode_mp3(source, work / f"{name}.mp3", f"{kbps}k")
            audio[name] = (work / f"{name}.mp3").read_bytes()
            loud[name] = audio_io.integrated_lufs(work / f"{name}.mp3")
    quieter = min(loud.values())
    data["gain"] = {name: round(10 ** ((quieter - value) / 20), 4) for name, value in loud.items()}
    data["id"] = hashlib.sha256(audio["remix"]).hexdigest()[:12]                 # notes of another remix are another's
    data["sizes"] = f"remix {len(audio['remix']) / 1e6:.1f} MB, original {len(audio['original']) / 1e6:.1f} MB, MP3 {kbps} kbps"
    card, pieces = _before_and_after(list(clips), list(facts), picture)
    title = f"Song {data['song']}".strip()
    page = (PAGE.replace("@@TITLE@@", html.escape(title)).replace("@@CLOCK@@", clock_js())
            .replace("@@CARD@@", card).replace("@@PIECES@@", pieces)
            .replace("@@DATA@@", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
            .replace("@@REMIX@@", base64.b64encode(audio["remix"]).decode()).replace("@@ORIGINAL@@", base64.b64encode(audio["original"]).decode()))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    return {"page": out, "bytes": out.stat().st_size, "remix_bytes": len(audio["remix"]), "original_bytes": len(audio["original"])}


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark light"><title>@@TITLE@@: listen</title>
<style>""" + STYLE + """
main{max-width:760px}body{overflow-wrap:anywhere}
button{background:var(--line);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:8px 12px;font:inherit;cursor:pointer;min-height:44px;min-width:44px}
button:hover{border-color:var(--mut)}button:focus-visible,textarea:focus-visible{outline:2px solid var(--acc);outline-offset:2px}button:disabled{opacity:.5;cursor:default}
.two,.transport,.row{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}.two button{flex:1;font-size:18px;min-height:56px}
.two button[aria-pressed=true]{background:var(--fg);color:var(--bg);font-weight:700}
.transport button{flex:1}#play{flex:2}#fault{width:100%;min-height:56px;font-weight:700;border-color:var(--acc)}
.t{font-variant-numeric:tabular-nums}#status{min-height:3em}
#strip{position:relative;display:flex;height:44px;margin-top:8px;cursor:pointer;user-select:none;border-radius:6px;overflow:hidden}
#strip div.s{min-width:0;overflow:hidden;white-space:nowrap;font-size:11px;padding:2px 3px;background:var(--line);border-right:1px solid var(--card)}
#strip div.s.build{background:#8886}#strip div.s.chorus{background:#8884}#strip div.s.drop{background:var(--mut);color:var(--bg);font-weight:700}
#head{position:absolute;top:0;bottom:0;width:2px;background:var(--acc);pointer-events:none;left:0}
#marks{position:relative;height:46px}#marks button{position:absolute;top:2px;width:28px;min-width:28px;padding:0;border-radius:14px;font-weight:700}
.fault{background:var(--acc);border-color:var(--acc);color:#fff}.unsure{background:#e8b04a;border-color:#e8b04a;color:#1a1a20}
#chips{display:flex;gap:6px;flex-wrap:wrap}
.pair{display:grid;grid-template-columns:1fr auto auto;gap:8px;align-items:center;margin:8px 0}
#found{list-style:none;padding:0;margin:8px 0}#found li{margin:8px 0}#found button{display:block;width:100%;text-align:left}
.badge{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;font-weight:700;margin-right:6px}
textarea{width:100%;min-height:110px;background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:8px;font:inherit}
</style></head><body><main>
<h1 id="h">@@TITLE@@</h1><div class="mut" id="sub"></div>
<div class="card">
<div class="two" role="group" aria-label="Which version plays">
<button type="button" data-which="remix" aria-pressed="true" disabled>Remix</button>
<button type="button" data-which="original" aria-pressed="false" disabled>Original</button></div>
<div class="transport"><button type="button" id="back" aria-label="Back one bar" disabled>&minus;1 bar</button>
<button type="button" id="play" disabled>Play</button>
<button type="button" id="forward" aria-label="Forward one bar" disabled>+1 bar</button></div>
<div id="where" class="t"></div><div id="status" class="mut" role="status" aria-live="polite">Loading the audio&hellip; If this stays, the page was opened in a preview that cannot run it: open it in a web browser.</div>
<div id="strip" aria-hidden="true"><div id="head"></div></div><div id="marks"></div>
<div class="row"><button type="button" id="fault" disabled>I hear a fault here</button></div>
<div id="chips"></div>
</div>
@@CARD@@
<div class="card"><label for="notes"><b>Your notes</b> <span class="mut">(copy them and send them; this browser keeps them until you clear them)</span></label>
<textarea id="notes" placeholder="Each press of the button adds a line. Write your own words after it."></textarea>
<div class="row"><button type="button" id="copy">Copy notes</button><button type="button" id="clear">Clear</button></div></div>
<div class="card"><b>What the checks and the ears said</b> <span class="mut" id="count"></span><ul id="found"></ul></div>
<div class="mut" id="foot"></div>
</main>
<script id="data" type="application/json">@@DATA@@</script>
@@PIECES@@
<script id="remix" type="application/octet-stream">@@REMIX@@</script>
<script id="original" type="application/octet-stream">@@ORIGINAL@@</script>
<script>
@@CLOCK@@
(function () {
  'use strict';
  var D = JSON.parse(document.getElementById('data').textContent);
  var $ = function (id) { return document.getElementById(id); };
  var WORD = { fault: 'Problem', unsure: 'Not sure' }, NAME = { remix: 'Remix', original: 'Original' };
  var ctx = new (window.AudioContext || window.webkitAudioContext)(), buffers = {}, out = {};
  var which = 'remix', playing = false, node = null, t0 = 0, off = 0, paused = 0, take = null, came = null, shownNoSinger = null;
  if (navigator.audioSession) navigator.audioSession.type = 'playback';      // a silenced iPhone still plays
  window.listenPage = { lastSwitch: null, ctx: ctx };                       // what a test reads

  // ---------------------------------------------------------------- the same musical place in both
  function barAt(r) { return r / D.bar_s + 1; }                               // remix seconds -> remix bar
  function covers(m, bar) { return bar >= m.at - 1e-6 && bar < m.end - 1e-6; }
  function singerAt(bar) { return D.maps.some(function (m) { return m.voice && covers(m, bar); }); }
  function takeAt(bar) {                       // the singer's take there, else any, else the nearest
    var here = D.maps.filter(function (m) { return covers(m, bar); });
    if (here.length) return here.filter(function (m) { return m.voice; })[0] || here[0];
    var best = null, far = Infinity;
    D.maps.forEach(function (m) {
      var d = Math.max(m.at - bar, bar - m.end, 0) - (m.voice ? 1e-3 : 0);
      if (d < far) { far = d; best = m; }
    });
    return best;
  }
  function toOriginal(r) {
    var bar = barAt(r); take = takeAt(bar);
    var song = take ? take.a + (bar - take.at) / take.s : bar;
    var o = clamp(D.beat0_s + (song - 1) * D.song_bar_s, 'original');
    came = { r: r, o: o };
    return o;
  }
  function toRemix(o) {                        // back through the take we came by, or the one that holds this song place
    // not moved on by a bar since we went over: back to where we were, also where that place was only counted to
    if (came && Math.abs(o - came.o) < D.song_bar_s) return clamp(came.r + (o - came.o) * (take ? take.s : 1) * D.bar_s / D.song_bar_s, 'remix');
    var song = (o - D.beat0_s) / D.song_bar_s + 1;
    var guess = take ? take.at + (song - take.a) * take.s : song, best = null;
    D.maps.forEach(function (m) {
      var bar = m.at + (song - m.a) * m.s;
      if (covers(m, bar) && (best === null || Math.abs(bar - guess) < Math.abs(best - guess))) best = bar;
    });
    return clamp(((best === null ? guess : best) - 1) * D.bar_s, 'remix');
  }
  function clamp(x, w) { var end = buffers[w] ? buffers[w].duration - 0.05 : x; return Math.max(0, Math.min(x, end)); }

  // ---------------------------------------------------------------- playing: one clock, both recordings
  function ready() { return !!(buffers.remix && buffers.original); }
  function place() { return playing ? off + Math.max(0, ctx.currentTime - t0) : paused; }
  function remixPlace() { return which === 'remix' ? place() : toRemix(place()); }
  function begin(w, at, when) {
    var src = ctx.createBufferSource(), env = ctx.createGain();
    src.buffer = buffers[w]; src.connect(env); env.connect(out[w]);
    env.gain.setValueAtTime(0, when); env.gain.linearRampToValueAtTime(1, when + 0.004);
    src.onended = function () { if (node && node.src === src && playing && place() >= buffers[w].duration - 0.2) { playing = false; node = null; paused = which === 'remix' ? 0 : toOriginal(0); say(true); draw(); } };
    src.start(when, at);
    node = { src: src, env: env }; off = at; t0 = when;
  }
  function end(when) {
    if (!node) return;
    node.env.gain.setValueAtTime(1, when); node.env.gain.linearRampToValueAtTime(0, when + 0.004);
    node.src.stop(when + 0.005); node = null;
  }
  function play() { if (playing || !ready()) return; hush(); ctx.resume(); playing = true; begin(which, paused, ctx.currentTime + 0.03); draw(); }
  function pause() { if (!playing) return; paused = place(); end(ctx.currentTime); playing = false; draw(); }
  function choose(w) {
    if (w === which || !ready()) return;
    var when = Math.max(ctx.currentTime + 0.05, t0), here = playing ? off + (when - t0) : paused;
    var there = w === 'original' ? toOriginal(here) : toRemix(here);
    if (playing) { end(when); which = w; begin(w, there, when); } else { which = w; paused = there; }
    window.listenPage.lastSwitch = { when: when, from: here, to: there };
    say(true); draw();
  }
  function seek(r) {                           // r: seconds of the remix
    if (!ready()) return;
    r = clamp(r, 'remix');
    var at = which === 'remix' ? r : toOriginal(r);
    if (playing) { var when = ctx.currentTime + 0.03; end(when); begin(which, at, when); } else paused = at;
    say(true); draw();
  }

  ctx.onstatechange = function () { if (playing && ctx.state !== 'running') pause(); };    // a call, a locked screen

  // ---------------------------------------------------------------- what is shown
  function clock(s) { return Math.floor(s / 60) + ':' + ('0' + Math.floor(s % 60)).slice(-2); }
  function barName(bar) { return 'bar ' + Math.floor(bar + 1e-6) + ', beat ' + (1 + Math.floor((bar + 1e-6) % 1 * 4)); }
  function sectionAt(bar) { var s = D.sections.filter(function (x) { return bar >= x.from - 1e-6 && bar < x.to - 1e-6; })[0]; return s ? s.label : ''; }
  function shown() { return audibleTime({ t: place(), playing: playing, startPos: off, outputLatency: contextLatency(ctx) }); }
  function now() {
    var at = shown(), r = which === 'remix' ? at : toRemix(at), bar = barAt(r);
    var where = which === 'remix' ? 'Remix \\u00b7 ' + barName(bar)
      : 'Original \\u00b7 original ' + barName((at - D.beat0_s) / D.song_bar_s + 1) + ' (remix bar ' + Math.floor(bar + 1e-6) + ')';
    return { at: at, r: r, bar: bar, text: where + ' \\u00b7 ' + clock(at) + ' \\u00b7 ' + sectionAt(bar) };
  }
  function say(changed) {
    var sung = singerAt(barAt(remixPlace()));
    if (!changed && sung === shownNoSinger) return;
    shownNoSinger = sung;
    $('status').textContent = sung ? NAME[which] + '. The singer is in this part.' : which === 'remix' ? 'Remix. No singer in this part.'
      : 'Original. No singer here in the remix, so the place is counted on from the nearest sung one.';
  }
  function draw() {
    var n = now();
    $('where').textContent = n.text;
    $('head').style.left = Math.min(100, Math.max(0, (n.bar - 1) / D.bars * 100)) + '%';
    $('play').textContent = playing ? 'Pause' : 'Play';
    document.querySelectorAll('[data-which]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.which === which); });
  }

  // ---------------------------------------------------------------- the strip, the marks, the chips, the findings
  function button(parent, text, label, act) {
    var b = document.createElement('button'); b.type = 'button'; b.textContent = text;
    if (label) b.setAttribute('aria-label', label);
    b.onclick = act; parent.appendChild(b); return b;
  }
  function hear(bar) { seek((bar - 2) * D.bar_s); play(); }                   // from one bar before
  D.sections.forEach(function (s) {
    var d = document.createElement('div'); d.className = 's ' + s.kind; d.style.flex = (s.to - s.from) + ' 1 0'; d.dataset.name = s.label;
    $('strip').appendChild(d);
    button($('chips'), s.label, s.label + ', remix bars ' + s.from + ' to ' + (s.to - 1), function () { seek((s.from - 1) * D.bar_s); }).className = 'chip';
  });
  $('strip').addEventListener('click', function (e) {
    var box = this.getBoundingClientRect(); seek((e.clientX - box.left) / box.width * D.bars * D.bar_s);
  });
  function marks() {                           // a name only where it fits, one mark for findings that would lie on each other
    var wide = $('marks').clientWidth, groups = [];
    $('strip').querySelectorAll('.s').forEach(function (d) { d.textContent = d.dataset.name; if (d.scrollWidth > d.clientWidth) d.textContent = ''; });
    D.findings.filter(function (f) { return f.bar !== null; }).forEach(function (f) {
      var x = Math.min(wide - 28, Math.max(0, (f.bar - 1) / D.bars * wide - 14)), last = groups[groups.length - 1];
      if (last && x - last.x < 30) last.list.push(f); else groups.push({ x: x, list: [f] });
    });
    $('marks').textContent = '';
    groups.forEach(function (g) {
      var bad = g.list.some(function (f) { return f.state === 'fault'; });
      var label = g.list.slice().sort(function (a, b) { return (a.state !== 'fault') - (b.state !== 'fault'); })
        .map(function (f) { return WORD[f.state] + ' at bar ' + f.bar + ': ' + f.title; }).join('; ');
      var b = button($('marks'), g.list.length > 1 ? String(g.list.length) : bad ? '!' : '?', label, function () { hear(g.list[0].bar); });
      b.className = bad ? 'fault' : 'unsure'; b.style.left = g.x + 'px';
    });
  }
  D.findings.forEach(function (f) {
    var li = document.createElement('li'), where = f.bar === null ? 'Whole remix' : 'Bar ' + f.bar + ', ' + clock((f.bar - 1) * D.bar_s);
    var holder = f.bar === null ? li : button(li, '', '', function () { hear(f.bar); });
    var badge = document.createElement('span'); badge.className = 'badge ' + f.state; badge.textContent = WORD[f.state];
    var line = document.createElement('b'); line.textContent = where + ': ' + f.title;
    var text = document.createElement('div'); text.className = 'mut'; text.textContent = f.text + ' (' + f.who + ')';
    holder.appendChild(badge); holder.appendChild(line); holder.appendChild(text); $('found').appendChild(li);
  });
  $('count').textContent = D.findings.length + ' to look at; ' + D.passed + (D.passed === 1 ? ' check passed' : ' checks passed') + (D.unmeasured ? ', ' + D.unmeasured + ' could not be measured' : '') +
    '. None of this is a verdict: your ear is.';
  $('sub').textContent = [D.style, D.bpm + ' BPM', clock(D.bars * D.bar_s)].filter(Boolean).join(' \\u00b7 ');
  $('foot').textContent = 'Both at the same loudness (the louder one turned down). The original is the recording as the studio holds it, at one steady tempo. ' +
    'Audio inside this file: ' + D.sizes + '. Nothing is sent anywhere. Keys: space play, S switch, arrows one bar, F fault.';

  // ---------------------------------------------------------------- pieces before and after: one thing sounds at a time
  var piece = null;
  function label(b, doing) { b.setAttribute('aria-label', b.getAttribute('aria-label').replace(/^(Play|Stop)/, doing));
    b.textContent = (doing === 'Play' ? '\\u25b6 ' : '\\u25a0 ') + (b.dataset.clip.indexOf('before') > 0 ? 'Before' : 'After'); }
  function hush() { if (!piece) return; var was = piece; piece = null; if (was.src.buffer) was.src.stop(); label(was.button, 'Play'); }
  document.querySelectorAll('[data-clip]').forEach(function (b) {
    b.onclick = function () {
      var again = piece && piece.button === b;
      hush(); if (again) return;
      pause(); ctx.resume(); label(b, 'Stop');
      var mine = piece = { button: b, src: ctx.createBufferSource() };
      new Promise(function (ok, no) { ctx.decodeAudioData(bytes(b.dataset.clip), ok, no); }).then(function (buffer) {
        if (piece !== mine) return;
        mine.src.buffer = buffer; mine.src.connect(ctx.destination); mine.src.onended = function () { if (piece === mine) { piece = null; label(b, 'Play'); } };
        mine.src.start();
      }, function () { label(b, 'Play'); piece = null; $('status').textContent = 'This browser could not read that piece.'; });
    };
  });

  // ---------------------------------------------------------------- notes: kept in this browser, sent nowhere
  var KEY = 'djai-listen:' + D.song + ':' + D.id;
  try { $('notes').value = localStorage.getItem(KEY) || ''; } catch (_) { /* private window: they stay in the page */ }
  function keep() { try { localStorage.setItem(KEY, $('notes').value); } catch (_) { /* as above */ } }
  $('notes').addEventListener('input', keep);
  function fault() {
    var n = now(), line = (D.song ? 'Song ' + D.song + ' | ' : '') + 'remix ' + barName(n.bar) + ' (' + clock(n.r) + ') | ' + sectionAt(n.bar) +
      ' | heard a fault while playing the ' + which + (which === 'original' ? ' (original ' + barName((n.at - D.beat0_s) / D.song_bar_s + 1) + ')' : '');
    $('notes').value += ($('notes').value ? '\\n' : '') + line;
    keep(); $('status').textContent = 'Noted: ' + barName(n.bar) + '.';
  }
  $('fault').onclick = fault;
  $('copy').onclick = function () {
    var box = $('notes');
    function byHand() { box.focus(); box.select(); var ok = false; try { ok = document.execCommand('copy'); } catch (_) { ok = false; }
      $('status').textContent = ok ? 'Copied.' : 'Select the text above and copy it.'; }
    if (navigator.clipboard) navigator.clipboard.writeText(box.value).then(function () { $('status').textContent = 'Copied.'; }, byHand); else byHand();
  };
  $('clear').onclick = function () {
    if ($('notes').value && !confirm('Delete all your notes?')) return;
    $('notes').value = ''; keep(); $('status').textContent = 'Notes cleared.';
  };
  $('play').onclick = function () { if (playing) pause(); else play(); };
  $('back').onclick = function () { seek(remixPlace() - D.bar_s); };
  $('forward').onclick = function () { seek(remixPlace() + D.bar_s); };
  document.querySelectorAll('[data-which]').forEach(function (b) { b.onclick = function () { choose(b.dataset.which); }; });
  document.addEventListener('keydown', function (e) {
    if (e.target.tagName === 'TEXTAREA' || e.ctrlKey || e.metaKey || e.altKey || $('play').disabled) return;
    if (e.code === 'Space') { if (e.target.tagName !== 'BUTTON') { e.preventDefault(); $('play').onclick(); } }
    else if (e.key === 's' || e.key === 'S') choose(which === 'remix' ? 'original' : 'remix');
    else if (e.key === 'f' || e.key === 'F') fault();
    else if (e.key === 'ArrowLeft') { e.preventDefault(); $('back').onclick(); }
    else if (e.key === 'ArrowRight') { e.preventDefault(); $('forward').onclick(); }
  });

  // ---------------------------------------------------------------- the audio
  function bytes(id) {
    var text = atob($(id).textContent.trim()), data = new Uint8Array(text.length);
    for (var i = 0; i < text.length; i++) data[i] = text.charCodeAt(i);
    return data.buffer;
  }
  function decode(w) {
    return new Promise(function (ok, no) { ctx.decodeAudioData(bytes(w), ok, no); }).then(function (b) {
      buffers[w] = b; out[w] = ctx.createGain(); out[w].gain.value = D.gain[w]; out[w].connect(ctx.destination);
    });
  }
  marks(); window.addEventListener('resize', marks); draw();
  Promise.all([decode('remix'), decode('original')]).then(function () {
    document.querySelectorAll('button:disabled').forEach(function (b) { b.disabled = false; });
    say(true); draw();
    (function loop() { if (playing) { draw(); say(false); } requestAnimationFrame(loop); })();
  }, function () { $('status').textContent = 'This browser could not read the audio.'; });
})();
</script></body></html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer.listen_page")
    ap.add_argument("run", help="a finished run of the producer")
    ap.add_argument("song", help="the song's booth folder")
    ap.add_argument("--out", help="the page to write (default: RUN/listen.html); never inside a Git work tree")
    ap.add_argument("--kbps", type=int, default=192, help="MP3 rate of both recordings (default %(default)s)")
    args = ap.parse_args(argv)
    made = make(args.run, args.song, args.out, args.kbps)
    print(f"{made['page']}: {made['bytes'] / 1e6:.1f} MB (remix {made['remix_bytes'] / 1e6:.1f} MB and original {made['original_bytes'] / 1e6:.1f} MB of MP3 inside)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
