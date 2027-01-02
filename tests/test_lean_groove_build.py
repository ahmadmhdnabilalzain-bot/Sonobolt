"""The groove intro build: ladder, listening loop and report, with every stage module stubbed."""

import json
import sys
import types
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

import djai.lean
import intro_fakes
from djai.lean import intro_decide, intro_measured  # noqa: E402,F401  (before any stage is stubbed: they bind the real ones)
from djai.lean import intro_label, audio_io, file_check, groove_build, groove_deck, groove_loop
from djai.lean.ear_audit import is_fault
from djai.lean.groove_types import STEMS, Check, Edit, Groove, Song

RATE = 44100
BPM = 120.0


class Stubs:
    """The stage modules. ``failing(label)`` says which checks fail; ``ears`` are the verdicts in order."""

    def sung_between(self, song, a, b):
        return False                      # nothing sung before the entry: the lyric check does not apply

    def __init__(self):
        self.failing = lambda shape, window: []
        self.ears = [{"status": "heard_ok", "findings": []}]
        self.heard = 0
        self.need = "none"
        self.usable = True
        self.last = None
        self.measured = []
        self.drift = ([], [])
        self.sung = 2.0
        self.map = {"source": "words only", "verse1_bar": None, "verse1_confidence": None}
        self.mapped, self.transcribed = [], 0
        self.under = lambda song, groove: {"intro": np.zeros_like(groove.audio), "song": np.zeros_like(song.mix),
                                           "report": {"runs": []}}
        self.extra, self.verse_bars = {}, []
        self.grid = lambda shape, window: ([], [])
        self.cleaned = []
        self.residue = lambda level: -40.0
        self.confidence = {"confidence": "ok", "reasons": []}
        self.mended = 0

    def remake(self, mix, stems, beats, downbeats, rate):
        self.beats = beats
        return Song(mix, stems, BPM, 0, 4, rate, self.confidence)

    def remake_mended(self, mix, stems, beats, downbeats, rate, *, extra=None, track=None, others=None):
        self.mended += 1          # as the real one: it remakes with ``one_tempo.remake``
        return sys.modules["djai.lean.one_tempo"].remake(mix, stems, beats, downbeats, rate)

    def _audio(self, song, n_bars, level):
        return np.full((int(round(n_bars * song.bar)), 2), level, np.float32)

    def build(self, song, *, n_bars=8, window=None, verse_bar=None):
        self.verse_bars.append(verse_bar)
        candidates = [
            {"window_bar": w, "window_bars": 2, "source": s, "vocal_max_db": v, "segments": [[w, 2, s]]}
            for w, s, v in ((0, "mix", -10.0), (1, "mix", -15.0), (2, "stems", -30.0))
        ]
        w = window or candidates[0]
        layers = {"rest": self._audio(song, n_bars, 0.1)} if w["source"] == "mix" else {}
        return Groove(self._audio(song, n_bars, 0.1), n_bars, 2, w["source"], w["window_bar"], w["window_bars"], layers,
                      {"usable": self.usable, "why": "stub", "candidates": candidates,
                       "window_bar": w["window_bar"], "segments": w.get("segments") or
                       [[w["window_bar"], w["window_bars"], w["source"]]], **self.extra,
                       "entry": {"vocal_onset_bar": self.sung}})

    def render_loop(self, x, song, w, length, n_bars):
        return self._audio(song, n_bars, 0.1)

    def choose_entry(self, song, *, verse_bar=None):
        return {"entry_bar": 2, "vocal_onset_bar": self.sung}

    def needs(self, groove, song):
        return {"action": self.need, "reason": "stub"}

    def reinforce(self, groove, song, *, force=False):
        return Groove(
            groove.audio,
            groove.n_bars,
            groove.entry_bar,
            "stems+beat",
            groove.window_bar,
            groove.window_bars,
            groove.layers,
            {**groove.report, "beat_layer": {"added": True}},
        )

    def make_beat(self, song, n_bars, *, seed=0):
        return {
            "audio": self._audio(song, n_bars, 0.1),
            "layers": {},
            "report": {"made": True},
        }

    def finish(self, groove, song, *, shape="auto", seed=0, level_nudge_db=0.0):
        used = "riser" if shape == "auto" else shape
        audio = np.concatenate(
            [
                np.zeros((441, 2), np.float32),
                groove.audio,
                song.mix[song.at(groove.entry_bar) :],
            ]
        )
        self.last = (used, (groove.window_bar, groove.source))
        return Edit(
            audio,
            BPM,
            441,
            441 + len(groove.audio),
            groove.n_bars,
            RATE,
            {"shape": used, "reason": "stub", **({"level_nudge_db": level_nudge_db} if level_nudge_db else {})},
        )

    def check(self, x, **kw):
        names = self.failing(*self.last)
        return [
            Check(n, n not in names, 5.0, 1.0, f"{n} is wrong")
            for n in ("one_tempo", "intro_steady", "true_peak", *(x for x in names if x == "intro_phrase"))
        ]

    def clean_instrumental(self, mix, stems, rate, a, b, bar=None):
        self.cleaned.append((a, b))
        return {"audio": np.full((b - a, 2), 0.05, np.float32), "source": "cleaned", "report": {"residue_db": -30.0}}

    def render_like(self, x, song, groove):
        return self.render_loop(x, song, groove.window_bar, groove.window_bars, groove.n_bars)

    def beat_under(self, song, groove):
        return self.under(song, groove)

    def song_map(self, audio, vocals, bars, **kw):
        self.mapped.append(kw)
        return dict(self.map)

    def transcribe(self, path, **kw):
        self.transcribed += 1
        return {"words": [{"start": 0.0, "end": 0.5, "word": "la", "p": 1.0}]}

    def stem_gain(self, mix, stems):
        return 1.0

    def residue_db(self, audio, vocals, rate):
        return self.residue(float(audio[len(audio) // 2, 0]))

    voice_left = residue_db

    def measure(self, audio, *, bpm, beat1_s, intro_bars, rate, drums=None):
        self.measured.append(audio if isinstance(audio, str) else "array")
        if drums is not None:
            self.drum_call = (bpm, beat1_s, intro_bars)
        return {"drift_ms": 1.0, "source": "file" if drums is None else "drums"}

    def verdict(self, m):
        failed, unjudged = self.grid(*self.last) if self.last else ([], [])
        if m["source"] == "drums":
            failed, unjudged = self.drift
        return [Check(n, n not in failed, None if n in unjudged else 20.0, 12.0,
                      f"Not judged: {n}." if n in unjudged else f"{n} is wrong")
                for n in ("grid_drift", "grid_offset", "grid_switch")]

    def picture(self, m, audio, out_png, title=None, *, rate):
        out_png.write_bytes(b"png")
        return out_png

    def verify(self, path, *, bpm, intro_bars, out_dir, **kw):
        self.kwargs = kw
        answer = self.ears[min(self.heard, len(self.ears) - 1)]
        self.heard += 1
        return answer


@pytest.fixture
def stubs(monkeypatch):
    s = Stubs()
    names = {
        "one_tempo": ("remake",),
        "bar_mend": ("remake_mended",),
        "groove_loop": ("build", "render_loop", "choose_entry", "render_like", "beat_under", "sung_between", "voice_left"),
        "beat_layer": ("needs", "reinforce", "make_beat"),
        "groove_finish": ("finish",),
        "file_check": ("check",),
        "grid_view": ("measure", "verdict", "picture"),
        "stem_clean": ("clean_instrumental", "residue_db", "stem_gain"),
        "song_map": ("song_map",),
        "lyrics": ("transcribe",),
        "ear_audit": ("verify",),
    }
    for module, funcs in names.items():
        stub = types.ModuleType(f"djai.lean.{module}")
        for f in funcs:
            setattr(stub, f, getattr(s, f))
        monkeypatch.setitem(sys.modules, f"djai.lean.{module}", stub)
        monkeypatch.setattr(djai.lean, module, stub, raising=False)          # ``from . import x`` reads this
    sys.modules["djai.lean.ear_audit"].is_fault = is_fault
    # the sheet's reading of bars off on the finished file: it pulls the bar readers, which the stubbed stages cannot serve
    sheet = types.ModuleType("djai.lean.song_check.sheet")
    sheet.bars_off_check = lambda rep, track=None: {"name": "bars_off", "passed": True, "value": 0, "limit": 0, "judged": True,
                                                    "advisory": True}
    monkeypatch.setitem(sys.modules, "djai.lean.song_check.sheet", sheet)
    return s


@pytest.fixture
def song(tmp_path):
    rng = np.random.default_rng(2)
    stems = tmp_path / "stems"
    stems.mkdir()
    x = (rng.standard_normal((RATE * 8, 2)) * 0.05).astype(np.float32)
    path = tmp_path / "09 - tune.wav"
    audio_io.save_wav(path, x)
    for name in STEMS:
        audio_io.save_wav(stems / f"{'melody' if name == 'other' else name}.wav", x / 4)
    return path, stems


def _run(song, tmp_path, **kw):
    path, stems = song
    kw.setdefault("owner_heard", True)          # synthetic audio and a fake ear; closed is in test_lean_owner_gate
    kw.setdefault("hear_rebuilds", True)
    kw.setdefault("four_parts", True)           # these folders hold the four parts only
    return groove_build.build_song(
        path,
        stems,
        tmp_path / "out",
        beats=(np.arange(16) * 0.5, np.arange(4) * 2.0),
        n_bars=2,
        **kw,
    )


def _outputs(tmp_path):
    return sorted(
        p.relative_to(tmp_path / "out").as_posix()
        for p in (tmp_path / "out").rglob("*.mp3")
    )


def test_ok_when_checks_pass_and_the_ear_hears_no_fault(stubs, song, tmp_path):
    rep = _run(song, tmp_path)
    assert (rep["status"], rep["reason"], rep["chosen"], rep["heard"]) == (
        "ok",
        None,
        "first",
        "heard_ok",
    )
    assert _outputs(tmp_path) == ["09 - tune.mp3"]
    assert [t["stage"] for t in rep["trace"]][:5] == [
        "load", "stem_level", "beats", "one_tempo", "song_drift",
    ]
    assert all({"seconds", "decision", "reason"} <= set(t) for t in rep["trace"])
    saved = json.loads(
        (tmp_path / "out" / "09 - tune_qa.json").read_text(encoding="utf-8")
    )
    assert saved["status"] == "ok" and set(stubs.kwargs) == {"vocals", "model", "ask"}
    assert groove_build.format_build(rep).startswith("09: ") and "tune" not in groove_build.format_build(rep)


def test_ladder_keeps_the_least_severe_attempt_and_says_why(stubs, song, tmp_path):
    # the first try also drifts; every later one is only unsteady
    stubs.failing = lambda shape, window: (["one_tempo", "intro_steady"] if (shape, window) == ("riser", (0, "mix"))
                                           else ["intro_steady"])
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok_with_issues" and rep["reason"] == "intro_steady is wrong"
    assert rep["chosen"] == "next_window"
    assert [a["label"] for a in rep["attempts"]] == ["first", "next_window", "straight", "added_beat"]


def test_ladder_skips_rungs_that_cannot_change_the_failure(stubs, song, tmp_path):
    stubs.failing = lambda shape, window: ["one_tempo"]
    assert [a["label"] for a in _run(song, tmp_path)["attempts"]] == ["first"]


def test_ladder_stops_at_the_first_clean_attempt(stubs, song, tmp_path):
    stubs.failing = lambda shape, window: [] if shape == "straight" else ["intro_steady"]
    rep = _run(song, tmp_path, debug=True)
    assert rep["status"] == "ok" and rep["chosen"] == "straight"
    assert (tmp_path / "out" / "09 - tune_debug" / "03_edit_straight.wav").exists()


def test_confirmed_fault_is_rebuilt_with_its_action(stubs, song, tmp_path):
    stubs.ears = [
        {
            "status": "heard_faults",
            "findings": [{"action": "clean_vocal", "why": "a voice", "at_s": 1.5}],
        },
        {"status": "heard_ok", "findings": []},
    ]
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok" and rep["chosen"] == "listen1_clean_vocal"
    assert (rep["groove"]["window_bar"], rep["source"]) == (0, "stems")
    assert [h["status"] for h in rep["listening"]] == ["heard_faults", "heard_ok"]
    assert _outputs(tmp_path) == ["09 - tune.mp3"]


def test_the_deciding_step_swaps_a_version_a_dj_would_refuse(stubs, song, tmp_path, monkeypatch):
    from djai.lean import decide
    said = iter([(False, [{"bar": 2, "severity": 5, "kind": "cut_phrase", "what": "cut"}]), (True, [])])
    heard = []

    def hear(attempt):
        heard.append(attempt["label"])
        plays, problems = next(said)
        return decide.opinion({"play_it": plays, "problems": problems, "bars": ["1: drums"]})

    def rank(question):
        raise decide.NotHeard("no credit")                           # the fixed table then picks

    def compare(one, two):                                           # the new version wins in both orders
        heard.append(f"{one['label']}|{two['label']}")
        return decide.Choice("2" if one["label"] == "first" else "1")

    monkeypatch.setattr(groove_build, "hear_edit", hear)
    monkeypatch.setattr(groove_build, "rank_actions", rank)
    monkeypatch.setattr(groove_build, "compare_edits", compare)
    waiting = _run(song, tmp_path, decide=True, owner_heard=False, hear_rebuilds=False)    # no audio goes out
    assert heard == [] and waiting["decision"]["outcome"] == "not_heard" and waiting["chosen"] == "first"
    assert "waiting for the owner" in waiting["decision"]["reason"]
    assert (waiting["deliver"], waiting["deliver_reason"]) == ("ok_with_note", "not heard: waiting for the owner")
    report = _run(song, tmp_path, decide=True, hear_rebuilds=False)   # his build is heard, no new version of it
    assert heard == ["first"] and report["decision"]["outcome"] == "undecided" and report["chosen"] == "first"
    assert "new versions wait for the owner" in report["decision"]["reason"]
    heard.clear()
    said = iter([(False, [{"bar": 2, "severity": 5, "kind": "cut_phrase", "what": "cut"}]), (True, [])])
    rep = _run(song, tmp_path, decide=True, owner_heard=True, hear_rebuilds=True)
    assert heard == ["first", "first|decide1_try_next_window", "decide1_try_next_window|first"]
    assert ["first", "decide1_try_next_window"] == [s["version"] for s in rep["decision"]["steps"]]
    assert (rep["chosen"], rep["decision"]["outcome"], rep["status"]) == ("decide1_try_next_window", "replaced", "ok")
    assert rep["deliver"] == "ok" and rep["decision"]["ranking"]["source"] == "table"
    plain = _run(song, tmp_path)
    assert not {"decision", "deliver", "deliver_reason"} & set(plain)  # off unless asked


def test_the_ear_is_sent_the_intro_and_a_whole_phrase_and_a_refused_call_is_not_an_opinion(monkeypatch, tmp_path):
    from djai.lean import decide, intro_ear, listen_api
    listener = intro_fakes.install(monkeypatch, intro_fakes.Listener(
        lambda prompt: {"play_it": True, "problems": [], "bars": ["1"]}))
    edit = types.SimpleNamespace(audio=np.zeros((RATE * 40, 2), np.float32), rate=RATE, beat0=RATE // 10,
                                 entry=RATE // 10 + RATE * 16, bpm=120.0, intro_bars=8)
    with intro_ear.opened(intro_ear.Door(tmp_path, "k", "01", **intro_fakes.CAPS)):
        said = groove_build.hear_edit({"edit": edit})
        assert said.plays and said.usage["calls"] == 1 and said.usage["cost_usd"] > 0
        assert listener.calls[0][0] == pytest.approx(32, rel=0.01)                  # 16 bars of 2 s

        def refuse(*a):
            raise listen_api.ListenerOff("no credit")

        listener.hear = refuse
        edit.audio = edit.audio + 0.1                                             # another file: not kept
        with pytest.raises(decide.NotHeard, match="no credit"):
            groove_build.hear_edit({"edit": edit})


def test_at_most_one_more_listen_and_the_fault_stays_in_the_reason(stubs, song, tmp_path):
    stubs.ears = [{"status": "heard_faults", "findings": [{"action": "try_next_window", "what": "a voice", "at_s": 1.5}]}]
    rep = _run(song, tmp_path)
    assert stubs.heard == 2 and len(rep["listening"]) == 2
    assert rep["status"] == "ok_with_issues" and "heard: a voice at 1.50 s" in rep["reason"]
    assert len(_outputs(tmp_path)) == 1


def test_cost_and_calls_are_summed_over_the_track(stubs, song, tmp_path):
    stubs.ears = [{"status": "heard_faults", "findings": [{"action": "straight_shape"}], "calls": 3, "cost_usd": 0.0021},
                  {"status": "heard_ok", "findings": [], "calls": 1, "cost_usd": 0.0007}]
    rep = _run(song, tmp_path)
    assert rep["listening_total"] == {"verify_calls": 2, "calls": 4, "cost_usd": 0.0028}


def test_level_action_changes_the_intro_and_not_the_song(stubs, song, tmp_path):
    stubs.ears = [
        {
            "status": "heard_faults",
            "findings": [{"action": "level_up", "why": "quiet"}],
        },
        {"status": "heard_ok", "findings": []},
    ]
    rep = _run(song, tmp_path)
    assert rep["finish"]["level_nudge_db"] == groove_build.LEVEL_STEP_DB


def test_not_heard_is_not_asked_again_and_is_delivered_with_the_reason(stubs, song, tmp_path):
    stubs.ears = [{"status": "not_heard", "reason": "the request timed out", "findings": [], "calls": 1, "cost_usd": None}]
    rep = _run(song, tmp_path)
    assert stubs.heard == 1 and rep["status"] == "ok_with_issues" and rep["heard"] == "not_heard"
    assert "the request timed out" in rep["reason"] and _outputs(tmp_path) == ["09 - tune.mp3"]
    assert rep["listening_total"] == {"verify_calls": 1, "calls": 1, "cost_usd": 0.0}


def test_listening_off_is_never_a_silent_pass(stubs, song, tmp_path):
    rep = _run(song, tmp_path, listen=False)
    assert (
        stubs.heard == 0
        and rep["status"] == "ok_with_issues"
        and "switched off" in rep["reason"]
    )


@pytest.mark.parametrize("reason", ["listening is switched off (DJAI_EAR_AUDIT=0)",
                                    "the account has no credit (HTTP 402)"])
def test_the_reason_a_file_was_not_heard_is_kept(stubs, song, tmp_path, reason):
    stubs.ears = [{"status": "not_heard", "reason": reason, "findings": []}]
    rep = _run(song, tmp_path)
    assert stubs.heard == 1 and rep["status"] == "ok_with_issues" and reason in rep["reason"]
    assert "internal_errors" not in rep


def test_retime_tries_another_window_then_says_it_stays_off_beat(stubs, song, tmp_path):
    stubs.ears = [{"status": "heard_faults", "findings": [{"action": "retime", "what": "a flam"}]}]
    rep = _run(song, tmp_path)
    assert [h["action"] for h in rep["listening"]] == [None, "retime"]
    assert "heard: a flam" in rep["reason"] and "still off the beat after trying another loop window" in rep["reason"]


def test_vocal_track_lines_up_with_the_finished_file():
    from djai.lean import groove_finish, groove_loop

    rng = np.random.default_rng(3)
    x = (rng.standard_normal((RATE * 16, 2)) * 0.03).astype(np.float32)          # the mix IS the vocal
    silent = np.zeros_like(x)
    song = Song(x, {"drums": silent, "bass": silent, "other": silent, "vocals": x}, BPM, 0, 8, RATE, {})
    loop = groove_loop.render_loop(x, song, 1, 2, 4)
    groove = Groove(loop, 4, 4, "mix", 1, 2, {"rest": loop}, {"segments": [[1, 2, "mix"], [1, 2, "mix"]]})
    edit = groove_finish.finish(groove, song, shape="straight")
    track = groove_build.vocal_track(song, groove, edit, -2.0)
    assert track.shape == edit.audio.shape
    want = edit.audio * 10 ** (-2.0 / 20)
    for a, b in ((0, 441), (RATE, edit.entry - RATE), (edit.entry, len(edit.audio))):
        assert np.allclose(track[a:b], want[a:b], atol=2e-3), (a, b)
    groove.layers, groove.window_bar = {}, None                                   # a made beat has no voice
    assert not groove_build.vocal_track(song, groove, edit, 0.0)[:edit.entry].any()


@pytest.mark.parametrize("raised", [True, False])
def test_a_broken_listener_is_an_internal_error(stubs, song, tmp_path, raised):
    calls = []

    def broken(path, **kw):
        calls.append(kw)
        if raised:
            raise TypeError("unexpected keyword")
        return {"status": "not_heard", "reason": "the audit itself failed (TypeError)", "findings": []}

    sys.modules["djai.lean.ear_audit"].verify = broken
    rep = _run(song, tmp_path)
    assert len(calls) == 1 and set(calls[0]) == {"bpm", "intro_bars", "out_dir", "vocals", "model", "ask"}
    assert rep["status"] == "ok_with_issues" and "TypeError" in rep["internal_errors"][0]
    assert "internal error in the listener" in rep["reason"] and _outputs(tmp_path) == ["09 - tune.mp3"]
    assert any(t["decision"] == "internal_error" for t in rep["trace"])


def test_low_tempo_confidence_is_never_ok(stubs, song, tmp_path):
    stubs.confidence = {"confidence": "low", "reasons": ["the downbeat votes are split"]}
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok_with_issues" and "the downbeat votes are split" in rep["reason"]


def test_a_loop_of_stems_is_cleaned_and_a_loop_of_the_mix_is_not(stubs, song, tmp_path):
    stubs.ears = [{"status": "heard_faults", "findings": [{"action": "clean_vocal", "what": "a voice"}]},
                  {"status": "heard_ok", "findings": []}]
    rep = _run(song, tmp_path)
    assert len(stubs.cleaned) == 1 and rep["groove"]["stem_clean"] == {"residue_db": -30.0}
    assert [t["decision"] for t in rep["trace"] if t["stage"] == "stem_clean"] == ["cleaned"]


def test_leftover_vocal_fails_a_check_and_a_cleaner_attempt_wins(stubs, song, tmp_path):
    stubs.residue = lambda level: -6.0
    rep = _run(song, tmp_path)
    assert rep["attempts"][0]["failed"] == ["intro_vocal"]
    assert "made_beat" not in [a["label"] for a in rep["attempts"]]     # a usable groove is never swapped for a made one
    assert rep["source"] != "beat"


def test_leftover_vocal_that_stays_is_named(stubs, song, tmp_path):
    stubs.residue = lambda level: -6.0
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok_with_issues" and "6 dB under the groove at bar 1" in rep["reason"]
    assert any(c["name"] == "intro_vocal" and not c["passed"] for c in rep["checks"])


def test_the_mp3_is_measured_and_the_picture_saved_beside_the_report(stubs, song, tmp_path):
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok" and stubs.measured[-1].endswith("09 - tune.mp3")
    assert rep["grid_picture"].endswith("09 - tune_grid.png") and (tmp_path / "out" / "09 - tune_grid.png").exists()
    names = [c["name"] for c in rep["checks"]]
    assert {"grid_drift", "grid_offset", "grid_switch", "intro_vocal", "instrumental_start", "song_drift"} <= set(names)


def test_a_check_that_was_not_judged_is_never_a_pass(stubs, song, tmp_path):
    stubs.grid = lambda shape, window: ([], ["grid_drift"])
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok_with_issues" and "grid_drift was not judged" in rep["reason"]
    assert [a["label"] for a in rep["attempts"]] == ["first"]
    assert next(c for c in rep["checks"] if c["name"] == "grid_drift")["judged"] is False


def test_drift_is_said_and_not_rebuilt(stubs, song, tmp_path):
    stubs.grid = lambda shape, window: (["grid_drift"], [])
    rep = _run(song, tmp_path)
    assert [a["label"] for a in rep["attempts"]] == ["first"] and stubs.heard == 1
    assert "grid_drift is wrong" in rep["reason"] and "a rebuild does not cure drift" in rep["reason"]


def test_a_step_at_the_switch_goes_up_the_ladder(stubs, song, tmp_path):
    stubs.grid = lambda shape, window: (["grid_switch"] if window == (0, "mix") else [], [])
    rep = _run(song, tmp_path)
    assert rep["chosen"] == "next_window" and rep["status"] == "ok"


def test_grid_errors_do_not_fail_the_song(stubs, song, tmp_path):
    def boom(*a, **k):
        raise OSError("disk")

    sys.modules["djai.lean.grid_view"].picture = boom
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok" and rep["grid_picture"] is None and any("no grid picture" in w for w in rep["warnings"])
    sys.modules["djai.lean.grid_view"].measure = boom
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok_with_issues" and "grid measurement failed" in rep["reason"]
    assert rep["output"] and _outputs(tmp_path) == ["09 - tune.mp3"]


def test_the_real_grid_view_on_synthetic_kicks(tmp_path):
    bar = 2 * RATE                                                               # 120 BPM
    x = np.zeros((32 * bar + RATE, 2), np.float32)
    t = np.arange(int(0.08 * RATE)) / RATE
    kick = (0.8 * np.sin(2 * np.pi * 60 * t) * np.exp(-t / 0.02)).astype(np.float32)[:, None]
    for i in range(128):
        start = 441 + i * RATE // 2
        x[start:start + len(kick)] += kick
    edit = Edit(x, BPM, 441, 441 + 8 * bar, 8)
    measured, checks = groove_build.grid_checks(x, edit)
    assert measured is not None and [c.name for c in checks] == list(groove_build.GRID_CHECKS)
    assert all(c.judged and c.passed for c in checks), [c.why for c in checks]
    audio_io.save_wav(tmp_path / "k.wav", x)
    warnings: list = []
    assert groove_build._grid_picture(measured, tmp_path / "k.wav", tmp_path / "g.png", edit, warnings), warnings
    assert (tmp_path / "g.png").stat().st_size > 10000
    short = Edit(x[:4 * RATE], BPM, 441, 2 * RATE, 1)
    assert not any(c.judged for c in groove_build.grid_checks(short.audio, short)[1])


def test_a_late_vocal_fails_without_a_rebuild(stubs, song, tmp_path):
    stubs.sung = 6.0                                        # 2 intro bars + 4 bars past the entry
    rep = _run(song, tmp_path)
    check = next(c for c in rep["checks"] if c["name"] == "instrumental_start")
    assert check["passed"] and check["value"] == 6.0                             # 6 bars is inside the limit
    stubs.sung = 16.0
    rep = _run(song, tmp_path)
    assert [a["label"] for a in rep["attempts"]] == ["first"] and rep["status"] == "ok_with_issues"
    assert "The file plays 16.0 bars before the singing starts (0:32)" in rep["reason"]


def test_a_song_without_vocals_is_not_judged_for_its_start(stubs, song, tmp_path):
    stubs.sung = None
    rep = _run(song, tmp_path)
    check = next(c for c in rep["checks"] if c["name"] == "instrumental_start")
    assert check["judged"] is False and "no sung phrase" in rep["reason"] and rep["status"] == "ok_with_issues"


def test_drift_in_the_song_drums_is_measured_on_their_own_timeline(stubs, song, tmp_path):
    stubs.drift = (["grid_drift"], [])
    rep = _run(song, tmp_path)
    assert stubs.drum_call == (BPM, 0.0, 0)
    assert rep["status"] == "ok_with_issues" and "In the song's own drums: grid_drift is wrong" in rep["reason"]
    assert "a rebuild does not cure drift" in rep["reason"] and [a["label"] for a in rep["attempts"]] == ["first"]


def test_the_real_song_drift_on_synthetic_drums():
    n = 32 * 2 * RATE
    drums = np.zeros((n, 2), np.float32)
    t = np.arange(int(0.08 * RATE)) / RATE
    kick = (0.8 * np.sin(2 * np.pi * 60 * t) * np.exp(-t / 0.02)).astype(np.float32)[:, None]
    for i in range(127):
        drums[i * RATE // 2:i * RATE // 2 + len(kick)] += kick
    stems = {s: drums if s == "drums" else np.zeros_like(drums) for s in STEMS}
    steady = groove_build.song_drift(Song(drums, stems, BPM, 0, 32, RATE, {}))
    assert steady.name == "song_drift" and steady.judged and steady.passed, steady.why
    silent = Song(drums, {**stems, "drums": np.zeros_like(drums)}, BPM, 0, 32, RATE, {})
    assert not groove_build.song_drift(silent).judged


def test_unusable_loop_gets_a_made_beat(stubs, song, tmp_path):
    stubs.usable = False
    rep = _run(song, tmp_path)
    assert rep["source"] == "beat" and rep["status"] == "ok"


def test_missing_stems_and_a_failing_stage_refuse_with_the_stage(stubs, song, tmp_path):
    path, stems = song
    rep = groove_build.build_song(path, tmp_path / "nowhere", tmp_path / "a")
    assert rep["status"] == "refused" and rep["reason"].startswith("no_stems")

    def boom(*a, **k):
        raise ValueError("boom")

    sys.modules["djai.lean.one_tempo"].remake = boom
    rep = _run(song, tmp_path)
    assert (
        rep["status"] == "refused"
        and rep["reason"] == "error in one_tempo: ValueError: boom"
    )
    assert (tmp_path / "out" / "09 - tune_qa.json").exists()


def test_cli_engine_defaults_to_v2_and_runs_groove_on_request(
    monkeypatch, capsys, tmp_path
):
    from djai.lean import cli

    monkeypatch.setattr(
        groove_build,
        "build_song",
        lambda song, stems, out, **_: {
            "song": song.name,
            "status": "refused",
            "reason": "stub",
        },
    )
    cli.main(
        [
            "intros",
            "build",
            "a.wav",
            "--stems",
            str(tmp_path),
            "--out",
            str(tmp_path),
            "--engine",
            "groove",
        ]
    )
    assert f"{intro_label.label('a.wav')}: REFUSED stub" in capsys.readouterr().out


def test_reinforce_that_adds_nothing_keeps_the_songs_own_groove(stubs, song, tmp_path):
    beat = sys.modules["djai.lean.beat_layer"]
    beat.reinforce = lambda groove, song, **k: replace(groove, report={**groove.report, "beat_layer": {"added": False}})

    def never(*a, **k):
        raise AssertionError("a made beat replaced the song's own groove")

    beat.make_beat = never
    stubs.need = "reinforce"
    stubs.failing = lambda shape, window: ["intro_level"]
    rep = _run(song, tmp_path)
    assert rep["source"] != "beat" and not any("never" in str(t) or "made a beat" in str(t) for t in rep["trace"])
    assert all(t["decision"] != "failed" for t in rep["trace"] if t["stage"] == "beat_layer")


def test_a_later_window_is_never_swapped_for_a_made_beat(stubs):
    loop = Groove(np.zeros((8, 2), np.float32), 2, 0, "mix", 0, 2, {}, {"usable": True})
    stubs.need = "beat"
    assert groove_build._with_beat(None, loop, [], 0, swap=False) is loop


def test_tags_reach_beat_layer_and_its_warning_reaches_the_report(stubs, song, tmp_path, monkeypatch):
    seen = {}
    beat = sys.modules["djai.lean.beat_layer"]

    def make(s, n_bars, *, seed=0):
        seen.update(s.report)
        return {"audio": stubs._audio(s, n_bars, 0.1), "layers": {}, "report": {"warnings": ["neutral pulse used"]}}

    beat.make_beat = make
    stubs.need = "beat"
    monkeypatch.setattr(groove_build._module("groove_export"), "read_tags",
                        lambda path: {"title": "t", "artist": "a", "language": "ara", "cover": False})
    rep = _run(song, tmp_path)
    assert (seen["title"], seen["artist"], seen["language"]) == ("t", "a", "ar") and "genre" not in seen
    assert rep["source"] == "beat" and "beat_layer: neutral pulse used" in rep["warnings"]


def test_the_original_is_never_overwritten_whatever_its_path_is_spelled_like(stubs, tmp_path, song, monkeypatch):
    path, stems = song
    out = tmp_path / "out"
    out.mkdir()
    original = tmp_path / "09 - tune.mp3"
    audio_io.save_wav(tmp_path / "x.wav", audio_io.load(path, RATE))
    original.write_bytes((tmp_path / "x.wav").read_bytes())
    (out / "09 - tune.mp3").hardlink_to(original)        # the same file under another name, as a case-blind disk gives
    before = original.read_bytes()
    rep = _run((original, stems), tmp_path)
    assert rep["status"] != "refused" and original.read_bytes() == before
    assert (out / "09 - tune (Intro).mp3").exists()


def test_tag_hints_leave_out_what_is_missing(tmp_path, monkeypatch):
    export = groove_build._module("groove_export")
    monkeypatch.setattr(export, "read_tags", lambda path: {"language": "und", "cover": False})
    warnings = []
    assert groove_build.tag_hints(tmp_path / "x.mp3", warnings) == {} and not warnings


def _quiet_stems(scale: float, noise: float = 0.0):
    rng = np.random.default_rng(1)
    parts = {name: rng.normal(0, 0.05, (RATE * 4, 2)).astype(np.float32) for name in STEMS}
    mix = sum(parts.values())
    stems = {name: x * np.float32(scale) for name, x in parts.items()}
    stems["other"] = stems["other"] + rng.normal(0, noise, mix.shape).astype(np.float32)
    return mix, stems


def test_quiet_stems_are_levelled_once_and_the_later_stages_see_no_gain():
    mix, stems = _quiet_stems(10 ** (-3.3 / 20))
    trace, warnings = [], []
    levelled = groove_build.level_stems(mix, stems, trace, warnings)
    assert trace[0]["stage"] == "stem_level" and trace[0]["decision"] == "+3.30 dB" and not warnings
    assert abs(groove_build._module("stem_clean").stem_gain(mix, levelled) - 1.0) < 1e-3
    loop = groove_build._module("groove_loop")
    _, again, miss = loop.match_stems(Song(mix, levelled, BPM, 0, 2, RATE, {}))
    assert abs(again - 1.0) < 1e-3 and miss < -80


@pytest.mark.parametrize("scale,noise", [(0.3, 0.0), (1.0, 0.02)])
def test_an_absurd_stem_fit_is_refused(scale, noise):
    mix, stems = _quiet_stems(scale, noise)
    trace, warnings = [], []
    assert groove_build.level_stems(mix, stems, trace, warnings) is stems
    assert trace[0]["decision"] == "not applied" and "stems left at their own level" in warnings[0]


def test_a_neutral_pulse_is_never_a_clean_ok(stubs, song, tmp_path):
    beat = sys.modules["djai.lean.beat_layer"]
    beat.make_beat = lambda s, n_bars, *, seed=0: {
        "audio": stubs._audio(s, n_bars, 0.1), "layers": {}, "report": {"pattern": "genre:neutral"}}
    stubs.need = "beat"
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok_with_issues" and "neutral pulse" in rep["reason"]


def test_a_crashed_loop_falls_back_to_a_made_beat_and_says_why(stubs, song, tmp_path):
    def broken(*a, **k):
        raise RuntimeError("no loop today")

    sys.modules["djai.lean.groove_loop"].build = broken
    rep = _run(song, tmp_path)
    assert rep["source"] == "beat" and rep["status"] == "ok_with_issues"
    assert "no loop today" in rep["reason"] and "made beat" in rep["reason"]


def load_mix(song_path):
    return groove_build.audio_io.load(song_path)


def test_the_beat_under_is_laid_once_and_replaces_the_older_layer(stubs, song, tmp_path):
    def under(song, groove):
        return {"intro": np.full_like(groove.audio, 0.05), "song": np.full_like(song.mix, 0.05),
                "report": {"runs": [{"bars": [2, 3], "source": "own"}]}}

    stubs.under, stubs.extra, stubs.need = under, {"needs_beat_bars": [0], "verse_needs_beat_bars": [2]}, "reinforce"
    seen = {}
    finish = sys.modules["djai.lean.groove_finish"].finish

    def spy(groove, heard, **kw):
        line = heard.at(2)
        added = heard.mix[:, 0] - song_mix[:, 0]
        seen.update(intro=float(groove.audio[100, 0]), well_before=float(np.abs(added[: line - RATE // 10]).max()),
                    before=float(added[line - 1]), after=float(added[line]))
        return finish(groove, heard, **kw)

    song_mix = load_mix(song[0])
    sys.modules["djai.lean.groove_finish"].finish = spy
    stubs.failing = lambda shape, window: ["intro_level"]
    rep = _run(song, tmp_path)
    assert seen["intro"] == pytest.approx(0.15) and seen["well_before"] == pytest.approx(0.0, abs=1e-6)
    assert seen["before"] == pytest.approx(0.05, abs=1e-6)                     # it is under way at the bar line
    assert seen["after"] == pytest.approx(0.05, abs=1e-6)                      # once, however many attempts
    assert rep["beat_added"] == "under bars 2-3 (own)" and rep["source"] != "stems+beat"
    assert "added_beat" not in [a["label"] for a in rep["attempts"]]


def test_the_beat_under_the_song_does_not_jump_in_at_the_entrys_bar_line():
    at, reach = 2 * RATE, int(groove_build.BEAT_ACROSS_S * RATE)
    n = np.arange(4 * RATE)
    bed = 0.02 * np.sin(2 * np.pi * 220 * n / RATE)
    since = np.maximum(n - (at - int(0.004 * RATE)), 0) / RATE     # a kick that starts 4 ms before its bar line
    hit = 0.6 * np.sin(0.5 * np.pi * np.minimum(since / 0.004, 1.0)) ** 2 * np.exp(-since / 0.08) * np.cos(2 * np.pi * 60 * since)
    layer = np.repeat(hit[:, None], 2, axis=1).astype(np.float32)

    after = groove_build.beat_from_entry(layer, at, RATE)
    assert np.array_equal(after[at - reach :], layer[at - reach :])               # the hit is whole
    assert not after[: at - reach - int(groove_build.BEAT_FADE_S * RATE)].any()   # and the rest before is not added

    cut = layer.copy()
    cut[:at] = 0.0

    def spike(beat):
        return file_check.bar_line_spike(bed + beat[:, 0], RATE, at)

    assert spike(cut) > file_check.SEAM_FLOOR > spike(after)
    assert spike(after) == pytest.approx(spike(layer), rel=0.05)


def test_the_beat_from_the_entry_works_at_the_start_of_the_song():
    layer = np.ones((RATE, 2), np.float32)
    assert np.array_equal(groove_build.beat_from_entry(layer, 0, RATE), layer)
    assert np.array_equal(groove_build.beat_from_entry(layer, 100, RATE), layer)


def test_a_continuous_intro_warns_on_the_phrase_and_is_not_reshaped(stubs, song, tmp_path):
    stubs.extra = {"continuous": True, "pickup_in_audio_beats": 1.0}
    stubs.need = "beat"
    stubs.failing = lambda shape, window: ["intro_phrase"]
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok" and rep["source"] != "beat"
    assert any(w.startswith("Warning:") for w in rep["warnings"])
    assert "straight" not in [a["label"] for a in rep["attempts"]]


def test_the_phrase_check_still_fails_a_looped_intro(stubs, song, tmp_path):
    stubs.failing = lambda shape, window: ["intro_phrase"]
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok_with_issues" and "intro_phrase" in rep["attempts"][0]["failed"]


def test_words_are_cached_and_a_failed_map_is_not_an_error(stubs, song, tmp_path):
    _run(song, tmp_path)
    _run(song, tmp_path)
    assert stubs.transcribed == 1 and len(stubs.mapped) == 2 and stubs.mapped[0]["words"][0]["word"] == "la"
    assert not list((tmp_path / "out").rglob("mix.wav"))

    def broken(*a, **k):
        raise RuntimeError("no map")

    sys.modules["djai.lean.song_map"].song_map = broken
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok" and "no section map: RuntimeError" in rep["warnings"]
    assert rep["entry_source"] == "first sustained sung phrase"


def test_voice_without_words_is_found_and_words_are_not_gaps():
    rate = 8000
    x = np.zeros((40 * rate, 2), np.float32)
    tone = np.sin(2 * np.pi * 220 * np.arange(len(x)) / rate).astype(np.float32)[:, None]
    x[8 * rate:16 * rate] = 0.05 * tone[8 * rate:16 * rate]          # soft singing, no words
    x[20 * rate:30 * rate] = 0.3 * tone[20 * rate:30 * rate]         # heard
    words = [{"start": t, "end": t + 0.9} for t in range(20, 30)]
    assert groove_build.voiced_gaps(x, rate, words, 35.0) == [(8.0, 16.0)]
    assert groove_build.voiced_gaps(x, rate, words, 6.0) == []


def test_gap_words_are_shifted_to_their_place_and_cached(stubs, tmp_path):
    calls = []

    def transcribe(path, model_size):
        calls.append(path)
        return {"words": [{"start": 1.0, "end": 1.5, "word": "softly", "p": 0.9}]}

    sys.modules["djai.lean.lyrics"].transcribe = transcribe
    x = np.full((20 * 8000, 2), 0.01, np.float32)
    for _ in range(2):
        words = groove_build.gap_words(x, 8000, [(8.0, 16.0)], tmp_path, "d", [])
        assert words[0]["start"] == pytest.approx(8.7)
    assert len(calls) == 1



def _long_song(music=lambda k: 0.1, voice=lambda k: 0.0, bars=40, rate=8000):
    """``bars`` bars of 2 s; drums, bass and other at ``music(k)``, the vocals at ``voice(k)``."""
    n = 2 * rate
    tone = np.sin(2 * np.pi * 220 * np.arange(n) / rate).astype(np.float32)[:, None].repeat(2, axis=1)
    part = {name: np.concatenate([tone * (voice(k) if name == "vocals" else music(k)) for k in range(bars)])
            for name in STEMS}
    return Song(sum(part.values()), part, 120.0, 0, bars, rate, {})


def _line(at, words=4, tokens=4, heard=True):
    return {"s": 2.0 * at, "at": at, "words": words, "tokens": tokens, "heard": heard}


@pytest.mark.parametrize("at,agreeing,used", [
    (17.42, (3, 18), 18), (17.42, (3, None), 17), (79.42, (6, 76), 79), (61.89, (29, 55), 62), (5.45, (6, 5), 6),
    (7.34, (8, 8), 7), (28.18, (11, None), 28)])
def test_the_entry_bar_of_a_lyric_line(stubs, at, agreeing, used):
    assert groove_build.line_entry(at, *agreeing) == used


def test_the_first_real_line_skips_calls_two_worders_and_silent_places():
    song = _long_song(voice=lambda k: 0.2 if k >= 10 else 0.0)
    lines = [_line(2, words=0), _line(4, heard=False), _line(6, heard=False),      # names, then nobody sings there
             _line(10, words=2, tokens=2), _line(11, heard=False), _line(12, heard=False)]
    found = groove_build.first_real_line(lines, song.stems["vocals"], song.rate)
    assert found["at"] == 11
    assert groove_build.first_real_line(lines[:3], song.stems["vocals"], song.rate) is None
    called = [_line(12), _line(13, words=0), _line(14, words=0), _line(15)]
    assert groove_build.first_real_line(called, song.stems["vocals"], song.rate)["at"] == 12
    called[0]["heard"] = False                                                     # unheard, with shouting after it
    assert groove_build.first_real_line(called, song.stems["vocals"], song.rate) is None


def _decide(stubs, detector, **section):
    stubs.sung = float(detector)
    sys.modules["djai.lean.groove_loop"].choose_entry = lambda song, *, verse_bar=None: {
        "entry_bar": detector, "vocal_onset_bar": float(detector)}
    song = _long_song(voice=lambda k: 0.2)
    groove_build._decide_entry(song, {"source": "lyrics+words", **section})
    return song.report


FIT = {"offset_s": 3.0, "agreeing": 9, "matched": 10}


@pytest.mark.parametrize("detector,at,used", [(3, 28.1, 28), (15, 8.0, 8), (0, 1.6, 0), (0, 9.2, 9)])
def test_the_fitted_first_line_decides_earlier_or_later(stubs, detector, at, used):
    report = _decide(stubs, detector, fit=FIT, timed_lines=[_line(at), _line(at + 2)], verse1_bar=20,
                     verse1_confidence=0.9)
    table = report["entry_table"]
    assert table["used"] == used and table["offset_s"] == 3.0 and table["detector"] == detector
    assert report.get("verse_bar", detector) == used


def test_without_a_fit_the_detector_decides_unless_a_line_is_heard_before_it(stubs):
    assert _decide(stubs, 7, verse1_bar=20, verse1_confidence=0.9)["entry_table"]["used"] == 7
    early = _decide(stubs, 7, first_line={"at": 4.1, "s": 8.2})
    assert early["entry_table"]["used"] == 4 and early["first_real"]["at"] == 4.1
    assert _decide(stubs, 7, first_line={"at": 12.0, "s": 24.0})["entry_table"]["used"] == 7


def _words_in(bar, count):
    return [[2.0 * bar + 0.1 * i, 2.0 * bar + 0.1 * i + 0.05] for i in range(count)]


def test_a_scene_is_much_talk_or_a_long_voice_over_missing_music(stubs, monkeypatch):
    states = ["none"] * 12 + ["full"] * 28
    monkeypatch.setattr(sys.modules["djai.lean.beat_layer"], "drum_states", lambda song: states, raising=False)
    music = _long_song()
    assert groove_build.scene_end(music, {"unmatched_words": _words_in(5, 14)}, 20) is None
    assert groove_build.scene_end(music, {"unmatched_words": _words_in(5, 16)}, 20) == 6
    called = {"unmatched_words": _words_in(5, 16) + _words_in(15, 3)}          # names over the full groove
    assert groove_build.scene_end(music, called, 20) == 6
    assert groove_build.scene_end(music, {"unmatched_words": None}, 20) is None
    quiet = _long_song(music=lambda k: 0.001 if k < 8 else 0.1, voice=lambda k: 0.1 if k < 8 else 0.0)
    assert groove_build.scene_end(quiet, {"unmatched_words": []}, 20) == 8
    hummed = _long_song(voice=lambda k: 0.1 if k < 8 else 0.0)                 # wordless singing over the music
    assert groove_build.scene_end(hummed, {"unmatched_words": []}, 20) is None


def test_the_real_opening_needs_eight_bars_of_drums_after_the_scene(stubs, monkeypatch):
    states = ["none"] * 12 + ["full"] * 12
    monkeypatch.setattr(sys.modules["djai.lean.beat_layer"], "drum_states", lambda song: states, raising=False)
    assert groove_build.own_opening(None, 20, 11)
    assert not groove_build.own_opening(None, 20, 13)          # the scene runs into the eight bars
    assert not groove_build.own_opening(None, 18, 4)           # the drums have not started
    assert not groove_build.own_opening(None, 6, 0)


def test_a_lyric_line_left_before_the_entry_fails_the_file(stubs):
    song = _long_song(bars=8)
    song.report["first_real"] = {"at": 1.0, "s": 2.0}
    groove = Groove(song.mix[:100], 2, 3, "mix", 0, 2, {}, {})
    edit = types.SimpleNamespace()
    check = groove_build.lyric_check(song, groove, edit)
    assert not check.passed and check.value == 1.0 and "bar 1" in check.why
    groove.entry_bar = 1
    assert groove_build.lyric_check(song, groove, edit).passed


@pytest.mark.parametrize("real_opening,start", [(False, 1), (True, 0)])
def test_after_a_scene_groove_loop_is_told_where_the_songs_own_opening_starts(stubs, song, tmp_path, monkeypatch,
                                                                              real_opening, start):
    loops = sys.modules["djai.lean.groove_loop"]
    stubs.map = {"source": "lyrics+words", "unmatched_words": []}
    loops.choose_entry = lambda song, *, verse_bar=None: {"entry_bar": 1, "vocal_onset_bar": 1.0}
    monkeypatch.setattr(groove_build, "scene_end", lambda *a: 0)
    monkeypatch.setattr(groove_build, "own_opening", lambda *a: real_opening)
    asked = []
    build = loops.build

    def spy(song, *, n_bars=8, window=None, verse_bar=None, opening_from=None):
        asked.append((verse_bar, opening_from))
        return build(song, n_bars=n_bars, window=window, verse_bar=verse_bar)

    loops.build = spy
    rep = _run(song, tmp_path)
    assert asked[0] == (1, start)
    assert rep["finish"]["shape"] == ("straight" if not real_opening else rep["finish"]["shape"])


@pytest.mark.parametrize("scene,held,onset", [(None, 8.0, 8.0), (None, None, 9.5), ({"end_bar": 7}, 8.0, 9.5)])
def test_the_singing_starts_where_the_voice_is_held_unless_a_scene_was_there(stubs, scene, held, onset):
    sys.modules["djai.lean.groove_loop"].held_voice = lambda song, bar, until, pickup: held
    song = _long_song()
    song.report.update(first_real={"at": 9.5, "s": 19.0}, scene=scene)
    assert groove_build.sung_from(song, types.SimpleNamespace(entry_bar=8, report={}), None) == (True, onset)


def _loop(total, missing=0.0, source="stems", cropped=False, phrase_ok=True, level_ok=True):
    return {"total": total, "parts": {"missing": missing}, "source": source, "cropped": cropped,
            "phrase_ok": phrase_ok, "level_ok": level_ok}


def test_only_a_loop_as_good_on_every_count_replaces_one_for_its_chord_phrase(stubs):
    sys.modules["djai.lean.groove_loop"].SPARSE_BADNESS = 25.0
    good = _loop(9.0, missing=0.2)
    worse = [_loop(12.0), _loop(9.0, cropped=True), _loop(9.0, phrase_ok=False), _loop(9.0, level_ok=False),
             _loop(9.0, missing=30.0)]
    assert groove_build.loops_no_worse([_loop(10.0), *worse, good]) == [good]
    assert groove_build.loops_no_worse([_loop(10.0, source="mix"), good]) == []     # a voice would have to be removed
    assert groove_build.loops_no_worse([]) == []


@pytest.mark.parametrize("by_drums, picked", [({"b"}, "b"), (set(), "a")])
def test_a_loop_whose_drums_show_beat_1_goes_before_one_only_the_bass_vouches_for(stubs, monkeypatch, by_drums, picked):
    monkeypatch.setattr(groove_build, "loops_no_worse", lambda candidates: ["a", "b"])
    monkeypatch.setattr(groove_build, "_window_groove", lambda song, loop, c: c)
    monkeypatch.setattr(groove_build, "_file_passes", lambda song, again, bass: bass or again in by_drums)
    monkeypatch.setattr(groove_build, "_cleaned", lambda song, again, trace: again)
    monkeypatch.setattr(groove_build, "_with_beat", lambda song, again, *a, **k: again)
    groove = Groove(np.zeros((8, 2), np.float32), 8, 8, "stems", 0, 8, {}, {"tier": "d", "candidates": []})
    rungs = {r[0]: r[1] for r in groove_build.ladder(None, groove, groove, [], 0)}
    assert rungs["in_step"]() == picked


@pytest.mark.parametrize("residue,offered", [(-10.0, True), (-30.0, False)])
def test_a_leftover_voice_in_the_own_opening_offers_a_rung_without_it(stubs, monkeypatch, residue, offered):
    monkeypatch.setattr(groove_build, "_vocal_residues", lambda song, groove: [-60.0, residue])
    report = {"continuous": True, "tier": "o", "segments": [[0, 8, "lead"]]}
    groove = Groove(np.zeros((8, 2), np.float32), 8, 8, "mix", 0, 8, {}, report)
    labels = [r[0] for r in groove_build.ladder(None, groove, groove, [], 0)]
    assert ("unvoiced" in labels) is offered


def test_every_intro_is_offered_room_in_its_melody_before_it_is_finished(stubs, song, tmp_path):
    rep = _run(song, tmp_path)
    stages = [t["stage"] for t in rep["trace"]]
    assert stages.index("melody_room:first") < stages.index("groove_finish:first")


@pytest.mark.parametrize("segments, offered", [
    ([[0, 4, "open"], [0, 4, "lead"]], True),
    ([[0, 8, "lead"]], False),             # the song's own whole opening is never swapped for a loop
])
def test_only_an_opening_that_is_repeated_can_give_way_to_a_loop(monkeypatch, segments, offered):
    monkeypatch.setattr(groove_build, "_vocal_residues", lambda song, groove: [-60.0])
    report = {"continuous": True, "tier": "o", "segments": segments}
    groove = Groove(np.zeros((8, 2), np.float32), 8, 8, "mix", 0, 8, {}, report)
    labels = [r[0] for r in groove_build.ladder(None, groove, groove, [], 0)]
    assert ("song_loop" in labels) is offered
    assert "intro_steady" in groove_build.HELPS["song_loop"]


def test_a_last_bar_that_is_all_pickup_has_no_leftover_voice_to_judge(monkeypatch):
    voice = np.random.default_rng(0).normal(0, 0.1, (8 * 44100, 2)).astype(np.float32)
    song = Song(voice, {"vocals": voice}, 240.0, 0, 8)
    monkeypatch.setattr(groove_loop, "render_like", lambda x, song, groove: x)
    report = {"continuous": True, "pickup_in_audio_beats": 4.0}
    groove = Groove(np.zeros_like(voice), 8, 8, "mix", 0, 8, {}, report)
    assert groove_build._vocal_residues(song, groove)[-1] == groove_build.NO_VOICE_DB


@pytest.mark.parametrize("failing, thinned, tried, kept", [
    ({}, True, [0.6], 0.6),                                                      # nothing lost: the owner's strength
    ({0.6: "intro_level"}, True, [0.6, 0.3], 0.3),                               # the first strength that passes
    ({0.6: "intro_level", 0.3: "intro_level", 0.0: "intro_level"}, True, [0.6, 0.3, 0.0], 0.6),    # not the room's doing
    ({0.6: "intro_vocal"}, True, [0.6, 0.3], 0.3),                               # a leftover voice comes through
    ({0.6: "intro_level"}, False, [0.6], 0.6),                                   # nothing was thinned
    ({0.6: "clicks"}, True, [0.6], 0.6),
])
def test_the_melody_is_thinned_less_where_the_full_strength_costs_a_level_check(monkeypatch, failing, thinned, tried, kept):
    amounts = []

    def finished(label, laid, amount, *rest):
        amounts.append(amount)
        checks = [Check(failing[amount], False, 1.0, 1.0, "")] if amount in failing else []
        return {"laid": amount, "edit": None, "checks": checks, "score": groove_build.score(checks), "thinned": thinned}

    monkeypatch.setattr(groove_build, "_finished", finished)
    monkeypatch.setattr(groove_build, "lay_beat", lambda song, groove, trace: (groove, song))
    out = groove_build._attempt("first", lambda: None, "auto", None, [], 0, None)
    assert (amounts, out["laid"]) == (tried, kept)


def test_a_thinning_asked_for_one_song_is_built_as_asked(monkeypatch):
    calls = []

    def finished(label, laid, amount, *rest, bands=None):
        calls.append((amount, bands))
        checks = [Check("intro_level", False, 1.0, 1.0, "")]          # the default would now step back; this does not
        return {"laid": amount, "edit": None, "checks": checks, "score": groove_build.score(checks), "thinned": True}

    monkeypatch.setattr(groove_build, "_finished", finished)
    monkeypatch.setattr(groove_build, "lay_beat", lambda song, groove, trace: (groove, song))
    asked = {"amount": 1.0, "bands": {1000: -6.0}}
    out = groove_build._attempt("thin", lambda: None, "auto", None, [], 0, None, melody=asked)
    assert calls == [(1.0, {1000: -6.0})] and out["melody"] == asked


def test_the_rebuilder_thins_one_step_from_the_version_at_hand():
    rebuild = groove_build.Rebuilder(None, None, [], [], 0, None)
    now = {"groove": None, "shape": "auto", "level_db": 0.0, "room": {"amount": 0.6, "cuts_db": {"1000": -2}, "more": True}}
    assert rebuild.plan("thin_melody_more", now)[3] == {"amount": 0.8}
    assert rebuild.plan("thin_melody_less", now)[3] == {"amount": 0.4}
    assert rebuild.plan("thin_melody_more", {**now, "room": {**now["room"], "more": False}}) is None
    assert rebuild.plan("thin_melody_less", {**now, "room": {**now["room"], "cuts_db": None}}) is None
    assert rebuild.plan("thin_melody_more", {**now, "room": None}) is None
    thinned = {**now, "melody": {"amount": 1.0}}
    assert rebuild.plan("level_up", thinned)[3] == {"amount": 1.0} and len(rebuild.plan("level_up", now)) == 3


def test_the_report_does_not_say_heard_for_what_only_code_measured():
    assert groove_build.describe({"what": "a gap", "status": "measured only", "at_s": 1.0}) == "measured, not heard: a gap at 1.00 s"
    assert groove_build.describe({"what": "a gap", "status": "confirmed"}) == "heard: a gap"


def test_a_build_can_leave_a_deck_for_the_mixer(stubs, song, tmp_path):
    """The deck holds the delivered version; a file the mixer cannot take is still delivered, and the report says why."""
    rep = groove_build.build_song(*song, tmp_path / "out", beats=(np.arange(16) * 0.5, np.arange(4) * 2.0), n_bars=8, deck=True,
                                  four_parts=True)
    deck = groove_deck.load(rep["deck"])
    assert deck.name == song[0].stem and deck.bar_frames[8] == round(8 * 4 * 60 / BPM * RATE)
    assert deck.info["exit"]["policy"].startswith("no chorus found")
    short = _run(song, tmp_path, deck=True)
    assert short["deck"] is None and short["output"]["path"] and any("intro of 8 bars" in w for w in short["warnings"])
    assert "deck" not in _run(song, tmp_path)


def test_a_new_build_is_checked_bar_by_bar_unless_switched_off(stubs, song, tmp_path):
    _run(song, tmp_path)
    assert stubs.mended == 1
    _run(song, tmp_path, mend=False)
    assert stubs.mended == 1 and stubs.beats is not None


def test_a_repair_starts_from_the_samples_of_the_build_before(stubs, song, tmp_path):
    """On two real songs a second remake gave other bars; so the song at its tempo is made once and read again (DJAI-660)."""
    from djai.lean import remade
    kept = tmp_path / "remade"
    first = _run(song, tmp_path, remade=kept)
    assert stubs.mended == 1 and (kept / remade.NOTE).is_file()
    mix = remade.load(kept).mix
    again = _run(song, tmp_path, remade=kept, replay={"beats": [[0.0], [0.0]], "actions": [], "history": []})
    assert stubs.mended == 1 and np.array_equal(remade.load(kept).mix, mix) and again["one_tempo"]["confidence"] == first["one_tempo"]["confidence"]
    assert not any("again for this repair" in w for w in again["warnings"])
    remade.drop(kept)
    lost = _run(song, tmp_path, remade=kept, replay={"beats": [[0.0], [0.0]], "actions": [], "history": []})
    assert stubs.mended == 2 and any("again for this repair" in w for w in lost["warnings"])
    (kept / remade.NOTE).unlink()                                          # broken off while it was written
    assert remade.load(kept) is None


def test_one_round_asks_the_section_map_once(stubs, song, tmp_path):
    for _ in range(2):
        rep = _run(song, tmp_path, remade=tmp_path / "remade", sections=True)
    assert len(stubs.mapped) == 1 and not any("no section map" in w for w in rep["warnings"])


def test_a_build_leaves_the_beats_of_its_file_for_a_player(stubs, song, tmp_path):
    rep = _run(song, tmp_path)
    data = json.loads((tmp_path / "out" / "09 - tune_beats.json").read_text(encoding="utf-8"))
    assert data["anchors"] == rep["tempo_grid"]["anchors"] == [{"bar": 1, "at_s": round(rep["beat1_s"], 6), "bpm": rep["bpm"]}]
    assert data["file"] == rep["output"]["name"]


@pytest.mark.parametrize("stems_leak, cuts_leak, made", [(False, False, [False]), (True, False, [False, True]), (True, True, [False, True])])
def test_the_played_cuts_make_the_intro_only_where_a_voice_is_left_in_it(stubs, song, tmp_path, monkeypatch, stems_leak, cuts_leak, made):
    """DJAI-680: heard for every song, the played cuts changed an intro the owner had approved. They wait for the alarm."""
    plain, real, tried = stubs.remake_mended, groove_build.best_edit, []

    def mended(mix, stems, *args, extra=None, **kw):
        out = plain(mix, stems, *args)
        return replace(out, stems={**out.stems, **{name: np.zeros_like(mix) for name in groove_build._module("played_cuts").NAMES}})

    def best_edit(of, *args, **kw):
        tried.append(bool(of.played))
        assert set(of.stems) == {"drums", "bass", "other", "vocals"}                 # what measures is the four stems, always
        stubs.residue = lambda level: -5.0 if (cuts_leak if of.played else stems_leak) else -40.0
        return real(of, *args, **kw)

    cuts = groove_build._module("played_cuts")
    monkeypatch.setattr(cuts, "read", lambda folder, mix, vocals: {name: np.zeros_like(mix) for name in cuts.NAMES})
    monkeypatch.setattr(sys.modules["djai.lean.bar_mend"], "remake_mended", mended)
    monkeypatch.setattr(groove_build, "best_edit", best_edit)
    rep = _run(song, tmp_path, remade=tmp_path / "remade")
    assert tried == made
    said = [t["decision"] for t in rep["trace"] if t["stage"] == "played_cuts"]
    assert said == ([] if not stems_leak else [f"the intro {'stays made of the stems' if cuts_leak else 'is made of the played cuts'}"])
    tried.clear()                                    # a repair starts from the kept song and hears the same cuts
    _run(song, tmp_path, remade=tmp_path / "remade", replay={"beats": [[0.0], [0.0]], "actions": [], "history": []})
    assert tried == made



# ---- an opening whose voice cannot be taken out gives way to bars without one (DJAI-665) ------------------------------
@pytest.mark.parametrize("segments, offered", [
    ([[0, 8, "lead"]], True),
    ([[0, 4, "open"], [0, 4, "lead"]], False),      # a repeated opening has its own rung (``song_loop``)
])
def test_a_one_piece_opening_is_offered_a_voice_free_loop_after_unvoiced(monkeypatch, segments, offered):
    monkeypatch.setattr(groove_build, "_vocal_residues", lambda song, groove: [-10.0])
    report = {"continuous": True, "tier": "o", "segments": segments}
    groove = Groove(np.zeros((8, 2), np.float32), 8, 8, "mix", 0, 8, {}, report)
    labels = [r[0] for r in groove_build.ladder(None, groove, groove, [], 0)]
    assert ("clean_loop" in labels) is offered
    assert not offered or labels.index("unvoiced") < labels.index("clean_loop")
    assert groove_build.HELPS["clean_loop"] == {"intro_vocal"}


def _attempts(monkeypatch, failed: dict, **how) -> tuple[list, str]:
    """``best_edit`` over rungs whose attempts fail the checks ``failed`` names: which were built, which was chosen."""
    built = []

    def attempt(label, make, shape, song, trace, seed, debug, **kw):
        built.append(label)
        checks = [Check(n, False, -10.0, -20.0, n) for n in failed.get(label, ())]
        return {"label": label, "checks": checks, "score": groove_build.score(checks), "groove": None}

    rung = lambda name: (name, lambda: None, "auto")
    report = {"continuous": True, "tier": "o", "segments": [[0, 8, "lead"]]}
    groove = Groove(np.zeros((8, 2), np.float32), 8, 8, "mix", 0, 8, {}, report)
    monkeypatch.setattr(groove_build, "_attempt", attempt)
    monkeypatch.setattr(groove_build, "first_groove", lambda *a: (groove, groove))
    monkeypatch.setattr(groove_build, "sung_from", lambda *a: (False, None))
    monkeypatch.setattr(groove_build, "ladder", lambda *a, **kw: iter([rung("unvoiced"), rung("clean_loop")]))
    best, _, _ = groove_build.best_edit(SimpleNamespace(report={}), [], **how)
    return built, best["label"]


def test_the_voice_free_loop_cures_what_unvoiced_left(monkeypatch):
    built, best = _attempts(monkeypatch, {"first": ["intro_vocal"], "unvoiced": ["intro_vocal"]})
    assert built == ["first", "unvoiced", "clean_loop"] and best == "clean_loop"


def test_the_voice_free_loop_is_not_built_once_the_voice_is_gone(monkeypatch):
    built, best = _attempts(monkeypatch, {"first": ["intro_vocal"]})
    assert built == ["first", "unvoiced"] and best == "unvoiced"


def test_the_voice_free_loop_is_not_taken_when_it_brings_a_new_fault(monkeypatch):
    built, best = _attempts(monkeypatch, {"first": ["intro_vocal"], "unvoiced": ["intro_vocal"], "clean_loop": ["ending"]})
    assert built[-1] == "clean_loop" and best == "first"           # ``ending`` ranks under ``intro_vocal``: still barred


# ---- the song's own opening goes first: the played cuts before any voice-free loop (review of pull request 526) ------
@pytest.mark.parametrize("cuts_leak, asked", [(False, 0), (True, 1)])
def test_the_voice_free_loop_waits_for_the_played_cuts(stubs, song, tmp_path, monkeypatch, cuts_leak, asked):
    plain, real_edit, real_try, tries = stubs.remake_mended, groove_build.best_edit, groove_build._clean_try, []

    def mended(mix, stems, *args, extra=None, **kw):
        out = plain(mix, stems, *args)
        return replace(out, stems={**out.stems, **{name: np.zeros_like(mix) for name in groove_build._module("played_cuts").NAMES}})

    def best_edit(of, *args, **kw):
        assert kw.get("clean_loop") is False                          # no pass of its own may swap the opening
        stubs.residue = lambda level: -5.0 if (cuts_leak or not of.played) else -40.0
        return real_edit(of, *args, **kw)

    def clean_try(of, *args, **kw):
        tries.append(bool(of.played))
        return real_try(of, *args, **kw)

    cuts = groove_build._module("played_cuts")
    monkeypatch.setattr(cuts, "read", lambda folder, mix, vocals: {name: np.zeros_like(mix) for name in cuts.NAMES})
    monkeypatch.setattr(sys.modules["djai.lean.bar_mend"], "remake_mended", mended)
    monkeypatch.setattr(groove_build, "best_edit", best_edit)
    monkeypatch.setattr(groove_build, "_clean_try", clean_try)
    _run(song, tmp_path)
    assert len(tries) == asked                  # the cuts cured it: no loop. Both kept the voice: one try, not two


def test_the_voice_free_loop_is_taken_when_both_keep_the_voice(stubs, song, tmp_path, monkeypatch):
    real_ladder, real_attempt = groove_build.ladder, groove_build._attempt

    def ladder(of, groove, loop, trace, seed, given=None):
        yield from (r for r in real_ladder(of, groove, loop, trace, seed) if r[0] != "clean_loop")
        yield ("clean_loop", lambda: groove, "auto")

    def attempt(label, *args, **kw):
        out = real_attempt(label, *args, **kw)
        if label == "clean_loop":                                     # the loop has no voice in it
            out["checks"] = [c for c in out["checks"] if c.name != "intro_vocal"]
            out["score"] = groove_build.score(out["checks"])
        return out

    stubs.residue = lambda level: -6.0
    monkeypatch.setattr(groove_build, "ladder", ladder)
    monkeypatch.setattr(groove_build, "_attempt", attempt)
    rep = _run(song, tmp_path)
    assert rep["chosen"] == "clean_loop" and [a["label"] for a in rep["attempts"]].count("clean_loop") == 1
    assert [a["label"] for a in rep["attempts"]].count("first") == 1


def test_the_first_pass_can_be_told_to_leave_the_voice_free_loop(monkeypatch):
    built, best = _attempts(monkeypatch, {"first": ["intro_vocal"], "unvoiced": ["intro_vocal"]}, clean_loop=False)
    assert built == ["first", "unvoiced"] and best != "clean_loop"


# ---- an asked entry bar holds for every loop built after the first (review of pull request 526) ----------------------
@pytest.mark.parametrize("segments, rungs", [([[0, 8, "lead"]], {"unvoiced", "clean_loop"}),
                                             ([[0, 4, "open"], [0, 4, "lead"]], {"unvoiced", "song_loop"})])
def test_an_asked_entry_bar_reaches_every_loop_built_again(monkeypatch, segments, rungs):
    asked = {}
    loops = SimpleNamespace(build=lambda song, **kw: asked.setdefault(len(asked), kw))
    monkeypatch.setattr(groove_build, "_module", lambda name: loops if name == "groove_loop"
                        else SimpleNamespace(four_later=lambda *a: None))
    monkeypatch.setattr(groove_build, "_vocal_residues", lambda song, groove: [-10.0])
    monkeypatch.setattr(groove_build, "_with_beat", lambda song, groove, *a, **kw: groove)
    monkeypatch.setattr(groove_build, "_cleaned", lambda song, groove, trace: groove)
    report = {"continuous": True, "tier": "o", "segments": segments}
    groove = Groove(np.zeros((8, 2), np.float32), 8, 8, "mix", 0, 8, {}, report)
    for given in ({"entry_bar": 5}, {}):
        asked.clear()
        for label, make, _ in groove_build.ladder(SimpleNamespace(report={}, bar=8.0), groove, groove, [], 0, given):
            if label in rungs:
                make()
        assert len(asked) == len(rungs) and all(kw.get("entry_bar") == given.get("entry_bar") for kw in asked.values())
