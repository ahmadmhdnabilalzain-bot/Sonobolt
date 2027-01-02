"""The one page the owner opens (DJAI-700): the whole remix first, the singer over the new beat, the melody seen as notes and
heard (the original above the remix, each with its play button and its MIDI), key and tempo of both. The instrumental is a
second small page of its own, sent with the first. Every sound is inside its page, so nothing is fetched or downloaded one by
one, and each is an ordinary player a phone has.

Each page stays under ``LIMIT``: the remix is written at the highest rate that fits, ``256`` kbps for a song of up to about five
and a half minutes. What he reads is plain words: no file name and no word of ours. The first lines claim only what this run
read, and say what it did not.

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
RATES = (256, 224, 192, 160, 128, 96)                 # of a whole-length sound, the highest that fits
SHORT_KBPS = 160                                      # the few seconds of the short pieces
NOT_JUDGED = "Not judged by us: whether it sounds good. That is for your ears."
SECOND_FILE = "The instrumental comes as a second file with this one."
NO_INSTRUMENTAL = "There is no instrumental: the singer is not in this remix."
# The extended mix follows the page. A page that is a file in his hand never changes, so it says one thing that stays true and
# names that file; only a page the app serves, and can rewrite, has a button and says how the mix stands.
LONG_COMES = "The long version for DJs comes as its own file a few minutes after this one."
EXTENDED = {                                          # a served page: ``{name}`` is the long version's page
    "being made": '<button type="button" disabled>Extended mix: being made</button><p class="mut">It follows by itself.</p>',
    "ready": '<p><a class="button" href="{name}">Extended mix</a></p><p class="mut">It is ready.</p>',
    "failed": "<p>The extended mix could not be made. The remix above is complete.</p>"}
NOTES_SAID = "Each block is a note: higher is higher in pitch, and time runs to the right. A thin upright line starts a bar."
BLACK_KEYS = (1, 3, 6, 8, 10)
ROW = 7                                               # of the drawing's 360 across, for one semitone

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark light"><title>@@TITLE@@</title>
<style>""" + STYLE + """
main{max-width:760px}body{overflow-wrap:anywhere}h2{font-size:16px;margin:0 0 8px}audio{display:block;width:100%;min-height:44px}
figure{margin:0 0 12px}figcaption{font-weight:700;margin-bottom:4px}svg{display:block;width:100%;height:auto;margin:6px 0}
a.small{display:inline-block;padding:12px 0;min-height:44px;font-size:13px}
a.button{display:inline-block;background:var(--line);color:var(--fg);border-radius:6px;padding:10px 14px;min-height:44px;text-decoration:none}
button:disabled{opacity:.6;cursor:default}
.places{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
button{background:var(--line);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:8px 12px;font:inherit;cursor:pointer;min-height:44px}
button:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
table{border-collapse:collapse;width:100%;overflow-wrap:normal}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}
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


def _card(title: str, inner: str, name: str = "") -> str:
    named = f' id="{name}"' if name else ""
    return f'<section class="card"{named}><h2>{html.escape(title)}</h2>{inner}</section>'


def roll(notes: list, bars: int, low: int, high: int, label: str) -> str:
    """The notes ``(bar from the start, bars long, MIDI pitch)`` as a piano roll of ``bars`` bars between the pitches ``low``
    and ``high``."""
    if not notes:
        return '<p class="mut">No notes were read here.</p>'
    width, height = 360, (high - low + 1) * ROW
    rows = "".join(f'<rect x="0" y="{(high - p) * ROW}" width="{width}" height="{ROW}" fill="var(--line)" opacity="0.45"/>'
                   for p in range(low, high + 1) if p % 12 in BLACK_KEYS)
    grid = "".join(f'<line x1="{k * width / bars:.1f}" y1="0" x2="{k * width / bars:.1f}" y2="{height}" stroke="var(--line)"/>' for k in range(bars + 1))
    blocks = "".join(f'<rect class="note" x="{x * width / bars:.1f}" y="{(high - p) * ROW + 0.5:.1f}" width="{max(long * width / bars - 1, 2):.1f}" '
                     f'height="{ROW - 1}" rx="1.5" fill="var(--acc)"/>' for x, long, p in notes)
    return f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(label, quote=True)}">{rows}{grid}{blocks}</svg>'


def _link(data: bytes, name: str, said: str) -> str:
    return f'<a class="small" download="{name}.mid" href="data:audio/midi;base64,{base64.b64encode(data).decode()}">{html.escape(said)}</a>'


def _one_sound(out: str | Path, number: int | None, sound: np.ndarray, rate: int, ends: str, heading: str, label: str) -> dict:
    """A page of one whole-length sound. ``{"bytes", "kbps"}``."""
    out = Path(out)
    title = (f"Song {number}" if number is not None else "Your remix") + ends
    seconds = len(sound) / rate
    kbps = next((k for k in RATES if 4 / 3 * seconds * k * 125 + len(PAGE.encode()) + 8000 < LIMIT), None)
    if kbps is None:
        raise ValueError(f"{seconds:.0f} s of sound does not fit on one page under {LIMIT} bytes")
    with tempfile.TemporaryDirectory() as tmp:
        data = _mp3(sound, rate, kbps, Path(tmp))
    page = (PAGE.replace("@@TITLE@@", html.escape(title)).replace("<p>@@MEASURED@@</p>\n", "")
            .replace('<p class="mut">@@NOT_JUDGED@@</p>\n', "")
            .replace("@@BODY@@", _card(heading, _player(data, label))))
    out.write_text(page, encoding="utf-8")
    return {"bytes": out.stat().st_size, "kbps": kbps}


def make_instrumental(out: str | Path, *, number: int | None, sound: np.ndarray, rate: int) -> dict:
    """The second page: the remix without the singer."""
    ends = ": your remix without the singer" if number is not None else " without the singer"
    return _one_sound(out, number, sound, rate, ends, "Instrumental (the remix without the singer)", "Instrumental")


def make_extended(out: str | Path, *, number: int | None, sound: np.ndarray, rate: int) -> dict:
    """The page the extended mix comes on, after the others."""
    ends = ": the extended mix" if number is not None else ", the extended mix"
    return _one_sound(out, number, sound, rate, ends, "Extended mix (longer, for a DJ)", "Extended mix")


def long_name(number: int | None) -> str:
    """The file of the long version's page, named so that he knows it."""
    return f"song{number}-long-version.html" if number is not None else "long-version.html"


def _extended_block(state: str, number: int | None) -> str:
    return f"<!--extended-->{EXTENDED[state].format(name=long_name(number))}<!--/extended-->"


def set_extended(page: str | Path, state: str, number: int | None = None) -> None:
    """Rewrites the extended mix's card of a served page at ``page``: ``state`` is "being made", "ready" or "failed". The page
    is replaced whole, never half written."""
    page = Path(page)
    before, rest = page.read_text(encoding="utf-8").split("<!--extended-->", 1)
    new = page.with_suffix(".new")
    new.write_text(before + _extended_block(state, number) + rest.split("<!--/extended-->", 1)[1], encoding="utf-8")
    new.replace(page)


def make(out: str | Path, *, number: int | None, sounds: dict, rate: int, midis: dict[str, bytes], keys: dict, melody: str,
         rolls: dict[str, list], bars: int | dict, places: list[tuple[str, float]] = (), singer_words: str = "",
         sides: tuple[str, str] = ("", ""), words_kept: int | None = None, measured: set = frozenset(), served: bool = False,
         key_doubt: str = "") -> dict:
    """Writes the page to ``out``; ``{"bytes", "remix_kbps"}``. ``sounds``: ``remix``, ``singer``, ``before``, ``after``,
    ``instrumental`` (audio at ``rate``; singer and instrumental may be None; the instrumental is not put on this page, see
    ``make_instrumental``). ``rolls``: ``before``/``after`` -> the melody's notes over ``bars`` bars (``roll``; or a number for each side). ``midis``:
    ``before``, ``after`` and, where there is one, ``singer``. ``keys``: ``original``/``remix`` -> ``(key, bpm, unsure)``.
    ``melody``: one plain line. ``places``: ``(label, seconds)`` in the remix to tap. ``singer_words``: what the singer's piece
    holds. ``sides``: what plays in the melody before and after. ``words_kept``: per cent of the singer's words the remix
    keeps. ``measured``: see ``_first_lines``. ``served``: the app serves this page and rewrites it (``set_extended``). ``key_doubt``: said under the keys."""
    out = Path(out)
    title = f"Song {number}: your remix" if number is not None else "Your remix"
    named = f"song{number if number is not None else ''}"
    pitches = [round(p) for side in rolls.values() for _, _, p in side] or [60]
    low, high = min(pitches) - 1, max(pitches) + 1
    low = min(low, high - 11)                                                       # at least an octave of rows
    wide = bars if isinstance(bars, dict) else {"before": bars, "after": bars}
    drawn = {k: roll([(x, long, round(p)) for x, long, p in rolls[k]], wide[k], low, high, f"{said}: the notes of the melody")
             for k, said in (("before", "Original"), ("after", "Remix"))}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        short = {k: _mp3(sounds[k], rate, SHORT_KBPS, work) for k in ("singer", "before", "after") if sounds.get(k) is not None}
        links = {k: _link(midis[k], f"{named}-{file}", "MIDI notes") for k, file in (("before", "melody"), ("after", "remix-melody"))}
        singer_link = _link(midis["singer"], f"{named}-singer", "The singer's melody notes (MIDI)") if midis.get("singer") else ""
        taken = (sum(map(_inside, short.values())) + sum(len(x.encode()) for x in (*links.values(), *drawn.values(), singer_link))
                 + len(PAGE.encode()) + 4000)
        seconds = len(sounds["remix"]) / rate
        kbps = next((k for k in RATES if taken + 4 / 3 * seconds * k * 125 + 4096 < LIMIT), None)
        if kbps is None:
            raise ValueError(f"{seconds:.0f} s of remix does not fit on one page under {LIMIT} bytes")
        whole = _mp3(sounds["remix"], rate, kbps, work)
    said = lambda k: html.escape(f"{keys[k][0]}{' (not certain)' if keys[k][2] else ''}")               # noqa: E731
    table = (f'<table><tr><th></th><th>Before</th><th>After</th></tr><tr><th>Key</th><td>{said("original")}</td><td>{said("remix")}</td></tr>'
             f'<tr><th>Tempo</th><td>{keys["original"][1]:g} BPM</td><td>{keys["remix"][1]:g} BPM</td></tr>'
             f'<tr><th>Singer\'s words kept</th><td colspan="2">{"not measured" if words_kept is None else f"{words_kept} %"}</td></tr></table>')
    heard = "".join(f'<figure><figcaption>{name}</figcaption><p class="mut">{html.escape(says)}</p>{drawn[k]}'
                    f'{_player(short[k], name + ": the melody")}{links[k]}</figure>'
                    for k, name, says in (("before", "Original", sides[0]), ("after", "Remix", sides[1])))
    jumps = "".join(f'<button type="button" data-t="{at:.1f}">{html.escape(label)} {int(at) // 60}:{int(at) % 60:02d}</button>' for label, at in places)
    body = [_card("The whole remix", _player(whole, "The whole remix", "remix") + (f'<div class="places">{jumps}</div>' if jumps else ""))]
    if "singer" in short:
        said_of = f'<p class="mut">{html.escape(singer_words)}</p>' if singer_words else ""
        body.append(_card("The singer over the new beat", said_of + _player(short["singer"], "The singer over the new beat")))
    body.append(_card("The melody", f'<p>{html.escape(melody)}</p>{heard}<p class="mut">{html.escape(NOTES_SAID)}</p>{singer_link}'))
    body.append(_card("Key and tempo", table + (f"<p>{html.escape(key_doubt)}</p>" if key_doubt else "")))
    body.append(_card("Instrumental (the remix without the singer)",
                      f"<p>{html.escape(SECOND_FILE if sounds.get('instrumental') is not None else NO_INSTRUMENTAL)}</p>"))
    long_said = _extended_block("being made", number) if served else f"<p>{LONG_COMES}</p><p class=\"mut\">It is called {long_name(number)}</p>"
    body.append(_card("Extended mix (longer, for a DJ)", long_said, "long"))
    page = (PAGE.replace("@@TITLE@@", html.escape(title)).replace("@@MEASURED@@", html.escape(_first_lines(measured)))
            .replace("@@NOT_JUDGED@@", NOT_JUDGED).replace("@@BODY@@", "\n".join(body)))
    out.write_text(page, encoding="utf-8")
    return {"bytes": out.stat().st_size, "remix_kbps": kbps}
