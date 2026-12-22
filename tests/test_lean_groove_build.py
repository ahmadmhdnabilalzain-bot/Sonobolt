"""The groove intro build: ladder, listening loop and report, with every stage module stubbed."""

import json
import sys
from dataclasses import replace
import types

import numpy as np
import pytest

import djai.lean
from djai.lean import audio_io, groove_build
from djai.lean.groove_types import STEMS, Check, Edit, Groove, Song

RATE = 44100
BPM = 120.0


class Stubs:
    """The stage modules. ``failing(label)`` says which checks fail; ``ears`` are the verdicts in order."""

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
        self.grid = lambda shape, window: ([], [])
        self.cleaned = []
        self.residue = lambda level: -40.0
        self.confidence = {"confidence": "ok", "reasons": []}

    def remake(self, mix, stems, beats, downbeats, rate):
        self.beats = beats
        return Song(mix, stems, BPM, 0, 4, rate, self.confidence)

    def _audio(self, song, n_bars, level):
        return np.full((int(round(n_bars * song.bar)), 2), level, np.float32)

    def build(self, song, *, n_bars=8, window=None):
        candidates = [
            {"window_bar": w, "window_bars": 2, "source": s, "vocal_max_db": v}
            for w, s, v in ((0, "mix", -10.0), (1, "mix", -15.0), (2, "stems", -30.0))
        ]
        w = window or candidates[0]
        layers = {"rest": self._audio(song, n_bars, 0.1)} if w["source"] == "mix" else {}
        return Groove(self._audio(song, n_bars, 0.1), n_bars, 2, w["source"], w["window_bar"], w["window_bars"], layers,
                      {"usable": self.usable, "why": "stub", "candidates": candidates,
                       "window_bar": w["window_bar"],
                       "entry": {"vocal_onset_bar": self.sung}})

    def render_loop(self, x, song, w, length, n_bars):
        return self._audio(song, n_bars, 0.1)

    def choose_entry(self, song):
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

    def finish(self, groove, song, *, shape="auto", seed=0):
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
            {"shape": used, "reason": "stub"},
        )

    def check(self, x, **kw):
        names = self.failing(*self.last)
        return [
            Check(n, n not in names, 5.0, 1.0, f"{n} is wrong")
            for n in ("one_tempo", "intro_steady", "true_peak")
        ]

    def clean_instrumental(self, mix, stems, rate, a, b, bar=None):
        self.cleaned.append((a, b))
        return {"audio": np.full((b - a, 2), 0.05, np.float32), "source": "cleaned", "report": {"residue_db": -30.0}}

    def stem_gain(self, mix, stems):
        return 1.0

    def residue_db(self, audio, vocals, rate):
        return self.residue(float(audio[len(audio) // 2, 0]))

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
        "groove_loop": ("build", "render_loop", "choose_entry"),
        "beat_layer": ("needs", "reinforce", "make_beat"),
        "groove_finish": ("finish",),
        "file_check": ("check",),
        "grid_view": ("measure", "verdict", "picture"),
        "stem_clean": ("clean_instrumental", "residue_db", "stem_gain"),
        "ear_audit": ("verify",),
    }
    for module, funcs in names.items():
        stub = types.ModuleType(f"djai.lean.{module}")
        for f in funcs:
            setattr(stub, f, getattr(s, f))
        monkeypatch.setitem(sys.modules, f"djai.lean.{module}", stub)
        monkeypatch.setattr(djai.lean, module, stub, raising=False)          # ``from . import x`` reads this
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
    assert saved["status"] == "ok" and set(stubs.kwargs) == {"vocals"}
    assert "09 - tune.mp3" in groove_build.format_build(rep)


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
    edit = Edit(np.ones((100000, 2), np.float32), BPM, 0, 50000, 2)
    loud = groove_build._nudge_level(edit, 1.5).audio
    assert loud[0, 0] == pytest.approx(10 ** (1.5 / 20), rel=1e-4) and np.all(
        loud[50000:] == 1.0
    )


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
    groove = Groove(loop, 4, 4, "mix", 1, 2, {"rest": loop}, {})
    edit = groove_finish.finish(groove, song, shape="straight")
    track = groove_build.vocal_track(song, groove, edit, -2.0)
    assert track.shape == edit.audio.shape
    want = edit.audio * 10 ** (-2.0 / 20)
    for a, b in ((0, 441), (RATE, edit.entry - RATE), (edit.entry, len(edit.audio))):
        assert np.allclose(track[a:b], want[a:b], atol=2e-3), (a, b)
    groove.layers = {}                                                            # a stems or made-beat intro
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
    assert len(calls) == 1 and set(calls[0]) == {"bpm", "intro_bars", "out_dir", "vocals"}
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
    assert rep["status"] == "ok" and rep["grid_picture"] is None and "no grid picture" in rep["warnings"][-1]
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
    assert "a.wav: REFUSED stub" in capsys.readouterr().out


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
