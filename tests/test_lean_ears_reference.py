"""Synthetic checks of the producer checks (djai.lean.ears.reference).

A small profile is built from synthetic "songs" (pink noise, a mono bass and kicks, each
with its own random tilt); one defect is injected per case and the matching check must
report it, while a fresh song of the same family stays clean. These establish that each
detector fires on the defect it is built for; they say nothing about the thresholds on
real music, which were checked on real mixes and mastered control songs (docs/PROGRESS.md).
"""
import json

import numpy as np
import pytest
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

from djai.lean.ears import critique, reference
from djai.lean.ears.reference import build_profile, chorus_lift, findings_of_song, measure, measure_song

from test_lean_ears import build

RATE = 44100
SECONDS = 12


def _band(x, lo, hi):
    return sosfiltfilt(butter(4, [lo, hi], "bandpass", fs=RATE, output="sos"), x)


def _pink(rng, n):
    spec = np.fft.rfft(rng.standard_normal(n))
    spec[1:] /= np.sqrt(np.arange(1, len(spec)))
    y = np.fft.irfft(spec, n)
    return y / np.max(np.abs(y))


def make_song(seed, *, level=0.3):
    """Stereo (n, 2): decorrelated pink noise over a mono bass and a four-on-the-floor kick."""
    rng = np.random.default_rng(seed)
    n = SECONDS * RATE
    t = np.arange(n) / RATE
    mid, side = _pink(rng, n), _pink(rng, n) * rng.uniform(0.25, 0.35)
    kick = np.zeros(n)
    hit = np.sin(2 * np.pi * 55 * np.arange(8000) / RATE) * np.exp(-np.arange(8000) / 1500)
    for i in range(0, n - 8000, RATE // 2):
        kick[i:i + 8000] += hit
    bass = np.sin(2 * np.pi * 55 * t) * rng.uniform(0.18, 0.24)
    tilt = rng.uniform(0.85, 1.15)                       # each song its own brightness
    centre = mid + tilt * 0.5 * _band(mid, 2000, 8000) + bass + 0.5 * kick
    return level * np.stack((centre + side, centre - side), axis=1).astype(np.float32)


def _vocal(seed, esses=0.0):
    rng = np.random.default_rng(seed)
    n = SECONDS * RATE
    t = np.arange(n) / RATE
    v = np.sin(2 * np.pi * 220 * t) * (np.sin(2 * np.pi * 2 * t) > -0.5)
    v = v + 0.03 * _band(rng.standard_normal(n), 5000, 10000) * (np.sin(2 * np.pi * 2 * t) > -0.5)
    if esses:
        v = v + esses * _band(rng.standard_normal(n), 5000, 10000) * (np.sin(2 * np.pi * 2 * t) > 0.9)
    return v.astype(np.float32)


@pytest.fixture(scope="module")
def profile():
    songs = [{"overall": measure(make_song(s), RATE, _vocal(s)), "sections": [],
              "chorus_lift_lu": 1.0 + 0.2 * s} for s in range(12)]
    return build_profile(songs)


def codes(x, profile, vocal=None):
    song = {"overall": measure(x, RATE, vocal), "sections": [], "chorus_lift_lu": None}
    return {f.code for f in findings_of_song(song, profile)}


def test_known_good_song_passes(profile):
    assert codes(make_song(100), profile, _vocal(100)) == set()


def test_harshness_detected(profile):
    x = make_song(101)
    y = x + 1.2 * _band(x.T, 2500, 5000).T.astype(np.float32)
    assert "harshness" in codes(y, profile)


def test_resonance_peak_detected(profile):
    x = make_song(102)
    t = np.arange(len(x)) / RATE
    tone = 0.05 * np.sin(2 * np.pi * 3100 * t).astype(np.float32)
    song = {"overall": measure(x + tone[:, None], RATE), "sections": [], "chorus_lift_lu": None}
    hit = [f for f in findings_of_song(song, profile) if f.code == "resonance_peak"]
    assert hit and abs(hit[0].evidence["hz"] - 3100) < 150
    assert hit[0].fix["action"] == "eq_notch"


def test_sibilance_detected_on_the_vocal(profile):
    assert "sibilance" in codes(make_song(103), profile, _vocal(103, esses=0.6))


def test_boomy_and_thin_low_end(profile):
    x = make_song(104)
    low = _band(x.T, 30, 110).T.astype(np.float32)
    assert "boomy_low_end" in codes(x + 2.0 * low, profile)
    assert "thin_low_end" in codes(x - 0.97 * low, profile)


@pytest.mark.parametrize("band", [(30, 110), (20, 18000)], ids=["bass", "whole"])
def test_mono_collapse_detected(profile, band):
    """One channel's band flipped: the mono sum cancels it."""
    x = make_song(105).copy()
    part = _band(x[:, 1], *band).astype(np.float32)
    x[:, 1] = x[:, 1] - 2 * part
    song = {"overall": measure(x, RATE), "sections": [], "chorus_lift_lu": None}
    hit = [f for f in findings_of_song(song, profile) if f.code == "mono_collapse"]
    assert hit and hit[0].evidence["mono_loss_db"] < -6
    assert hit[0].confidence >= 0.8


def test_wide_low_end_detected(profile):
    x = make_song(106).copy()
    low = _band(x[:, 0], 30, 110).astype(np.float32)
    x[:, 0] += 0.5 * low                                 # bass leans left: side signal under 120 Hz
    x[:, 1] -= 0.5 * low
    assert "wide_low_end" in codes(x, profile)


def test_over_compression_detected(profile):
    x = make_song(107)
    assert "over_compressed" in codes(np.clip(x * 6, -0.5, 0.5) * 0.7, profile)


def test_chorus_lift(profile):
    assert chorus_lift("s", {}, 0.0, [-10.0], [-16.0], profile)[0].code == "no_chorus_lift"
    assert not chorus_lift("s", {}, 0.0, [-12.0], [-10.0], profile)
    assert not chorus_lift("s", {}, 0.0, [], [-10.0], profile)


def test_gain_does_not_move_tone(profile):
    x = make_song(108)
    a, b = measure(x, RATE), measure(x * 0.25, RATE)
    assert a["areas_db"]["presence"] == pytest.approx(b["areas_db"]["presence"], abs=0.01)
    assert a["crest_db"] == pytest.approx(b["crest_db"], abs=0.01)
    assert b["lufs_median"] < a["lufs_median"] - 11


def test_streamed_short_term_equals_common():
    from djai.lean.ears.common import short_term_lufs
    from djai.lean.ears.reference import short_term
    x = make_song(110)
    _, want = short_term_lufs(x, RATE)
    assert short_term(x, RATE) == pytest.approx(want, abs=0.01)


def test_song_from_files_uses_sections(tmp_path):
    x = make_song(109)
    sf.write(tmp_path / "s.wav", x, RATE)
    (tmp_path / "structure.json").write_text(json.dumps({"sections": [
        {"label": "intro", "index": 0, "start_bar": 0, "end_bar": 1},
        {"label": "verse", "index": 0, "start_bar": 1, "end_bar": 2}]}))
    (tmp_path / "analysis.json").write_text(json.dumps({"grid": {"bars": [0.0, 1.0, 11.0], "duration": 12.0}}))
    r = measure_song(tmp_path / "s.wav", tmp_path)
    assert [s["label"] for s in r["sections"]] == ["verse"]
    assert r["chorus_lift_lu"] is None


def _strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


def test_shipped_profile_is_aggregate_numbers_only():
    p = reference.load_profile()
    assert "one person's playlist" in p["about"] and p["sample"]["source"] == "one person's playlist"
    assert p["sample"]["n_songs"] >= 20
    allowed = {"overall", "verse", "chorus", "n", "tonal_db", "areas_db", "lufs_median", "lufs_p95", "crest_db",
               "side_ratio", "corr_floor", "low_ratio_db", "harsh_p95_db", "resonance_db", "sibilance_db",
               *reference.AREAS, *reference.WIDTH_BANDS}
    assert set(_strings(p["regions"])) <= allowed           # no names of songs anywhere in the numbers
    for region in p["regions"].values():
        band = region["areas_db"]["presence"]
        assert len(band) == len(reference.PERCENTILES) and band == sorted(band)
        assert not any(k.startswith("_") for k in region)


@pytest.mark.slow
def test_mix_checks_are_advisory_except_a_flipped_channel_which_blocks(tmp_path):
    """On a render: the checks run and stay advisory; a phase flip is physics, so it blocks."""
    out = tmp_path / "mix"
    out.mkdir()
    build(out)
    plain = critique(out, write=False)
    assert "producer" not in plain["errors"]
    assert not {f["critic"] for f in plain["findings"]} & {"reference", "tone", "stereo", "dynamics"}
    x, rate = sf.read(out / "mix.wav", dtype="float32", always_2d=True)
    x[int(70 * rate):, 1] *= -1                          # right channel flipped for the last song part
    sf.write(out / "mix.wav", x, rate, subtype="FLOAT")
    flipped = critique(out, write=False)
    hit = [f for f in flipped["findings"] if f["code"] == "mono_collapse"]
    assert hit and hit[0]["time_s"] > 65
    assert "mono_collapse" not in {f["code"] for f in flipped["advisory"]}
