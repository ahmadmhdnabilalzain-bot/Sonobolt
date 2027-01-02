"""Which instruments are offered for a song's instrumental tune: facts in, at most three out, or none. Made songs only."""
import dataclasses
import types

import numpy as np
import pytest

from djai.lean.booth.song import DeckSong
from djai.lean.producer import instrument_fit as fit
from djai.lean.producer import score as sc
from djai.lean.producer import sound_registry
from djai.lean.producer.render import render


@pytest.fixture(autouse=True)
def all_here(monkeypatch):
    every = {name: dataclasses.replace(s, ready=lambda: True) for name, s in sound_registry.sounds().items()}
    monkeypatch.setattr(sound_registry, "sounds", lambda: every)
    return every


def song(pitches, steps=(1, 3, 5, 7, 9, 11, 13, 15), bpm=120.0, maqam=None, part="melody", state="sure"):
    raw = [[1, s, 2, p, 0.8] for s, p in zip(steps, pitches)]
    return types.SimpleNamespace(bpm=bpm, maqam=maqam, figure={"part": part, "bars": 1, "raw": raw, "take": [9, 10], "state": state})


MAQAM = ["G4", "A4", "B4-50", "C5", "B4-50", "A4", "G4", "F4"]
PLAIN = ["C4", "E4", "G4", "C5", "G4", "E4", "D4", "C4"]


def test_a_tune_with_quarter_tones_goes_to_instruments_that_can_give_them(all_here):
    found = fit.best(song(MAQAM))
    assert found and len(found) <= 3 and found[0]["sound"] == "zither.qanun"
    assert not {f["sound"] for f in found} & {"piano.house", "guitar.nylon", "mallet.marimba", "mallet.balafon"}
    for f in found:
        sound = all_here[f["sound"]]
        assert sound.low <= 65 + 12 * f["octave"] and 72 + 12 * f["octave"] <= sound.high
        assert f["play"] == {"under": "melody", "song": [9, 10], "octave": f["octave"]} and "quarter tones" in f["reason"]
        assert f["values"] in ({}, {"ornament": 0.0, "loose": 0.0})


def test_a_plain_tune_and_what_the_original_plays():
    plain = [f["sound"] for f in fit.best(song(PLAIN))]
    assert "zither.qanun" not in plain and {"guitar.nylon", "piano.house"} <= set(plain)
    heard = fit.best(song(PLAIN), originals=["solo violin", "drums"])
    assert heard[0]["sound"].startswith("strings.violin") and "family" in heard[0]["reason"]


def test_nothing_is_offered_where_nothing_fits_and_never_for_a_sung_line():
    assert fit.best(song(MAQAM, part="voice")) == []                                   # the singer's line stays the singer's
    assert fit.best(song(MAQAM, part="bass")) == []
    assert fit.best(types.SimpleNamespace(bpm=120.0, maqam=None, figure=None)) == []
    assert fit.best(song(["C1", "C7"] * 4)) == []                                      # wider than any of them reaches
    assert fit.octave_for(40, 45, 60, 90) == 2 and fit.octave_for(40, 100, 60, 90) is None


def test_an_instrument_whose_recordings_are_away_is_not_offered(monkeypatch, all_here):
    every = dict(all_here) | {"zither.qanun": dataclasses.replace(all_here["zither.qanun"], ready=lambda: False)}
    monkeypatch.setattr(sound_registry, "sounds", lambda: every)
    assert "zither.qanun" not in {f["sound"] for f in fit.best(song(MAQAM))}


# ------------------------------------------------------------------------------------------------ the sung hook
RATE, BPM = 44100, 120.0
BAR = int(2.0 * RATE)


def _voice(bars=8):
    """A made singer: a note on beats 1 and 2 of every bar, silent on 3 and 4; in bar 1 the first note is come into from
    two semitones under."""
    out = np.zeros(bars * BAR, np.float32)
    for bar in range(bars):
        for beat, midi in ((0, 64.0), (1, 65.0)):
            t = np.arange(int(0.45 * RATE)) / RATE
            pitch = midi - (2.0 * (t < 0.07) if bar == 0 and beat == 0 else 0.0)
            phase = np.cumsum(440 * 2 ** ((pitch - 69) / 12)) * 2 * np.pi / RATE
            env = np.minimum(t / 0.01, 1) * np.clip((0.45 - t) / 0.02, 0, 1)
            at = bar * BAR + beat * BAR // 4
            out[at:at + len(t)] += (0.3 * env * (np.sin(phase) + 0.4 * np.sin(2 * phase))).astype(np.float32)
    return np.repeat(out[:, None], 2, axis=1)


def sung_song(notes=((1, 1, 4, "E4", 0.9), (1, 5, 4, "F4", 0.8)), part="voice", maqam=None):
    voice = _voice()
    none = np.zeros_like(voice)
    song = DeckSong("1", BPM, 0, 8, {"mix": voice, "instrumental": none, "beat_bass": none, "vocals": voice, "other": none,
                                     "bass": none, "drums": none})
    rows = [list(n) for n in notes]
    hook = {"part": part, "bars": 1, "from": 1, "where": [1], "notes": rows, "sure": 0.7, "basis": "comes twice"}
    return types.SimpleNamespace(bpm=BPM, maqam=maqam, song=song, figure=None, tunes={"hook": hook, "hook_raw": hook})


@pytest.fixture
def slow_fiddle(monkeypatch):
    """The attack of each recording as a stand-in: the erhu swells for 0.4 s, the rest speak at once (no recording is read)."""
    monkeypatch.setattr(fit, "attack_s", lambda inst, midi: 0.4 if inst.name == "fiddle.erhu" else 0.008)


def test_the_sung_hook_gets_candidates_that_can_play_all_of_it(all_here, slow_fiddle):
    got = fit.sung(sung_song())
    assert len(got["candidates"]) >= 3
    for c in got["candidates"]:
        low, high = c["recorded"]
        assert low - fit.PAST <= c["range"][0] and c["range"][1] <= high + fit.PAST and c["attack_ms"] <= c["short_ms"] == 500.0
        assert c["values"] in ({}, {"ornament": 0.0}) and "speaks in" in c["reason"] and c["ornaments"]
    quick = fit.sung(sung_song([(1, s, 0.5, "E4", 0.8) for s in range(1, 9)]))          # 62 ms notes
    assert "fiddle.erhu" in {name for name, why in quick["refused"] if "longer than its shorter notes" in why}
    quarter = fit.sung(sung_song([(1, 1, 4, "E4-50", 0.9), (1, 5, 4, "F4", 0.8)]))
    assert "piano.house" in {name for name, _ in quarter["refused"]}
    assert fit.sung(sung_song(part="melody")) == {"candidates": [], "refused": []}


def test_the_hook_is_written_as_sung_with_a_grace_only_where_the_singer_comes_into_a_note():
    song = sung_song()
    came = fit.approaches(song)
    assert list(came) == [0] and abs(came[0] - 62.0) < 0.6
    play = fit.lead(song, {"octave": 1}, 9, 13)
    assert (play["from"], play["to"], play["bars"]) == (9, 13, 1)
    assert [r[3] for r in play["notes"]] == ["D5", "E5", "F5"] and play["notes"][0][2] == 0.5
    assert play["notes"][1][:3] == [1, 1.5, 3.5] and play["notes"][2][:4] == [1, 5, 4, "F5"]


def test_in_the_gaps_no_note_stands_on_the_singer():
    song = sung_song([(1, 1, 2, "E4", 0.9), (1, 11, 2, "F4", 0.8), (1, 15, 1, "E4", 0.8)])
    play = fit.gaps(song, {"octave": 1}, (3, 7), 17)
    assert (play["from"], play["to"], play["bars"]) == (17, 21, 4)
    assert [(r[0], r[1]) for r in play["notes"]] == [(b, s) for b in (1, 2, 3, 4) for s in (11, 15)]      # the sung step 1 is left
    assert fit.gaps(sung_song([(1, 1, 2, "E4", 0.9)]), {"octave": 0}, (3, 7), 17) is None


def test_the_hook_play_changes_the_rendered_remix_and_keeps_off_the_singer(monkeypatch, all_here):
    def tone(events, rate, values):
        out = np.zeros((int(max(e.start + e.length for e in events) * rate) + 64, 2), np.float32)
        for e in events:
            t = np.arange(int(e.length * rate)) / rate
            at = int(round(e.start * rate))
            out[at:at + len(t)] += (e.velocity * np.sin(2 * np.pi * 440 * 2 ** ((e.pitch - 69) / 12) * t))[:, None]
        return out

    every = dict(all_here) | {"standin.tone": sound_registry.Sound("standin.tone", "notes", "lead", "?", tone, "own synth")}
    monkeypatch.setattr(sound_registry, "sounds", lambda: every)
    song = sung_song([(1, 11, 2, "F4", 0.8)])
    song.rate, song.bars, song.key, song.cents, song.parts = RATE, 8, "A minor", 0, ("voice",)
    song.chords, song.sections, song.words = [], [], []
    song.facts = lambda: {"bars": 8, "parts": song.parts, "tunes": list(song.tunes)}
    song.take = lambda part, a, b, bpm, **how: song.song.read("vocals", int(round(song.song.at(a))), int(round(song.song.at(b))))
    score = {"style": "house", "bpm": BPM, "bars": 16, "key": "A minor", "cents": 0,
             "sections": [{"name": "a", "kind": "verse", "from": 1, "to": 17, "energy": 1}],
             "tracks": [{"name": "voice", "part": "voice", "play": [{"take": [1, 5], "at": 1}]}], "master": {"lufs": -14}}
    plain = render(score, song).mix
    hooked = dict(score, tracks=score["tracks"] + [{"name": "hook", "sound": "standin.tone", "play": [
        {"hook": "gaps", "song": [1, 5], "from": 1, "to": 5}, {"hook": "lead", "from": 9, "to": 11}]}])
    assert sc.check(hooked, song.facts()) == []
    made = render(hooked, song)
    assert made.mix.shape == plain.shape and not np.allclose(made.mix, plain, atol=1e-4)
    x = np.abs(made.tracks["hook"]).max(axis=1)
    step = int(BAR / 16)
    assert x[10 * step:12 * step].max() > 0.05 and x[:8 * step].max() < 1e-3             # in the silence, not on the singer
    assert x[made.at(9):made.at(11)].max() > 0.05
    wrong = dict(score, tracks=[{"name": "hook", "sound": "standin.tone", "play": [{"hook": "gaps", "song": [1, 4], "from": 1, "to": 5}]}])
    assert any("hook gaps needs" in line for line in sc.check(wrong, song.facts()))


def test_the_words_say_the_language_and_the_note_only_where_none_were_read():
    said = lambda words=(), noted=None: fit.language(types.SimpleNamespace(words=[{"word": w} for w in words], language=noted))
    assert said(["\u064a\u0627", "\u0644\u064a\u0644"]) == "arabic" and said(["hello"]) == "other"
    assert said(noted="Arabic") == "arabic" and said(noted="ar") == "arabic" and said(noted="\u0639\u0631\u0628\u064a") == "arabic"
    assert said(noted="english") == "other"
    assert said(["hello", "world"], noted="arabic") == "other"                       # the words win
    assert said() == "" and fit.language(types.SimpleNamespace()) == ""
    assert fit.arabic(types.SimpleNamespace(language="Arabic"))
    assert fit.NOT_KNOWN in fit._said(["x"], types.SimpleNamespace(), False)
    assert fit._said(["x"], types.SimpleNamespace(language="en"), False) == "x"
    assert fit._said(["x"], types.SimpleNamespace(), True) == "x"                    # the notes already say whose family


def test_a_sound_that_folds_badly_to_mono_is_offered_with_the_width_it_needs_alone(all_here, slow_fiddle, monkeypatch):
    from djai.lean.producer import sound_registry as reg

    monkeypatch.setitem(reg.NOT_FOR, "strings.violin", {reg.DROP_LEAD: reg.Limit("it loses 5 dB in mono", narrow=True)})
    got = fit.sung(sung_song(), most=20)
    assert '"width": 0.3' in next(c["reason"] for c in got["candidates"] if c["sound"] == "strings.violin")
    monkeypatch.setitem(reg.NOT_FOR, "strings.violin", {reg.DROP_LEAD: reg.Limit("dull")})
    assert "strings.violin" in {name for name, why in fit.sung(sung_song(), most=20)["refused"] if "dull" in why}


def test_among_those_that_suit_the_song_its_number_decides_and_always_the_same_way():
    found = [{"sound": s, "points": p} for s, p in (("guitar.nylon", 2.5), ("piano.house", 2.5), ("zither.qanun", 3.0),
                                                    ("mallet.marimba", 1.0))]
    song = lambda no: types.SimpleNamespace(song=types.SimpleNamespace(no=no))
    firsts = {fit.ranked(found, song(str(no)))[0]["sound"] for no in range(40)}
    assert firsts == {"guitar.nylon", "piano.house", "zither.qanun"}                 # never the one that suits far less
    assert all(fit.ranked(found, song(str(no)))[-1]["sound"] == "mallet.marimba" for no in range(40))
    assert fit.ranked(found, song("66")) == fit.ranked(found[::-1], song("66"))
    assert [f["sound"] for f in fit.ranked(found, types.SimpleNamespace())][0] == "zither.qanun"      # no number: the best
