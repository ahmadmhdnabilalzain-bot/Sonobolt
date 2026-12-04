"""The stem judge on a short synthetic song with known stems (tools/qa/stembench, code-synthesised kit).

Truth must pass; a leak injected at a measured level must read back near that level and be caught where
it matters; each artefact must raise its own finding. This establishes the detectors and their
thresholds on synthetic audio only, not musical judgement on real recordings.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "qa" / "stembench"))
import bench as B  # noqa: E402

from djai.lean.ears import stemcheck as C  # noqa: E402

RATE = B.RATE


@pytest.fixture(scope="module")
def song():
    return B.build_song(0, dur=30.0, lib=None)


def run(song, stems=None, words="song"):
    st = stems or song["stems"]
    return C.check(song["mix"], st["drums"], st["vocals"], st["melody"], RATE, song["words"] if words == "song" else words)


def codes(rep):
    return {f["code"] for f in rep["findings"]}


def test_bench_stems_add_back_to_the_mix(song):
    assert B.sdr(sum(song["stems"].values()), song["mix"]) > 100


def test_truth_passes(song):
    rep = run(song)
    assert rep["verdict"] == "pass", rep["findings"]
    assert rep["numbers"]["leak"]["vocals_in_drums"]["re_stem_db"] < -38


def test_truth_passes_without_word_timings(song):
    assert run(song, words=None)["verdict"] == "pass"


@pytest.mark.parametrize("src,dst,level,code", [
    ("vocals", "drums", -28, "vocals_in_drums"),
    ("melody", "drums", -25, "melody_in_drums"),
    ("vocals", "melody", -20, "vocals_in_melody"),
    ("drums", "melody", -18, "drums_in_melody"),
    ("drums", "vocals", -18, "drums_in_vocals"),
    ("melody", "vocals", -18, "melody_in_vocals"),
])
def test_known_leak_is_caught_where_it_matters(song, src, dst, level, code):
    rep = run(song, B.inject(song["stems"], src, dst, level))
    assert code in codes(rep)
    assert rep["verdict"] != "pass"
    read = rep["numbers"]["leak"][f"{src}_in_{dst}"]["re_stem_db"]
    assert abs(read - level) < 6.0, read                      # the number reads the level, not just a flag


def test_drum_ghost_inaudible_level_is_not_flagged(song):
    rep = run(song, B.inject(song["stems"], "vocals", "drums", -55))
    assert "vocals_in_drums" not in codes(rep)


def test_phase_altered_ghost_is_caught_without_the_waveform_match(song):
    rep = run(song, B.inject(song["stems"], "vocals", "drums", -30, scramble=True))
    assert "vocals_ridge_in_drums" in codes(rep)
    assert rep["numbers"]["leak"]["vocals_in_drums"]["re_stem_db"] < -38   # the projection alone misses it


@pytest.mark.slow
def test_late_stem_and_late_set_are_reported_and_measured_after_alignment(song):
    st = song["stems"]
    rep = run(song, {**st, "vocals": np.roll(st["vocals"], 1105, axis=0)})
    assert "misaligned" in codes(rep)
    assert rep["numbers"]["alignment"]["stem_lag"]["vocals"] == 1105
    late = run(song, {k: np.roll(v, 1105, axis=0) for k, v in st.items()})
    assert late["numbers"]["alignment"]["sum_lag"] == 1105
    assert "sum_residual" not in codes(late)                  # the lag is the finding, not a false residual


def test_sum_check_catches_a_lost_stem(song):
    st = song["stems"]
    rep = run(song, {**st, "melody": st["melody"] * 0.1})
    assert "sum_residual" in codes(rep)
    assert rep["numbers"]["sum"]["residual_db"] > -8


def test_chopped_hits(song):
    st = song["stems"]
    rep = run(song, {**st, "drums": B.chop_hits(st["drums"], 0.5)})
    assert "chopped_hits" in codes(rep)
    assert 0.3 < rep["numbers"]["chopped"]["share"] < 0.7


def test_gated_vocal(song):
    st = song["stems"]
    assert "gating" in codes(run(song, {**st, "vocals": B.gate(st["vocals"])}))


def test_vocal_floor_needs_unsung_time_and_says_so():
    x = np.random.default_rng(0).standard_normal(8 * RATE).astype(np.float32) * 0.01
    n = C.measure(x * 3, x, x, x, RATE, [{"start": 0.0, "end": 8.0}])
    assert n["vocal_floor"]["floor_db"] is None               # unsupported, not a clean pass


def test_empty_stem_is_flagged_not_passed(song):
    st = song["stems"]
    rep = run(song, {**st, "drums": st["drums"] * 0, "melody": st["melody"] + st["drums"]})
    assert "stem_silent" in codes(rep)
    assert rep["verdict"] != "pass"


def test_si_sdr_and_sdr_against_truth():
    r = np.random.default_rng(1).standard_normal(4000)
    assert B.sdr(r + 0.1 * r[::-1], r) == pytest.approx(20.0, abs=1.0)
    assert B.si_sdr(0.5 * r, r) > 100 > B.sdr(0.5 * r, r)


@pytest.mark.slow
def test_cli_and_engine_record(song, tmp_path, capsys):
    import soundfile as sf
    for k, v in {"mix": song["mix"], **song["stems"]}.items():
        sf.write(tmp_path / f"{k}.wav", v, RATE, subtype="FLOAT")
    half = song["stems"]["melody"] * 0.5
    sf.write(tmp_path / "m1.wav", half, RATE, subtype="FLOAT")
    sf.write(tmp_path / "m2.wav", half, RATE, subtype="FLOAT")
    (tmp_path / "asr.json").write_text(json.dumps({"words": song["words"]}))
    out = tmp_path / "report.json"
    d = str(tmp_path)
    assert C.main([f"{d}/mix.wav", f"{d}/drums.wav", f"{d}/vocals.wav", f"{d}/m1.wav", f"{d}/m2.wav",
                   "--asr", f"{d}/asr.json", "--json", str(out)]) == 0
    assert "PASS" in capsys.readouterr().out
    assert json.loads(out.read_text())["verdict"] == "pass"
    st = {k: v for k, v in song["stems"].items() if k != "melody"}
    rec = C.stem_check_record(song["mix"], {**st, "bass": half, "other": half}, RATE)
    assert rec["verdict"] == "pass" and not [f for f in rec["findings"] if f["severity"] > 0.5]
    assert C.stem_check_record(song["mix"], {"drums": st["drums"]}, RATE)["verdict"] == "error"
