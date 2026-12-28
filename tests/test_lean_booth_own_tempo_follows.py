"""A deck at its own tempo ("bpm" on a play, sync off): the censor marks, the screen's play position, its beat lines and
bar numbers follow it, slower, faster, stepping up and stepping down."""
from __future__ import annotations

import json
import shutil
import subprocess

import numpy as np
import pytest

from djai.lean.booth import censor, engine, notes, score as sc
from djai.lean.booth.song import DeckSong, load
from djai.lean.booth_screen import export
from test_lean_booth_censor import _folder
from test_lean_booth_screen import FILE_NAMES, RATE, STATE_JS, _states

node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
BAR_S = 2.0                         # a bar at the mix's 120 BPM
SPEEDS = {"slower": [108], "faster": [132], "rising": [108, 120, 132], "falling": [132, 120, 108]}


def _score(speeds, song="01"):
    """One play after another on the mix at 120, each four mix bars at its own tempo, each from song bar 3."""
    return {"bars": 4 * len(speeds), "tempo": [[1, 120]], "plays": [
        {"id": f"p{k}", "song": song, "from": 3, "at": 1 + 4 * k, "bars": 4, "bpm": bpm} for k, bpm in enumerate(speeds)]}


def _mix_bar(k, bpm, song_bar):
    """Where a song bar sounds in play ``k``."""
    return 1 + 4 * k + (song_bar - 3) * 120 / bpm


def _voice(audio, bar, beats=0.5):
    x = audio[int((bar - 1) * BAR_S * RATE):int((bar - 1 + beats / 4) * BAR_S * RATE)].mean(1)
    t = np.arange(len(x)) / RATE
    return 2 * abs(np.mean(x * np.exp(-2j * np.pi * 1000 * t)))


@pytest.mark.parametrize("name", SPEEDS)
def test_a_marked_word_is_muted_where_the_deck_has_it(tmp_path, name):
    _folder(tmp_path)
    notes.add_censor(tmp_path / "01", 4.0, 2, "word")                # bar 4, its first two beats
    songs = {"01": load(tmp_path / "01")}
    audio = engine.render(_score(SPEEDS[name]), songs, limit=False).audio
    for k, bpm in enumerate(SPEEDS[name]):
        start, end = _mix_bar(k, bpm, 4.0), _mix_bar(k, bpm, 4.5)
        assert _voice(audio, start + 0.02) < 0.004 and _voice(audio, end - 0.15) < 0.004, (k, bpm)
        assert _voice(audio, start - 0.2) > 0.1 and _voice(audio, end + 0.08) > 0.1, (k, bpm)
    said = censor.said(sc.own_tempo(_score(SPEEDS[name])), songs)
    assert len(said) == len(SPEEDS[name])


def _ramp_song():
    """Its samples say where they are in it."""
    n = 32 * 2 * RATE
    ramp = np.repeat((np.arange(n, dtype=np.float32) / n * 0.5)[:, None], 2, axis=1)
    return DeckSong("r", 120.0, 0, 32, {k: ramp for k in FILE_NAMES}), n


@node
@pytest.mark.parametrize("name", SPEEDS)
def test_the_screens_play_position_is_the_engines(tmp_path, name):
    song, n = _ramp_song()
    score = _score(SPEEDS[name], "r")
    audio = engine.render(score, {"r": song}, limit=False).audio[:, 0]
    data = tmp_path / "data.json"
    for receipt in ({"version": "v"}, {"version": "v", "did": sc.own_tempo(score)}):       # as written, and as run
        data.write_text(json.dumps(export.data(score, receipt, {"r": song})))
        bars = [1 + 4 * k + x for k in range(len(SPEEDS[name])) for x in (0.6, 2.3, 3.7)]
        times = [(b - 1) * BAR_S for b in bars]
        for bar, t, state in zip(bars, times, _states(data, times)):
            heard = audio[int(round(t * RATE))] / 10 ** (song.trim_db / 20) * n / 0.5 / RATE
            k = int((bar - 1) // 4)
            deck = next(d for d in state["decks"] if d)
            assert deck["time"] == pytest.approx(heard, abs=0.02), (name, bar)
            assert deck["time"] == pytest.approx((3 - 1 + (bar - 1 - 4 * k) * SPEEDS[name][k] / 120) * BAR_S, abs=0.002)
            assert deck["tempo"] == pytest.approx((SPEEDS[name][k] / 120 - 1) * 100, abs=0.01)
            assert (deck["phase"] is None) == (SPEEDS[name][k] != 120)          # no phase to say against another tempo


def _drawn(data, t, width=1400):
    """What the lanes draw at time ``t``: every text, and every thin upright line, with where."""
    waves = (export.WEB / "waves.js").as_uri()
    script = (f"import {{lanes, WINDOW_S, scratchWords}} from {json.dumps(waves)};"
              f"import {{stateAt}} from {json.dumps(STATE_JS.as_uri())};"
              "import {readFileSync} from 'node:fs';"
              f"const d = JSON.parse(readFileSync({json.dumps(str(data))}));"
              "globalThis.window = { devicePixelRatio: 1 };"
              "const texts = [], rects = [];"
              "const g = new Proxy({ font: '', measureText(s) { return { width: s.length * 6.5 }; },"
              "  fillText(s, x, y) { texts.push([s, x, y]); }, fillRect(x, y, w, h) { rects.push([x, y, w, h]); } },"
              "  { get: (o, k) => (k in o ? o[k] : () => {}), set: (o, k, v) => { o[k] = v; return true; } });"
              f"const canvas = {{ clientWidth: {width}, clientHeight: 200, width: 0, height: 0, getContext: () => g }};"
              f"lanes(canvas, d, stateAt(d, {t}), {t});"
              "console.log(JSON.stringify({ texts, rects, window: WINDOW_S }));")
    return json.loads(subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, check=True,
                                     text=True).stdout)


@node
@pytest.mark.parametrize("name", SPEEDS)
def test_beat_lines_and_bar_numbers_stand_where_the_deck_plays_them(tmp_path, name):
    song, _ = _ramp_song()
    score = _score(SPEEDS[name], "r")
    data = tmp_path / "data.json"
    data.write_text(json.dumps(export.data(score, {"version": "v"}, {"r": song})))
    for k, bpm in enumerate(SPEEDS[name]):
        t = (1 + 4 * k + 2 - 1) * BAR_S                             # two mix bars into the play
        got = _drawn(data, t)
        per_px = got["window"] / 1400
        left, right = ((b * BAR_S - t) / per_px + 700 for b in (4 * k, 4 * k + 4))         # this play's own stretch
        numbers = {int(s): x - 4 for s, x, _ in got["texts"] if s.isdigit() and left < x - 4 < right}
        for song_bar in (4, 5, 6):
            when = (_mix_bar(k, bpm, song_bar) - 1) * BAR_S
            assert numbers[song_bar] == pytest.approx((when - t) / per_px + 700, abs=2.5), (name, bpm, song_bar)
        beat_s = 60 / bpm                                           # one line a beat of the song, as long as it lasts
        lines = sorted({x for x, y, w, h in got["rects"] if w in (1, 2) and h == 6 and y < 10})
        inside = [x for x in lines if numbers[4] < x < numbers[5]]
        assert len(inside) == 3 and np.diff([numbers[4], *inside, numbers[5]]) == pytest.approx(beat_s / per_px, abs=2.5)


@node
def test_a_deck_with_sync_off_shows_its_own_tempo_and_no_sync_lamp():
    panels = (export.WEB / "panels.js").read_text(encoding="utf-8")
    assert "d.own ?? song.bpm" in panels and "'SYNC OFF'" in panels
    assert "lamp('sync', d && !d.effect && !d.bent && !d.own" in panels


def test_a_decks_tempo_cannot_move_while_it_lasts_and_the_mix_may_move_between():
    song, _ = _ramp_song()
    moving = {**_score([108], "r"), "tempo": [[1, 120], [3, 126]]}
    assert "at one tempo while it lasts" in "; ".join(sc.check(moving, {"r": song}, RATE)[0])


@node
@pytest.mark.parametrize("width", [1900, 370, 160])
def test_a_scratchs_words_fit_their_lane_and_nothing_is_drawn_under_them(tmp_path, width):
    from test_lean_booth_screen import RECEIPT, SCORE, SONGS
    data = tmp_path / "data.json"
    data.write_text(json.dumps(export.data(SCORE, RECEIPT, SONGS)))
    scratch = json.loads(data.read_text())["scratches"][0]
    got = _drawn(data, scratch["start"] + 0.1, width)
    (said, x, y), = [t for t in got["texts"] if "fader" in t[0] or t[0] in ("forward", "back", "held")]
    assert x + len(said) * 6.5 <= width                       # the fake face is 6.5 px a letter
    lane = next(r for r in got["rects"] if r[2] == width and r[3] > 16 and r[1] <= y <= r[1] + r[3])
    under = [r for r in got["rects"] if r is not lane and r[2] < 8 and lane[1] <= r[1] < y + 3 and r[3] <= lane[3] - 16]
    assert not under, under[:3]


GLIDES = {"rising": {"bpm": [[1, 108], [7, 132]]}, "falling": {"bpm": [[1, 132], [7, 108]]},
          "bend up": {"bend": [{"at": 3, "beats": 8, "percent": 6}]}, "bend down": {"bend": [{"at": 3, "beats": 8, "percent": -6}]}}


def _glide(extra, song="r"):
    return {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "g", "song": song, "from": 3, "at": 1, "bars": 8, **extra}]}


@node
@pytest.mark.parametrize("name", GLIDES)
def test_the_screen_follows_a_tempo_that_glides_and_a_bend(tmp_path, name):
    song, n = _ramp_song()
    score = _glide(GLIDES[name])
    audio = engine.render(score, {"r": song}, limit=False).audio[:, 0]
    data = tmp_path / "data.json"
    bars = [1.7, 2.9, 3.6, 4.4, 5.8, 7.3, 8.6]
    times = [(b - 1) * BAR_S for b in bars]
    for receipt in ({"version": "v"}, {"version": "v", "did": sc.own_tempo(score)}):
        data.write_text(json.dumps(export.data(score, receipt, {"r": song})))
        seen = []
        for bar, t, state in zip(bars, times, _states(data, times)):
            heard = audio[int(round(t * RATE))] / 10 ** (song.trim_db / 20) * n / 0.5 / RATE
            deck = next(d for d in state["decks"] if d)
            assert deck["time"] == pytest.approx(heard, abs=0.02), (name, bar)
            seen.append(deck)
        tempos = [d["tempo"] for d in seen]
        if "bpm" in GLIDES[name]:
            assert [d["own"] for d in seen] == pytest.approx(np.interp(bars, [1, 7], [p[1] for p in GLIDES[name]["bpm"]]), abs=0.3)
            assert np.all(np.diff(tempos[:-1]) * (1 if name == "rising" else -1) > 0)
        else:                                       # 6% only while the hand is on it: mix bars 3 to 5
            want = 6 if name == "bend up" else -6
            assert [round(t) for t in tempos] == [want if 3 <= b < 5 else 0 for b in bars] and seen[2]["bent"]


@node
@pytest.mark.parametrize("name", ["rising", "bend up"])
def test_beat_lines_and_bar_numbers_follow_a_glide_and_a_bend(tmp_path, name):
    song, _ = _ramp_song()
    score = _glide(GLIDES[name])
    data = tmp_path / "data.json"
    data.write_text(json.dumps(export.data(score, {"version": "v"}, {"r": song})))
    t = 3 * BAR_S                                                   # mix bar 4
    got = _drawn(data, t)
    per_px = got["window"] / 1400
    numbers = {int(s): x - 4 for s, x, _ in got["texts"] if s.isdigit() and x > 40}
    times = np.arange(0, 8 * BAR_S, 0.01)
    at = np.array([next(d for d in s["decks"] if d)["time"] for s in _states(data, times.tolist())])
    assert len(numbers) >= 4
    for bar, x in numbers.items():                                  # each number stands when the record passes that bar
        assert x == pytest.approx((np.interp((bar - 1) * BAR_S, at, times) - t) / per_px + 700, abs=2.5), (name, bar)


@pytest.mark.parametrize("name", GLIDES)
def test_a_marked_word_stays_muted_under_a_glide_and_a_bend(tmp_path, name):
    _folder(tmp_path)
    notes.add_censor(tmp_path / "01", 6.0, 2, "word")
    songs = {"01": load(tmp_path / "01")}
    plain = {"01": DeckSong(**{**{f: getattr(songs["01"], f) for f in ("no", "bpm", "beat0", "bars", "audio", "scale")},
                               "fixed_trim": 0.0})}
    score = _glide(GLIDES[name], "01")
    muted, loud = (engine.render(score, s, limit=False).audio.mean(1) for s in (songs, plain))

    def level(x):
        k = np.arange(len(x) // 441) * 441
        return np.array([np.abs(np.fft.rfft(x[a:a + 2205] * np.hanning(len(x[a:a + 2205])), 2205))[40:70].max() for a in k])

    there = level(loud)                                             # not where the mix itself fades at its ends
    gone = (level(muted) < 0.02 * there.max()) & (there > 0.2 * there.max())
    spans = np.flatnonzero(np.diff(np.concatenate(([0], gone[:-10].astype(int), [0]))))
    assert len(spans) == 2                                          # one silent stretch, and only one
    length = (spans[1] - spans[0]) * 0.01
    assert 0.6 < length < 1.2                                       # half a bar of the song at 108 to 132 BPM
