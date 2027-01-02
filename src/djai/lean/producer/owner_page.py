"""The one page the owner opens (DJAI-700): the whole remix first, the singer over the new beat, the melody's notes, the melody
before and after, key and tempo of both, the instrumental. Every sound is inside the page, so nothing is fetched or downloaded
one by one, and each is an ordinary player a phone has.

The page stays under ``LIMIT``: the remix and the instrumental are written at the best pair of rates that fits, the remix kept
high first; a song too long for both keeps the instrumental in the folder and the page says so. What he reads is plain words:
no file name and no word of ours. The first lines claim only what this run read, and say what it did not.

Limits: tried in a desktop browser set to a phone's size, not on a telephone. A file preview that does not run scripts plays
the sounds from the page itself, which some phones are slow with.
"""
from __future__ import annotations

import base64
import html
import math
import tempfile
from pathlib import Path

import numpy as np

from .. import audio_io
from ..intro_review_page import STYLE

LIMIT = 15_800_000                                    # bytes: under the owner's 16 MB with room to spare
PAIRS = ((256, 128), (224, 128), (192, 128), (224, 96), (192, 112), (192, 96))     # the remix never under 192 for the sake of the other
ALONE = (256, 224, 192, 160, 128, 96)                 # the remix by itself; under 192 only for a song too long for anything else
SHORT_KBPS = 160                                      # the few seconds of the short pieces
NOT_JUDGED = "Not judged by us: whether it sounds good. That is for your ears."
TOO_LONG = "The instrumental is too long to sit on this page. It is in the folder."
NO_INSTRUMENTAL = "There is no instrumental: the singer is not in this remix."

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark light"><title>@@TITLE@@</title>
<style>""" + STYLE + """
main{max-width:760px}body{overflow-wrap:anywhere}h2{font-size:16px;margin:0 0 8px}audio{display:block;width:100%;min-height:44px}
.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}figure{margin:0}figcaption{font-weight:700;margin-bottom:4px}
.notes a{display:inline-block;padding:10px 0;margin-right:16px;min-height:44px}svg{max-width:100%;height:auto}
.places{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
button{background:var(--line);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:8px 12px;font:inherit;cursor:pointer;min-height:44px}
button:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}
</style></head><body><main>
<h1>@@TITLE@@</h1>
<p>@@MEASURED@@</p>
<p class="mut">@@NOT_JUDGED@@</p>
@@BODY@@
</main>
<script>
// a phone plays a long sound better from memory than from the page's own text; where this cannot run, the text is played
for (const a of document.querySelectorAll('audio')) {
  fetch(a.src).then(r => r.blob()).then(b => { if (a.paused && !a.currentTime) a.src = URL.createObjectURL(b); }).catch(() => {});
}
for (const b of document.querySelectorAll('[data-t]')) {
  b.addEventListener('click', () => {
    const a = document.getElementById('remix');
    const go = () => { a.currentTime = Number(b.dataset.t); a.play(); };
    if (a.readyState >= 1) go(); else { a.addEventListener('loadedmetadata', go, { once: true }); a.load(); }
  });
}
</script>
</body></html>
"""


def _mp3(x: np.ndarray, rate: int, kbps: int, work: Path) -> bytes:
    x = np.asarray(x, np.float32)
    audio_io.save_wav(work / "a.wav", np.repeat(x[:, None], 2, axis=1) if x.ndim == 1 else x, rate)
    audio_io.encode_mp3(work / "a.wav", work / "a.mp3", f"{kbps}k")
    return (work / "a.mp3").read_bytes()


def _inside(data: bytes) -> int:
    """The characters ``data`` takes inside the page."""
    return 4 * math.ceil(len(data) / 3)


def _all(parts: list[str]) -> str:
    return " and ".join(parts) if len(parts) < 3 else ", ".join(parts[:-1]) + ", and " + parts[-1]


def _first_lines(measured: set) -> str:
    """What was measured on this remix, and what was not: ``measured`` holds of "singer", "key", "tempo", "clicks" those read."""
    said = ["the singer is in time with the new beat"] if "singer" in measured else []
    if shown := [w for w in ("key", "tempo") if w in measured]:
        said.append("the key and tempo are the ones shown below" if len(shown) == 2 else f"the {shown[0]} is the one shown below")
    said += ["no clicks were found in anything we made"] if "clicks" in measured else []
    unread = [words for name, words in (("singer", "whether the singer is in time with the new beat"), ("key", "the key"),
                                        ("tempo", "the tempo"), ("clicks", "whether anything clicks")) if name not in measured]
    return " ".join([*([f"Measured: {_all(said)}."] if said else []), *([f"Not measured: {_all(unread)}."] if unread else [])])


def _player(data: bytes, label: str, name: str = "") -> str:
    named = f'id="{name}" ' if name else ""
    return (f'<audio controls preload="metadata" {named}aria-label="{html.escape(label, quote=True)}" '
            f'src="data:audio/mpeg;base64,{base64.b64encode(data).decode()}"></audio>')


def _card(title: str, inner: str) -> str:
    return f'<section class="card"><h2>{html.escape(title)}</h2>{inner}</section>'


def make(out: str | Path, *, number: int | None, sounds: dict, rate: int, midis: dict[str, bytes], keys: dict, melody: str,
         picture: str = "", places: list[tuple[str, float]] = (), singer_words: str = "", sides: tuple[str, str] = ("", ""),
         words_kept: int | None = None, measured: set = frozenset()) -> dict:
    """Writes the page to ``out``; ``{"bytes", "remix_kbps", "instrumental_kbps"}``. ``sounds``: ``remix``, ``singer``,
    ``before``, ``after``, ``instrumental`` (audio at ``rate``; singer and instrumental may be None). ``midis``: what he reads
    on the link -> the file. ``keys``: ``original``/``remix`` -> ``(key, bpm, unsure)``. ``melody``: one plain line.
    ``places``: ``(label, seconds)`` in the remix to tap. ``singer_words``: what the singer's piece holds. ``sides``: what plays
    in the melody before and after. ``words_kept``: per cent of the singer's words the remix keeps. ``measured``: see
    ``_first_lines``."""
    out = Path(out)
    title = f"Song {number}: your remix" if number is not None else "Your remix"
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        short = {k: _mp3(sounds[k], rate, SHORT_KBPS, work) for k in ("singer", "before", "after") if sounds.get(k) is not None}
        links = " ".join(f'<a download="song{number if number is not None else ""}-{"melody" if i == 0 else "singer"}.mid" '
                         f'href="data:audio/midi;base64,{base64.b64encode(data).decode()}">{html.escape(label)} (MIDI)</a>'
                         for i, (label, data) in enumerate(midis.items()))
        taken = sum(map(_inside, short.values())) + len(links.encode()) + len(picture.encode()) + len(PAGE.encode()) + 4000
        seconds = {k: len(sounds[k]) / rate for k in ("remix", "instrumental") if sounds.get(k) is not None}

        def fits(*rates_of: tuple[str, int]) -> bool:
            return taken + sum(4 / 3 * seconds[k] * kbps * 125 + 4096 for k, kbps in rates_of) < LIMIT

        pair = next(((a, b) for a, b in PAIRS if "instrumental" in seconds and fits(("remix", a), ("instrumental", b))), None)
        remix_kbps = pair[0] if pair else next((a for a in ALONE if fits(("remix", a))), None)
        if remix_kbps is None:
            raise ValueError(f"{seconds['remix']:.0f} s of remix does not fit on one page under {LIMIT} bytes")
        long = {"remix": _mp3(sounds["remix"], rate, remix_kbps, work)}
        if pair:
            long["instrumental"] = _mp3(sounds["instrumental"], rate, pair[1], work)
    said = lambda k: html.escape(f"{keys[k][0]}{' (not certain)' if keys[k][2] else ''}")               # noqa: E731
    table = (f'<table><tr><th></th><th>Before</th><th>After</th></tr><tr><th>Key</th><td>{said("original")}</td><td>{said("remix")}</td></tr>'
             f'<tr><th>Tempo</th><td>{keys["original"][1]:g} BPM</td><td>{keys["remix"][1]:g} BPM</td></tr>'
             f'<tr><th>Singer\'s words kept</th><td colspan="2">{"not measured" if words_kept is None else f"{words_kept} %"}</td></tr></table>')
    heard = "".join(f'<figure><figcaption>{name}</figcaption><p class="mut">{html.escape(says)}</p>{_player(short[k], name + ": the melody")}</figure>'
                    for k, name, says in (("before", "Before", sides[0]), ("after", "After", sides[1])))
    jumps = "".join(f'<button type="button" data-t="{at:.1f}">{html.escape(label)} {int(at) // 60}:{int(at) % 60:02d}</button>' for label, at in places)
    body = [_card("The whole remix", _player(long["remix"], "The whole remix", "remix") + (f'<div class="places">{jumps}</div>' if jumps else ""))]
    if "singer" in short:
        said_of = f'<p class="mut">{html.escape(singer_words)}</p>' if singer_words else ""
        body.append(_card("The singer over the new beat", said_of + _player(short["singer"], "The singer over the new beat")))
    body.append(_card("The melody", f'<p>{html.escape(melody)}</p><p class="notes">{links}</p><div class="pair">{heard}</div>{picture}'))
    body.append(_card("Key and tempo", table))
    instrumental = (_player(long["instrumental"], "Instrumental") if "instrumental" in long else
                    f"<p>{html.escape(TOO_LONG if 'instrumental' in seconds else NO_INSTRUMENTAL)}</p>")
    body.append(_card("Instrumental (the remix without the singer)", instrumental))
    page = (PAGE.replace("@@TITLE@@", html.escape(title)).replace("@@MEASURED@@", html.escape(_first_lines(measured))).replace("@@NOT_JUDGED@@", NOT_JUDGED)
            .replace("@@BODY@@", "\n".join(body)))
    out.write_text(page, encoding="utf-8")
    return {"bytes": out.stat().st_size, "remix_kbps": remix_kbps, "instrumental_kbps": pair[1] if pair else None}
