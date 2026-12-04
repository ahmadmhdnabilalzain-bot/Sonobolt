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
        "clipping": {"thresh_dbtp": -0.3, "ticks": []},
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
    ("dead_air", mutate(("intro", "dead_air_s"), 0.5)),
    ("silent_hole", mutate(("silences",), [[3.0, 3.4]])),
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


def test_every_check_has_a_case():
    assert {c for c, _ in CASES} == set(iv.CHECKS)


@pytest.mark.parametrize("cid,change", CASES, ids=[c for c, _ in CASES])
def test_check_fails_when_number_crosses_limit(cid, change):
    d = change(copy.deepcopy(clean()))
    v = iv.verdict(d)
    assert v["failed"] == [cid], v["failed"]
    assert not v["pass"]
    assert v["checks"][cid]["passed"] is False
    assert (cid in v["last_bar_failed"]) == cid.startswith("lb_")
    assert v["last_bar_pass"] == (not cid.startswith("lb_"))


def test_missing_measurement_is_unmeasured_not_a_pass():
    d = clean()
    del d["last_bar"]["beat4_peak_dbfs"]
    del d["seam"]["click_count"]
    v = iv.verdict(d)
    assert (
        v["checks"]["lb_headroom"]["passed"] is None
        and v["checks"]["lb_headroom"]["reason"] == "not measured"
    )
    assert set(v["unmeasured"]) == {"lb_headroom", "seam_clicks"}
    assert v["failed"] == [] and v["pass"] is False and v["last_bar_pass"] is False


def test_empty_review_is_all_unmeasured():
    v = iv.verdict({"song": "x", "status": "ok"})
    assert v["pass"] is False and len(v["unmeasured"]) == len(iv.CHECKS)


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
