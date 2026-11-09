"""Owner rule (DJ Zaino, 9 Nov 2026): a song in a mix ends with its mix chorus -- "the verse after the second
chorus shouldn't be played". Established here: what the renderer writes of a deck, on synthetic songs whose source
carries a marker tone from the mix chorus's end onward (verse 2 and everything after). Software behaviour, not
musical quality.

Per deck the tests check, from the timeline data the renderer already records (``segment_*_frames``, ``bar_frames``,
``p['spans']``, ``deck_signals/*.npy``, ``bar_bounds_s``):

* the exit bar is the mix chorus's end in the song's own timeline (source frame, sample exact);
* the deck's own signals (track and vocal) are exactly zero from that output frame on;
* the marker tone is nowhere in the finished ``mix.wav`` after it (a control proves the source had it).

The echo-out is derived from the chorus's last bar only, so the marker never reaches it. A blend renders one extra
source bar for the outgoing release and gates it to zero (``overlap._last_fade``; ``report._handover_row`` raises if
the deck sounds past the handover); a tempo cut renders no extra bar. The last song's outro keeps
60 ms of the chorus's last sung word (``add_outro``): bounded, not silent. "Full songs" (``web/fullsongs.py``) play
whole songs and are exempt.
"""
import json

import numpy as np
import pytest

from djai.lean.djedit import build_edit_deck, plan_edit
from djai.lean.mix import plan, render
from djai.lean.mix.buffer import open_wav_frames
from djai.lean.mix.plan import chorus_end_native
from test_lean_djedit import _grid, _structure

RATE = 11025
MARK = 0.3                         # marker tone amplitude in the source
LEAK_MAX = MARK / 30               # -30 dB: nothing of it may be heard (the master has no make-up gain)
NB = 44                            # bars per song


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
    """A DJ-edit deck built from a synthetic song whose source carries ``hz`` from the mix chorus's end on."""

    def __init__(self, tmp, name, bpm, hz, structure=None, *, last=False, outro=True):
        self.hz, self.last = hz, last
        self.g = g = _grid(nb=NB, bpm=bpm)
        st = _structure(g, **(structure or {}))
        self.chorus_end = plan_edit(st, None, g).mix_chorus["end_bar"]
        mix, stems = _audio(g, st, float(g.bars[self.chorus_end]), hz)
        work = tmp / name
        work.mkdir()
        (work / "structure.json").write_text(json.dumps(st))
        rec = {"grid": {"bars": [float(b) for b in g.bars]}}
        self.deck, self.tl = build_edit_deck(name, rec, mix, stems, g, work, last=last, rate=RATE, outro=outro)


@pytest.fixture(scope="module")
def tmp(tmp_path_factory):
    return tmp_path_factory.mktemp("noverse")


def _check_timeline(s: Song):
    """The deck's exit bar sits at the mix chorus's end in the song's own timeline, sample exact."""
    ep = s.deck.info["djedit"]["plan"]
    body = ep["segments"][-1]
    assert ep["mix_chorus"]["end_bar"] == body["src_end_bar"] == s.chorus_end
    bf, out0, (src0, _) = s.tl["bar_frames"], s.tl["segment_out_frames"][-1], s.tl["segment_src_frames"][-1]
    exit_bar = s.deck.info["outro"]["cut_prepared_bar"] if s.last else s.deck.exit_bar
    assert exit_bar == body["out_end_bar"]
    assert bf[exit_bar] - out0 == _frame(s.g, s.chorus_end) - src0
    if not s.last:      # control: the deck as built does carry the marker after the exit
        assert _tone_amp(s.deck.mix[bf[exit_bar]:, 0], s.hz) > 0.5 * MARK


def _chorus_end_s(rep, p, i, d):
    """Output time of deck ``i``'s mix chorus end (its handover or cut), from the bar map."""
    ce, _ = chorus_end_native(d)
    return rep["bar_bounds_s"][p["starts"][i] + ce - p["spans"][i][0]]


def _assert_deck_signals_silent_from(out, span, frame):
    """The deck's own track and vocal, as the renderer saved them, are exactly zero from output ``frame`` on."""
    for kind in ("track", "vocal"):
        sig = np.load(out / span[kind])
        assert not np.any(sig[max(0, frame - span["offset_frames"] + 1):]), f"{kind} sounds after the chorus end"


def _assert_marker_gone(master, frame, hz):
    leak = _tone_amp(master[frame:], hz)
    assert leak < LEAK_MAX, f"verse-2 marker heard after the chorus end ({leak:.4f} of {MARK})"


def _render_and_check(tmp, songs, name, **plan_kw):
    """Render ``songs`` as one set and hold every deck to the rule; returns (report, plan)."""
    for s in songs:
        _check_timeline(s)
    decks = [s.deck for s in songs]
    p = plan(decks, overlap=8, ramp=8, rate=RATE, **plan_kw)
    out = tmp / name
    rep = render(decks, p, out, rate=RATE)
    master = np.asarray(open_wav_frames(out / "mix.wav"), np.float32).mean(axis=1)
    spans = json.loads((out / "deck_spans.json").read_text())["decks"]
    exits = {e["deck"]: e["output_s"] for e in rep["events"] if e["event"] == "exit_after_chorus2"}
    for i, s in enumerate(songs):
        t_end = _chorus_end_s(rep, p, i, decks[i])
        if s.last:       # its outro bed follows the chorus; 60 ms of the chorus's last sung word ring into it
            _assert_marker_gone(master, int((t_end + 0.2) * RATE), s.hz)
            continue
        assert t_end == pytest.approx(exits[s.deck.name], abs=2e-3)
        _assert_marker_gone(master, int(round(t_end * RATE)), s.hz)
        _assert_deck_signals_silent_from(out, spans[i], int(round(t_end * RATE)))
    return rep, p


def test_a_blended_set_never_writes_a_deck_past_its_mix_chorus(tmp):
    """Three songs, blend joins with the tempo hold, the last with its outro."""
    songs = [Song(tmp, "a", 120, 1234.0), Song(tmp, "b", 124, 1777.0), Song(tmp, "c", 126, 2345.0, last=True)]
    rep, p = _render_and_check(tmp, songs, "blend")
    assert not any(p["cuts"]) and all(s.deck.info["tempo_hold_bar"] for s in songs[:2])
    assert [h["rule"] for h in rep["handovers"]] == ["chorus_end", "chorus_end"]
    assert all(h["gone_minus_handover_ms"] <= 0.0 for h in rep["handovers"])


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
    rep, p = _render_and_check(tmp, songs, "cut", allow_cuts=True)
    assert all(p["cuts"]) and rep["handovers"][0]["rule"] == "tempo_cut"
    assert rep["handovers"][0]["gone_minus_cut_ms"] <= 0.0


def test_the_last_song_without_an_outro_plays_on(tmp):
    """Not a leak but a stated exemption: ``outro=False`` (and the 'no outro' fallback) keep the song to its end."""
    s = Song(tmp, "tail", 120, 1234.0, last=True, outro=False)
    assert s.deck.exit_bar is None and "outro" not in s.deck.info
    assert _tone_amp(s.deck.mix[_frame(s.g, s.chorus_end):, 0], s.hz) > 0.5 * MARK
