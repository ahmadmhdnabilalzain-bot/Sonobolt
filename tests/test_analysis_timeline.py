"""BUILD-LIST items 2 and 3: playback-lead contract (ffmpeg-encoded click track + canned ffprobe output) and
hot-start padding (a toy zero-state tracker stands in for Beat This, so CI needs no model)."""
from __future__ import annotations

import shutil

import numpy as np
import pytest
import soundfile as sf

from djai.lean import audio_io
from djai.lean.analysis import schema
from djai.lean.analysis import timeline as T

needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg missing")
RATE = 44100


def _click_wav(path, times=(0.5, 1.0, 1.5, 2.0), dur=3.0):
    x = np.zeros(int(dur * RATE), np.float32)
    for t in times:
        x[int(round(t * RATE)):int(round(t * RATE)) + 200] = 0.8
    sf.write(str(path), x, RATE, subtype="FLOAT")
    return x


def _first_click_s(y, thr=0.05):
    y = y.mean(axis=1) if y.ndim == 2 else y
    return int(np.argmax(np.abs(y) > thr)) / RATE


# ------------------------------------------------------------------------------------ playback lead
@needs_ffmpeg
def test_mp3_click_track_reports_the_lame_delay_and_one_frame(tmp_path):
    _click_wav(tmp_path / "c.wav")
    audio_io.encode_mp3(tmp_path / "c.wav", tmp_path / "c.mp3")
    lead = T.playback_lead_ms(tmp_path / "c.mp3")
    assert lead["codec"] == "mp3" and lead["gapless_info"] is True
    assert lead["start_time_ms"] == pytest.approx(1105 / RATE * 1000, abs=1.0)        # 1105 samples = 25.06 ms
    assert lead["frame_ms"] == pytest.approx(1152 / RATE * 1000, abs=0.01)
    assert lead["playback_lead_ms"] == pytest.approx(lead["start_time_ms"] + lead["frame_ms"], abs=0.01)
    assert lead["playback_lead_ms"] == pytest.approx(51.18, abs=1.0)


@needs_ffmpeg
def test_ffmpeg_decode_trims_the_delay_so_analysis_clicks_sit_at_true_time(tmp_path):
    _click_wav(tmp_path / "c.wav")
    audio_io.encode_mp3(tmp_path / "c.wav", tmp_path / "c.mp3")
    audio_io.decode_to_wav(tmp_path / "c.mp3", tmp_path / "d.wav")
    y, sr = sf.read(str(tmp_path / "d.wav"), dtype="float32")
    assert sr == RATE
    assert _first_click_s(y) == pytest.approx(0.5, abs=0.002)       # analysis timeline = true time
    # a decoder that does not trim would put it playback_lead_ms later
    lead = T.playback_lead_ms(tmp_path / "c.mp3")["playback_lead_ms"]
    assert T.analysis_to_playback_s(0.5, lead) == pytest.approx(0.5 + lead / 1000)


@needs_ffmpeg
def test_wav_has_zero_lead_and_mp3_without_gapless_header_has_zero(tmp_path):
    _click_wav(tmp_path / "c.wav")
    w = T.playback_lead_ms(tmp_path / "c.wav")
    assert w["playback_lead_ms"] == 0.0 and w["gapless_info"] is False
    import subprocess
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp_path / "c.wav"), "-c:a", "libmp3lame",
                    "-write_xing", "0", str(tmp_path / "n.mp3")], check=True)
    n = T.playback_lead_ms(tmp_path / "n.mp3")
    assert n["codec"] == "mp3" and n["playback_lead_ms"] == 0.0 and "without a gapless header" in n["assumption"]


def test_canned_probe_cases():
    mp3 = T.lead_from_probe({"streams": [{"codec_name": "mp3", "sample_rate": "44100", "start_time": "0.025057"}]})
    assert mp3["playback_lead_ms"] == pytest.approx(25.057 + 26.122, abs=0.01)
    low = T.lead_from_probe({"streams": [{"codec_name": "mp3", "sample_rate": "22050", "start_time": "0.050"}]})
    assert low["frame_ms"] == pytest.approx(576 / 22050 * 1000, abs=0.01)         # MPEG-2: 576-sample frames
    flac = T.lead_from_probe({"streams": [{"codec_name": "flac", "sample_rate": "44100", "start_time": "0.000000"}]})
    assert flac["playback_lead_ms"] == 0.0
    aac = T.lead_from_probe({"streams": [{"codec_name": "aac", "sample_rate": "44100", "start_time": "0.046"}]})
    assert aac["playback_lead_ms"] == pytest.approx(46.0) and "not measured" in aac["assumption"]


def test_missing_start_time_is_an_explicit_assumption_not_a_silent_default():
    na = T.lead_from_probe({"streams": [{"codec_name": "mp3", "sample_rate": "44100", "start_time": "N/A"}]})
    assert na["playback_lead_ms"] == 0.0 and na["gapless_info"] is None
    assert na["warnings"] and "assumed" in na["assumption"]
    empty = T.lead_from_probe({})
    assert empty["codec"] == "unknown" and empty["playback_lead_ms"] == 0.0


def test_timeline_block_fits_the_record_schema_and_build_without_a_file_is_a_status_block():
    blk = T.lead_from_probe({"streams": [{"codec_name": "mp3", "sample_rate": "44100", "start_time": "0.025057"}]})
    errs = []
    schema._check(blk, schema.SCHEMA["properties"]["timeline"], schema.SCHEMA, "$.timeline", errs)
    assert errs == []

    class Ctx:
        audio_path = None
    assert schema.is_status_block(T.build(Ctx()))


# ------------------------------------------------------------------------------------ hot start
def _kicks(start_on_kick: bool, rate=22050, bpm=120.0, dur=8.0, fade=0.0):
    P = 60 / bpm
    x = np.zeros(int(dur * rate))
    t = np.arange(int(0.2 * rate)) / rate
    k = np.exp(-t / 0.05) * np.sin(2 * np.pi * 60 * t)
    for i in range(int(dur / P) - 1):
        a = int(round((i * P + (0.0 if start_on_kick else 0.3)) * rate))
        x[a:a + len(k)] += k[:max(0, len(x) - a)]
    if fade:
        n = int(fade * rate)
        x[:n] *= np.linspace(0, 1, n)
    return x, rate, P


def _toy_tracker(x, rate):
    """A zero-state frame tracker: onset = rise of 10 ms frame energy, the first frame has nothing before it
    (so a kick already at full level in frame 0 is not an onset). Stands in for the failure Beat This shows."""
    x = x.mean(axis=1) if x.ndim == 2 else x
    hop = int(0.01 * rate)
    e = np.sqrt(np.add.reduceat(x ** 2, np.arange(0, len(x) - hop, hop)))
    d = np.diff(e, prepend=e[0])
    pk = np.flatnonzero((d > 0.3 * d.max()) & (d >= np.roll(d, 1)) & (d > np.roll(d, -1)))
    return pk * hop / rate


def test_hot_start_detection():
    x, rate, _ = _kicks(True)
    assert T.is_hot_start(x, rate)
    y, rate, _ = _kicks(False)
    assert not T.is_hot_start(y, rate)                            # silent first 300 ms
    z, rate, _ = _kicks(True, fade=0.5)
    assert not T.is_hot_start(z, rate)                            # fade-in: not padded


def test_cut_on_a_kick_loses_beat_one_without_the_pad_and_keeps_it_with_the_pad():
    x, rate, P = _kicks(True)
    plain = _toy_tracker(x, rate)
    assert plain.min() > 0.05                                     # documents the need: the beat at 0 is missed
    padded, pad_s = T.pad_hot_start(x, rate)
    assert pad_s == pytest.approx(0.05, abs=1e-3)
    b = _toy_tracker(padded, rate)
    nb, info = T.unpad_beats(b, pad_s, P)
    assert abs(nb[0]) <= 0.015                                    # first beat present within 15 ms of 0
    assert np.diff(nb[:5]) == pytest.approx([P] * 4, abs=0.02)


def test_non_hot_start_is_not_padded():
    x, rate, _ = _kicks(False)
    y, pad_s = T.pad_hot_start(x, rate)
    assert pad_s == 0.0 and y is x


def test_unpad_clamps_within_an_eighth_beat_and_drops_beyond():
    P = 0.5
    t, info = T.unpad_beats(np.array([0.0, 0.02, 0.05, 0.1, 0.5]), 0.05, P)   # -> -0.05 -0.03 0 .05 .45
    assert info == {"dropped": 0, "clamped": 2}                   # 1/8 beat = 62.5 ms: both clamped to 0
    assert t[0] == 0.0 and t[1] == 0.0 and t[2] == 0.0
    t2, info2 = T.unpad_beats(np.array([0.0, 0.5]), 0.1, P)       # -0.1 is beyond 62.5 ms: dropped
    assert info2["dropped"] == 1 and len(t2) == 1


def test_estimate_wrapper_pads_a_hot_file_and_maps_back(tmp_path):
    x, rate, P = _kicks(True, rate=22050)
    path = tmp_path / "hot.wav"
    sf.write(str(path), x, rate, subtype="FLOAT")
    seen = {}

    def estimate(p):
        y, r = sf.read(p, dtype="float32")
        seen["n"] = len(y)
        b = _toy_tracker(y, r)
        return b, b[::4]

    beats, downs, info = T.estimate_beats_hot_start(path, estimate, rate=rate)
    assert info["padded"] and info["pad_ms"] == pytest.approx(50.0, abs=0.1)
    assert seen["n"] == len(x) + int(0.05 * rate)
    assert abs(beats[0]) <= 0.015 and len(downs) >= 1
    quiet = _kicks(False, rate=22050)[0]
    sf.write(str(tmp_path / "q.wav"), quiet, rate, subtype="FLOAT")
    _, _, info2 = T.estimate_beats_hot_start(tmp_path / "q.wav", estimate, rate=rate)
    assert not info2["padded"] and seen["n"] == len(quiet)


# ------------------------------------------------------------------------------------ record wiring
@needs_ffmpeg
def test_assembled_record_carries_a_valid_timeline_block(tmp_path):
    from djai.lean.analysis import record
    audio = tmp_path / "t.wav"
    _click_wav(audio)
    audio_io.encode_mp3(audio, tmp_path / "t.mp3")
    work = tmp_path / "work"
    work.mkdir()
    rec = record.assemble(work, track_id="t", audio_path=tmp_path / "t.mp3")
    assert rec["timeline"]["codec"] == "mp3" and rec["timeline"]["playback_lead_ms"] == pytest.approx(51.18, abs=1.0)
    assert schema.validate(rec) == [] and schema.leaks(rec) == []
    none = record.assemble(work, track_id="t")                       # no audio file: a status block, still valid
    assert schema.is_status_block(none["timeline"]) and schema.validate(none) == []
