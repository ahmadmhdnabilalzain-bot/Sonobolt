"""The intro review picture: every lane is drawn from the right data (synthetic fixtures, no recordings).

Engineering tests: they say the lanes carry the spans, counter values, join positions and flags they were given, not
that the picture helps a listener decide."""
import sys
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from djai.lean import intro_review  # noqa: E402
from djai.lean.intro_fixtures import intro_case  # noqa: E402
from test_lean_intro_qa import render  # noqa: E402

N_BARS = 8


@pytest.fixture(scope="module")
def edit():
    case = intro_case("house", 0)
    e = render(case, n_bars=N_BARS)
    return case, e


def report_for(e, **extra):
    return {"entry_s": e.entry_s, "beats": list(e.beats), "bpm": e.bpm, "seams_s": list(e.splices_s), **extra}


def test_counter_counts_up_to_the_switch(edit):
    _, e = edit
    c = intro_review.counter_labels(e.beats, e.entry_s)
    by_t = {round(x["t"], 3): x for x in c["labels"]}
    assert c["ok"] and c["bars"] == N_BARS
    first = c["labels"][0]
    assert first["label"] == "1.1" and first["pre_switch"]
    at_switch = by_t[round(float(e.beats[N_BARS * 4]), 3)]
    assert at_switch["label"] == f"{N_BARS + 1}.1" and not at_switch["pre_switch"]
    last_pre = c["labels"][N_BARS * 4 - 1]
    assert last_pre["label"] == f"{N_BARS}.4" and last_pre["pre_switch"]
    pre = [x["label"] for x in c["labels"] if x["pre_switch"]]
    assert len(pre) == N_BARS * 4 and pre[:8] == ["1.1", "1.2", "1.3", "1.4", "2.1", "2.2", "2.3", "2.4"]


def test_counter_uses_given_intro_bars(edit):
    _, e = edit
    c = intro_review.counter_labels(e.beats[N_BARS * 4 - 8:], e.entry_s, intro_bars=N_BARS)
    assert c["labels"][8]["label"] == "9.1" and c["labels"][0]["label"] == "7.1"


def test_fx_rows_stack_overlaps_and_absent_is_empty():
    rows = intro_review.fx_rows([{"name": "b", "start_s": 4.0, "end_s": 6.0}, {"name": "a", "start_s": 1.0, "end_s": 5.0},
                                 {"name": "c", "start_s": 5.0, "end_s": 7.0}])
    got = {r["name"]: r for r in rows}
    assert (got["a"]["start_s"], got["a"]["end_s"], got["a"]["row"]) == (1.0, 5.0, 0)
    assert got["b"]["row"] == 1 and got["c"]["row"] == 0          # c starts when a ends, b overlaps both
    assert intro_review.fx_rows(None) == [] and intro_review.fx_rows([]) == []


def test_kicks_on_grid_are_not_flagged_and_a_late_kick_is(edit):
    _, e = edit
    drums = e.audio
    ok = intro_review.kick_marks(drums, e.rate, e.beats, 10.0)
    assert len(ok) >= 8 and not any(k["flagged"] for k in ok)
    assert max(abs(k["offset_ms"]) for k in ok) < intro_review.KICK_TOL_S * 1e3
    off = np.array(e.beats, float)
    off[6] += 0.035                                        # the line is 35 ms after the kick: inside the 50 ms tolerance (DJAI-445)
    near = intro_review.kick_marks(drums, e.rate, off, 10.0)
    hit = [k for k in near if abs(k["beat_s"] - off[6]) < 1e-3]
    assert hit and not hit[0]["flagged"] and -42 < hit[0]["offset_ms"] < -28 and sum(k["flagged"] for k in near) == 0
    off[6] += 0.020                                        # 55 ms: over it (a kick more than the 60 ms search from its line is a missing kick)
    bad = intro_review.kick_marks(drums, e.rate, off, 10.0)
    hit = [k for k in bad if abs(k["beat_s"] - off[6]) < 1e-3]
    assert hit and hit[0]["flagged"] and -62 < hit[0]["offset_ms"] < -48
    assert sum(k["flagged"] for k in bad) == 1
    assert intro_review.KICK_TOL_S == 0.050


def test_loop_seams_are_the_reports_and_the_switch_is_not_a_seam(edit):
    _, e = edit
    d = intro_review.review_data(e.audio, e.rate, report_for(e, seams_s=[3.9, 7.8, e.entry_s]))
    assert d["seams_s"] == [3.9, 7.8] and d["switch_s"] == round(e.entry_s, 4)


def test_vocal_lane_uses_the_layer_and_otherwise_says_it_is_a_proxy(edit):
    case, e = edit
    b0, r = case.truth["b_groove_s"], e.rate
    vocal = np.zeros_like(e.audio)
    song_vocal = case.layers["vocal"][int(b0 * r):]
    vocal[int(e.entry_s * r):int(e.entry_s * r) + len(song_vocal)] = song_vocal[:len(vocal) - int(e.entry_s * r)]
    lane = intro_review.vocal_lane(e.audio, r, vocal)
    assert lane["source"] == "edit vocal layer"
    start = e.entry_s + (case.truth["section_b_start_s"] - b0)
    assert abs(lane["spans"][0][0] - start) < 0.1 and lane["spans"][0][1] > start + 3
    assert not any(a < e.entry_s - 0.1 for a, _ in lane["spans"])
    assert "proxy" in intro_review.vocal_lane(e.audio, r, None)["source"]


def test_phrase_marks_from_analysis_and_from_tempo(edit):
    _, e = edit
    bars = [round(100.0 + 2.0 * i, 3) for i in range(80)]
    rec = {"grid": {"bars": bars}, "first_vocal_bar": 12, "chorus": {"occurrences": [{"start_bar": 20}]}}
    rep = {"source_t0_s": 100.0, "switch_src_s": 100.0}
    ph = intro_review.phrase_marks(rep, rec, 30.0, 2.0, 400.0)
    assert ph["source"] == "analysis record"
    assert [(m["t"], m["bars"], m["sixteen"]) for m in ph["marks"][:3]] == [(46.0, 8, False), (62.0, 16, True), (78.0, 24, False)]
    assert ph["first_vocal_s"] == 30.0 + 24.0 and ph["first_chorus_s"] == 30.0 + 40.0
    ph2 = intro_review.phrase_marks({}, None, e.entry_s, 2.0, e.entry_s + 40)
    assert "edit tempo" in ph2["source"] and [m["bars"] for m in ph2["marks"]] == [8, 16]
    assert ph2["marks"][0]["t"] == round(e.entry_s + 16.0, 4) and ph2["first_vocal_s"] is None


def test_clipping_ticks_at_the_over(edit):
    _, e = edit
    x = np.zeros((e.rate * 4, 2), np.float32)
    x[int(1.5 * e.rate)] = [0.99, 0.99]                          # -0.09 dBFS sample peak, over -1
    x[int(2.5 * e.rate)] = [0.80, 0.80]                          # -1.9 dBFS: under the line (-1 dBTP, DJAI-447)
    t = intro_review.clip_ticks(x, e.rate)
    assert intro_review.CLIP_DBTP == -1.0
    assert len(t) == 1 and abs(t[0]["t"] - 1.5) < 0.001 and t[0]["dbtp"] > -1.0
    x[int(3.0 * e.rate)] = [0.92, 0.92]                          # -0.7 dBFS: over the new ceiling, under the old -0.3
    assert len(intro_review.clip_ticks(x, e.rate)) == 2
    assert intro_review.clip_ticks(e.audio, e.rate) == []        # the fixture peaks at 0.7


def test_intersample_peak_is_found_between_samples():
    r = 44100
    t = np.arange(r) / r
    x = np.sin(2 * np.pi * 11025 * t + np.pi / 4) * 0.99          # samples at +-0.70: true peak 0.99
    ticks = intro_review.clip_ticks(np.stack([x, x], 1).astype(np.float32), r)
    assert ticks and ticks[0]["dbtp"] > -1.0


def test_low_band_correlation_is_one_for_mono_and_minus_one_for_antiphase():
    r = 44100
    t = np.arange(r * 2) / r
    s = (0.5 * np.sin(2 * np.pi * 60 * t)).astype(np.float32)
    mono = intro_review.low_corr(np.stack([s, s], 1), r)
    assert min(v for v in mono["corr"][3:] if v is not None) > 0.99
    anti = intro_review.low_corr(np.stack([s, -s], 1), r)
    assert max(v for v in anti["corr"][3:] if v is not None) < -0.99
    assert intro_review.low_corr(np.zeros((r, 2), np.float32), r)["corr"][0] is None


def test_digital_silence_before_the_switch_is_marked(edit):
    _, e = edit
    x = e.audio.copy()
    a, b = int((e.entry_s - 0.4) * e.rate), int(e.entry_s * e.rate)
    x[a:b] = 0.0
    s = intro_review.digital_silences(x, e.rate, e.entry_s + 1.0)
    assert any(abs(p - (e.entry_s - 0.4)) < 0.01 and abs(q - e.entry_s) < 0.01 for p, q in s)


def test_loudness_line_has_400ms_windows_and_follows_the_level(edit):
    _, e = edit
    quiet = (e.audio * 0.1).astype(np.float32)
    a, b = intro_review.loudness_line(e.audio, e.rate), intro_review.loudness_line(quiet, e.rate)
    assert a["win_s"] == 0.4 and len(a["t"]) == len(a["lufs"]) > 100
    assert 15 < np.median(a["lufs"]) - np.median(b["lufs"]) < 25


def test_picture_is_written_fast_with_every_lane(edit, tmp_path):
    case, e = edit
    fx = [{"name": "riser", "start_s": e.entry_s - 3.0, "end_s": e.entry_s - 0.2},
          {"name": "snare roll", "start_s": e.entry_s - 1.0, "end_s": e.entry_s}]
    out = tmp_path / "x" / "song_review.png"
    t0 = time.process_time()
    d = intro_review.render_review_png(e.audio, e.rate, report_for(e, fx_timeline=fx), out, source=e.source, title="fixture")
    assert time.process_time() - t0 < 8.0                          # target about 5 s on the owner's PC; processor time, so a
    #                                                                 busy machine's waiting does not count
    assert out.is_file() and out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert [f["name"] for f in d["fx"]] == ["riser", "snare roll"] and d["fx"][1]["row"] == 1
    assert d["zoom_s"][0] == pytest.approx(max(0.0, e.entry_s - 8 * e.bar_s), abs=1e-3)
    assert d["zoom_s"][1] == pytest.approx(e.entry_s + 4 * e.bar_s, abs=1e-3)
    assert d["spectrogram_s"][0] == pytest.approx(e.entry_s - 2 * e.bar_s, abs=1e-3)
    assert d["kicks"]["of"] > 20 and d["kicks"]["flagged"] == 0
    assert isinstance(d["reasons"], list) and isinstance(d["notes"], list) and isinstance(d["verdict_pass"], bool)   # DJAI-437: the exact reasons ride with the numbers
    g = d["geometry"]
    assert len(g["panels"]) == 3 and all(p["right_px"] > p["left_px"] for p in g["panels"])
    from PIL import Image
    im = np.asarray(Image.open(out).convert("RGB")).astype(int)
    assert im.shape[1] == g["width_px"] and im.shape[0] == g["height_px"]
    # the fx overlay and strip change the picture
    out2 = tmp_path / "plain.png"
    d2 = intro_review.render_review_png(e.audio, e.rate, report_for(e), out2, source=e.source)
    assert d2["fx"] == []
    im2 = np.asarray(Image.open(out2).convert("RGB")).astype(int)
    assert im.shape == im2.shape and int((np.abs(im - im2).sum(axis=-1) > 60).sum()) > 3000


def test_picture_without_source_vocal_or_analysis_still_draws(edit, tmp_path):
    _, e = edit
    d = intro_review.render_review_png(e.audio, e.rate, {"entry_s": e.entry_s, "bpm": e.bpm, "beats": list(e.beats)},
                                       tmp_path / "bare.png")
    assert Path(d["png"]).is_file() and d["seams_s"] == [] and d["fx"] == []
    assert "proxy" in d["vocal"]["source"] and "edit tempo" in d["phrases"]["source"]


def test_edit_helper_takes_beats_seams_and_switch_from_the_edit(edit, tmp_path):
    _, e = edit
    d = intro_review.render_edit_review(e, {"fx_timeline": [{"name": "riser", "start_s": 1.0, "end_s": 2.0}]}, tmp_path / "h.png")
    assert d["seams_s"] == [round(s, 4) for s in e.splices_s if abs(s - e.entry_s) > 1e-3]
    assert d["fx"][0]["name"] == "riser" and d["switch_s"] == round(e.entry_s, 4)
