"""The bridge from a finished groove file to the mixer (``groove_deck``)."""
import json
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean import audio_io
from djai.lean import groove_deck as gd
from djai.lean.groove_types import Edit, Groove, Song
from djai.lean.mix import plan, render
from djai.lean.mix.deck import REGULAR, ROLL, SCRATCH, WORD_LOOP
from djai.lean.mix.effects import loop_gain, loop_roll, lp_sweep, scratch_bar, word_loop

RATE = 8000
BPM = 120
BAR = 2 * RATE
FIND_WORD = gd.scratch_word


@pytest.fixture(autouse=True)
def _no_word_search(monkeypatch):
    """The search measures the stems of eight bars, seconds a deck: only the tests about it run it."""
    monkeypatch.setattr(gd, "scratch_word", lambda song, entry_bar: (None, "not searched"))


def _song(bars=48, sections=(), level="high"):
    rng = np.random.default_rng(1)
    stems = {k: rng.standard_normal((bars * BAR + 500, 2)).astype(np.float32) * 0.05
             for k in ("drums", "bass", "vocals", "other")}
    report = {"song_map": {"sections": [{"label": a, "start_bar": b, "end_bar": c, "level": level} for a, b, c in sections]}}
    return Song(sum(stems.values()), stems, BPM, 100, bars, RATE, report)


def _edit(song, entry_bar, gain=0.5, lead=0):
    intro = np.full((8 * BAR, 2), 0.01, np.float32)
    audio = np.concatenate((np.zeros((lead, 2), np.float32), intro, song.mix[song.at(entry_bar):] * gain))
    return Edit(audio, BPM, lead, lead + len(intro), 8, RATE)


def _pair(song):
    first, second = (gd.deck_of(n, song, _edit(song, 4), entry_bar=4) for n in ("a", "b"))
    return [first, gd.as_last(second)]


CHORUSES = (("verse", 4, 12), ("chorus", 12, 20), ("verse", 20, 28), ("chorus", 28, 36))


def _sung_only(song, spans):
    """The song with a voice in these bars alone; the mix stays the sum of its parts."""
    voice = np.zeros_like(song.stems["vocals"])
    for a, b in spans:
        voice[song.at(a):song.at(b)] = song.stems["vocals"][song.at(a):song.at(b)]
    stems = {**song.stems, "vocals": voice}
    return Song(sum(stems.values()), stems, song.bpm, song.beat0, song.bars, song.rate, song.report)


@pytest.mark.parametrize("sung, out, moved", [
    ([(4, 35.5)], 36, False),                              # nobody sings over the planned line: it stays
    ([(4, 35.5), (36, 39)], 36, False),                    # the next line starts on it: it is not run over
    ([(4, 38.5)], 40, True),                               # sung over: the nearest free phrase line, never the bare bar 39
    ([(4, 31.5), (32.5, 42)], 32, True),                   # the earlier one is nearer
    ([(4, 31.5), (33, 39.5)], 40, True),                   # two as near: the later one, more of the song is heard
    ([(4, 48)], 36, False)])                               # none is free: it stays, and the fault stands
def test_a_way_out_under_a_sung_sound_moves_to_the_nearest_free_phrase_line(sung, out, moved):
    song = _sung_only(_song(sections=CHORUSES), sung)
    edit = _edit(song, 4)
    before = edit.audio.copy()
    deck = gd.deck_of("a", song, edit, entry_bar=4)
    told = deck.info["exit"]
    assert (told["source_bar"], told["planned_source_bar"], bool(told["moved"])) == (out, 36, moved) and deck.exit_bar == 8 + out - 4
    assert np.array_equal(edit.audio, before) and np.array_equal(deck.mix, before)                 # only the point moves, never the sound
    assert ("nearest phrase line" in told["policy"]) == moved


def test_no_line_further_than_sixteen_bars_is_taken():
    song = _sung_only(_song(bars=80, sections=CHORUSES), [(4, 53)])
    assert gd.deck_of("a", song, _edit(song, 4), entry_bar=4).info["exit"]["source_bar"] == 36     # the next free line is bar 56


def test_the_dj_may_still_order_another_line():
    song = _sung_only(_song(sections=CHORUSES), [(4, 38.5)])
    song.report["leave_steps"] = 1
    told = gd.deck_of("a", song, _edit(song, 4), entry_bar=4).info["exit"]
    assert told["source_bar"] == 44 and "asked for by the DJ" in told["policy"]


def test_the_deck_reads_the_file_on_its_exact_bar_lines_with_the_songs_voice_at_the_files_level():
    song = _song(sections=CHORUSES)
    deck = gd.deck_of("a", song, _edit(song, 4, lead=37), entry_bar=4, pickup_beats=1, camelot="8A")
    assert deck.bar_frames[:10] == [k * BAR for k in range(10)]
    assert deck.info["song_gain_db"] == pytest.approx(-6.02, abs=0.01) and deck.info["camelot"] == "8A"
    cue, beat = 8 * BAR, BAR // 4
    assert not deck.vocals[: cue - beat].any()
    assert np.allclose(deck.vocals[cue - beat:cue + 50], song.stems["vocals"][song.at(4) - beat:song.at(4) + 50] * 0.5, atol=1e-4)
    assert deck.exit_bar == 8 + 36 - 4 and deck.info["exit"]["source_bar"] == 36
    assert deck.info["played_s"] == 2.0 * 40
    window = deck.exit_stems
    assert window["start"] == deck.bar_frames[deck.exit_bar - 8]
    assert np.allclose(window["bass"][:50], song.stems["bass"][song.at(28):song.at(28) + 50] * 0.5, atol=1e-4)
    assert np.allclose(deck.entry_bass["bass"][:50], song.stems["bass"][song.at(4):song.at(4) + 50] * 0.5, atol=1e-4)


def test_two_decks_blend_over_the_whole_intro():
    song = _song(sections=CHORUSES)
    decks = _pair(song)
    planned = plan(decks, rate=RATE)
    assert planned["cuts"] == [False] and planned["starts"][1] == decks[0].exit_bar - planned["join_overlap"][0]


@pytest.mark.parametrize("sections, out, why", [
    (CHORUSES, 36, "chorus 2"),
    ((("chorus", 0, 4), *CHORUSES), 36, "chorus 2"),                         # one before the entry does not count
    ((("chorus", 12, 20), ("chorus", 20, 24), ("chorus", 32, 40)), 40, "chorus 2"),     # touching ones are one
    ((("chorus", 12, 20), ("chorus", 21, 28), ("chorus", 32, 40)), 40, "chorus 2"),     # and so is one with a bar of rest in it
    ((("chorus", 3, 12), ("chorus", 28, 36), ("chorus", 44, 48)), 36, "chorus 2"),      # the song enters inside its first one
    ((("chorus", 0, 7), ("chorus", 12, 20), ("chorus", 28, 36)), 36, "chorus 2"),       # most of the first one is not heard
    ((("chorus", 12, 20), ("chorus", 28, 37)), 36, "moved one bar"),
    ((("chorus", 12, 20), ("chorus", 28, 38)), 38, "off the phrase lines"),
    ((("chorus", 12, 24),), 24, "chorus 1"),
    ((("chorus", 4, 8),), 48, "no chorus"),                                  # too early to leave
    ((), 48, "no chorus"),
])
def test_a_song_hands_over_at_the_end_of_its_second_chorus(sections, out, why):
    maps = {"sections": [{"label": a, "start_bar": b, "end_bar": c} for a, b, c in sections]}
    bar, reason = gd.exit_bar(maps, 4, 50)
    assert bar == out and why in reason
    assert gd.exit_bar(None, 4, 200)[0] == 4 + gd.NO_CHORUS_BARS


def test_a_file_that_does_not_fit_is_refused():
    song = _song()
    with pytest.raises(ValueError, match="not the song"):
        gd.deck_of("a", song, _edit(song, 4), entry_bar=5)
    short = _edit(song, 4)
    short.intro_bars = 4
    with pytest.raises(ValueError, match="8 bars"):
        gd.deck_of("a", song, short, entry_bar=4)


def test_the_low_pass_knob_starts_dry_and_leaves_the_voice():
    rate = 44100
    t = np.arange(2 * rate) / rate
    for hz, kept in ((300, True), (8000, False)):
        x = np.stack([np.sin(2 * np.pi * hz * t)] * 2, axis=1).astype(np.float32) * 0.5
        y = lp_sweep(x, rate)
        assert y[0, 0] == x[0, 0] and np.allclose(y[: rate // 20], x[: rate // 20], atol=0.05)
        assert (np.abs(y[-rate // 5: -rate // 50]).max() > 0.45) == kept
        assert kept or np.abs(y[-rate // 5: -rate // 50]).max() < 0.01


def test_the_regular_transition_closes_the_top_of_the_song_that_leaves(tmp_path):
    song = _song(sections=CHORUSES)
    top = {}
    for name, shape in (("with", REGULAR), ("without", replace(REGULAR, low_pass_bars=0))):
        decks = _pair(song)
        planned = plan(decks, rate=RATE, techniques=[shape])
        report = render(decks, planned, tmp_path / name, rate=RATE, master=False)
        assert report["handovers"][0]["ok"]
        leaving = np.load(tmp_path / name / "deck_signals" / "01_a_track.npy")
        end = decks[0].bar_frames[decks[0].exit_bar]
        top[name] = [float(np.std(np.diff(leaving[end - k * BAR // 2:end - k * BAR // 2 + BAR // 4]))) for k in (8, 1)]
    assert top["with"][0] == pytest.approx(top["without"][0], rel=0.02)     # two bars before the knob moves
    assert top["with"][1] < 0.6 * top["without"][1]


def test_a_loop_roll_repeats_the_first_beats_on_the_grid():
    beat = BAR // 4
    x = np.random.default_rng(3).standard_normal((2 * BAR, 2)).astype(np.float32) * 0.1
    y = loop_roll(x, RATE)
    skip = int(0.004 * RATE) + 1                               # the crossfade
    for start, length in ((0, 2), (2, 2), (4, 1), (5, 1), (6, 0.5), (6.5, 0.5), (7, 0.25), (7.25, 0.25), (7.5, 0.25), (7.75, 0.25)):
        a, b = round(start * beat), round((start + length) * beat)
        assert np.allclose(y[a + skip:b], x[skip:b - a], atol=1e-6), start
    assert len(y) == len(x)


def test_a_roll_leaves_the_entry_and_the_song_before_it_alone(tmp_path):
    """Two mixes that differ only in the roll differ only in the leaving song's last two bars; its voice rolls with it."""
    song = _song(sections=CHORUSES)
    audio, voice = {}, {}
    for name, shape in (("plain", replace(ROLL, roll=False)), ("roll", ROLL)):
        decks = _pair(song)
        render(decks, plan(decks, allow_cuts=True, techniques=[shape]), tmp_path / name, master=False)
        audio[name] = np.load(tmp_path / name / "deck_signals" / "01_a_track.npy")
        voice[name] = np.load(tmp_path / name / "deck_signals" / "01_a_vocal.npy")
    out = _pair(song)[0].bar_frames[40]
    for kind in (audio, voice):
        moved = np.flatnonzero(np.abs(kind["plain"] - kind["roll"]) > 1e-3)
        assert out - 2 * BAR <= moved[0] and out - BAR // 2 < moved[-1] < out


def test_a_word_loop_repeats_the_beat_from_the_word_and_keeps_what_was_before_it():
    beat, at = BAR / 4, 700
    x = np.random.default_rng(4).standard_normal((2 * BAR, 2)).astype(np.float32) * 0.1
    y = word_loop(x, at, beat, RATE)
    skip = int(0.004 * RATE) + 1
    assert len(y) == len(x) and np.array_equal(y[:at], x[:at])
    for k in range(int((len(x) - at) / beat)):
        a, b = at + round(k * beat), at + round((k + 1) * beat)
        assert np.allclose(y[a + skip:b], x[at + skip:at + b - a], atol=1e-6), k


def test_a_loud_word_is_held_near_the_level_of_its_line_and_a_quiet_one_is_not_raised():
    x = np.full((4 * BAR, 2), 0.1, np.float32)
    at, beat = 3 * BAR, BAR / 4
    x[at:at + int(beat)] = 0.4
    assert loop_gain(x, at, beat) == pytest.approx(0.25 * 10 ** (1 / 20), rel=1e-3)
    y = word_loop(x, at, beat, RATE, 0.5)
    assert np.abs(y[at + 50:at + 60]).max() == pytest.approx(0.4) and np.abs(y[at + int(1.5 * beat)]).max() == pytest.approx(0.2)
    x[at:at + int(beat)] = 0.05
    assert loop_gain(x, at, beat) == 1.0


def _heard(song, *beats_before_exit_and_word):
    """``song`` with words heard so many beats before its hand-over at bar 36, each half a beat long."""
    beat = BAR / 4
    song.words = [{"word": w, "start": (song.at(36) - k * beat) / RATE, "end": (song.at(36) - (k - 0.5) * beat) / RATE}
                  for k, w in beats_before_exit_and_word]
    return song


def test_the_word_to_loop_is_the_last_one_of_meaning_with_room_before_the_hand_over():
    song = _heard(_song(sections=CHORUSES), (12, "river"), (6, "mountain"), (5, "the"), (1, "thunder"))
    deck = gd.deck_of("a", song, _edit(song, 4), entry_bar=4)
    word, out = deck.info["words"]["leave"], deck.bar_frames[40]
    assert -0.15 * RATE <= word["at"] - (out - 6 * BAR / 4) <= 0.05 * RATE + 1
    assert "mountain" not in json.dumps(deck.info) and "words" not in song.report and "mountain" not in repr(song)
    assert gd.deck_of("b", _heard(song, (1, "thunder")), _edit(song, 4), entry_bar=4).info["words"]["leave"] is None


def test_a_song_that_enters_on_the_word_the_other_leaves_on_is_a_match():
    song = _heard(_song(sections=CHORUSES), (128, "Mountain!"), (6, "mountain"))        # bar 4 is 128 beats before bar 36
    words = gd.deck_of("a", song, _edit(song, 4), entry_bar=4).info["words"]
    assert words["enter"]["id"] == words["leave"]["id"]


def test_a_word_loop_changes_only_the_leaving_song_from_the_word_on(tmp_path):
    song = _heard(_song(sections=CHORUSES), (6, "mountain"))
    audio = {}
    for name, shape in (("plain", replace(WORD_LOOP, word=False)), ("loop", WORD_LOOP)):
        decks = _pair(song)
        render(decks, plan(decks, allow_cuts=True, techniques=[shape]), tmp_path / name, master=False)
        audio[name] = np.load(tmp_path / name / "deck_signals" / "01_a_track.npy")
    out = decks[0].bar_frames[40]
    moved = np.flatnonzero(np.abs(audio["plain"] - audio["loop"]) > 1e-3)
    assert decks[0].info["words"]["leave"]["at"] < moved[0] and moved[-1] < out


def _word(rate=RATE):
    """A tone that starts at once and dies away in 0.3 s, as a word cut out of a stem."""
    t = np.arange(int(0.3 * rate)) / rate
    tone = np.concatenate((np.zeros(40), np.sin(2 * np.pi * 900 * t) * np.exp(-9 * t))) * 0.3
    return {"start": 40, "voice": np.repeat(tone[:, None], 2, axis=1).astype(np.float32)}


def test_a_scratch_ends_on_the_one_and_sits_near_the_music():
    rate = 44100
    bed = np.random.default_rng(3).standard_normal((2 * rate, 2)).astype(np.float32) * 0.1
    bar, done = scratch_bar(bed, _word(rate), "chirp", 4, rate)
    assert bar.shape == bed.shape and done["technique"] == "chirp"
    level = [10 * np.log10(np.mean(np.square(x))) for x in (bed, bar)]
    assert abs(level[1] - level[0]) < 5.1                   # the music is down 5 dB and something plays over it
    assert np.abs(bar[0] - bed[0]).max() < 1e-3 and np.abs(bar[-1] - bed[-1]).max() < 0.02      # no step into the bar or out of it


def test_a_scratch_changes_the_last_bar_only_and_needs_a_clean_word(tmp_path):
    song = _song(sections=CHORUSES)
    audio = {}
    for name, shape in (("plain", replace(SCRATCH, scratch=None)), ("scratch", SCRATCH)):
        decks = _pair(song)
        decks[1].scratch_word = _word()
        rep = render(decks, plan(decks, allow_cuts=True, techniques=[shape]), tmp_path / name, master=False)
        audio[name] = audio_io.load(tmp_path / name / "mix.wav")
    n = min(map(len, audio.values()))
    moved = np.flatnonzero(np.abs(audio["plain"][:n] - audio["scratch"][:n]).max(axis=1) > 0.01)
    event = next(e for e in json.loads((tmp_path / "scratch" / "mix_report.json").read_text())["events"] if e["event"] == "scratch")
    one = event["output_s"] + event["bar_s"]
    rate = len(audio["scratch"]) / rep["duration_s"]
    assert len(moved) and event["output_s"] - 0.01 <= moved[0] / rate and moved[-1] / rate <= one + 0.01
    assert event["word_of"] == "b" and event["technique"] == "chirp"
    decks = _pair(song)
    with pytest.raises(ValueError, match="b: no clean word"):
        render(decks, plan(decks, allow_cuts=True, techniques=[SCRATCH]), tmp_path / "none", master=False)


def test_a_song_whose_voice_is_not_clean_has_no_word_to_scratch():
    word, why = FIND_WORD(_song(sections=CHORUSES), 4)      # noise in every stem
    assert word is None and why.startswith("refused")


def test_the_word_to_scratch_survives_the_way_to_disk(tmp_path, monkeypatch):
    monkeypatch.setattr(gd, "scratch_word", lambda song, entry_bar: (_word(), "clean"))
    song = _song(sections=CHORUSES)
    back = gd.load(gd.save(gd.deck_of("a", song, _edit(song, 4), entry_bar=4), tmp_path / "deck"))
    assert back.scratch_word["start"] == 40 and np.array_equal(back.scratch_word["voice"], _word()["voice"])
    assert back.info["scratch_word"] == "clean"


def _laid(song):
    """A four-bar loop of the song twice, and the file made of it: quieter, its last two beats replaced by a drum fill."""
    layers = {k: np.concatenate([song.stems[k][song.at(8):song.at(12)]] * 2) for k in ("drums", "bass", "other")}
    laid = Groove(sum(layers.values()), 8, 4, "stems", 8, 4, layers)
    edit = _edit(song, 4)
    intro = laid.audio * 0.5
    intro[-BAR // 2:] = layers["drums"][-BAR // 2:]
    edit.audio[:len(intro)] = intro
    return laid, edit


def test_the_intro_melody_is_only_what_the_file_holds():
    laid, edit = _laid(_song())
    melody = gd.intro_melody(edit, laid)
    kept = 7 * BAR
    assert np.allclose(melody[:kept], laid.layers["other"][:kept] * 0.5, atol=1e-4)
    assert not melody[-BAR // 2:].any()                      # the fill has no melody to take out
    assert gd.intro_melody(edit, replace(laid, layers={})) is None


def test_a_clash_of_keys_takes_the_intro_melody_down(tmp_path):
    """Keys far apart: under the leaving song the intro's melody is lowered band by band, more than for close keys, and is
    never pulled out whole (DJAI-505, 113)."""
    song = _song(sections=CHORUSES)
    laid, edit = _laid(song)
    applied = {}
    for name, key in (("far", "2B"), ("near", "8A")):
        a = gd.deck_of("a", song, _edit(song, 4), entry_bar=4, camelot="8A")
        b = gd.as_last(gd.deck_of("b", song, edit, entry_bar=4, camelot=key, laid=laid))
        b = gd.load(gd.save(b, tmp_path / name / "deck"))    # the melody survives the way to disk
        render([a, b], plan([a, b], allow_cuts=True, techniques=[REGULAR]), tmp_path / name)
        assert not b.info["key_rule"]["other_applied"]
        applied[name] = b.info["melody_eq"]["max_dip_db"]
    assert 0 < applied["far"] <= 12.0 and applied["far"] > applied["near"]


def test_a_saved_deck_comes_back_the_same(tmp_path):
    song = _song(sections=CHORUSES)
    deck = gd.deck_of("a", song, _edit(song, 4), entry_bar=4, pickup_beats=2)
    back = gd.load(gd.save(deck, tmp_path / "deck"))
    assert (back.name, back.bar_frames, back.bpm, back.exit_bar, back.info) == (deck.name, deck.bar_frames, deck.bpm, deck.exit_bar, deck.info)
    for ours, theirs in ((deck.mix, back.mix), (deck.vocals, back.vocals), (deck.exit_stems["drums"], back.exit_stems["drums"]),
                         (deck.entry_bass["bass"], back.entry_bass["bass"])):
        assert np.array_equal(ours, theirs)
    assert gd.annotate(tmp_path / "deck", build="ok").info == {**deck.info, "build": "ok"}
    assert gd.load(tmp_path / "nothing") is None
    (tmp_path / "deck" / "deck.json").write_text('{"format": 0}')
    assert gd.load(tmp_path / "deck") is None


def test_the_last_song_plays_to_its_end():
    song = _song(sections=CHORUSES)
    deck = gd.as_last(gd.deck_of("a", song, _edit(song, 4), entry_bar=4))
    assert deck.exit_bar is None and deck.exit_stems is None and "exit" not in deck.info
    assert deck.bar_frames[-1] == len(deck.mix) and deck.info["played_s"] == pytest.approx(len(deck.mix) / RATE, abs=0.01)


def test_the_mix_command_plays_groove_decks_with_the_regular_transition(tmp_path, monkeypatch):
    """``mix --style groove``: a deck is built once per recording, the last song keeps its end, every join is ``REGULAR``."""
    cli = pytest.importorskip("djai.lean.cli")
    from djai.lean import groove_build

    song, built = _song(sections=CHORUSES), []
    record = {"source": {"sha256": "x"}, "stems": {"paths": {k: str(tmp_path / "stems" / f"{k}.wav") for k in song.stems}}}

    def build(path, stems, out, *, deck):
        built.append((path.stem, stems, deck))
        made = gd.deck_of(path.stem, song, _edit(song, 4), entry_bar=4)
        return {"status": "ok", "reason": None, "deck": str(gd.save(made, out / f"{path.stem}_deck"))}

    monkeypatch.setattr(cli, "analyze", lambda path, work, **kw: record)
    monkeypatch.setattr(groove_build, "build_song", build)
    decks = []
    for last in (False, True):
        for _ in range(2):
            deck, rec = cli.build_deck(tmp_path / "a.mp3", tmp_path / "work", last=last, style="groove")
        decks.append(deck)
    assert built == [("a", tmp_path / "stems", True)] and rec is record
    assert decks[0].exit_bar == 40 and decks[1].exit_bar is None and decks[0].info["build"]["status"] == "ok"
    (chosen, shapes), account = cli._choose_joins(SimpleNamespace(style="groove"), decks, None)
    assert chosen is decks and shapes == [REGULAR] and account == {"fixed": "regular"}

    record["source"]["sha256"] = "another recording"
    monkeypatch.setattr(groove_build, "build_song", lambda *a, **kw: {"status": "refused", "reason": "no beat"})
    audio_io.save_wav(tmp_path / "a.wav", np.full((44100 * 40, 2), 0.1, np.float32), 44100)
    deck, _ = cli.build_deck(tmp_path / "a.wav", tmp_path / "work", last=False, style="groove")
    assert "no beat" in deck.info["held"] and "no beat" in deck.info["own_opening"]     # DJAI-658: it still plays


def test_a_deck_tells_the_chooser_what_its_build_knows():
    """An exact grid lets the chooser blend; a hand-over moved one bar past the chorus still leaves on it; an unsure name says nothing."""
    parts = (("verse", 0, 23), ("chorus", 23, 31), ("verse", 31, 44))
    song = _song(sections=parts)
    song.report["exact"] = True
    assert gd.known(song, 4, 32) == {"grid_exact": True, "exit_on_chorus": True, "opens_on_chorus": False}
    assert gd.known(song, 4, 24)["exit_on_chorus"] is True and gd.known(song, 4, 20)["exit_on_chorus"] is False
    assert gd.known(_song(sections=parts, level="low"), 4, 32) == {"grid_exact": False, "exit_on_chorus": None, "opens_on_chorus": None}

    chooser = pytest.importorskip("djai.lean.chooser")
    a, b = _pair(song)
    picks = {}
    for exact in (True, False):
        for deck in (a, b):
            deck.info["known"] = {"grid_exact": exact, "exit_on_chorus": True, "opens_on_chorus": False}
        _, shapes, account = chooser.plan_transitions([a, b])
        picks[exact] = {row["technique"] for row in account["joins"][0]["refused"]}
    assert "long_blend" in picks[False] and "long_blend" not in picks[True]


def test_a_mix_of_levelled_songs_keeps_their_level_and_dynamics(tmp_path):
    """``level_lufs``: one gain and no compressor, so away from the join the mix is the song itself, only turned."""
    song = _song(sections=CHORUSES)
    decks = _pair(song)
    report = render(decks, plan(decks, allow_cuts=True, techniques=[REGULAR]), tmp_path, level_lufs=-14.0,
                    master_ceiling_dbtp=-1.0)
    level = report["master"]["limiter"]["level"]
    assert report["master"]["mastering"] is None and level["gain_db"] <= 1.0
    mixed = audio_io.load(tmp_path / "mix.wav")[10 * BAR:20 * BAR]
    own = decks[0].mix[10 * BAR:20 * BAR]
    gain = float((mixed * own).sum() / (own * own).sum())
    assert np.abs(mixed - own * gain).max() < 0.02 * np.abs(mixed).max()
