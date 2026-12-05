"""Golden render: a short synthetic set must keep sounding the same (audit P2).

The render's numbers are compared with ``tests/golden/mix_songs.json``: per-bar RMS in
three bands, stereo width and peak of ``mix.wav``, plus the plan's tempo and bar map.
No audio is stored, and a failure names the bars and bands that moved.

If you changed the sound on purpose, regenerate it and say what moved in the PR::

    DJAI_UPDATE_GOLDEN=1 python -m pytest tests/test_lean_golden.py

A refactor must never need that. Numbers, not a hash, because the same render differs
in its last bits across platforms. The set plays the shapes the transition chooser uses: an
exit-shape blend, a big-gap join and the old tempo cut (echo-out and drop; the generated bridge
that used to play there was dropped, DJAI-304). ``keep_pitch`` would send the blend's intro through Rubber Band, whose output depends on the FFmpeg build, so varispeed stands in
for it here: the stretch itself is not covered. Passing says the output did not move, not that it
sounds good.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from scipy.signal import butter, sosfilt

from djai.lean import gainride, stretch
from djai.lean.mix import Deck, plan, render
from djai.lean.mix.deck import TEMPO_CUT, Shape

GOLDEN = Path(__file__).parent / "golden" / "mix_songs.json"
RATE = 44100
DB_TOLERANCE = 0.05       # per-bar levels; a real change of 0.2 dB must fail
GAIN_TOLERANCE_DB = 0.3   # the master's MP3-overshoot trim depends on the encoder build
REPORT_TOLERANCE = 0.01   # seconds, BPM and ratios in the plan
DB_FLOOR = -80.0          # silent bars: below this, only rounding noise is left
REPORT_KEYS = ("duration_s", "transitions", "tempo_per_global_bar", "beats_per_global_bar",
               "bar_bounds_s", "tempo_ratio_per_deck", "handovers", "tempo_cuts")


EXIT_BLEND = Shape(technique="long_blend", family="long_blend", overlap=8, echo=False, fade_beats=1.0, low_out_bars=2, bass_late=True)
BIG_GAP = Shape(technique="big_gap", family="big_gap", overlap=0, intro_bars=0, sweep_bars=0, echo=True, effect=False, fade_beats=0.25,
                low_out_bars=2, stems_out_bars=(4, 2), hold="vocal")


def _song(name: str, bpm: float, nbars: int, seed: int, root_hz: float, *, exit_bar=None, hold=None,
          stem_intro=False, level=1.0, camelot=None) -> Deck:
    """Kick, chord, hats and a sung line: every band, the vocal paths and the limiter.
    ``stem_intro``: a harmonic intro stem, which brings in melody taming on a blend.
    ``level``: a quieter song makes the seam ride act at the handover."""
    rng = np.random.default_rng(seed)
    bar = int(round(RATE * 240 / bpm))
    beat = bar // 4
    n = bar * nbars
    t = np.arange(n) / RATE
    chord = sum(np.sin(2 * np.pi * root_hz * r * t) for r in (1.0, 1.25, 1.5)) * 0.05
    mix = np.stack((chord * 1.1, chord * 0.9), axis=1)
    kick = 0.6 * np.sin(2 * np.pi * 55 * np.arange(beat // 2) / RATE) * np.exp(-np.arange(beat // 2) / (0.05 * RATE))
    hat = rng.standard_normal((beat // 4, 2)) * 0.08 * np.exp(-np.arange(beat // 4) / (0.01 * RATE))[:, None]
    for k in range(0, n - beat, beat):
        mix[k:k + len(kick)] += kick[:, None]
        h = k + beat // 2
        mix[h:h + len(hat)] += hat
    vocals = np.zeros_like(mix)
    for b in range(8, nbars - 2):        # sung in phrases: 3 bars on, 1 off
        if b % 4 != 3:
            a, z = b * bar, (b + 1) * bar
            line = 0.12 * np.sin(2 * np.pi * root_hz * 4 * t[a:z]) * np.hanning(z - a)
            vocals[a:z] = line[:, None]
    mix += vocals
    other = np.stack((chord, chord), axis=1)[:8 * bar].astype(np.float32) if stem_intro else None
    d = Deck(name=name, mix=(mix * level).astype(np.float32), vocals=(vocals * level).astype(np.float32),
             bar_frames=[k * bar for k in range(nbars + 1)], bpm=bpm, beats_per_bar=4, exit_bar=exit_bar,
             intro_other=other, info={"choruses": [], **({"camelot": camelot} if camelot else {})})
    if hold is not None:
        d.info["tempo_hold_bar"] = hold
    if exit_bar is not None:      # the drums and bass a big-gap join pulls out
        a0 = (exit_bar - 8) * bar
        d.exit_stems = {"start": a0, "drums": ((mix - vocals - np.stack((chord * 1.1, chord * 0.9), axis=1)) * level).astype(np.float32)[a0:],
                        "bass": np.zeros((n - a0, 2), np.float32)}
    return d


def _bar_levels(wav: Path, bounds_s: list[float]) -> dict:
    x, rate = sf.read(wav, dtype="float64", always_2d=True)
    mono = x.mean(axis=1)
    low = sosfilt(butter(4, 150, "low", fs=rate, output="sos"), mono)
    high = sosfilt(butter(4, 2500, "high", fs=rate, output="sos"), mono)
    signals = {"low": low, "mid": mono - low - high, "high": high, "side": (x[:, 0] - x[:, 1]) / 2}
    edges = [int(round(s * rate)) for s in bounds_s]
    spans = [(a, b) for a, b in zip(edges, edges[1:]) if b > a]

    def db(v: float) -> float:
        return 20 * float(np.log10(max(v, 1e-12)))

    levels = {k: [db(np.sqrt(np.mean(s[a:b] ** 2))) for a, b in spans] for k, s in signals.items()}
    levels["peak"] = [db(np.abs(x[a:b]).max()) for a, b in spans]
    return levels


def _numbers_only(rows: list[dict]) -> list[dict]:
    """Plan rows without their prose: rewording a client note is not a change in sound."""
    return [{k: v for k, v in r.items() if not isinstance(v, str)} for r in rows]


def fingerprint(out: Path, report: dict) -> dict:
    gain = report["master"]["uniform_gain_db"]
    # bar levels before the master's trim, so the encoder build cannot move every bar at once
    levels = {k: [round(max(DB_FLOOR, v - gain), 3) for v in vals]
              for k, vals in _bar_levels(out / "mix.wav", report["bar_bounds_s"]).items()}
    plan_numbers = {k: report.get(k) for k in REPORT_KEYS}
    plan_numbers["handovers"] = _numbers_only(report["handovers"])
    plan_numbers["tempo_cuts"] = _numbers_only(report["tempo_cuts"])
    return {"uniform_gain_db": round(gain, 3), "report": plan_numbers, "bars": levels}


def _walk(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _walk(v, f"{path}.{k}" if path else str(k))
    elif isinstance(x, (list, tuple)):
        yield f"{path}#len", len(x)
        for i, v in enumerate(x):
            yield from _walk(v, f"{path}[{i}]")
    else:
        yield path, x


def differences(want: dict, got: dict) -> list[str]:
    """Readable list of everything that moved beyond its tolerance."""
    a, b = dict(_walk(want)), dict(_walk(json.loads(json.dumps(got))))
    out = []
    for k in sorted(a.keys() | b.keys()):
        if k not in a or k not in b:
            out.append(f"{k}: {'new' if k not in a else 'gone'}")
            continue
        u, v = a[k], b[k]
        if isinstance(u, (int, float)) and not isinstance(u, bool) and isinstance(v, (int, float)):
            tol = (GAIN_TOLERANCE_DB if k == "uniform_gain_db" else DB_TOLERANCE if k.startswith("bars.")
                   else REPORT_TOLERANCE)
            if abs(u - v) > tol:
                out.append(f"{k}: golden {u}, now {v} ({v - u:+.3f})")
        elif u != v:
            out.append(f"{k}: golden {u!r}, now {v!r}")
    return out


def render_golden_set(out: Path, *, ride: bool = True) -> dict:
    """The golden set rendered into ``out`` (the report). ``ride=False`` plans no master gain ride."""
    def rubberband_stand_in(pcm, tempo, rate, pitch=1.0):
        assert pitch == 1.0 and abs(tempo - 1.0) <= stretch.VARISPEED_MAX, "the golden scenario must stay within varispeed"
        return stretch.varispeed(pcm, tempo, rate)

    with pytest.MonkeyPatch.context() as mp:
        mp.delenv("DJAI_SOUND_LIB", raising=False)     # synthesized kit: same result on CI
        mp.setattr(stretch, "rubberband", rubberband_stand_in)
        if not ride:
            mp.setattr(gainride, "plan_envelope", lambda peaks, ms, rate, target: np.zeros(len(peaks)))
        decks = [_song("alpha", 124.0, 24, 1, 110.0, exit_bar=20, hold=12, camelot="8A"),     # blend
                 _song("bravo", 126.0, 24, 2, 146.83, exit_bar=20, hold=12, camelot="10A",    # big-gap join
                       stem_intro=True, level=0.7),
                 _song("charlie", 100.0, 20, 3, 98.0, exit_bar=16),                 # tempo cut
                 _song("delta", 128.0, 16, 4, 130.81, stem_intro=True)]
        return render(decks, plan(decks, overlap=8, allow_cuts=True, rate=RATE,
                                  techniques=[EXIT_BLEND, BIG_GAP, TEMPO_CUT]), out, rate=RATE,
                      master=False)       # the golden pins the engine's own levels; mastering has tests/test_lean_mastering.py


@pytest.fixture(scope="module")
def rendered_set(tmp_path_factory):
    out = tmp_path_factory.mktemp("golden")
    return out, render_golden_set(out)


@pytest.fixture(scope="module")
def rendered(rendered_set):
    return fingerprint(*rendered_set)


@pytest.mark.slow
def test_the_master_ride_moves_bars_only_inside_its_windows(rendered_set, tmp_path):
    """The same set with no master ride differs from it only where a ride was reported, and by no more than
    the ride's depth: nothing else in the master moves a bar."""
    out, report = rendered_set
    plain = render_golden_set(tmp_path, ride=False)
    rides = report["master"]["limiter"]["ride"]["rides"]
    assert rides, "the golden set must contain a ride, or this test checks nothing"
    bounds = report["bar_bounds_s"]
    with_ride, without = _bar_levels(out / "mix.wav", bounds), _bar_levels(tmp_path / "mix.wav", bounds)
    for band, vals in with_ride.items():
        for i, (a, b) in enumerate(zip(bounds, bounds[1:])):
            moved = vals[i] - without[band][i]
            window = [r for r in rides if r["start_s"] < b and r["end_s"] > a]
            if not window:
                assert abs(moved) <= DB_TOLERANCE, f"{band}[{i}] moved {moved:+.3f} dB outside every ride window"
            else:
                assert -max(r["reduction_db"] for r in window) - DB_TOLERANCE <= moved <= DB_TOLERANCE, (band, i, moved)
    assert plain["master"]["limiter"]["ride"]["n_rides"] == 0


@pytest.mark.slow
def test_render_matches_golden(rendered):
    if os.environ.get("DJAI_UPDATE_GOLDEN"):
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(json.dumps(rendered, indent=0, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        return
    moved = differences(json.loads(GOLDEN.read_text(encoding="utf-8")), rendered)
    assert not moved, (f"the render moved in {len(moved)} place(s), first 30:\n" + "\n".join(moved[:30])
                       + "\nIf this is on purpose: DJAI_UPDATE_GOLDEN=1 python -m pytest tests/test_lean_golden.py,"
                         " and say what moved in the PR.")


def test_tolerance_catches_a_small_level_change():
    want = json.loads(GOLDEN.read_text(encoding="utf-8"))
    got = json.loads(json.dumps(want))
    assert differences(want, got) == []
    got["bars"]["low"][3] += 0.2
    assert [m.split(":")[0] for m in differences(want, got)] == ["bars.low[3]"]
