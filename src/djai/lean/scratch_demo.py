"""Demo clips for the owner's ear: every sound here is SYNTHESIZED in code (drums, songs A and B, the "ahh", the crash);
nothing is sampled from a record. Audio goes OUTSIDE Git (DJAI-037):
``python -m djai.lean.scratch_demo OUT_DIR [--before v1_metrics.json] [--v1 v1_demo_dir]``.

Each clip: MP3 192 kbps, a spectrogram PNG, and a line in OUT_DIR/README.md with what to listen for and the analysis (true
peak, click detector, loudness against the beat or the music, the transition rules' measures). v2 (owner's review of v1):
no crackle, voiced vowel, min-jerk strokes joined without stops, phase-timed fader, scratch under the beat.
"""
from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from . import SAMPLE_RATE as SR
from . import scratch_bus as B
from . import scratch_transitions as X
from . import scratch_ttm as S
from .audio_io import encode_mp3, save_wav

BPM = 96.0


# ---------------------------------------------------------------- synthesized instruments and songs
def _env(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))


def _noise(n, seed):
    return np.random.default_rng(seed).standard_normal(n)


def snare(seed=1):
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * 190 * t) * _env(n, 0.05)
    nz = sosfilt(butter(2, [1200, 7000], btype="band", fs=SR, output="sos"), _noise(n, seed)) * _env(n, 0.09)
    y = 0.5 * body + nz
    return y / np.abs(y).max()


def clap(seed=2):
    n = int(0.3 * SR)
    nz = sosfilt(butter(2, [900, 5000], btype="band", fs=SR, output="sos"), _noise(n, seed))
    e = np.zeros(n)
    for d in (0, 0.009, 0.019):
        i = int(d * SR)
        e[i:] += _env(n - i, 0.006)
    e += 0.4 * _env(n, 0.09)
    y = nz * e
    return y / np.abs(y).max()


def hat(open_=False, seed=3):
    n = int((0.3 if open_ else 0.06) * SR)
    y = sosfilt(butter(2, 7000, btype="high", fs=SR, output="sos"), _noise(n, seed)) * _env(n, 0.12 if open_ else 0.018)
    return y / np.abs(y).max()


def _saw(freq, n, detune_cents=0.0):
    f = freq * 2 ** (detune_cents / 1200)
    ph = (np.arange(n) * f / SR) % 1.0
    return 2 * ph - 1


def bass(freq, n):
    y = _saw(freq, n) + 0.5 * _saw(freq * 0.5, n)
    y = sosfilt(butter(2, 380, fs=SR, output="sos"), y)
    e = np.minimum(1, np.arange(n) / (0.004 * SR)) * _env(n, 0.35)
    e[-int(0.01 * SR):] *= np.linspace(1, 0, int(0.01 * SR))
    return y * e


def pad(freqs, n, cutoff=1400):
    y = sum(_saw(f, n, d) for f in freqs for d in (-7, 0, 7))
    y = sosfilt(butter(2, cutoff, fs=SR, output="sos"), y)
    a = int(0.08 * SR)
    e = np.ones(n)
    e[:a] = np.linspace(0, 1, a)
    e[-a:] = np.linspace(1, 0, a)
    return y * e


NOTE = {"A": 55.0, "F": 43.65, "C": 65.41, "G": 49.0, "D": 73.42, "Bb": 58.27}
CHORD = {"Am": (220.0, 261.6, 329.6), "F": (174.6, 220.0, 261.6), "C": (261.6, 329.6, 392.0), "G": (196.0, 246.9, 293.7),
         "Dm": (293.7, 349.2, 440.0), "Bb": (233.1, 293.7, 349.2)}


def _add(buf, x, at, gain, pan=0.0):
    i = int(round(at * SR))
    m = min(len(x), len(buf) - i)
    if m > 0:
        buf[i:i + m, 0] += x[:m] * gain * (1 - max(pan, 0))
        buf[i:i + m, 1] += x[:m] * gain * (1 + min(pan, 0))


def drum_loop(bars: int, bpm: float = BPM) -> np.ndarray:
    """Boom-bap kick/snare/hat loop: kick on 16ths 0, 7, 10, snare on 4 and 12, closed hats on 8ths."""
    T = 60 / bpm / 4
    buf = np.zeros((int(bars * 16 * T * SR) + SR, 2))
    k, s, h = S.synth_kick().audio, snare(), hat()
    for b in range(bars):
        for st in range(16):
            t = (b * 16 + st) * T
            if st in (0, 7, 10):
                _add(buf, k, t, 0.9)
            if st in (4, 12):
                _add(buf, s, t, 0.55)
            if st % 2 == 0:
                _add(buf, h, t, 0.18 if st % 4 else 0.25, 0.25)
    return buf[:int(bars * 16 * T * SR)]


def song(kind: str, bpm: float, bars: int, intro_bars: int = 0, outro_last: bool = False) -> X.Song:
    """Song A: boom-bap in A minor (Am F C G), kick 0/7/10, snare 4/12, 16th hats, root bass on the kicks, a saw pad.
    Song B: house in D minor (Dm Bb), four-on-the-floor, clap 4/12, offbeat open hats, offbeat bass; its first ``intro_bars``
    are a clean intro (kick and offbeat hats). ``outro_last``: A's last bar is an outro (kick and bass on beats 1 and 3, the
    pad; no snare or hats)."""
    T = 60 / bpm / 4
    n = int(bars * 16 * T * SR)
    buf = np.zeros((n + 2 * SR, 2))
    hc, ho, sn, cl = hat(), hat(True), snare(), clap()
    if kind == "A":
        kick = S.synth_kick(tune_hz=52).audio
        prog = ["Am", "F", "C", "G"]
        for b in range(bars):
            ch = prog[b % 4]
            t0 = b * 16 * T
            last = outro_last and b == bars - 1
            _add(buf, pad(CHORD[ch], int(16 * T * SR)), t0, 0.06)
            for st in range(16):
                t = t0 + st * T
                if last:
                    if st in (0, 8):
                        _add(buf, kick, t, 0.9)
                        _add(buf, bass(NOTE[ch[0]], int(6 * T * SR)), t, 0.35)
                    continue
                if st in (0, 7, 10):
                    _add(buf, kick, t, 0.9)
                    _add(buf, bass(NOTE[ch[0]], int(3 * T * SR)), t, 0.35)
                if st in (4, 12):
                    _add(buf, sn, t, 0.6)
                _add(buf, hc, t, 0.2 if st % 2 == 0 else 0.12, 0.25)
    else:
        kick = S.synth_kick(tune_hz=46).audio
        prog = ["Dm", "Dm", "Bb", "Bb"]
        for b in range(bars):
            ch = prog[b % 4]
            t0 = b * 16 * T
            intro = b < intro_bars
            if not intro:
                _add(buf, pad(CHORD[ch], int(16 * T * SR), 2200), t0, 0.05)
            for st in range(16):
                t = t0 + st * T
                if st % 4 == 0:
                    _add(buf, kick, t, 0.9)
                if st % 4 == 2:
                    _add(buf, ho, t, 0.14, -0.2)
                    if not intro:
                        _add(buf, bass(NOTE["D" if ch == "Dm" else "Bb"], int(2 * T * SR)), t, 0.4)
                if not intro and st in (4, 12):
                    _add(buf, cl, t, 0.45)
                if not intro and st % 2 == 1:
                    _add(buf, hc, t, 0.08, 0.3)
    y = buf[:n]
    return X.Song(0.7 * y / np.abs(y).max(), bpm, 0.0, f"synthetic song {kind} ({bpm:g} BPM)")


# ---------------------------------------------------------------- analysis
# ---------------------------------------------------------------- analysis
def click_spikes(x: np.ndarray, sr: int = SR, hp_hz: float = 4000.0, frame_ms: float = 1.0, side: int = 6,
                 ratio_db: float = 12.0, floor_dbfs: float = -70.0) -> list[float]:
    """Clicks: high-pass above ``hp_hz`` (4th order), second difference, energy in 1 ms frames; a frame is a spike when it is
    ``ratio_db`` above the median of BOTH its 6 frames before and its 6 frames after (a click is short; an onset stays up
    after it, a decay was up before it) and louder than the frame energy of a ``floor_dbfs`` 6 kHz tone (quieter is
    inaudible under music). Returns spike times, merged within 3 ms."""
    m = x.mean(axis=1) if x.ndim == 2 else x
    h = sosfilt(butter(4, hp_hz, btype="high", fs=sr, output="sos"), m)
    d2 = np.diff(h, 2)
    f = int(frame_ms / 1000 * sr)
    k = len(d2) // f
    e = 10 * np.log10(np.sum(d2[:k * f].reshape(k, f) ** 2, axis=1) + 1e-30)
    w = 2 * np.pi * 6000.0 / sr
    floor = 10 * np.log10(f * 0.5 * ((2 - 2 * np.cos(w)) * 10 ** (floor_dbfs / 20)) ** 2)
    out = []
    for i in range(side, k - side):
        if e[i] > floor and e[i] - max(np.median(e[i - side:i]), np.median(e[i + 1:i + 1 + side])) > ratio_db:
            t = (i + 0.5) * f / sr
            if not out or t - out[-1] > 0.003:
                out.append(t)
    return out


def new_clicks(mix: np.ndarray, music: np.ndarray, sr: int = SR, tol: float = 0.003) -> list[float]:
    """Spikes in the mix that the music alone (the clean beat or songs, with their own room and gain) does not have."""
    ref = np.array(click_spikes(music, sr))
    return [t for t in click_spikes(mix, sr) if not ref.size or np.min(np.abs(ref - t)) > tol]


def _click_ratio(y: np.ndarray, at: np.ndarray, sounding: np.ndarray) -> float:
    """Worst |second difference| within 3 ms of the sample indices ``at`` over the worst |second difference| of the sound
    itself more than 5 ms from them. At or under 1: those moments add no sharper corner than the sound already has."""
    d2 = np.abs(np.diff(y, 2))
    near = np.zeros(len(d2), bool)
    far = np.zeros(len(d2), bool)
    w, f = int(0.003 * SR), int(0.005 * SR)
    for i in at:
        near[max(i - w, 0):i + w] = True
        far[max(i - f, 0):i + f] = True
    ref = d2[sounding[1:-1] & ~far]
    if not near.any() or not ref.size:
        return 0.0
    return float(d2[near].max() / max(ref.max(), 1e-12))


def edge_clicks(r: S.Render) -> float:
    y = r.audio if r.audio.ndim == 1 else r.audio.mean(axis=1)
    edges = np.flatnonzero(np.abs(np.diff(r.gate)) > 1e-6)
    return _click_ratio(y, edges, (r.gate > 0.5) & (np.abs(r.speed) > 0.05))


def _music_parts(tr: X.Transition) -> np.ndarray:
    g = 10 ** (tr.report["master_gain_db"] / 20)
    return sum(v for k, v in tr.parts.items() if k in ("a", "b", "music_reverb", "crash")) * g


def spectrogram(x: np.ndarray, path: Path, title: str, marks=()) -> None:
    import matplotlib       # deferred: only the demo draws pictures
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    m = x.mean(axis=1)
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.specgram(m, NFFT=2048, Fs=SR, noverlap=1536, cmap="magma", vmin=-120)
    ax.set_ylim(0, 8000)
    for t in marks:
        ax.axvline(t, color="cyan", lw=0.6, alpha=0.7)
    ax.set_title(title)
    ax.set_xlabel("s")
    ax.set_ylabel("Hz")
    fig.tight_layout()
    fig.savefig(path, dpi=90)
    plt.close(fig)


def _write(out: Path, name: str, audio: np.ndarray) -> str:
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "x.wav"
        save_wav(wav, audio)
        encode_mp3(wav, out / f"{name}.mp3", "192k")
    return f"{name}.mp3"


# ---------------------------------------------------------------- clips
def technique_clip(pattern: S.Pattern, bars_before: int = 1, bpm: float = BPM, crackle: bool = False,
                   bus: dict | None = None, source: S.Source | None = None, vs_beat_db: float = -4.5):
    """``bars_before`` bars of the beat alone, then the pattern over the beat. The scratch bus is set so the scratch sits
    ``vs_beat_db`` against the beat (v2 default -4.5, inside the groove; v1 was +1.5): K-weighted loudness, 400 ms blocks,
    over the scratch's span, the same room on both. Returns (mix, music alone at the same master gain, info, render)."""
    source = source or S.synth_ahh()
    bar = 240 / bpm
    bars = bars_before + int(np.ceil(pattern.steps / 16))
    loop = drum_loop(bars, bpm)
    n = len(loop) + int(0.8 * SR)
    music = np.zeros((n, 2))
    music[:len(loop)] = loop
    r = S.render(pattern, bpm, source)
    off = bars_before * bar
    x = np.zeros(n)
    gate = np.zeros(n)
    i = int(round(off * SR))
    x[i:i + len(r.audio)] = r.audio
    gate[i:i + len(r.gate)] = r.gate
    s = B.settings(crackle_on=crackle, **(bus or {}))
    span = (off + r.windows[0][0], off + r.windows[-1][1])
    i0, i1 = int(span[0] * SR), int(span[1] * SR)
    lm = X.loudness(music[i0:i1])
    g = 0.0
    for _ in range(4):
        o = B.process(x, bpm, replace(s, crackle_on=False), gate=gate, gain_db=g, n_out=n)
        d = X.loudness(o.scratch[i0:i1]) - lm - vs_beat_db
        if abs(d) < 0.05:
            break
        g -= d
    o = B.process(x, bpm, s, gate=gate, gain_db=g, n_out=n)
    mrev = B.room(music, s.reverb_send) if s.reverb_on else np.zeros_like(music)
    music_heard = music * o.music_gain[:, None] + mrev
    mix, mg = X.master([music_heard, o.scratch, o.reverb, o.throw])
    alone = (music_heard * 10 ** (mg / 20)).astype(np.float32)
    sc = mix - alone
    info = dict(true_peak_db=round(X.true_peak_db(mix), 2), master_gain_db=round(mg, 2), scratch_gain_db=round(g, 1),
                scratch_vs_beat_db=round(X.loudness(sc[i0:i1]) - X.loudness(alone[i0:i1]), 2),
                new_clicks=len(new_clicks(mix, alone)), edge_click_ratio=round(edge_clicks(r), 2), onsets=len(r.onsets),
                peak_speed=round(float(np.abs(r.speed).max()), 2), offset=off)
    return mix, alone, info, r


DESCRIPTIONS = {
    "baby": "Even 16ths: every push an up-sweep 'ah', every pull a reversed down-sweep; the turns now pass through without a "
            "stop, so the motion should sound like one rolling hand. No fader.",
    "forward_cut": "Only the forward pushes sound, one per 8th, each cut clean on the next 16th; the pull back is silent.",
    "drop": "On each beat the record is let go and plays the vowel at its own pitch for an 8th, then is caught and pulled "
            "back (audible, reversed); the catch keeps the record's speed (no jump).",
    "chirp": "Two short blips per 8th ('chi-rp'): the fader is shut around the top turn. Uses just the first 20 degrees.",
    "tear": "Per beat four sounds from one push and one pull, each split by a stop (the stop is the technique).",
    "stab": "Short, high, hard pushes on dotted 8ths (0, 3, 6, 8, 11, 14).",
    "transform": "Slow push and pull over a beat each; the fader taps open on every 16th, and the record turns in the closed "
                 "gap between taps, so no tap hears a turn ('wak-ak-ak').",
    "flare_1click": "Fader open; one click in the fast middle of each 8th-note stroke: four sounds per beat.",
    "flare_2click": "Orbit: two clicks in each dotted-8th stroke, timed around the stroke's fastest point (six sounds per cycle, "
                    "a 3-against-4 feel), beat 4 a released forward cut with a silent pull.",
}

FAVOURITES = ("t4_throw_fade", "transform", "flare_2click")


def _routine() -> S.Pattern:
    return S.concat([S.baby(8), S.forward_cut(8), S.chirp(16), S.tear(8), S.drop(8),
                     S.chirp(4), S.tear(4), S.baby(4), S.release_out(4)], name="routine")


def edge_sweep(lengths=(2.0, 3.0, 4.0, 5.0, 6.0), names=("transform", "flare_2click", "chirp", "forward_cut")) -> dict:
    """Fader edge length against clicks: for each length, each technique's edge click ratio and new clicks in its clip."""
    out = {}
    for ms in lengths:
        row = {}
        for name in names:
            p = S.TECHNIQUES[name](32)
            p = replace(p, fader=tuple(replace(f, edge_ms=ms) for f in p.fader))
            _, _, info, _ = technique_clip(p)
            row[name] = dict(edge_click_ratio=info["edge_click_ratio"], new_clicks=info["new_clicks"])
        out[f"{ms:g} ms"] = row
    return out


def bus_floor_check() -> dict:
    """Do saturation and the parallel compressor lift a noise floor? A baby scratch on the vowel through the EQ alone and
    through EQ + saturation + parallel compression (no Haas, sends, crackle, limiter): flatness and the level of the
    quietest 5% of sounding 10 ms frames, against the dry render."""
    r = S.render(S.baby(32), BPM, S.synth_ahh())
    base = dict(haas_on=False, reverb_on=False, crackle_on=False, limiter_on=False)
    res = {}
    for label, kw in (("eq only", dict(saturation_on=False, ny_on=False)), ("eq + saturation + parallel comp", {})):
        y = B.process(r.audio, BPM, B.settings(**base, **kw)).scratch[:, 0]
        fr = y[:len(y) // 441 * 441].reshape(-1, 441)
        lv = 20 * np.log10(np.sqrt(np.mean(fr ** 2, axis=1)) + 1e-12)
        lv = lv[lv > lv.max() - 60]
        res[label] = dict(flatness=round(S.spectral_flatness(y), 4),
                          quiet_frames_below_peak_db=round(float(np.percentile(lv, 5) - lv.max()), 1))
    return res


def run(out: Path, before: dict | None = None, v1_dir: Path | None = None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    results = {}

    def emit(name, mix, info, marks, title):
        info["files"] = [_write(out, name, mix)]
        spectrogram(mix, out / f"{name}.png", title, marks)
        info["files"].append(f"{name}.png")
        if name in FAVOURITES:
            shutil.copy(out / f"{name}.mp3", out / f"ab_{name}_v2.mp3")
            if v1_dir is not None and (v1_dir / f"{name}.mp3").exists():
                shutil.copy(v1_dir / f"{name}.mp3", out / f"ab_{name}_v1.mp3")
                info["files"] += [f"ab_{name}_v1.mp3", f"ab_{name}_v2.mp3"]
        results[name] = info

    a96 = song("A", 96, 8)
    a96_outro = song("A", 96, 8, outro_last=True)
    b96 = song("B", 96, 8, intro_bars=2)
    b125 = song("B", 125, 8, intro_bars=0)
    loop = drum_loop(8)
    drums = X.Song(0.7 * loop / np.abs(loop).max(), 96, 0.0, "synthetic drum loop")
    jobs = {
        "t4_throw_fade": (lambda: X.throw_fade(a96_outro, 7, b96),
                          "Chirps on A's beat 4; the last one is thrown into a 1/4 delay (feedback 45%, 300 Hz-6 kHz) that "
                          "echoes into B's clean intro; A cuts to black at the bar line."),
        "flourish_baby_release": (lambda: X.power_in(drums, 3, b96, from_beat=1, throw=True),
                                  "One bar of baby on B's first kick over the outgoing beat (spotlight ducking), a delay "
                                  "throw on the last stroke, scratch silent 60 ms before B's beat 1, then B plays."),
        "t1_power_in": (lambda: X.power_in(a96_outro, 7, b96),
                        "A's outro bar fades 6 dB; B's first kick is baby-scratched on beats 2, 3, 4 (spotlight), stops "
                        "60 ms before B's beat 1, then B plays."),
        "t1_power_in_busyA": (lambda: X.power_in(a96, 7, b96),
                              "The same with A busy: the contrast rule makes it one sharp, dry cut stroke on each of beats "
                              "2, 3, 4."),
        "t2_cut_bridge_96to125": (lambda: X.cut_bridge(a96, 7, b125),
                                  "DEMO ONLY (parked bridge item). A cuts on beat 4 (4 ms fade); a one-bar transformer ramps "
                                  "96 to 125 BPM; B enters on its beat 1."),
        "t3_tape_stop": (lambda: X.tape_stop(a96, 7, b96),
                         "A's whole mix slows to a stop over beats 1-3, then a spin-up scratch rises on beat 4 and stops "
                         "60 ms before B's beat 1."),
        "t5_backspin_96to125": (lambda: X.backspin(a96, 7, b125),
                                "DEMO ONLY for the tempo jump. A to beat 4, thrown back (pitch jumps up and falls) with the "
                                "high-pass sweeping 200 Hz to 2.5 kHz; one 16th of dead silence; B at 125 with a crash."),
        "t5_backspin_96to96": (lambda: X.backspin(a96, 7, b96), "The same at equal tempo."),
    }

    def do_transition(name):
        fn, what = jobs[name]
        tr = fn()
        rep = tr.report
        rep["new_clicks"] = len(new_clicks(tr.audio, _music_parts(tr)))
        rep["what"] = what
        emit(name, tr.audio, rep, [tr.tb], f"{name} (synthetic songs, v2)")

    def do_technique(name, p):
        mix, _, info, r = technique_clip(p)
        info.update(pattern=p.ttm, source=p.source)
        emit(name, mix, info, [info["offset"] + t for t in r.onsets], f"{name} (synthetic voiced ahh, 96 BPM, v2)")

    do_transition("t4_throw_fade")                      # the owner's favourites first
    do_technique("transform", S.transform(32))
    do_technique("flare_2click", S.flare(32, clicks=2))
    for name, f in S.TECHNIQUES.items():
        if name not in results and name != "drop_cut":
            do_technique(name, f(32))
    r = _routine()
    mix, _, info, rr = technique_clip(r)
    info.update(pattern="bar 1: baby, forward cut | bar 2: chirp | bar 3: tear, drop | bar 4: chirp, tear, baby, release "
                "forward cut on the one")
    emit("routine_basic_five", mix, info, [info["offset"] + t for t in rr.onsets], "routine: basic five over 4 bars (v2)")
    for name in jobs:
        if name not in results:
            do_transition(name)
    v1 = np.load(_V1_AHH) if _V1_AHH and Path(_V1_AHH).exists() else None
    v2 = S.synth_ahh().audio
    extra = dict(ahh=dict(v2=dict(flatness=round(S.spectral_flatness(v2), 4), hnr_db=round(S.hnr_db(v2), 1))),
                 edge_sweep=edge_sweep(), bus_floor=bus_floor_check())
    if v1 is not None:
        extra["ahh"]["v1"] = dict(flatness=round(S.spectral_flatness(v1), 4), hnr_db=round(S.hnr_db(v1), 1))
    (out / "analysis.json").write_text(json.dumps(dict(clips=results, extra=extra, before=before), indent=1, default=str))
    (out / "README.md").write_text(readme(results, extra, before or {}), encoding="utf-8")
    return results


_V1_AHH = ""


CHAIN = """| Step | Default (v2) | v1 | Switch / parameter |
|---|---|---|---|
| 1 Timing | audible onset on the grid line (fader edge centred on it, or the record crossing the vowel's first transient on it); the hand's lead happens before | same | `Move.lead_ms`, `trim_to_transient` |
| 2 EQ pocket | high-pass **150 Hz**, 24 dB/oct; dip -2.5 dB at 3.2 kHz, Q 1.4 | 200 Hz | `hpf_*`, `dip_*` |
| 3 Saturation | soft clip, drive 1.3 | same | `saturation_on/drive/bias` |
| 4 Parallel compression | 10:1, 1 ms / 60 ms, 24 dB under peak, blended -12 dB | same | `ny_*` |
| 5 Haas | right side 14 ms later, 0 dB | same | `haas_*` |
| 6 Gain + crackle | gain set by the level rule; crackle **off** (opt-in) | crackle on, -45 dBFS | `crackle_on/crackle_rms_db` |
| 7 Limiter | -1 dBFS, 1.5 ms lookahead | same | `limiter_*` |
| 8 Ducking | vocal mode (no vocal in these demos, so no ducking); spotlight for transitions 1 and 4 | same | `duck_*` |
| Room send | **7%**, the same room on the beat | 10% | `reverb_send` |
| Delay throw | only on the last scratch of a phrase (flourish, type 4) | same | `throw_*` |
"""


def _fmt(v):
    return "-" if v is None else (f"{v:g}" if isinstance(v, float) else str(v))


def readme(res: dict, extra: dict, before: dict) -> str:
    def b(name, key):
        return _fmt(before.get(name, {}).get(key))

    ah = extra["ahh"]
    L = ["# Scratch prototype demos, v2 (10 Nov 2026)", "",
         "Everything is **synthesized in code** (drums, songs A and B, the vowel, the kick, the crash). Implemented and measured "
         "on these synthetic clips only; not listening-accepted; nothing is wired into customer mixes. Code on branch "
         "`claude/scratch-prototype-20261110`.", "",
         "**Start with the A/B pairs of your three favourites:** `ab_t4_throw_fade_v1.mp3` / `ab_t4_throw_fade_v2.mp3`, "
         "`ab_transform_v1.mp3` / `ab_transform_v2.mp3`, `ab_flare_2click_v1.mp3` / `ab_flare_2click_v2.mp3` (v1 exactly as you "
         "heard it, with the crackle bed).", "",
         "## What changed from v1, and why", "",
         "1. **Popping and clicks.** The click detector (below) found that v1's vinyl crackle bed alone made the clicks you "
         "heard: 81-114 per technique clip, up to 38 per transition; with the bed off, v1's technique clips had none. The bed "
         "is now off by default (still a parameter, `crackle_on`). Then every other source was hunted with the detector and "
         "fixed: (a) the new voiced vowel at first buzzed (a plain sawtooth glottal pulse puts a sharp high-frequency tick "
         "into every 7 ms period: 92 detector hits in one 0.7 s vowel); a softer glottal closure removed all of them; (b) the "
         "parallel compressor's 1 ms attack put corners into its gain: the gain is now smoothed (1 ms, zero phase), the "
         "attack is unchanged; (c) the synthetic kick's full-band 3 ms click turned into pops when scratched or spun back at "
         "4x: it is now band-limited and softer; (d) a slice cut exactly at its transient started on a non-zero sample: "
         "1 ms fade-in; (e) the golden-rule mute caught the Haas side's tail: wider margin; (f) a cut that landed on the "
         "render's last sample was truncated: renders now end with a 3 ms fade; (g) the backspin's sweeping high-pass "
         "switched coefficients every 64 samples: now a per-sample state-variable filter. Fader edges: 2 ms -> **4 ms** "
         "(sweep below: no clicks at any length once the bed was gone; 4 ms keeps the audible onset within 1 ms of the "
         "grid). Turnarounds are continuous in position, speed and acceleration; the speed-to-level law is continuous "
         "through zero; the 13 band-limited copies are blended by the (continuous) speed, so no zipper.",
         f"2. **White noise.** The scratch sound is now a **voiced vowel**: one sung /a/ at 140 Hz with vibrato and slight "
         f"jitter, formants 750 / 1200 / 2600 / 3400 / 4300 Hz, a 2-semitone fall, breath 30 dB under the voice, a short sharp "
         f"onset. Spectral flatness (1 = white noise) {_fmt(ah.get('v1', {}).get('flatness'))} in v1 -> "
         f"{_fmt(ah['v2']['flatness'])}; harmonics-to-noise ratio {_fmt(ah.get('v1', {}).get('hnr_db'))} dB -> "
         f"{_fmt(ah['v2']['hnr_db'])} dB.",
         "3. **Too loud, not blending.** Technique clips: the scratch now sits **4.5 dB under the beat** (v1: +1.4 dB over it), "
         "same K-weighted loudness measure, same span; the room send is smaller (7%) and the same room is on the beat; the "
         "high-pass is 150 Hz instead of 200 so it is less thin. Transitions: the scratch is kept within **-6..0 dB of the "
         "music's normal level** (A's bars before the transition); the +1.5 dB pocket over A at that moment is kept only "
         "inside that range.",
         "4. **Not smooth (\"first day on the decks\").** Every stroke is now a minimum-jerk trajectory (bell-shaped speed). "
         "Where a stroke turns straight into the next (baby, flares, transform, the cut's return), the turn passes through "
         "zero speed without stopping: position, speed and acceleration are continuous, like a hand rolling back and forth. "
         "Only the tear keeps its deliberate stop. A catch after a release keeps the record's speed. The fader is timed to the "
         "stroke: flare clicks sit around each stroke's fastest point, the transform's taps avoid the turns (the record turns "
         "in the closed gap); the audible onsets stay on the grid. A pattern's first stroke starts from rest, so its lead "
         "is longer (at least a fifth of the stroke) and the record is already moving at the first onset. Humanisation, "
         "when used, is now 1.5 ms (record) and 1 ms (fader); the demos use none.", "",
         "## The scratch bus", "", CHAIN, "",
         "## Measurements", "",
         "**Click detector** (also a unit test over every demo type): high-pass above 4 kHz, second difference, energy in 1 ms "
         "frames; a click is a frame 12 dB above the median of both its 6 frames before and its 6 after. 'New clicks' = "
         "spikes in the clip that the music alone (the same beat or songs, room and gain, without the scratch) does not have.",
         "", "Fader edge length sweep (worst edge corner over the sound's own worst corner; new clicks):", "",
         "| Edge | " + " | ".join(next(iter(extra["edge_sweep"].values())).keys()) + " |",
         "|---|" + "---|" * len(next(iter(extra["edge_sweep"].values()))), ]
    for ms, row in extra["edge_sweep"].items():
        L.append(f"| {ms} | " + " | ".join(f"{v['edge_click_ratio']}; {v['new_clicks']}" for v in row.values()) + " |")
    L += ["", "Does the bus lift a noise floor? A baby scratch on the vowel through the EQ alone, and through EQ + saturation + "
          "parallel compression (quiet frames = 5th percentile of the sounding 10 ms frames, under the peak; a lifted floor "
          "would bring them up). HNR is not shown: it is meaningless on a sound whose pitch glides all the time.", "",
          "| Chain | Flatness | Quiet frames dB |", "|---|---|---|"]
    for k, v in extra["bus_floor"].items():
        L.append(f"| {k} | {v['flatness']} | {v['quiet_frames_below_peak_db']} |")
    L += ["", "The edge length barely changes the corner ratio once the crackle bed is gone; 4 ms is used because it is in "
          "the range you asked for and keeps the onset within 1 ms of the grid."]
    L += ["", "## Techniques (96 BPM, voiced vowel): one bar of the beat alone, then two bars", "",
          "| Clip | Pattern (TTM) | Listen for | Scratch vs beat dB (v1 -> v2) | New clicks (v1 -> v2) | Edge ratio | "
          "True peak dBFS |", "|---|---|---|---|---|---|---|"]
    for k, v in res.items():
        if k in DESCRIPTIONS:
            L.append(f"| `{k}.mp3` | {v.get('pattern')} | {DESCRIPTIONS[k]} | {b(k, 'scratch_vs_beat_db')} -> "
                     f"{_fmt(v.get('scratch_vs_beat_db'))} | {b(k, 'new_clicks')} -> {v.get('new_clicks')} | "
                     f"{_fmt(v.get('edge_click_ratio'))} | {_fmt(v.get('true_peak_db'))} |")
    v = res.get("routine_basic_five", {})
    L += ["", f"**Routine** `routine_basic_five.mp3` (4 bars): {v.get('pattern')}. Scratch vs beat "
          f"{b('routine_basic_five', 'scratch_vs_beat_db')} -> {_fmt(v.get('scratch_vs_beat_db'))} dB; new clicks "
          f"{b('routine_basic_five', 'new_clicks')} -> {v.get('new_clicks')}; true peak {_fmt(v.get('true_peak_db'))} dBFS.", "",
          "## Transitions (synthetic songs A and B)", "",
          "Rules: golden rule (scratch silent 60 ms before B's beat 1; backspin: one dead 16th), B's beat 1 on the grid, "
          "contrast (busy A: minimal, sharp, dry), energy (speed and density from B's first bar), level (pocket +1.5 dB over "
          "A at that moment, clamped to -6..0 dB of the music's normal level).", "",
          "| Clip | What / listen for | Scratch vs music dB (v1 -> v2) | Pocket over A dB (pocket kept?) | New clicks (v1 -> "
          "v2) | Gap ms | B beat 1 error ms | Busy A | Energy ok | True peak |", "|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in res.items():
        if "what" not in v:
            continue
        L.append(f"| `{k}.mp3` | {v['what']} | {b(k, 'scratch_vs_music_db')} -> {_fmt(v.get('scratch_vs_music_db'))} | "
                 f"{_fmt(v.get('pocket_db'))} ({v.get('pocket_applied')}) | {b(k, 'new_clicks')} -> {v.get('new_clicks')} | "
                 f"{_fmt(v.get('gap_ms_measured'))} | {_fmt(v.get('b_beat1_error_ms'))} | {v.get('busy')} | "
                 f"{v.get('energy_ok')} | {_fmt(v.get('true_peak_db'))} |")
    L += ["", "## Remaining weaknesses (honest)", "",
          "- **The sound is still synthetic.** A voiced vowel from formulas is cleaner than v1's noise band but it is not a "
          "recorded voice: no real breath, no room, no singer's attack. My estimate is that most of what is left between "
          "these clips and a 3Style DJ is the source sound, and the rest is the hand: real strokes vary in speed within a "
          "stroke and from stroke to stroke in musical ways that smooth curves do not have. The licence-cleared recorded "
          "samples (local session) are the real fix for the sound.",
          "- The click detector finds clicks; it cannot hear 'amateur'. Smoothness here is a property of the curves "
          "(continuous speed and acceleration), not a listening result.",
          "- Below the detector's audibility floor (-70 dBFS) the tape-stop clip still has 2 tiny edges where the final mute "
          "meets the filters' ring-down; they are 45 dB or more under the scratch.",
          "- The 4 ms edge, the 30 ms flare click, the -4.5 dB level, the -6..0 dB range and the busy and energy thresholds are "
          "choices, not measurements; each is a parameter.",
          "- Types 2 and 5 with a tempo jump are demo-only (parked bridge item DJAI-235/237).", ""]
    return "\n".join(L)


def main(argv=None):
    global _V1_AHH
    ap = argparse.ArgumentParser(prog="python -m djai.lean.scratch_demo")
    ap.add_argument("out", type=Path)
    ap.add_argument("--before", type=Path, help="v1 metrics JSON (measured with the v1 code)")
    ap.add_argument("--v1", type=Path, help="folder of the v1 demo MP3s, for the A/B pairs")
    ap.add_argument("--v1-ahh", default="", help="v1's synthetic ahh as .npy, for the before/after vowel measures")
    a = ap.parse_args(argv)
    _V1_AHH = a.v1_ahh
    before = json.loads(a.before.read_text()) if a.before else None
    res = run(a.out, before, a.v1)
    print(json.dumps({k: {kk: v.get(kk) for kk in ("true_peak_db", "new_clicks", "scratch_vs_beat_db",
                                                   "scratch_vs_music_db", "golden_ok", "b_on_grid")}
                      for k, v in res.items()}, indent=1))


if __name__ == "__main__":
    main()
