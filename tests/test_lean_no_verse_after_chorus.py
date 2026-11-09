"""Owner rule (DJ Zaino, 9 Nov 2026): a song in a mix ends with its mix chorus -- "the verse after the second
chorus shouldn't be played". Established here: what the renderer writes of a deck, on synthetic songs whose source
carries a marker tone from the mix chorus's end onward (verse 2 and everything after). Software behaviour, not
musical quality.

Per deck the tests check, from the timeline data the renderer already records (``segment_*_frames``, ``bar_frames``,
``p['spans']``, ``deck_signals/*.npy``, ``bar_bounds_s``):

* the exit bar is the mix chorus's end in the song's own timeline (source frame, sample exact);
* the deck's own signals (track and vocal) are exactly zero from that output frame on;
* the marker tone is nowhere in the finished ``mix.wav`` after it.

Controls: the deck as built does carry the marker after its exit, and a render with the release gate removed
(``overlap._last_fade``) makes the checks above fail, so the renderer is what removes it.

The echo-out is derived from the chorus's last bar only, so the marker never reaches it. A blend renders one extra
source bar for the outgoing release and gates it to zero (``report._handover_row`` raises if the deck sounds past
the handover); a tempo cut renders no extra bar. The last song ends on its mix chorus too: with an 8-bar outro bed
(``add_outro``, which keeps 60 ms of the chorus's last sung word), or else a fade-out. "Full songs"
(``web/fullsongs.py``) play whole songs and are exempt.
"""
import json
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.djedit import END_FADE_BARS, _last_song_exit_bar, build_edit_deck, plan_edit
from djai.lean.mix import overlap, plan, render, report
from djai.lean.mix.buffer import open_wav_frames
from djai.lean.mix.plan import chorus_end_native
from test_lean_djedit import _grid, _structure

RATE = 11025
MARK = 0.3                         # marker tone amplitude in the source
LEAK_MAX = MARK / 30               # -30 dB: nothing of it may be heard (the master has no make-up gain)
NB = 44                            # bars per song
OUTRO_TAIL_S = 0.2                 # the outro bed starts clear of the chorus's last word after this long


def _tone_amp(x: np.ndarray, hz: float, win_s: float = 0.25) -> float:
    """Largest amplitude of ``hz`` in any ``win_s`` Hann window (hop = half a window) of mono ``x``."""
    n = int(win_s * RATE)
    w = np.hanning(n)
    k = int(round(hz * n / RATE))
    best = 0.0
    for a in range(0, len(x) - n + 1, n // 2):
        spec = np.abs(np.fft.rfft(x[a:a + n] * w))
        best = max(best, 2.0 * float(spec[k - 1:k + 2].max()) / w.sum())
    return best


def _audio(g, st, mark_from_s: float, mark_hz: float):
    """Tonal kicks, bass, chords, a 440 Hz vocal in every lyric section, and ``mark_hz`` in the vocal (hence the
    mix) from ``mark_from_s`` to the end of the song. No broadband noise to hide a leaked marker in."""
    n = int(g.duration * RATE)
    t = np.arange(n) / RATE
    drums = np.zeros(n)
    for b in g.beats:
        i = int(round(b * RATE))
        k = min(n - i, 1500)
        if k > 0:
            drums[i:i + k] += 0.5 * np.sin(2 * np.pi * 60 * np.arange(k) / RATE) * np.exp(-np.arange(k) / 400.0)
    bass = 0.2 * np.sin(2 * np.pi * 55 * t)
    other = 0.05 * (np.sin(2 * np.pi * 220 * t) + np.sin(2 * np.pi * 330 * t))
    voc = np.zeros(n)
    for s in st["sections"]:
        i, j = int(g.bars[s["start_bar"]] * RATE), int(g.bars[min(s["end_bar"], len(g.bars) - 1)] * RATE)
        voc[i:j] = 0.3 * np.sin(2 * np.pi * 440 * t[i:j])
    m0 = min(n, int(mark_from_s * RATE))
    voc[m0:] += MARK * np.sin(2 * np.pi * mark_hz * t[m0:])
    stems = {k: np.repeat(v[:, None], 2, axis=1).astype(np.float32)
             for k, v in (("drums", drums), ("bass", bass), ("other", other), ("vocals", voc))}
    return sum(stems.values()).astype(np.float32), stems


def _frame(g, bar):
    return int(round(float(g.bars[bar]) * RATE))


class Song:
    """A DJ-edit deck built from a synthetic song whose source carries ``hz`` from the mix chorus's end on.
    ``audio_past_s``: where the audio ends, in seconds past the mix chorus's end bar line (default: the grid's end)."""

    def __init__(self, tmp, name, bpm, hz, structure=None, *, nb=NB, audio_past_s=None, last=False, outro=True):
        self.hz, self.last, self.outro = hz, last, outro
        self.g = g = _grid(nb=nb, bpm=bpm)
        st = _structure(g, **(structure or {}))
        self.chorus_end = plan_edit(st, None, g).mix_chorus["end_bar"]
        mix, stems = _audio(g, st, float(g.bars[self.chorus_end]), hz)
        if audio_past_s is not None:
            n = int((float(g.bars[self.chorus_end]) + audio_past_s) * RATE)
            mix, stems = mix[:n], {k: v[:n] for k, v in stems.items()}
        work = tmp / name
        work.mkdir()
        (work / "structure.json").write_text(json.dumps(st))
        rec = {"grid": {"bars": [float(b) for b in g.bars]}}
        self.deck, self.tl = build_edit_deck(name, rec, mix, stems, g, work, last=last, rate=RATE, outro=outro)


@pytest.fixture(scope="module")
def tmp(tmp_path_factory):
    return tmp_path_factory.mktemp("noverse")


def _check_timeline(s: Song):
    """The deck's exit bar sits at the mix chorus's end in the song's own timeline, sample exact, and what the
    deck holds after it is free of the marker (the control: the prepared deck of a middle song still has it)."""
    ep = s.deck.info["djedit"]["plan"]
    body = ep["segments"][-1]
    assert ep["mix_chorus"]["end_bar"] == body["src_end_bar"] == s.chorus_end
    bf, out0, (src0, _) = s.tl["bar_frames"], s.tl["segment_out_frames"][-1], s.tl["segment_src_frames"][-1]
    exit_bar = s.deck.info["exit"]["prepared_bar"]
    assert exit_bar == body["out_end_bar"]
    assert bf[exit_bar] - out0 == _frame(s.g, s.chorus_end) - src0
    after = s.deck.mix[bf[exit_bar] + int(OUTRO_TAIL_S * RATE):, 0]
    if s.last:      # the outro bed (or nothing) follows the chorus: no verse in it
        assert _tone_amp(after, s.hz) < LEAK_MAX
    else:
        assert _tone_amp(after, s.hz) > 0.5 * MARK


@dataclass
class Rendered:
    """A rendered set and the data the checks read."""
    songs: list
    rep: dict
    p: dict
    out: object
    master: np.ndarray
    spans: list

    def chorus_end_s(self, i):
        """Output time of deck ``i``'s mix chorus end (its handover or cut), from the bar map."""
        ce, _ = chorus_end_native(self.songs[i].deck)
        return self.rep["bar_bounds_s"][self.p["starts"][i] + ce - self.p["spans"][i][0]]

    def end_frame(self, i):
        return int(round(self.chorus_end_s(i) * RATE))


def _render(tmp, songs, name, **plan_kw) -> Rendered:
    decks = [s.deck for s in songs]
    p = plan(decks, overlap=8, ramp=8, rate=RATE, **plan_kw)
    out = tmp / name
    rep = render(decks, p, out, rate=RATE)
    master = np.asarray(open_wav_frames(out / "mix.wav"), np.float32).mean(axis=1)
    spans = json.loads((out / "deck_spans.json").read_text())["decks"]
    return Rendered(songs, rep, p, out, master, spans)


def _assert_deck_signals_silent_from(out, span, frame):
    """The deck's own track and vocal, as the renderer saved them, are exactly zero from output ``frame`` on."""
    for kind in ("track", "vocal"):
        sig = np.load(out / span[kind])
        assert not np.any(sig[max(0, frame - span["offset_frames"] + 1):]), f"{kind} sounds after the chorus end"


def _assert_marker_gone(master, frame, hz):
    leak = _tone_amp(master[frame:], hz)
    assert leak < LEAK_MAX, f"verse-2 marker heard after the chorus end ({leak:.4f} of {MARK})"


def _render_and_check(tmp, songs, name, **plan_kw) -> Rendered:
    """Render ``songs`` as one set and hold every deck to the rule."""
    for s in songs:
        _check_timeline(s)
    r = _render(tmp, songs, name, **plan_kw)
    exits = {e["deck"]: e["output_s"] for e in r.rep["events"] if e["event"] == "exit_after_chorus2"}
    for i, s in enumerate(songs):
        if s.last:       # 60 ms of the chorus's last word may ring into the outro bed
            _assert_marker_gone(r.master, r.end_frame(i) + int(OUTRO_TAIL_S * RATE), s.hz)
            continue
        assert r.chorus_end_s(i) == pytest.approx(exits[s.deck.name], abs=2e-3)
        _assert_marker_gone(r.master, r.end_frame(i), s.hz)
        _assert_deck_signals_silent_from(r.out, r.spans[i], r.end_frame(i))
    return r


def test_a_blended_set_never_writes_a_deck_past_its_mix_chorus(tmp):
    """Three songs, blend joins with the tempo hold, the last with its outro."""
    songs = [Song(tmp, "a", 120, 1234.0), Song(tmp, "b", 124, 1777.0), Song(tmp, "c", 126, 2345.0, last=True)]
    r = _render_and_check(tmp, songs, "blend")
    assert not any(r.p["cuts"]) and all(s.deck.info["tempo_hold_bar"] for s in songs[:2])
    assert [h["rule"] for h in r.rep["handovers"]] == ["chorus_end", "chorus_end"]
    assert all(h["gone_minus_handover_ms"] <= 0.0 for h in r.rep["handovers"])


def test_the_checks_fail_when_the_release_bar_is_not_gated(tmp, monkeypatch):
    """Control: with the extra release bar left open the marker is rendered and the checks catch it."""
    gated = overlap._last_fade

    def ungated(dk, length, shape, e):
        fade = gated(dk, length, shape, e)
        fade[e:] = 1.0
        return fade
    monkeypatch.setattr(overlap, "_last_fade", ungated)
    monkeypatch.setattr(report, "HANDOVER_TOL_MS", 1e9)        # the renderer's own guard would stop the render first
    songs = [Song(tmp, "g_a", 120, 1234.0), Song(tmp, "g_b", 124, 2345.0, last=True)]
    r = _render(tmp, songs, "ungated")
    with pytest.raises(AssertionError, match="verse-2 marker"):
        _assert_marker_gone(r.master, r.end_frame(0), songs[0].hz)
    with pytest.raises(AssertionError, match="sounds after the chorus end"):
        _assert_deck_signals_silent_from(r.out, r.spans[0], r.end_frame(0))


def test_no_verse_1_still_ends_on_the_mix_chorus(tmp):
    """The song opens with its chorus: no verse 1, so ``pick_cues`` falls back to ``full[1]``."""
    s = Song(tmp, "nov", 120, 1234.0, dict(verse=None, choruses=((8, 16), (24, 32))))
    _render_and_check(tmp, [s, Song(tmp, "nov_c", 124, 2345.0, last=True)], "noverse1")


def test_a_mix_chorus_that_is_the_songs_last_chorus(tmp):
    s = Song(tmp, "lastc", 120, 1234.0, dict(verse=(8, 16), choruses=((16, 24),)))
    assert s.chorus_end == 24 < NB                       # only the verse-after-chorus follows it
    _render_and_check(tmp, [s, Song(tmp, "lastc_c", 124, 2345.0, last=True)], "lastchorus")


def test_a_tempo_cut_ends_on_the_mix_chorus_too(tmp):
    songs = [Song(tmp, "cut_a", 100, 1234.0), Song(tmp, "cut_b", 150, 2345.0, last=True)]
    r = _render_and_check(tmp, songs, "cut", allow_cuts=True)
    assert all(r.p["cuts"]) and r.rep["handovers"][0]["rule"] == "tempo_cut"
    assert r.rep["handovers"][0]["gone_minus_cut_ms"] <= 0.0


def test_the_last_song_without_an_outro_stops_on_the_chorus_end_with_a_fade(tmp):
    songs = [Song(tmp, "f_a", 120, 1234.0), Song(tmp, "f_b", 124, 2345.0, last=True, outro=False)]
    last = songs[1].deck
    r = _render_and_check(tmp, songs, "fade")
    assert len(last.mix) == last.bar_frames[-1] == last.bar_frames[last.exit_bar]          # nothing past the cut
    assert last.info["exit"]["fade_bars"] == END_FADE_BARS
    bar = last.bar_frames[last.exit_bar] - last.bar_frames[last.exit_bar - 1]
    level = lambda a, b: float(np.sqrt(np.mean(last.mix[a:b] ** 2)))
    before_fade = last.bar_frames[last.exit_bar - END_FADE_BARS - 1]
    assert level(len(last.mix) - bar, len(last.mix)) < 0.5 * level(before_fade, before_fade + bar)
    assert np.abs(last.mix[-1]).max() < 1e-3
    assert r.rep["duration_s"] < r.chorus_end_s(1) + 5.0                                   # the render stops there too


@pytest.mark.parametrize("outro", [True, False], ids=["outro", "fade"])
@pytest.mark.parametrize("audio_past_s", [0.0, -1.0], ids=["ends_on_the_last_bar_line", "ends_inside_the_last_bar"])
def test_the_last_song_whose_mix_chorus_ends_with_the_song(tmp, outro, audio_past_s):
    """The song is its chorus (no paste, no verse): the chorus end is the audio's end. The last song still builds,
    ends on a bar line that exists, and has nothing after it."""
    s = Song(tmp, f"end_{outro}_{audio_past_s}", 120, 1234.0, dict(verse=None, choruses=((8, 16),)), nb=16,
             audio_past_s=audio_past_s, last=True, outro=outro)
    d = s.deck
    exit_bar = d.info["exit"]["prepared_bar"]
    assert exit_bar < len(d.bar_frames)
    if outro:
        assert d.info["outro"]["cut_prepared_bar"] == exit_bar and d.exit_bar == exit_bar + 8
    else:
        assert d.exit_bar == exit_bar and len(d.mix) == d.bar_frames[exit_bar]
    assert _tone_amp(d.mix[d.bar_frames[exit_bar] + int(OUTRO_TAIL_S * RATE):, 0], s.hz) < LEAK_MAX


def test_a_chorus_end_past_the_last_bar_line_ends_with_the_song_not_on_an_earlier_bar():
    deck = SimpleNamespace(bar_frames=[0, 10, 20, 25], info={"djedit": {"warnings": []}})
    assert _last_song_exit_bar(deck, 3) == 3 and not deck.info["djedit"]["warnings"]
    assert _last_song_exit_bar(deck, 5) == 3
    assert "ends with the song" in deck.info["djedit"]["warnings"][0]
