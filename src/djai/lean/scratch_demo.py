"""Demo clips for the owner's ear: every sound here is SYNTHESIZED in code (drums, songs A and B, the "ahh", the crash, the vinyl
bed); nothing is sampled from a record. Audio goes OUTSIDE Git (DJAI-037): ``python -m djai.lean.scratch_demo OUT_DIR``.

Each clip: MP3 192 kbps with the crackle bed and a ``_nocrackle`` twin, a spectrogram PNG, and a line in OUT_DIR/README.md with
what to listen for and the analysis (true peak, clicks at fader edges and cuts, the transition rules' measures).
"""
from __future__ import annotations

import argparse
import json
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
def _click_ratio(y: np.ndarray, at: np.ndarray, sounding: np.ndarray) -> float:
    """Worst |second difference| within 3 ms of the sample indices ``at`` over the worst |second difference| of the sound
    itself more than 5 ms from them. At or under 1: those moments add no sharper corner than the sound already has (no
    click); a click would stand far above it."""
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
    """``_click_ratio`` at the scratch render's fader edges, against the scratch while it sounds."""
    y = r.audio if r.audio.ndim == 1 else r.audio.mean(axis=1)
    edges = np.flatnonzero(np.abs(np.diff(r.gate)) > 1e-6)
    return _click_ratio(y, edges, (r.gate > 0.5) & (np.abs(r.speed) > 0.05))


def cut_clicks(tr: X.Transition) -> float:
    """``_click_ratio`` of everything but B and the crash at A's cuts and at the scratch's end (Tb - gap), against the rest of
    that sum. B's own attack is meant to be sharp, so it is left out."""
    y = sum(v for k, v in tr.parts.items() if k not in ("b", "crash")).mean(axis=1)
    gap = tr.report.get("gap_ms_target", 60.0) / 1000
    at = [int(round(t * SR)) for t in [*tr.report.get("a_cuts_s", []), tr.tb - gap]]
    return _click_ratio(y, np.array(at), np.abs(y) > 1e-4)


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
def technique_clip(pattern: S.Pattern, bars_before: int = 1, bpm: float = BPM, crackle: bool = True,
                   bus: dict | None = None, source: S.Source | None = None, pocket_db: float = 1.5):
    """``bars_before`` bars of the beat alone, then the pattern over the beat; scratch ``pocket_db`` louder than the beat
    (K-weighted, 400 ms blocks, over the scratch's span)."""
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
    la = X.loudness(music[i0:i1])
    g = 0.0
    for _ in range(4):
        o = B.process(x, bpm, replace(s, crackle_on=False), gate=gate, gain_db=g, n_out=n)
        d = X.loudness(o.scratch[i0:i1]) - la - pocket_db
        if abs(d) < 0.05:
            break
        g -= d
    o = B.process(x, bpm, s, gate=gate, gain_db=g, n_out=n)
    mrev = B.room(music, s.reverb_send) if s.reverb_on else 0
    mix, mg = X.master([music * o.music_gain[:, None], o.scratch, o.reverb + mrev, o.throw])
    info = dict(true_peak_db=round(X.true_peak_db(mix), 2), master_gain_db=round(mg, 2), scratch_gain_db=round(g, 1),
                edge_click_ratio=round(edge_clicks(r), 2), onsets=len(r.onsets),
                peak_speed=round(float(np.abs(r.speed).max()), 2), offset=off)
    return mix, info, r


DESCRIPTIONS = {
    "baby": "Even 16ths: every push is an up-sweep 'ah', every pull a reversed down-sweep; the pitch glides through each turn and "
            "the sound dips at each turn (the record stops). No fader.",
    "forward_cut": "Only the forward pushes sound, one per 8th, each cut clean on the next 16th; the pull back is silent. Listen "
                   "for the onset landing with the hats.",
    "drop": "On each beat the record is let go and plays the 'ahh' at its own pitch for an 8th, then is caught and yanked back "
            "(audible, reversed and higher).",
    "chirp": "Two short bright blips per 8th ('chi-rp'): the fader is shut around the top turn, so you hear the push start and "
             "the pull end only. Uses just the first 20 degrees of the sound.",
    "tear": "Per beat four sounds from one push and one pull, each split by a stop: the second sound of each pair continues "
            "the first, it does not restart.",
    "stab": "Short, high, hard pushes on dotted 8ths (0, 3, 6, 8, 11, 14): higher and louder than the forward cut.",
    "transform": "Slow push and pull over a beat each; the fader strobes open for a 1/32 on each 16th ('wak-ak-ak'), the turn "
                 "is never heard.",
    "flare_1click": "Fader starts open; one click in each 8th-note stroke: four sounds per beat, the turn audible.",
    "flare_2click": "Orbit: two clicks in each dotted-8th stroke (six sounds per cycle, a 3-against-4 feel), and beat 4 is a "
                    "released forward cut with a silent pull, as in Hansen & Bresin's measured bars.",
}


def run(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    results = {}

    def emit(name, mix, mix_nc, info, marks, title):
        files = [_write(out, name, mix)]
        if mix_nc is not None:
            files.append(_write(out, name + "_nocrackle", mix_nc))
        spectrogram(mix, out / f"{name}.png", title, marks)
        files.append(f"{name}.png")
        info["files"] = files
        results[name] = info

    for name, f in S.TECHNIQUES.items():
        if name == "drop_cut":
            continue
        p = f(32)
        mix, info, r = technique_clip(p)
        mix_nc, _, _ = technique_clip(p, crackle=False)
        info.update(pattern=p.ttm, source=p.source)
        emit(f"{name}", mix, mix_nc, info, [info["offset"] + t for t in r.onsets], f"{name} (synthetic ahh, 96 BPM)")

    routine = S.concat([S.baby(8), S.forward_cut(8), S.chirp(16), S.tear(8), S.drop(8),
                        S.chirp(4), S.tear(4), S.baby(4), S.release_out(4)], name="routine")
    mix, info, r = technique_clip(routine)
    mix_nc, _, _ = technique_clip(routine, crackle=False)
    info.update(pattern="bar 1: baby, forward cut | bar 2: chirp | bar 3: tear, drop | bar 4: chirp, tear, baby, release "
                "forward cut on the one")
    emit("routine_basic_five", mix, mix_nc, info, [info["offset"] + t for t in r.onsets], "routine: basic five over 4 bars")

    a96 = song("A", 96, 8)
    a96_outro = song("A", 96, 8, outro_last=True)
    b96 = song("B", 96, 8, intro_bars=2)
    b125 = song("B", 125, 8, intro_bars=0)
    loop = drum_loop(8)
    drums = X.Song(0.7 * loop / np.abs(loop).max(), 96, 0.0, "synthetic drum loop")
    jobs = [
        ("flourish_baby_release", lambda **k: X.power_in(drums, 3, b96, from_beat=1, throw=True, **k),
         "1 bar of baby on B's first kick over the outgoing beat (spotlight: the beat ducks 2.5 dB while the fader is open), "
         "a delay throw on the last stroke, scratch silent 60 ms before B's beat 1, then B plays."),
        ("t1_power_in", lambda **k: X.power_in(a96_outro, 7, b96, **k),
         "A's outro bar fades 6 dB; B's first kick is baby-scratched on beats 2, 3, 4 (spotlight ducking), stops 60 ms "
         "before B's beat 1, then B plays."),
        ("t1_power_in_busyA", lambda **k: X.power_in(a96, 7, b96, **k),
         "The same with A busy (full beat to the end): the contrast rule makes it one sharp, dry cut stroke on each of "
         "beats 2, 3, 4, no reverb."),
        ("t2_cut_bridge_96to125", lambda **k: X.cut_bridge(a96, 7, b125, **k),
         "DEMO ONLY (parked bridge item). A cuts on beat 4 (4 ms fade, no click); a one-bar transformer ramps 96 to 125 "
         "BPM; B enters on its beat 1 at 125."),
        ("t3_tape_stop", lambda **k: X.tape_stop(a96, 7, b96, **k),
         "A's whole mix slows to a stop over beats 1-3 (pitch falling), then a spin-up scratch rises on beat 4 and "
         "stops 60 ms before B's beat 1."),
        ("t4_throw_fade", lambda **k: X.throw_fade(a96_outro, 7, b96, **k),
         "Chirps on A's beat 4; the last one is thrown into a 1/4 delay (feedback 45%, 300 Hz-6 kHz) that echoes into "
         "B's clean intro; A cuts to black at the bar line."),
        ("t5_backspin_96to125", lambda **k: X.backspin(a96, 7, b125, **k),
         "DEMO ONLY for the tempo jump. A plays to beat 4, is thrown back at -4x (pitch jumps up and falls) with the "
         "high-pass sweeping 200 Hz to 2.5 kHz; one 16th of dead silence; B slams in at 125 with a synthesized crash."),
        ("t5_backspin_96to96", lambda **k: X.backspin(a96, 7, b96, **k),
         "The same at equal tempo: B (96) enters on the bar line with the crash."),
    ]
    for name, fn, what in jobs:
        tr = fn()
        tr_nc = None if "backspin" in name else fn(bus={"crackle_on": False})   # the backspin has no crackle bed
        rep = tr.report
        rep["click_ratio_at_cuts"] = round(cut_clicks(tr), 2)
        rep["what"] = what
        emit(name, tr.audio, None if tr_nc is None else tr_nc.audio, rep, [tr.tb], f"{name} (synthetic songs)")
    (out / "analysis.json").write_text(json.dumps(results, indent=1, default=str))
    (out / "README.md").write_text(readme(results), encoding="utf-8")
    return results


CHAIN = """| Step | Default | Switch / parameter |
|---|---|---|
| 1 Timing | audible onset on the grid line (fader edge centred on it, or the record crossing the sample's first transient on it); the hand's 51 ms lead happens before; raw slices trimmed to the transient | `Move.lead_ms`, `trim_to_transient` |
| 2 EQ pocket | high-pass 200 Hz, 24 dB/oct; peaking dip -2.5 dB at 3.2 kHz, Q 1.4 | `hpf_on/hpf_hz/hpf_order`, `dip_on/dip_hz/dip_db/dip_q` |
| 3 Saturation | tape-style soft clip, drive 1.3, slight bias (even harmonics) | `saturation_on/drive/bias` |
| 3b Crush | off: 12 bits, hold 2 samples when on | `crush_on/crush_bits/crush_hold` |
| 4 Parallel "New York" compression | 10:1, attack 1 ms, release 60 ms, threshold 24 dB under the bus peak, made up to the dry RMS, blended 12 dB under the dry | `ny_*` |
| 5 Haas | right side delayed 14 ms, 0 dB; no mono guard (owner: "no one use mono. its 2026") | `haas_on/haas_ms/haas_level_db` |
| 6 Channel gain + crackle bed | gain set by the pocket rule; synthesized vinyl hiss + crackle at -45 dBFS RMS under the scratches | `crackle_on/crackle_rms_db` |
| 7 Limiter | ceiling -1 dBFS, 1.5 ms lookahead, 50 ms release | `limiter_on/ceiling_db/lookahead_ms` |
| 8 Ducking | "vocal": scratch -2.5 dB while a vocal is present (needs the vocal stem; the demos have no vocal, so nothing ducks in the technique clips and the routine); "spotlight": the music -2.5 dB while the scratch fader is open, attack 5 ms, release 80 ms | `duck_mode/duck_db/duck_attack_ms/duck_release_ms` |
| Send: room | wet 10% (range 5-15%), one short algorithmic room (RT60 0.35 s) shared with the music, taken after the EQ | `reverb_on/reverb_send`; in the engine it should be the mix's own space |
| Send: delay throw | off unless asked: 1/4 (or dotted 1/8), feedback 35% (45% in type 4), high-pass 300 Hz and low-pass 6 kHz in the loop, opened only on the last scratch of a phrase | `throw_*` |
"""


def _fmt(v):
    return "-" if v is None else (f"{v:g}" if isinstance(v, float) else str(v))


def readme(res: dict) -> str:
    L = ["# Scratch prototype demos (10 Nov 2026)", "",
         "Everything you hear is **synthesized in code**: the drum loop, songs A and B, the \"ahh\" scratch sound, the kick, the "
         "crash and the vinyl crackle. No record, sample pack or customer audio. The scratch sound is a stand-in for the classic "
         "\"ahhh\" as Hansen describes it (a noise band about 1 kHz wide centred 1.2-1.5 kHz with a falling pitch), not a copy. "
         "Words as scratch sources come later (licence check running).", "",
         "Status: implemented and measured on these synthetic clips only. Nothing is listening-accepted; nothing is wired into "
         "customer mixes (off by default). Code: `src/djai/lean/scratch_ttm.py`, `scratch_bus.py`, `scratch_transitions.py`, "
         "`scratch_demo.py` on branch `claude/scratch-prototype-20261110`. Regenerate: `python -m djai.lean.scratch_demo <dir>`.", "",
         "Every clip has a twin `_nocrackle.mp3` without the vinyl bed so you can judge the bed (the backspin clips have no bed: "
         "their silent 16th must be dead silent). The `.png` next to each is its spectrogram (0-8 kHz; cyan lines = intended "
         "onsets, or B's beat 1). Peaks are 4x-oversampled true peaks; all clips are at or under -1 dBFS.", "",
         "## The scratch bus (every scratch goes through it, in this order)", "", CHAIN,
         "## Techniques (96 BPM, synthetic ahh): one bar of the beat alone, then two bars of the technique", "",
         "The scratch sits 1.5 dB above the beat (K-weighted loudness, 400 ms blocks, over the scratch's span). Click ratio: the "
         "sharpest corner within 3 ms of a fader edge over the sharpest corner of the scratch itself away from edges; at or "
         "under 1 means the edges add nothing click-like.", "",
         "| Clip | Pattern (TTM) | Source | Listen for | True peak dBFS | Click ratio | Peak speed |",
         "|---|---|---|---|---|---|---|"]
    for k, v in res.items():
        if k in DESCRIPTIONS:
            L.append(f"| `{k}.mp3` | {v.get('pattern')} | {v.get('source')} | {DESCRIPTIONS[k]} | {_fmt(v.get('true_peak_db'))} | "
                     f"{_fmt(v.get('edge_click_ratio'))} | {_fmt(v.get('peak_speed'))}x |")
    v = res.get("routine_basic_five", {})
    L += ["", "## Routine: the basic five over 4 bars (default bus: vocal-duck mode, Haas widening on)", "",
          f"`routine_basic_five.mp3`: one bar of beat, then {v.get('pattern')}. Listen for the phrase flowing from one "
          "technique to the next without gaps or level jumps, and ending on a released 'ahh' cut exactly on the one. "
          f"True peak {_fmt(v.get('true_peak_db'))} dBFS, click ratio {_fmt(v.get('edge_click_ratio'))}.", "",
          "## Transitions between two songs (synthetic A and B)", "",
          "A = boom-bap in A minor, 96 BPM (its 'outro' variant ends with kick and bass on 1 and 3, no hats or snare). B = house "
          "in D minor, 96 or 125 BPM, its first bars a clean intro (kick and offbeat hats) in the 96 version. Two bars of A, A's "
          "final bar, then B. Rules on every clip:", "",
          "- **Golden rule:** the scratch is silent 60 ms before B's beat 1 (type 5: one 16th of dead silence). B's beat 1 is on "
          "the grid to the sample.",
          "- **Contrast:** A is busy when its final bar is at or over -20 dBFS RMS and 4.5 onsets/s; then the scratch is minimal, "
          "sharp and dry (half the events, short gates, no sends). Type 4 is refused for a busy A.",
          "- **Energy:** B's first bar sets the scratch's speed (mean speed at least Hansen's mean, scaled up with B's onset "
          "density over his 5.7 tones/s) and, unless contrast applies, its tone density at least B's.",
          "- **Pocket:** the scratch is 1-2 dB louder (target 1.5) than A at that moment (K-weighted, 400 ms blocks); where A is "
          "silent or near silent there, than A's final bar.", "",
          "| Clip | What happens / listen for | A busy (RMS, onsets/s) | B onsets/s | Scratch tones, density, mean speed | "
          "Pocket dB (against) | Gap ms | B beat 1 error ms | Sends | Click ratio at cuts | True peak |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in res.items():
        if "what" not in v:
            continue
        sc = v.get("scratch", {})
        extra = ""
        if v.get("silent_16th") is not None:
            extra = f"; silent 16th: {v['silent_16th']}"
        if v.get("throw_tail_bars_to_minus60dB") is not None:
            extra = (f"; echo tail {v['throw_tail_bars_to_minus40dB']} bars to -40 dB, {v['throw_tail_bars_to_minus60dB']} "
                     "bars to -60 dB")
        L.append(f"| `{k}.mp3` | {v['what']} ({v.get('pattern')}; source: {v.get('source')}{extra}) | "
                 f"{v.get('busy')} ({_fmt(v.get('a_rms_db'))}, {_fmt(v.get('a_onsets_s'))}) | {_fmt(v.get('b_onsets_s'))} | "
                 f"{sc.get('tones')}, {_fmt(sc.get('tone_density'))}/s, {_fmt(sc.get('mean_speed'))}x | "
                 f"{_fmt(v.get('pocket_db'))} ({v.get('pocket_ref')}) | {_fmt(v.get('gap_ms_measured'))} | "
                 f"{_fmt(v.get('b_beat1_error_ms'))} | {v.get('sends')} | {_fmt(v.get('click_ratio_at_cuts'))} | "
                 f"{_fmt(v.get('true_peak_db'))} |")
    L += ["", "Notes on the table: 'Gap ms' is from the scratch's last non-silent sample (above -80 dBFS) to B's beat 1; where "
          "it is over 60 the scratch's last sound ended earlier anyway (for example a tap that closed before the cut-off). "
          "Energy check passes when mean speed >= 0.9 x the required speed and (unless contrast applies) tone density >= B's "
          "onsets/s.", "",
          "## Known weaknesses (honest)", "",
          "- Only synthetic sources. The 'ahh' is a model of a description, not the real sound; real words and hits are not "
          "tested, and Hansen's gesture numbers were measured on one sample only.",
          "- Strokes are smooth textbook curves (cosine, ease-in/out) with optional +-5% speed and 3 ms timing jitter; real "
          "hands have uneven speed within a stroke (Hansen & Bresin: 'not straight lines'). No platter noise, needle or "
          "slipmat friction model.",
          "- Several numbers are choices with no source: 2 ms fader edge, 30 ms flare click, 50 ms chirp closed time, 20 ms "
          "release ramp, 25 ms baby lead, the velocity-to-level law, the busy and energy thresholds, the 1.5 dB pocket target.",
          "- The onset counter (spectral flux, absolute threshold) undercounts quiet hi-hats; the busy and energy decisions "
          "lean on it.",
          "- The room and the delay are simple; in the engine the room should match the mix's own space. The delay tail at 45% "
          "feedback falls about 7 dB per beat, so it is audible for about 1.5 bars, not the 2-4 bars asked: raise "
          "`throw_feedback` to about 0.6 for a longer tail.",
          "- Types 2 and 5 with a tempo jump are demo-only (parked bridge item DJAI-235/237).",
          "- Analysis is not listening: the click ratio, peaks and loudness numbers say nothing about whether it sounds like a "
          "DJ. Only your ear decides.", ""]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m djai.lean.scratch_demo")
    ap.add_argument("out", type=Path)
    a = ap.parse_args(argv)
    res = run(a.out)
    print(json.dumps({k: {kk: v.get(kk) for kk in ("true_peak_db", "edge_click_ratio", "golden_ok", "b_on_grid", "pocket_db")}
                      for k, v in res.items()}, indent=1))


if __name__ == "__main__":
    main()
