"""The code-owned verdict (DJAI-427 to DJAI-433): synthetic review dicts, one failing number per check."""

from __future__ import annotations

import copy
import json

import pytest

from djai.lean import intro_verdict as iv


def clean() -> dict:
    t = [round(i * 0.1, 1) for i in range(0, 400)]
    lufs = [
        -24.0 if x < 3.8 else -12.0 for x in t
    ]  # quiet intro, then main part; switch at 3.8 s? see below
    lufs = [-16.0 if x < 3.8 else -13.0 for x in t]
    return {
        "switch_s": 3.8,
        "bar_s": 1.9,
        "rate": 44100,
        "kicks": {"flagged": 1, "of": 30},
        "intro": {
            "bars": 8.0,
            "beats": 32,
            "whole_8_or_16": True,
            "dead_air_s": 0.02,
            "bass_block": False,
            "bass_db_per_bar": [-40, -35, -30],
        },
        "seam": {
            "click_count": 0,
            "dc_db": [-70.0, -70.0],
            "noise_floor_db": -75.0,
            "mono_low_loss_db": -0.5,
            "first_kick": {"lead_in": True},
            "double_downbeat": {"double": False, "min_gap_ms": None},
        },
        "mix": {
            "low_lr": {"diff_db": 0.5, "corr": 0.97},
            "sub30": {"db": -60, "hills": False},
            "level": {"main_lufs": -13.0, "ramp_db": 5.0},
            "last_bars": {"identical": False},
        },
        "last_bar": {
            "kind": "riser",
            "beat4_peak_dbfs": -3.0,
            "beat1_original_dbfs": -2.0,
            "tail": {"db_at_line": -40.0, "crosses_line": False},
            "bass_vs_vocal": {"bass_minus_vocal_db": -10.0, "flag": False},
            "first_transient": {
                "offset_ms": 2.0,
                "attacks": 1,
                "kind": "on the line",
                "flag": False,
            },
        },
        "loudness": {
            "t": t,
            "lufs": [-30.0 if x < 1.9 else v for x, v in zip(t, lufs)],
        },
        "clipping": {"thresh_dbtp": -1.0, "ticks": []},
        "silences": [],
    }


def mutate(path: tuple, value):
    def f(d: dict) -> dict:
        cur = d
        for k in path[:-1]:
            cur = cur[k]
        cur[path[-1]] = value
        return d

    return f


def test_clean_passes():
    v = iv.verdict(clean())
    assert (
        v["failed"] == [] and v["unmeasured"] == [] and v["pass"] and v["last_bar_pass"]
    )
    assert v["notes"] == [] and v["reasons"] == []
    assert set(v["checks"]) == set(iv.CHECKS)
    assert all(
        c["passed"] is True and c["rubric"] and c["limit"] for c in v["checks"].values()
    )


def slam(d: dict) -> dict:
    d["loudness"]["lufs"] = [-24.0 if t < 3.8 else -12.0 for t in d["loudness"]["t"]]
    return d


CASES = [
    ("grid_kicks", mutate(("kicks", "flagged"), 10)),
    ("intro_length", mutate(("intro", "whole_8_or_16"), False)),
    (
        "stripped_start",
        lambda d: (
            d
            | {
                "loudness": {
                    "t": d["loudness"]["t"],
                    "lufs": [
                        -12.5 if t < 1.9 else v
                        for t, v in zip(d["loudness"]["t"], d["loudness"]["lufs"])
                    ],
                }
            }
        ),
    ),
    ("bass_gradual", mutate(("intro", "bass_block"), True)),
    ("energy_ramp", mutate(("mix", "level", "ramp_db"), 1.0)),
    ("loudness_slam", slam),
    ("clipping", mutate(("clipping", "ticks"), [{"t": 1.0, "dbtp": -0.5}])),
    ("dead_air", mutate(("intro", "dead_air_s"), 0.08)),
    ("silent_hole", mutate(("silences",), [[3.0, 3.4]])),      # before the switch (3.8 s): our intro
    ("seam_clicks", mutate(("seam", "click_count"), 1)),
    ("phase_cancel", mutate(("seam", "mono_low_loss_db"), -8.0)),
    ("lead_in", mutate(("seam", "first_kick", "lead_in"), False)),
    ("double_downbeat", mutate(("seam", "double_downbeat", "double"), True)),
    ("dc_offset", mutate(("seam", "dc_db"), [-30.0, -70.0])),
    ("noise_floor", mutate(("seam", "noise_floor_db"), -40.0)),
    ("low_one_sided", mutate(("mix", "low_lr", "diff_db"), -6.0)),
    ("low_phase", mutate(("mix", "low_lr", "corr"), -0.2)),
    ("sub_rumble", mutate(("mix", "sub30", "hills"), True)),
    ("turnaround", mutate(("mix", "last_bars", "identical"), True)),
    ("lb_shape", mutate(("last_bar", "kind"), "flat (flag)")),
    ("lb_headroom", mutate(("last_bar", "beat4_peak_dbfs"), -0.2)),
    ("lb_tail", mutate(("last_bar", "tail", "crosses_line"), True)),
    ("lb_bass_vs_vocal", mutate(("last_bar", "bass_vs_vocal", "flag"), True)),
    ("lb_first_transient", mutate(("last_bar", "first_transient", "flag"), True)),
]


# DJAI-444 / DJAI-435: these measure the original recording or loudness, so crossing the limit is a note, never a failure
NOTE_ONLY = {
    "stripped_start": "advisory",
    "energy_ramp": "advisory",
    "loudness_slam": "advisory",
    "dc_offset": "source",
    "noise_floor": "source",
    "lb_first_transient": "source",
}


def test_every_check_has_a_case():
    assert {c for c, _ in CASES} == set(iv.CHECKS)


@pytest.mark.parametrize("cid,change", CASES, ids=[c for c, _ in CASES])
def test_check_fails_or_notes_when_number_crosses_limit(cid, change):
    d = change(copy.deepcopy(clean()))
    v = iv.verdict(d)
    c = v["checks"][cid]
    assert c["passed"] is False
    if cid in NOTE_ONLY:
        assert c["scope"] == NOTE_ONLY[cid] and c["status"] == "note"
        assert v["failed"] == [] and v["pass"] and v["last_bar_pass"]
        assert [n["check"] for n in v["notes"]] == [cid]
        return
    assert c["scope"] == "intro" and c["status"] == "fail"
    assert v["failed"] == [cid], v["failed"]
    assert not v["pass"]
    assert (cid in v["last_bar_failed"]) == cid.startswith("lb_")
    assert v["last_bar_pass"] == (not cid.startswith("lb_"))


@pytest.mark.parametrize("cid,change", CASES, ids=[c for c, _ in CASES])
def test_every_failure_and_note_says_check_measured_limit_time_and_bar_beat(cid, change):
    """DJAI-437: the exact reason is in the text, never a bare check id."""
    v = iv.verdict(change(copy.deepcopy(clean())))
    text = v["checks"][cid]["text"]
    assert text.startswith(cid) and "measured" in text and "limit" in text and "where:" in text
    assert "bar " in text and " beat " in text and " s" in text, text
    assert (text in v["reasons"]) == (cid not in NOTE_ONLY)
    assert (text in [n["text"] for n in v["notes"]]) == (cid in NOTE_ONLY)


def test_tolerances_are_50_ms():
    """DJAI-445 / DJAI-447: 50 ms for the kick grid, the first transient and the silence in our intro."""
    assert iv.KICK_TOL_MS == 50.0 and iv.FIRST_TRANSIENT_MAX_MS == 50.0 and iv.DEAD_AIR_MAX_S == 0.05
    assert iv.CLIP_DBTP_MAX == -1.0
    ok = clean()
    ok["intro"]["dead_air_s"] = 0.05
    assert iv.verdict(ok)["checks"]["dead_air"]["passed"] is True
    ok["intro"]["dead_air_s"] = 0.051
    assert iv.verdict(ok)["failed"] == ["dead_air"]


def test_a_timing_error_above_25_ms_inside_the_limit_is_an_advisory_note_on_a_passing_check():
    d = clean()
    d["kicks"]["marks"] = [{"beat_s": 5.7, "attack_s": 5.74, "offset_ms": 40.0, "flagged": False}]
    d["last_bar"]["first_transient"].update(offset_ms=30.0, flag=False)
    v = iv.verdict(d)
    assert v["pass"] and v["failed"] == []
    k, t = v["checks"]["grid_kicks"], v["checks"]["lb_first_transient"]
    assert k["status"] == "pass" and k["measured"]["max_abs_offset_ms"] == 40.0
    assert "+40.0 ms" in k["text"] and "5.740 s (bar" in k["text"] and "25 ms" in k["text"]
    assert t["status"] == "pass" and "+30.0 ms" in t["text"]
    d["last_bar"]["first_transient"].update(offset_ms=20.0)
    assert iv.verdict(d)["checks"]["lb_first_transient"]["text"] == ""        # inside 25 ms: no note


def test_a_click_at_a_loop_join_is_a_failure_with_its_time_and_bar_beat():
    d = clean()
    d["seam"]["click_count"] = 1
    d["seam"]["clicks"] = [{"t": 1.9, "ratio": 9.0, "click": True}]
    v = iv.verdict(d)
    assert v["failed"] == ["seam_clicks"]
    assert "click at 1.900 s (bar 2 beat 1)" in v["checks"]["seam_clicks"]["text"]


def test_a_gap_or_clipping_inside_the_untouched_song_body_is_a_note_not_a_failure():
    d = clean()
    d["silences"] = [[10.0, 10.4]]                                     # after the switch (3.8 s): the original recording
    d["clipping"]["ticks"] = [{"t": 20.0, "dbtp": -0.2}]
    v = iv.verdict(d)
    assert v["pass"] and v["failed"] == []
    assert {n["check"] for n in v["notes"]} == {"silent_hole", "clipping"}
    assert v["checks"]["silent_hole"]["scope"] == v["checks"]["clipping"]["scope"] == "source"
    assert "10.000 s" in v["checks"]["silent_hole"]["text"] and "20.000 s" in v["checks"]["clipping"]["text"]
    d["clipping"]["ticks"].append({"t": 2.0, "dbtp": -0.5})            # one tick in the intro we generate: a hard failure
    d["silences"].append([2.0, 2.3])
    assert set(iv.verdict(d)["failed"]) == {"silent_hole", "clipping"}


def test_the_peak_ceiling_is_minus_1_dbtp_and_an_old_review_threshold_is_not_trusted():
    d = clean()
    d["clipping"]["ticks"] = [{"t": 1.0, "dbtp": -0.8}]
    assert iv.verdict(d)["failed"] == ["clipping"]
    d["clipping"] = {"thresh_dbtp": -0.3, "ticks": []}                 # only ticks above -0.3 were recorded: cannot say none are over -1
    v = iv.verdict(d)
    assert v["checks"]["clipping"]["passed"] is None and v["failed"] == []


def test_missing_measurement_is_a_note_not_a_failure():
    """DJAI-444: "not measured" is a note, not a failure; a review where nothing was measured still passes nothing."""
    d = clean()
    del d["last_bar"]["beat4_peak_dbfs"]
    del d["seam"]["click_count"]
    v = iv.verdict(d)
    assert (
        v["checks"]["lb_headroom"]["passed"] is None
        and v["checks"]["lb_headroom"]["reason"] == "not measured"
        and v["checks"]["lb_headroom"]["status"] == "note"
    )
    assert set(v["unmeasured"]) == {"lb_headroom", "seam_clicks"}
    assert v["failed"] == [] and v["pass"] is True and v["last_bar_pass"] is True
    assert {n["check"] for n in v["notes"]} == {"lb_headroom", "seam_clicks"}
    assert all("not measured" in n["text"] and "where:" in n["text"] for n in v["notes"])


def test_empty_review_is_all_unmeasured_and_passes_nothing():
    v = iv.verdict({"song": "x", "status": "ok"})
    assert v["pass"] is False and len(v["unmeasured"]) == len(iv.CHECKS) and v["failed"] == []


def test_the_table_prints_the_reasons_and_notes():
    d = clean()
    d["last_bar"]["kind"] = "flat (flag)"
    d["seam"]["noise_floor_db"] = -40.0
    out = iv.format_table({"s": iv.verdict(d)})
    assert "lb_shape FAILED" in out and "noise_floor note" in out and "never a failure" in out


def test_cli_writes_verdicts_and_exit_code(tmp_path, capsys):
    (tmp_path / "01-a_review.json").write_text(json.dumps(clean()))
    bad = clean()
    bad["last_bar"]["kind"] = "flat (flag)"
    (tmp_path / "02-b_review.json").write_text(json.dumps(bad))
    assert iv.main([str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert (
        "01-a" in out
        and "PASS" in out
        and "lb_shape" in out
        and "1 PASS, 1 FAIL" in out
    )
    saved = json.loads((tmp_path / "verdicts.json").read_text())
    assert saved["01-a"]["pass"] is True and saved["02-b"]["failed"] == ["lb_shape"]
    (tmp_path / "02-b_review.json").unlink()
    assert iv.main([str(tmp_path)]) == 0


def test_the_render_saves_review_numbers_as_plain_json(tmp_path):
    import json

    import numpy as np

    from djai.lean.intro_render import _save_review_data
    out = tmp_path / "x_review_data.json"
    _save_review_data({"a": np.float64(1.5), "b": np.arange(3), "c": [{"d": np.int64(2)}], "png": tmp_path / "p.png"}, out)
    got = json.loads(out.read_text())
    assert got["a"] == 1.5 and got["b"] == [0, 1, 2] and got["c"] == [{"d": 2}] and got["png"].endswith("p.png")
