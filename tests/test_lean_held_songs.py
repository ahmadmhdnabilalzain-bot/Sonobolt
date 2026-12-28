"""No song is left out of a groove mix because its made intro is held or cannot be built (DJAI-658)."""
import json
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from djai.lean import ModelError, cli, groove_build, own_opening
from djai.lean import groove_deck as gd
from djai.lean.analyze import NO_VOCAL_ENTRY
from djai.lean.grid import Grid
from djai.lean.mix import plan
from djai.lean.mix.deck import FADE
from djai.lean.web.planning import track_spans
from test_lean_groove_deck import CHORUSES, _edit, _song

HOLD = {"status": "needs_words", "reason": "the words could not be read", "deliver": "hold",
        "deliver_reason": "the words could not be read"}
OK = {"status": "ok", "reason": None}
RATE, BAR = 8000, 16000          # 120 BPM, four beats


def _refused(why):
    return {"status": "refused", "reason": why, "deliver": "hold", "deliver_reason": why}


def _rec(tmp_path, stem, *, sings=12, bars=48, first=0.0):
    tone = 0.2 * np.sin(2 * np.pi * 110 * np.arange(int((first + 2 * bars) * RATE)) / RATE)
    pcm = np.stack((tone, tone), axis=1).astype(np.float32)
    path = tmp_path / f"{stem}.wav"
    sf.write(path, pcm, RATE, subtype="FLOAT")
    stems = tmp_path / "stems" / stem
    stems.mkdir(parents=True, exist_ok=True)
    for name in ("drums", "bass", "vocals"):
        sf.write(stems / f"{name}.wav", pcm, RATE, subtype="FLOAT")
    return {"source": {"sha256": stem}, "first_vocal_bar": sings,
            "grid": Grid(beats=first + 0.5 * np.arange(4 * bars), bar_beat_index=0, beats_per_bar=4, bpm=120.0,
                         regular=True, drift_s=0.0, duration=first + 2.0 * bars).to_json(),
            "chorus": {"occurrences": [{"end_bar": 24}, {"end_bar": 40}]},
            "stems": {"paths": {n: str(stems / f"{n}.wav") for n in ("drums", "bass", "vocals")}}}


@pytest.fixture
def world(tmp_path, monkeypatch):
    """``verdicts[stem]``: what the build says (or raises). ``built``: the builds that ran."""
    song, verdicts, built, recs = _song(sections=CHORUSES), {}, [], {}
    monkeypatch.setattr(own_opening, "SAMPLE_RATE", RATE)
    monkeypatch.setattr(own_opening, "estimate_beats", lambda path: (np.zeros(0), np.zeros(0)))     # no beat model here
    monkeypatch.setattr(own_opening, "onset_beats", lambda mix, rate: np.zeros(0))
    real_load = cli.load
    monkeypatch.setattr(cli, "load", lambda path, rate=RATE: real_load(path, RATE))
    real_deck = own_opening.deck
    monkeypatch.setattr(own_opening, "deck", lambda *a, **kw: real_deck(*a, **{**kw, "rate": RATE}))

    def analyze(path, work, **kw):
        rec = recs.get(path.stem)
        if isinstance(rec, Exception):
            raise rec
        return rec or _rec(tmp_path, path.stem)

    def build(path, stems, out, *, deck):
        built.append(path.stem)
        rep = verdicts.get(path.stem, OK)
        if isinstance(rep, Exception):
            raise rep
        rep = dict(rep)
        if rep["status"] != "refused" and not rep.get("no_deck"):
            made = gd.deck_of(path.stem, song, _edit(song, 4), entry_bar=4)
            rep["deck"] = str(gd.save(made, out / f"{path.stem}_deck"))
        return rep

    monkeypatch.setattr(cli, "analyze", analyze)
    monkeypatch.setattr(groove_build, "build_song", build)

    def args(*names, **kw):
        for n in names:
            if not (tmp_path / f"{n}.wav").exists():
                _rec(tmp_path, n)
        return SimpleNamespace(songs=[tmp_path / f"{n}.wav" for n in names], work=tmp_path / "work",
                               style="groove", **kw)

    return SimpleNamespace(verdicts=verdicts, recs=recs, built=built, args=args, tmp=tmp_path)


def _screen(world, *names, **kw):
    songs, held = cli._screen_held(world.args(*names, **kw))
    return [s.stem for s in songs], held


def _own(song, why):
    return {"song": song, "reason": why, "in_the_mix": True, "intro": "own opening"}


@pytest.mark.parametrize("verdict, why", [
    (HOLD, "the words could not be read"),
    ({"status": "needs_words", "reason": "no words"}, "no words"),
    ({"status": "ok_with_issues", "reason": "x", "deliver": "hold",
      "deliver_reason": "no version passed the file checks: true peak"}, "true peak"),
    ({"status": "ok_with_issues", "reason": "x", "deliver": "hold", "deliver_reason": "review: the join clashes"},
     "review: the join clashes"),
    (_refused("no beat"), "no beat"),
    (_refused("no_stems: none found"), "no_stems"),
    (_refused("error in load: ValueError"), "error in load"),
    ({"status": "ok", "reason": None, "no_deck": True}, "no groove deck"),
    (RuntimeError("boom"), "no made intro could be built (RuntimeError: boom)"),
    (ValueError("the stems are not in one folder"), "not in one folder"),
], ids=["needs-words-held", "needs-words", "unmet-check", "review", "no-beat", "no-stems", "stage-error", "no-deck",
        "build-raises", "stems-folders"])
def test_every_reason_keeps_the_song_in_with_its_own_opening(world, verdict, why):
    world.verdicts["b"] = verdict
    songs, held = _screen(world, "a", "b")
    assert songs == ["a", "b"] and len(held) == 1
    assert why in held[0]["reason"] and held[0] == _own("b", held[0]["reason"])
    assert cli._held_line(held[0]).startswith("b: in the mix with its own opening, no made intro: ")


def test_every_song_held_still_makes_a_mix(world):
    world.verdicts["a"] = world.verdicts["b"] = HOLD
    assert _screen(world, "a", "b")[0] == ["a", "b"]


def test_a_song_that_cannot_be_analysed_stays_in(world):
    world.recs["b"] = IndexError("no grid")
    songs, held = _screen(world, "a", "b")
    assert songs == ["a", "b"] and held == [_own("b", "the song could not be analysed (IndexError)")]


def test_only_a_file_without_audio_is_left_out(world):
    world.args("a", "b", "c")
    (world.tmp / "b.wav").write_bytes(b"not audio")
    world.recs["b"] = RuntimeError("decode")
    songs, held = _screen(world, "a", "b", "c")
    assert songs == ["a", "c"] and not held[0]["in_the_mix"] and "cannot be decoded" in held[0]["reason"]
    assert cli._held_line(held[0]).startswith("b: left out of the mix, the file gives no audio")
    with pytest.raises(ValueError, match="fewer than two files can be decoded"):
        _screen(world, "a", "b")


@pytest.mark.parametrize("error", [ModelError("weights are missing"), MemoryError()], ids=["model", "memory"])
def test_a_failure_of_the_machine_is_not_taken_for_the_song(world, error):
    world.recs["b"] = error
    with pytest.raises(type(error)):
        _screen(world, "a", "b")


def test_songs_without_deliver_are_as_before(world):
    world.verdicts["b"] = {"status": "ok_with_issues", "reason": "nobody has heard this file"}
    assert _screen(world, "a", "b") == (["a", "b"], [])


def test_allow_held_keeps_the_made_intro_and_says_so(world):
    world.verdicts["b"] = HOLD
    songs, held = _screen(world, "a", "b", allow_held=True)
    assert songs == ["a", "b"] and held[0]["intro"] == "made" and "--allow-held" in cli._held_line(held[0])


def test_allow_held_without_a_deck_still_plays_the_song(world):
    world.verdicts["b"] = _refused("no beat")
    assert _screen(world, "a", "b", allow_held=True) == (["a", "b"], [_own("b", "no beat")])


def test_a_saved_deck_stays_held(world):
    world.verdicts["b"] = HOLD
    first = _screen(world, "a", "b", "c")
    assert _screen(world, "a", "b", "c") == first and world.built == ["a", "b", "c"]      # second time: the cache


@pytest.mark.parametrize("record", [{"status": "needs_words", "reason": "no words"},
                                    {"status": "ok_with_issues", "reason": "x"}], ids=["needs-words", "from-qa"])
def test_a_deck_saved_without_the_verdict_cannot_slip_through(world, record):
    """Decks saved before ``deliver`` was kept with them: the status, or the report beside the deck, still holds them."""
    assert _screen(world, "a", "b") == (["a", "b"], [])
    out = world.tmp / "work" / "b" / "groove"
    gd.annotate(out / "b_deck", build=record)
    if record["status"] != "needs_words":
        (out / "b_qa.json").write_text(json.dumps({**record, "deliver": "hold", "deliver_reason": "unmet"}))
    assert [h["intro"] for h in _screen(world, "a", "b")[1]] == ["own opening"]


@pytest.mark.parametrize("sings, silent", [(12, 0), (8, 0), (2, 6), (0, 8)])
def test_the_own_opening_never_skips_verse_one(world, sings, silent):
    rec = _rec(world.tmp, "s", sings=sings, first=0.5)
    d = own_opening.deck(world.tmp / "s.wav", rec, "why")
    assert d.info["own_opening"] == "why"                    # the measured grid, not an assumed one
    assert d.info["cue_bar"] == sings and d.info["silent_bars"] == silent
    cue = d.bar_frames[8]                                    # the line is eight bars in, on the song's own grid
    assert cue - d.bar_frames[0] == 8 * BAR and np.all(np.diff(d.bar_frames) == BAR)
    source, _ = sf.read(world.tmp / "s.wav", dtype="float32")
    at = int((0.5 + 2 * sings) * RATE)                       # where the voice starts in the file
    gain = 10 ** (d.info["song_gain_db"] / 20)
    np.testing.assert_allclose(d.mix[cue:cue + BAR], source[at:at + BAR] * gain, rtol=2e-3, atol=1e-4)
    if silent:                            # and the pickup before the first downbeat is kept
        first = d.bar_frames[silent]
        np.testing.assert_allclose(d.mix[first - 4000:first], source[:4000] * gain, rtol=2e-3, atol=1e-4)


def test_an_instrumental_and_a_song_without_a_grid(world):
    rec = _rec(world.tmp, "s", sings=0)
    rec["vocal_entry"] = {"note": NO_VOCAL_ENTRY}
    d = own_opening.deck(world.tmp / "s.wav", rec, "why")
    assert d.info["cue_bar"] == 8 and d.info["silent_bars"] == 0
    d = own_opening.deck(world.tmp / "s.wav", None, "why")
    assert own_opening.NO_GRID in d.info["own_opening"] and d.exit_bar and d.bar_frames[8] - d.bar_frames[0] == 8 * BAR


def test_missing_or_damaged_parts_do_not_cost_the_song(world):
    rec = _rec(world.tmp, "s")
    (world.tmp / "stems" / "s" / "drums.wav").unlink()
    (world.tmp / "stems" / "s" / "bass.wav").write_bytes(b"not audio")
    d = own_opening.deck(world.tmp / "s.wav", rec, "why")
    assert d.info["own_opening"] == "why" and np.any(d.mix) and not np.any(d.exit_stems["drums"])


def test_the_first_song_of_a_mix_starts_past_the_silence(world):
    _rec(world.tmp, "s", sings=2)
    _rec(world.tmp, "t")
    a = own_opening.deck(world.tmp / "s.wav", _rec(world.tmp, "s", sings=2), "why")
    b = own_opening.deck(world.tmp / "t.wav", _rec(world.tmp, "t"), "why", last=True)
    p = plan([a, b], overlap=8, allow_cuts=True)
    assert p["spans"][0][0] == 6 and p["starts"][0] == 0


def test_other_styles_are_not_screened(world):
    a = world.args("a", "b")
    a.style = "djedit"
    assert cli._screen_held(a) == (a.songs, [])
    assert world.built == []


@pytest.mark.parametrize("command", ["mix", "set"])
def test_the_flag_reaches_the_command(command, monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(cli, "render_songs", lambda args, **kw: seen.update(held=args.allow_held))
    monkeypatch.setattr(cli, "run_set", lambda args: seen.update(held=args.allow_held))
    monkeypatch.setattr(cli, "set_input_error", lambda songs, work: None)
    songs = [tmp_path / "a.mp3", tmp_path / "b.mp3"]
    for s in songs:
        s.write_bytes(b"x")
    cli.main([command, *map(str, songs), "--style", "groove", "--allow-held", "--out", str(tmp_path / "out"),
              "--work", str(tmp_path / "work")])
    assert seen == {"held": True}


def test_the_mix_is_rendered_with_every_song_and_reports_the_held_one(world):
    world.verdicts["b"] = HOLD
    world.recs["c"] = IndexError("no grid")
    out = world.tmp / "out"
    rep = cli.render_songs(world.args("a", "b", "c", out=out, overlap=8, ceiling=None))
    assert [t["name"] for t in rep["tracks"]] == ["a", "b", "c"] and world.built == ["a", "b"]
    assert [h["song"] for h in rep["held_songs"]] == ["b", "c"]
    line = "b: in the mix with its own opening, no made intro: the words could not be read"
    assert rep["needs_attention"][0] == line
    assert line in (out / "reasons.md").read_text(encoding="utf-8")
    with pytest.raises(SystemExit) as stop:
        cli._exit_on_attention(out)
    assert stop.value.code == cli.NEEDS_ATTENTION


def test_a_set_keeps_every_song_and_one_without_analysis_closes_it(world, monkeypatch):
    world.verdicts["b"] = HOLD
    world.recs["a"] = IndexError("no grid")
    seen = {}
    monkeypatch.setattr(cli.setplan, "song_profile", lambda sid, root: {"id": sid})

    def plan_order(profiles, **kw):
        seen.update(profiles=[p["id"] for p in profiles], start=kw["start"], end=kw["end"])
        return {"order": [p["id"] for p in profiles]}

    monkeypatch.setattr(cli.setplan, "plan_order", plan_order)
    monkeypatch.setattr(cli, "render_songs", lambda args: seen.update(mixed=[s.stem for s in args.songs], held=args.held))
    monkeypatch.setattr("djai.lean.reason.explain.after_render", lambda *a: None)
    cli.run_set(world.args("a", "b", "c", out=world.tmp / "out", shape="peak", start="a", end="b",
                           minutes=None))
    assert seen["profiles"] == ["b", "c"] and seen["mixed"] == ["b", "c", "a"]
    assert seen["start"] is None and seen["end"] == "b"
    assert [h["song"] for h in seen["held"]] == ["a", "b"]


# ---------------------------------------------------------------- the same rule outside the groove mix (web: djedit)

def test_no_plain_song_is_heard_past_two_minutes(world):
    rec = _rec(world.tmp, "long", sings=12, bars=120)                      # four minutes, its chorus ends late
    rec["chorus"]["occurrences"] = [{"end_bar": 60}, {"end_bar": 100}]
    d = own_opening.deck(world.tmp / "long.wav", rec, "why")
    heard = (d.bar_frames[d.exit_bar + 8] - d.bar_frames[0]) / RATE
    assert heard <= 120 and (d.exit_bar - 8) % 4 == 0 and d.info["exit"]["policy"].startswith("cut to")
    last = own_opening.deck(world.tmp / "long.wav", rec, "why", last=True)
    assert len(last.mix) / RATE <= 120 and (last.bar_frames[-1] == len(last.mix)) and np.abs(last.mix[-20:]).max() < 0.01
    assert ((len(last.bar_frames) - 1) - 8) % 4 == 0                       # it ends on a phrase


@pytest.mark.parametrize("reading", ["model", "double", "onsets", "none"])
def test_the_beat_is_read_from_the_mix_before_a_tempo_is_assumed(world, monkeypatch, reading):
    _rec(world.tmp, "s")
    beats = 0.5 * np.arange(192)
    if reading == "model":
        monkeypatch.setattr(own_opening, "estimate_beats", lambda path: (beats, beats[::4]))
    if reading == "double":                                                # too few beats until counted in double time
        monkeypatch.setattr(own_opening, "estimate_beats", lambda path: (np.arange(10) * 1.0, np.zeros(0)))
    if reading == "onsets":
        monkeypatch.setattr(own_opening, "estimate_beats", lambda path: (_ for _ in ()).throw(RuntimeError("no model")))
        monkeypatch.setattr(own_opening, "onset_beats", lambda mix, rate: beats)
    d = own_opening.deck(world.tmp / "s.wav", {"first_vocal_bar": 12}, "why")
    assert d.info["no_grid"] == (reading == "none") and d.info["no_blend"]          # no parts in this record either
    assert (own_opening.NO_GRID in d.info["own_opening"]) == (reading == "none")


def _djedit(world, *names, **kw):
    out = world.tmp / "out"
    a = world.args(*names, out=out, overlap=8, ceiling=None, **kw)
    a.style = "djedit"
    return cli.render_songs(a), out


def test_a_djedit_mix_plays_every_plain_song_and_fades_where_it_cannot_blend(world):
    world.args("a", "b")
    world.recs["b"] = IndexError("no grid")                                # no analysis: an assumed grid, never under a beat
    rep, out = _djedit(world, "a", "b", plain={"a": "no chorus found", "b": "analysis failed (IndexError)"})
    assert [t["name"] for t in rep["tracks"]] == ["a", "b"] and (out / "mix.mp3").is_file()
    assert [h["song"] for h in rep["held_songs"]] == ["a", "b"] and world.built == []
    assert [(c["technique"], c["overlap_bars"]) for c in rep["tempo_cuts"]] == [("fade", 0)]      # nothing overlaps


def test_a_djedit_song_whose_edit_cannot_be_built_still_plays(world, monkeypatch):
    monkeypatch.setattr(cli, "_edit_deck", lambda *a, **kw: (_ for _ in ()).throw(ValueError("needs a chorus")))
    rep, _ = _djedit(world, "a", "b")
    assert [t["name"] for t in rep["tracks"]] == ["a", "b"]
    assert [h["reason"] for h in rep["held_songs"]] == ["its edit could not be built (ValueError)"] * 2


@pytest.mark.parametrize("everywhere, faded", [(False, [True, False]), (True, [True, True])])
def test_only_joins_that_touch_a_song_without_a_beat_are_faded(everywhere, faded):
    decks = [SimpleNamespace(info={"no_blend": n}) for n in (True, False, False)]
    shapes = cli._faded(None, decks, everywhere=everywhere)
    assert [s is FADE for s in shapes] == faded and FADE.no_overlap


def _heard_s(d, to):
    return (to - round(d.info["silent_s"] * RATE)) / RATE


@pytest.mark.parametrize("last", [False, True])
def test_silence_in_front_does_not_count_against_the_two_minutes(world, last):
    rec = _rec(world.tmp, "long", sings=0, bars=120)          # its voice starts at once: eight silent bars in front
    rec["chorus"]["occurrences"] = [{"end_bar": 100}]
    d = own_opening.deck(world.tmp / "long.wav", rec, "why", last=last)
    assert d.info["silent_bars"] == 8 and d.info["silent_s"] == 16.0
    end = d.bar_frames[-1] if last else d.bar_frames[d.exit_bar + 8]
    assert 112 < _heard_s(d, end) <= 120                      # the two minutes are all the song's


@pytest.mark.parametrize("words, end_s", [([], 126.0), ([(123.0, 127.0)], 118.0),
                                          ([(113.0, 118.5), (119.0, 127.0)], 110.0),      # one line: a short breath
                                          ([(0.0, 400.0)], 126.0)],                       # nowhere to cut: the latest
                         ids=["no-words", "mid-line", "one-line-across-two", "sung-throughout"])
def test_the_last_song_is_not_cut_inside_a_sung_line(world, words, end_s):
    rec = _rec(world.tmp, "long", sings=11, bars=120)         # deck bar 0 is song bar 3 (6 s), phrases every 8 s
    work = world.tmp / "work" / "long"
    work.mkdir(parents=True)
    (work / "asr.json").write_text(json.dumps({"words": [{"word": "x", "start": a, "end": b} for a, b in words]}))
    d = own_opening.deck(world.tmp / "long.wav", rec, "why", last=True, work=work)
    assert 6.0 + d.bar_frames[-1] / RATE == end_s


@pytest.mark.parametrize("last", [False, True])
def test_a_song_at_40_bpm_stays_inside_two_minutes(world, last):
    _rec(world.tmp, "slow", bars=240)                         # eight minutes of audio
    grid = Grid(beats=1.5 * np.arange(320), bar_beat_index=0, beats_per_bar=4, bpm=40.0, regular=True, drift_s=0.0,
                duration=480.0).to_json()
    rec = {"first_vocal_bar": 8, "grid": grid, "chorus": {"occurrences": [{"end_bar": 60}]}}
    d = own_opening.deck(world.tmp / "slow.wav", rec, "why", last=last)
    assert d.bpm == 40.0 and not d.info["no_grid"]
    end = d.bar_frames[-1] if last else d.bar_frames[d.exit_bar + 8]
    assert _heard_s(d, end) <= 120 and (len(d.bar_frames) - 1 if last else d.exit_bar) == (20 if last else 12)


def test_the_track_limit_does_not_count_silence():
    rows = [{"id": "a", "title": "a", "start_s": 0.0, "end_s": 100.0},
            {"id": "b", "title": "b", "start_s": 90.0, "end_s": 222.0, "silent_s": 12.0}]
    assert [t["span_s"] for t in track_spans(rows)] == [100.0, 120.0]
