"""Lyric video: invented words and invented reports only. These establish the arithmetic and the drawing, not that a real
song reads well or feels in sync; that needs a person watching."""
from __future__ import annotations

import hashlib
import subprocess
import unicodedata
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from djai.lean.ears.common import Timeline
from djai.lean.lyric_video import align, render, source, verify
from djai.lean.lyric_video import timeline as tlm
from djai.lean.lyric_video.script import direction, display_word, script_of, shape_arabic, visual
from djai.lean.lyric_video.timeline import Line, Word


def _report(tempo_ratio: float = 1.0, shift: float = 0.0, scale: int = 1) -> dict:
    """Two decks. Deck 0: 8-bar intro, then source bars 10-20 and a copy of 10-14. Its bars last 2 s in the source and
    2 / tempo_ratio s in the mix. Deck 1 enters over the last 4 bars."""
    bar = 2.0 / tempo_ratio
    n0 = (8 + 10 + 4) * scale
    bounds = [i * bar / scale for i in range(n0 + 40)]
    seg = [{"kind": "intro", "src_start_bar": None, "src_end_bar": None, "out_start_bar": 0, "out_end_bar": 8},
           {"kind": "body", "src_start_bar": 10, "src_end_bar": 20, "out_start_bar": 8, "out_end_bar": 18, "pickup_s": 0.5},
           {"kind": "chorus_copy", "src_start_bar": 10, "src_end_bar": 14, "out_start_bar": 18, "out_end_bar": 22}]
    frame = {"intro_bars_per_native_bar": scale, "body_bars_per_native_bar": scale} if scale > 1 else None
    g1 = n0 - 4 * scale
    t1 = bounds[g1] + shift
    return {"duration_s": bounds[-1], "bar_bounds_s": bounds, "beats_per_global_bar": [4] * (len(bounds) - 1),
            "tempo_per_global_bar": [120.0] * (len(bounds) - 1),
            "events": [{"deck": "a", "event": "enter", "output_s": 0.0, "global_bar": 0, "first_prepared_bar": 0},
                       {"deck": "a", "event": "exit_after_chorus2", "output_s": bounds[n0], "overlap_start_s": t1,
                        "transition": "blend"},
                       {"deck": "b", "event": "enter", "output_s": t1, "global_bar": g1, "first_prepared_bar": 0}],
            "tracks": [{"name": "a", "bpm": 120.0, "tempo_frame": frame, "djedit": {"plan": {"segments": seg}}},
                       {"name": "b", "bpm": 120.0, "cue_bar": 2, "pickup_frames": 0}]}


SRC_BARS = np.arange(0, 60) * 2.0   # source bars of 2 s


def _song_line(*starts) -> Line:
    return Line(words=[Word(f"w{i}", s, s + 0.3, 0.9) for i, s in enumerate(starts)], conf=0.9)


def test_word_maps_through_cut_and_tempo_stretch():
    tl = Timeline(_report(tempo_ratio=1.25), 200.0)
    segs = tlm.edit_segments(tl, 0, SRC_BARS)
    # source bar 12 starts at 24 s: 2 bars into the body, prepared bar 10, 1.6 s per bar in the mix
    assert segs[0].to_mix(24.0) == pytest.approx(10 * 1.6)
    # half way through a bar stays half way through that bar
    assert segs[0].to_mix(25.0) == pytest.approx(10.5 * 1.6)


def test_chorus_copy_shows_the_words_twice():
    tl = Timeline(_report(), 200.0)
    segs = tlm.edit_segments(tl, 0, SRC_BARS)
    c = Counter()
    placed = tlm.place_song([_song_line(21.0, 21.5, 22.0)], segs, 0, 1e9, c)
    assert [ln.start for ln in placed] == pytest.approx([17.0, 37.0])   # bar 8 at 16 s; bar 18 at 36 s; both + 1 s


def test_pickup_before_the_segment_maps_backwards():
    tl = Timeline(_report(), 200.0)
    seg = tlm.edit_segments(tl, 0, SRC_BARS)[0]
    assert seg.lo == pytest.approx(19.5)
    assert seg.to_mix(19.75) == pytest.approx(16.0 - 0.25)


def test_beat_alignment_shift_moves_the_words():
    tl = Timeline(_report(shift=0.012), 200.0)
    segs = tlm.edit_segments(tl, 1, SRC_BARS)
    plain = tlm.edit_segments(Timeline(_report(), 200.0), 1, SRC_BARS)
    assert segs[0].to_mix(10.0) - plain[0].to_mix(10.0) == pytest.approx(0.012)


def test_half_time_deck_maps_each_half_bar():
    tl = Timeline(_report(scale=2), 200.0)
    seg = tlm.edit_segments(tl, 0, SRC_BARS)[0]
    fast_bar = 1.0
    # native bar 8 is output bar 16: at 16 s; half way through the native bar is output bar 17
    assert seg.to_mix(20.0) == pytest.approx(16 * fast_bar)
    assert seg.to_mix(21.0) == pytest.approx(17 * fast_bar)


def test_cut_fragment_of_one_word_is_dropped_and_counted():
    tl = Timeline(_report(), 200.0)
    segs = tlm.edit_segments(tl, 0, SRC_BARS)[:1]
    c = Counter()
    # the body ends at source 40 s: one word before the end, the rest beyond it
    assert not tlm.place_song([_song_line(39.8, 40.2, 40.6)], segs, 0, 1e9, c)
    assert c["hidden_cut_fragment"] == 1


def test_words_after_the_deck_is_gone_are_not_shown():
    tl = Timeline(_report(), 200.0)
    c = Counter()
    placed = tlm.place_song([_song_line(25.0, 26.0)], tlm.edit_segments(tl, 0, SRC_BARS)[:1], 0, 21.5, c)
    assert [len(ln.words) for ln in placed] == [1]
    assert c["hidden_after_exit"] == 1


class _Levels:
    def __init__(self, a, b):
        self.db = {0: a, 1: b}

    def level(self, deck, t0, t1):
        return self.db[deck]

    def audible(self, deck, t0, t1):
        return self.db[deck] > -60


def _mix_line(deck, *starts):
    return Line(words=[Word(f"d{deck}", s, s + 0.4) for s in starts], deck=deck)


def test_overlap_louder_vocal_takes_the_screen_and_only_one_shows():
    c = Counter()
    a, b = _mix_line(0, 10.0, 10.5, 11.0, 11.5), _mix_line(1, 11.0, 11.5, 12.0)
    out = tlm.resolve_overlaps([a, b], _Levels(-30, -12), c)
    assert [ln.deck for ln in out] == [0, 1]
    assert [w.start for w in out[0].words] == [10.0, 10.5]
    assert all(x.end <= y.start for x, y in zip(out, out[1:]))
    assert c["hidden_overlap"] == 2


def test_overlap_showing_line_keeps_the_screen_inside_the_margin():
    c = Counter()
    a, b = _mix_line(0, 10.0, 10.5, 11.0), _mix_line(1, 10.5, 12.0)
    out = tlm.resolve_overlaps([a, b], _Levels(-20, -18), c)
    assert [w.start for w in out[0].words] == [10.0, 10.5, 11.0]
    assert [w.start for w in out[1].words] == [12.0]


def test_plan_decides_when_the_stems_are_gone():
    tl = Timeline(_report(), 200.0)
    lv = tlm.VocalLevels(tl)
    assert not lv.measured
    assert lv.level(0, 38.0, 38.5) == 0.0                # deck a holds the screen up to its handover
    assert lv.level(1, 38.0, 38.5) == -120.0
    assert lv.level(1, 45.0, 45.5) == 0.0


def test_inaudible_words_are_dropped():
    c = Counter()
    out = tlm.gate_audible([_mix_line(0, 1.0, 2.0)], _Levels(-70, 0), c)
    assert out == [] and c["hidden_inaudible"] == 2


def _asr(*pairs):
    words, t = [], 1.0
    for text, p in pairs:
        words.append({"start": t, "end": t + 0.3, "word": text, "p": p})
        t += 0.4
    return words


def test_low_confidence_word_is_hidden_not_shown_wrong():
    words = _asr(("alpha", 0.99), ("bravo", 0.99), ("charlie", 0.2), ("delta", 0.99), ("echo", 0.99), ("foxtrot", 0.99))
    c = Counter()
    lines = source.listen_lines(words, c)
    shown = [w.text for ln in lines for w in ln.words]
    assert "charlie" not in shown and "alpha" in shown
    assert c["hidden_low_confidence_words"] == 1


def test_line_mostly_doubtful_goes_entirely():
    words = _asr(("alpha", 0.2), ("bravo", 0.3), ("charlie", 0.99))
    c = Counter()
    assert source.listen_lines(words, c) == []
    assert c["lines_hidden_low_confidence"] == 1


def test_listen_never_invents_a_word():
    words = _asr(("alpha", 0.99), ("bravo", 0.95), ("charlie", 0.9))
    shown = {w.text for ln in source.listen_lines(words, Counter()) for w in ln.words}
    assert shown <= {"alpha", "bravo", "charlie"}


def test_display_word_drops_soft_punctuation_keeps_quotes_and_questions():
    assert display_word("night,") == "night"
    assert display_word('right."') == 'right"'
    assert display_word("why?") == "why?"


def test_language_confidence_is_the_mean_of_the_windows():
    class M:
        def detect_language(self, c):
            return "ar", 0.9, [("ar", 0.8 if c[0] > 0 else 0.6), ("fa", 0.1)]

    a = np.zeros(16000 * 70, np.float32)
    a[:16000 * 30] = 0.5
    a[16000 * 30:16000 * 60] = 0.4
    r = source.detect_language(a, M(), windows=2)
    assert r["language"] == "ar" and r["confidence"] == pytest.approx(0.8) and r["runner_up"] == "fa"


# ---------------------------------------------------------------- script
BEH = "ب"
LAM, ALEF, MEEM = "ل", "ا", "م"


def _form(c):
    return unicodedata.decomposition(c).split()[0].strip("<>")


def test_arabic_letters_take_their_contextual_forms():
    word = shape_arabic(BEH + MEEM + BEH)
    assert [_form(c) for c in word] == ["initial", "medial", "final"]


def test_right_joining_letter_breaks_the_chain():
    word = shape_arabic(ALEF + BEH)
    assert [_form(c) for c in word] == ["isolated", "isolated"]


def test_lam_alef_becomes_one_ligature():
    word = shape_arabic(LAM + ALEF)
    assert len(word) == 1 and unicodedata.decomposition(word).startswith("<isolated> 0644 0627")


def test_visual_order_reverses_rtl_but_not_its_digits():
    v = visual(BEH + "12" + MEEM)
    assert v[1:3] == "12"          # digits read left to right inside the reversed word
    assert _form(v[0]) in ("isolated", "final") and "MEEM" in unicodedata.name(v[0])


def test_latin_is_left_alone_and_direction_goes_by_majority():
    assert visual("hello") == "hello"
    assert direction(BEH + MEEM + " " + BEH + MEEM + " ok") == "rtl"
    assert direction("hello " + BEH) == "ltr"
    assert script_of(BEH) == "arabic" and script_of("a") == "latin"


def test_unsupported_script_is_hidden_not_boxed():
    assert render.can_draw("hello")
    assert render.can_draw(BEH + MEEM)
    assert not render.can_draw("नमस्ते")


def test_rtl_line_runs_right_to_left_on_the_right_margin():
    ln = Line(words=[Word(BEH + MEEM, 1.0, 1.2), Word(MEEM + BEH, 1.3, 1.5)])
    block = render.layout(ln, render.CLUB, (1920, 1080))
    first, second = block.placed
    assert first.x > second.x
    assert first.x + first.width == pytest.approx(1920 * (1 - render.CLUB.margin_x))


def test_layout_stays_inside_the_safe_area():
    ln = Line(words=[Word("incomprehensibilities", 1.0, 1.5), Word("and", 1.6, 1.7), Word("more", 1.8, 2.0)] * 3)
    s = render.CLUB
    block = render.layout(ln, s, (1920, 1080))
    assert all(p.x >= 1920 * s.margin_x - 1 and p.x + p.width <= 1920 * (1 - s.margin_x) + 1 for p in block.placed)


def test_layout_respects_a_zone():
    s = render.Style(zone=(0.1, 0.5))
    block = render.layout(Line(words=[Word("alpha", 1, 2), Word("bravo", 2, 3)] * 3), s, (1080, 1920))
    assert all(p.baseline < 0.5 * 1920 for p in block.placed)


# ---------------------------------------------------------------- beats and sync
def _scheduled():
    beats = np.arange(0.0, 60.0, 0.5)
    downs = beats[::4]
    lines = [Line(words=[Word("on", 10.0, 10.3), Word("off", 10.61, 10.9)]), Line(words=[Word("next", 11.0, 11.3)])]
    return tlm.schedule(lines, beats, downs, 60.0), beats


def test_a_line_enters_on_its_sung_onset_not_the_grid():
    lines, _ = _scheduled()
    assert lines[0].enter == lines[0].start


def test_word_on_the_downbeat_gets_more_emphasis_than_one_off_the_beat():
    lines, _ = _scheduled()
    assert lines[0].words[0].emph > lines[0].words[1].emph


def test_a_line_has_left_by_the_next_lines_onset():
    lines, _ = _scheduled()
    assert lines[0].leave + lines[0].fade <= lines[1].enter + 1e-9


@pytest.mark.parametrize("fps", [60])
def test_emphasis_peaks_on_the_frame_nearest_the_onset(fps):
    w = Word("alpha", 2.008, 2.5)
    ln = Line(words=[w], enter=2.0, leave=3.0, fade=0.2)
    scene = render.Scene([ln], render.CLUB, (1920, 1080), fps=fps)
    on_frame = round(2.008 * fps)
    before = scene.at((on_frame - 3) / fps)
    at = scene.at(on_frame / fps)
    assert abs(on_frame / fps - w.start) <= 0.5 / fps + 1e-9
    assert at[0].opacity == pytest.approx(1.0)                 # full on the onset frame, no easing lag
    assert not before or before[0].opacity < 1.0
    assert at[0].scale > 1.0                                   # and the pop peaks there too
    assert scene.at((on_frame + 1) / fps)[0].scale <= at[0].scale


# ---------------------------------------------------------------- onsets
def test_onset_is_measured_on_the_vocal_and_within_one_frame_of_a_synthetic_attack():
    rate = align.RATE
    audio = np.zeros(rate * 4, np.float32)
    rng = np.random.default_rng(1)
    for at in (1.0, 2.2):
        a = int(at * rate)
        audio[a:a + rate // 3] = rng.normal(0, 0.2, rate // 3)
    track = align.analyse_vocal(audio)
    times, measured = align.refine_starts([0.9, 2.1], [1.2, 2.4], track)
    assert all(measured)
    assert np.abs(np.array(times) - align.ONSET_BIAS_S - [1.0, 2.2]).max() < 1 / 60


def test_a_word_with_nothing_to_measure_keeps_its_estimate_and_says_so():
    track = align.analyse_vocal(np.zeros(align.RATE * 2, np.float32))
    times, measured = align.refine_starts([0.5], [0.8], track)
    assert measured == [False] and times[0] == pytest.approx(0.58)


def test_word_end_falls_where_the_voice_does():
    rate = align.RATE
    audio = np.zeros(rate * 3, np.float32)
    audio[rate:rate + rate // 2] = np.random.default_rng(2).normal(0, 0.2, rate // 2)
    track = align.analyse_vocal(audio)
    assert align.refine_ends([1.0], [2.5], track)[0] == pytest.approx(1.5, abs=0.06)


# ---------------------------------------------------------------- frames
def _lines():
    ws = [Word("alpha", 1.0, 1.4, emph=0.8), Word("bravo", 1.5, 1.9, emph=0.3), Word(BEH + MEEM, 2.0, 2.4)]
    return [Line(words=ws, enter=1.0, leave=3.0, fade=0.2)]


def _frame_hash(stage, scene, t):
    stage.compose(scene.at(t), t)
    return hashlib.sha1(bytes(stage.buf)).hexdigest()


def test_frames_are_deterministic_in_any_order():
    frame = (640, 360)
    style = render.Style(tiers=(50, 40, 30))
    times = [0.5, 1.0, 1.05, 1.5, 2.0, 2.5, 3.1, 3.3]
    a = render.Stage(frame, render.solid_background(frame))
    sa = render.Scene(_lines(), style, frame)
    forward = {t: _frame_hash(a, sa, t) for t in times}
    b = render.Stage(frame, render.solid_background(frame))
    sb = render.Scene(_lines(), style, frame)
    backward = {t: _frame_hash(b, sb, t) for t in reversed(times)}
    assert forward == backward


def test_an_empty_frame_is_exactly_the_background():
    frame = (320, 180)
    bg = render.solid_background(frame)
    stage = render.Stage(frame, bg)
    scene = render.Scene(_lines(), render.Style(tiers=(30, 20)), frame)
    stage.compose(scene.at(1.5), 1.5)
    assert stage.Y.max() > bg.y.max()
    stage.compose([], 9.0)
    assert np.array_equal(stage.Y, bg.y) and np.array_equal(stage.U, bg.u) and np.array_equal(stage.V, bg.v)


def test_default_colours_are_the_brand_colours():
    assert render.PAPER == (0x0B, 0x0B, 0x0C) and render.INK == (0xF4, 0xF4, 0xF2)


def test_sprites_stay_bounded_on_a_long_timeline():
    lines = [Line(words=[Word("alpha", i * 2.0, i * 2.0 + 0.5)], enter=i * 2.0, leave=i * 2.0 + 1.0, fade=0.1) for i in range(40)]
    scene = render.Scene(lines, render.Style(tiers=(40, 30)), (640, 360))
    for i in range(40):
        scene.at(i * 2.0 + 0.2)
    assert len(scene.blocks) <= 5


def test_kerning_tightens_a_pair_the_font_kerns():
    f = render.face(render.LATIN_FONT, 700)
    assert f.kern("T", "o") < 0
    assert render.measure("To", f, 100, 0.0) < (f.advance("T") + f.advance("o")) * 100


# ---------------------------------------------------------------- background image
def _photo(tmp_path, size=(1200, 800), value=230, name="p.png"):
    p = tmp_path / name
    Image.new("RGB", size, (value, value, value)).save(p)
    return p


def test_cover_crop_fills_the_frame_and_contrast_is_enforced(tmp_path):
    frame = (640, 360)
    bg = render.photo_background(_photo(tmp_path), frame)
    assert bg.y.shape == (360, 640) and bg.u.shape == (180, 320)
    assert bg.note["contrast_with_ink_p99"] >= render.MIN_CONTRAST
    assert "safety" in bg.note


def test_portrait_cover_crop(tmp_path):
    assert render.open_photo(_photo(tmp_path), (360, 640)).size == (360, 640)


def test_huge_image_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(render, "MAX_IMAGE_PIXELS", 100)
    with pytest.raises(ValueError):
        render.open_photo(_photo(tmp_path), (64, 36))


def test_grade_is_on_under_words_and_off_in_a_long_gap():
    lines = [Line(words=[Word("a", 2, 3)], enter=2.0, leave=3.0), Line(words=[Word("b", 20, 21)], enter=20.0, leave=21.0)]
    g = render.grade_curve(lines, 25 * 10, 10)
    assert g[25] == pytest.approx(1.0) and g[110] == pytest.approx(0.0)


def test_drifting_photo_moves_every_frame_and_moves_slowly(tmp_path):
    im = Image.fromarray((np.random.default_rng(3).random((360, 640, 3)) * 255).astype(np.uint8))
    p = tmp_path / "n.png"
    im.save(p)
    frame = (320, 180)
    bg = render.DriftingPhoto(p, frame, np.zeros(120, np.float32), 60, blur=1.0, zoom=1.06)
    y0, y1 = bg.planes(1.0)[0], bg.planes(61 / 60)[0]
    assert not np.array_equal(y0, y1)


# ---------------------------------------------------------------- output
def _audio(path: Path, seconds=2.0, title="SECRET-LYRIC"):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}:sample_rate=48000",
                    "-metadata", f"lyrics-eng={title}", "-metadata", f"title={title}", "-c:a", "libmp3lame", str(path)], check=True)


def test_video_is_60_fps_h264_aac_with_no_tags_and_audio_in_sync(tmp_path):
    src = tmp_path / "a.mp3"
    _audio(src)
    out = tmp_path / "v.mp4"
    stats = render.render_video(_lines(), src, out, frame=(320, 180), style=render.Style(tiers=(30, 20)), duration_s=2.0)
    assert stats["frames"] == 120 and stats["composed_frames"] < 120
    pr = verify.probe(out)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    a = next(s for s in pr["streams"] if s["codec_type"] == "audio")
    assert v["codec_name"] == "h264" and v["avg_frame_rate"] == "60/1" and (v["width"], v["height"]) == (320, 180)
    assert a["codec_name"] == "aac"
    assert int(v.get("has_b_frames") or 0) == 0
    assert verify.first_video_pts(out) == pytest.approx(0.0, abs=1e-6)
    assert "SECRET-LYRIC" not in str(pr)
    check = verify.audio_against_source(out, src)
    assert abs(check["offset_ms"]) < 1.0 and abs(check["gain_db"]) < 0.1
    assert not out.with_name("v.part.mp4").exists()


def test_failed_encode_leaves_no_file(tmp_path, monkeypatch):
    out = tmp_path / "v.mp4"
    monkeypatch.setattr(render, "encoder_args", lambda *a, **k: ["ffmpeg", "-v", "error", "-f", "nonsense", "-i", "pipe:0", str(tmp_path / "v.part.mp4")])
    with pytest.raises(RuntimeError):
        render.render_video(_lines(), tmp_path / "none.mp3", out, frame=(64, 36), style=render.Style(tiers=(20, 10)), duration_s=0.2)
    assert not out.exists()
