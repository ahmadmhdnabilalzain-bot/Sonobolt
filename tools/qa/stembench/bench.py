"""Ground-truth stem benchmark: build test mixes whose true stems are known, corrupt them
at measured levels, and score any separator's output against the truth.

Sources: drums from the CC0 sound library (``DJAI_SOUND_LIB``; every entry is CC0-1.0, see
its manifest), falling back to code-synthesised hits when it is absent; bass, pad and pluck
from code; the voice is a *formant synth* (glottal source, moving formants, vibrato, jitter,
fricative and plosive bursts). No recording is used: a stated limitation, a separator
trained on real singing may treat this voice differently (see README.md).

Reverb per stem (the wet signal belongs to its stem) and one mastering-style lookahead limiter
gain applied to every stem alike, so ``drums + vocals + melody == mix`` holds exactly.

    python tools/qa/stembench/bench.py build OUT [--songs 4] [--dur 60]
    python tools/qa/stembench/bench.py score OUT/song0 SEPARATOR_DIR   # SDR / SI-SDR vs truth
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, istft, lfilter, sosfilt, stft

from djai.lean.limiter import gain_curve

RATE = 44100
STEMS = ("drums", "vocals", "melody")
FORMANTS = {"a": (800, 1200, 2700, 3400), "e": (500, 1850, 2500, 3400), "i": (290, 2250, 3000, 3600),
            "o": (470, 830, 2600, 3300), "u": (330, 760, 2450, 3200)}
SCALE = np.array([0, 2, 3, 5, 7, 8, 10])
PROGRESSIONS = ((0, 5, 3, 6), (0, 3, 4, 3), (5, 3, 0, 4), (0, 6, 5, 4))

SONGS = (  # bpm, tonic Hz (bass octave), singer f0 scale, genre tag, swing
    (124.0, 55.0, 1.0, "house", 0.0), (96.0, 49.0, 1.6, None, 0.08),
    (140.0, 41.2, 1.3, None, 0.0), (108.0, 61.7, 0.8, None, 0.05),
)


def _db(p, floor=1e-20):
    return 10 * np.log10(np.maximum(p, floor))


def _pow(x):
    return float(np.mean(np.square(x, dtype=np.float64)))


# --------------------------------------------------------------------------- drums
def _lib_kit(rng, genre, lib):
    from djai.lean.sounds import SoundLibrary
    L = SoundLibrary(lib)
    kit = {}
    for cat in ("kick", "snare", "clap", "hat_closed", "hat_open", "shaker", "perc_conga", "tom"):
        c = [e for e in L.entries_for(cat) if e.duration_s < 1.5]
        g = [e for e in c if genre and genre in (e.genres or [])]
        c = g or c
        kit[cat] = np.asarray(L.load(c[int(rng.integers(len(c)))], RATE), np.float64) if c else None
    return kit


def _synth_kit(rng):
    from djai.lean import sounds as S
    mono = {"kick": S._kick(RATE, 150, 50, 0.03, 0.4, rng=rng), "snare": S._clap(RATE, rng, bursts=1, tail=0.09),
            "clap": S._clap(RATE, rng), "hat_closed": S._hat(RATE, rng, 0.12, 0.02),
            "hat_open": S._hat(RATE, rng, 0.4, 0.12), "shaker": S._hat(RATE, rng, 0.1, 0.025, 0.8),
            "perc_conga": S._talking_drum(RATE, rng, 220.0, dur=0.3), "tom": S._kick(RATE, 200, 110, 0.05, 0.4, rng=rng)}
    return {k: np.column_stack((v, v)) / (np.abs(v).max() + 1e-9) for k, v in mono.items()}


def _place(buf, y, t, gain, pan=0.0):
    i = int(round(t * RATE))
    if i >= len(buf):
        return
    y = y[:len(buf) - i]
    buf[i:i + len(y), 0] += y[:, 0] * gain * np.cos((pan + 1) * np.pi / 4) * np.sqrt(2)
    buf[i:i + len(y), 1] += y[:, 1] * gain * np.sin((pan + 1) * np.pi / 4) * np.sqrt(2)


def drums_track(rng, n, bpm, swing, genre, lib, active):
    """Tempo-locked 16-step pattern; ``active(bar)`` mutes breakdown bars. Velocities vary."""
    kit = _lib_kit(rng, genre, lib) if lib and Path(lib).exists() else _synth_kit(rng)
    four = rng.random() < 0.5
    kick = [0, 4, 8, 12] if four else [0, 6, 10]
    back = kit["clap"] if kit.get("clap") is not None and rng.random() < 0.5 else kit["snare"]
    hat = np.arange(0, 16, 2 if rng.random() < 0.5 else 1)
    open_hat = [14] if rng.random() < 0.6 else []
    perc = rng.choice(16, size=3, replace=False)
    step = 60.0 / bpm / 4
    buf = np.zeros((n, 2))
    for bar in range(int(n / RATE / (16 * step)) + 1):
        if not active(bar):
            continue
        t0 = bar * 16 * step
        for s in range(16):
            t = t0 + (s + (swing if s % 2 else 0.0)) * step
            v = rng.uniform(0.85, 1.0)
            if s in kick:
                _place(buf, kit["kick"], t, 0.95 * v)
            if s in (4, 12):
                _place(buf, back, t, 0.7 * v)
            if s in hat and s not in open_hat:
                _place(buf, kit["hat_closed"], t, 0.28 * v, 0.2)
            if s in open_hat and kit.get("hat_open") is not None:
                _place(buf, kit["hat_open"], t, 0.25 * v, 0.2)
            if s in perc and kit.get("perc_conga") is not None:
                _place(buf, kit["perc_conga"], t, 0.22 * v, -0.3)
    return buf


# --------------------------------------------------------------------------- harmony
def _saw(f, rng, k=None):
    """Additive band-limited saw from a per-sample f (k partials: speed over purity)."""
    ph = np.cumsum(f) / RATE + rng.random()
    k = k or int(min(40, RATE * 0.4 / max(f.max(), 1.0)))
    return sum(np.sin(2 * np.pi * h * ph) / h for h in range(1, k + 1))


def _semis(d, o=0):
    d = np.asarray(d) + o
    return SCALE[d % 7] + 12 * (d // 7)


def melody_track(rng, n, bpm, tonic):
    """Bass, four-voice pad, plucked arpeggio."""
    prog = PROGRESSIONS[int(rng.integers(len(PROGRESSIONS)))]
    beat = 60.0 / bpm
    bar = 4 * beat
    t = np.arange(n) / RATE
    deg = np.array(prog)[(t / bar).astype(int) % len(prog)]
    bass_f = tonic * 2.0 ** (_semis(deg) / 12.0)
    bass_env = np.exp(-((t % (beat * 2)) / (beat * 1.2)))
    bass = sosfilt(butter(2, 400, "low", fs=RATE, output="sos"), _saw(bass_f, rng, 8)) * bass_env
    pad = np.zeros((n, 2))
    for o, pan in ((0, -0.5), (2, 0.5), (4, -0.2), (7, 0.2)):
        f = tonic * 4 * 2.0 ** (_semis(deg, o) / 12.0) * (1 + 0.002 * rng.standard_normal())
        x = _saw(f, rng, 14) / 4
        pad[:, 0] += x * (1 - pan) / 2
        pad[:, 1] += x * (1 + pan) / 2
    lfo = 0.5 + 0.5 * np.sin(2 * np.pi * t / (bar * 4))
    pad = sosfilt(butter(2, 2400, "low", fs=RATE, output="sos"), pad, axis=0) * (0.55 + 0.45 * lfo)[:, None]
    pl = np.zeros((n, 2))
    step = beat / 2
    pattern = rng.choice(7, size=8)
    for i in range(int(n / RATE / step)):
        s = int(i * step * RATE)
        f = tonic * 8 * 2.0 ** (float(_semis(deg[min(s, n - 1)], int(pattern[i % 8]))) / 12.0)
        m = min(int(0.5 * RATE), n - s)
        tt = np.arange(m) / RATE
        y = sum(np.sin(2 * np.pi * f * h * tt) * np.exp(-tt * (5 + 3 * h)) / h for h in range(1, 7))
        y[:40] *= np.linspace(0, 1, 40)[:len(y[:40])]
        p = np.sin(i * 1.7) * 0.6
        pl[s:s + m, 0] += y * (1 - p) / 2
        pl[s:s + m, 1] += y * (1 + p) / 2
    return np.column_stack((bass, bass)) * 0.9 + pad * 0.42 + pl * 0.22


# --------------------------------------------------------------------------- voice
def _voice_phrase(rng, f0s, syl_s):
    """One sung phrase: a source-filter voice with moving formants. Returns mono and syllable spans."""
    rate = RATE
    m = sum(int(d * rate) for d in syl_s)
    f = np.zeros(m)
    vowels, spans, i = [], [], 0
    for fn, d in zip(f0s, syl_s):
        k = int(d * rate)
        f[i:i + k] = fn
        vowels.append((i, i + k, "aeiou"[int(rng.integers(5))]))
        spans.append((i / rate, (i + k) / rate))
        i += k
    # portamento, late vibrato and slow wander: what a singer's partials do and a keyboard's don't
    w = int(0.04 * rate)
    kern = np.hanning(2 * w + 1)
    f = np.convolve(np.pad(f, w, mode="edge"), kern / kern.sum(), "valid")[:m]
    t = np.arange(m) / rate
    vib = 0.018 * np.clip((t - 0.25) / 0.3, 0, 1) * np.sin(2 * np.pi * rng.uniform(4.8, 6.2) * t)
    knots = np.arange(0, t[-1] + 0.2, 0.1)
    f = f * (1 + vib + np.interp(t, knots, rng.normal(0, 0.006, len(knots))))
    ph = np.cumsum(f) / rate
    src = sum(np.sin(2 * np.pi * h * ph) / h ** 1.2 for h in range(1, int(rate * 0.45 / f.max()) + 1))
    src = src + 0.015 * rng.standard_normal(m)                 # breath
    y = np.zeros(m)
    block = int(0.005 * rate)
    fm = np.zeros((m // block + 1, 4))
    for a, b, v in vowels:
        fm[a // block:b // block + 1] = FORMANTS[v]
    kern = np.hanning(13) / np.hanning(13).sum()
    fm = np.column_stack([np.convolve(np.pad(fm[:, j], 6, mode="edge"), kern, "valid") for j in range(4)])
    state = np.zeros((4, 2))
    for b in range(m // block + 1):
        seg = src[b * block:(b + 1) * block]
        if not len(seg):
            break
        out = np.zeros(len(seg))
        for j, (fc, gain) in enumerate(zip(fm[b], (1.0, 0.7, 0.35, 0.2))):
            r = np.exp(-np.pi * (60 + 25 * j) / rate)
            yy, state[j] = lfilter([1 - r], [1, -2 * r * np.cos(2 * np.pi * fc / rate), r * r], seg, zi=state[j])
            out += gain * yy
        y[b * block:b * block + len(seg)] = out
    y /= np.abs(y).max() + 1e-9
    for a, b, _ in vowels:                                     # syllable envelope + consonant at the onset
        k = b - a
        idx = np.arange(k)
        y[a:b] *= 0.35 + 0.65 * np.minimum(1, idx / (0.025 * rate)) * np.minimum(1, (k - idx) / (0.05 * rate))
        if rng.random() < 0.6:
            c = min(int(rng.uniform(0.03, 0.08) * rate), k)
            nz = sosfilt(butter(2, [rng.uniform(2500, 4500), rng.uniform(5000, 9000)], "band", fs=rate, output="sos"),
                         rng.standard_normal(c))
            y[a:a + c] = y[a:a + c] * 0.3 + nz * 0.5 * np.hanning(c)
    return y, spans


def vocal_track(rng, n, bpm, tonic, scale, sung):
    """Stereo vocal and word-like spans; ``sung(bar)`` says which bars carry singing."""
    out = np.zeros(n)
    words = []
    beat = 60.0 / bpm
    bar = 4 * beat
    tune = rng.choice(7, size=16) + 7
    b = 0
    while b * bar < n / RATE:
        if not sung(b):
            b += 1
            continue
        d = rng.choice([beat / 2, beat, beat * 1.5], size=int(rng.integers(5, 12)), p=[0.5, 0.35, 0.15])
        d = d[np.cumsum(d) < bar * 1.7]
        if not len(d):
            d = np.array([beat])
        f0 = tonic * 2 * scale * 2.0 ** ((SCALE[tune[(np.arange(len(d)) + b) % 16] % 7] + 12) / 12.0)
        y, spans = _voice_phrase(rng, f0, d)
        s = int(b * bar * RATE)
        y = y[:max(0, n - s)]
        out[s:s + len(y)] += y * rng.uniform(0.75, 1.0)
        words += [{"start": round(b * bar + a, 3), "end": round(b * bar + z, 3), "word": "la", "p": 1.0}
                  for a, z in spans if b * bar + z < n / RATE]
        b += 2
    return np.column_stack((out, out)), words


def _reverb(x, rng, rt, wet, predelay=0.02):
    m = int(rt * RATE)
    t = np.arange(m) / RATE
    ir = np.stack([rng.standard_normal(m) * np.exp(-6.9 * t / rt) for _ in range(2)], axis=1)
    ir = sosfilt(butter(1, [200, 7000], "band", fs=RATE, output="sos"), ir, axis=0)
    ir /= np.sqrt(np.sum(ir ** 2, axis=0, keepdims=True))
    d = int(predelay * RATE)
    y = np.stack([fftconvolve(x[:, c], ir[:, c])[:len(x) - d] for c in range(2)], axis=1)
    out = x.copy()
    out[d:] += wet * y
    return out


# --------------------------------------------------------------------------- songs
def build_song(index=0, dur=60.0, lib=None, seed=0) -> dict:
    """Truth stems (frames, 2) float32 at RATE, the mix, and word spans. drums + vocals + melody == mix."""
    bpm, tonic, scale, genre, swing = SONGS[index % len(SONGS)]
    rng = np.random.default_rng(seed + 1000 * index)
    n = int(dur * RATE)
    bars = int(dur / (4 * 60.0 / bpm)) + 1
    # structure: instrumental head, sung block, instrumental break, sung block, tail
    head = max(2, bars // 6)
    brk = (bars // 2, bars // 2 + max(2, bars // 8))
    sung = lambda b: head <= b < bars - 2 and not brk[0] <= b < brk[1]
    drum_on = lambda b: not brk[0] <= b < brk[0] + 1
    d = drums_track(rng, n, bpm, swing, genre, lib, drum_on)
    m = melody_track(rng, n, bpm, tonic)
    v, words = vocal_track(rng, n, bpm, tonic, scale, sung)
    d = _reverb(d, rng, 0.45, 0.25)
    m = _reverb(m, rng, 1.2, 0.3)
    v = _reverb(v, rng, 1.8, 0.45)
    # musical balance: vocal on top, drums punchy (rms re the melody)
    tm = np.sqrt(_pow(m)) + 1e-9
    d = d / (np.sqrt(_pow(d)) + 1e-9) * tm * 1.1
    v = v / (np.sqrt(_pow(v[np.abs(v).max(axis=1) > 1e-4])) + 1e-9) * tm * 1.25
    k = 1.9 / (np.abs(d + v + m).max() + 1e-9)         # pushed 5.6 dB into the limiter
    g = gain_curve(k * (d + v + m), 0.98, RATE)[:, None]
    st = {"drums": d * k * g, "vocals": v * k * g, "melody": m * k * g}
    st = {s: x.astype(np.float32) for s, x in st.items()}
    return {"rate": RATE, "stems": st, "mix": sum(st.values()), "words": words, "bpm": bpm}


def write_song(song: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    sf.write(str(out / "mix.wav"), song["mix"], song["rate"], subtype="FLOAT")
    for s, x in song["stems"].items():
        sf.write(str(out / f"{s}.wav"), x, song["rate"], subtype="FLOAT")
    (out / "asr.json").write_text(json.dumps({"model": "bench-truth", "words": song["words"]}))


def load_song(d: Path) -> dict:
    st = {s: sf.read(str(d / f"{s}.wav"), dtype="float32")[0] for s in STEMS}
    mix, rate = sf.read(str(d / "mix.wav"), dtype="float32")
    return {"rate": rate, "stems": st, "mix": mix, "words": json.loads((d / "asr.json").read_text())["words"]}


# --------------------------------------------------------------------------- corruptions
def _stft(x, n):
    return stft(x, RATE, nperseg=n, noverlap=n * 3 // 4, axis=0)[2]


def _istft(Z, n, like):
    y = istft(Z, RATE, nperseg=n, noverlap=n * 3 // 4, freq_axis=0, time_axis=-1)[1]
    y = np.asarray(y)
    if y.ndim == 2 and y.shape[0] == 2 and like.ndim == 2:
        y = y.T
    out = np.zeros_like(like)
    m = min(len(like), len(y))
    out[:m] = y[:m]
    return out


def level_gain(src, dst, level_db) -> float:
    """Gain putting ``src`` at ``level_db`` re the *whole-stem* rms of ``dst``."""
    return float(np.sqrt(_pow(dst) / (_pow(src) + 1e-20)) * 10 ** (level_db / 20))


def inject(st: dict, src: str, dst: str, level_db: float, scramble: bool = False) -> dict:
    """Move part of ``src`` into ``dst`` at a measured level. The stems still sum to the mix
    (what a mask separator does); ``scramble`` randomises the leaked copy's phase per bin so
    the leak keeps its spectrogram but no longer correlates with its source."""
    a = level_gain(st[src], st[dst], level_db)
    leak = st[src] * a
    out = dict(st)
    out[src] = st[src] - leak
    out[dst] = st[dst] + (phase_scramble(leak) if scramble else leak)
    return {k: v.astype(np.float32) for k, v in out.items()}


def phase_scramble(x, seed=3):
    rng = np.random.default_rng(seed)
    Z = _stft(x, 4096)
    return _istft(Z * np.exp(2j * np.pi * rng.random(Z.shape[0]))[:, None, None], 4096, x)


def mask_separator(st: dict, mix, leak: float = 0.0, n: int = 4096) -> dict:
    """An oracle soft-mask separator made worse by ``leak``: each stem's mask is the truth's
    power share, mixed with ``leak`` of the rest. Real STFT masking, so it also smears and
    keeps the mix phase as a mask model does. Stems sum to the mix."""
    X = _stft(mix, n)
    P = {k: np.abs(_stft(v, n)) ** 2 for k, v in st.items()}
    tot = sum(P.values()) + 1e-20
    out = {}
    for k in st:
        M = P[k] / tot
        out[k] = _istft(X * ((1 - leak) * M + leak * (1 - M) / (len(st) - 1)), n, st[k])
    return out


def musical_noise(x, amount=0.6, seed=5, floor_db=-30.0):
    """Random TF knock-out of low-level cells with occasional boosts (oversubtraction): birdies."""
    rng = np.random.default_rng(seed)
    Z = _stft(x, 1024)
    P = np.abs(Z) ** 2
    quiet = P < np.percentile(P, 99.5) * 10 ** (floor_db / 10)
    Z = np.where(quiet & (rng.random(P.shape) < amount), 0, Z) * np.where(quiet & (rng.random(P.shape) < 0.01), 6.0, 1.0)
    return _istft(Z, 1024, x)


def chop_hits(d, share=0.5, after_s=0.03, seed=7):
    """Cut the tail of ``share`` of the hits ``after_s`` after their attack, 1 ms fade: a brutal gate."""
    from djai.lean.ears.stemcheck import hits_of
    rng = np.random.default_rng(seed)
    y = d.copy()
    h = hits_of(d.mean(axis=1), RATE)
    fade = int(0.001 * RATE)
    for i, p in enumerate(h):
        if rng.random() > share:
            continue
        a = int(p + after_s * RATE)
        b = int(h[i + 1] - 0.004 * RATE) if i + 1 < len(h) else len(y)
        if b - a < 4 * fade:
            continue
        y[a:a + fade] *= np.linspace(1, 0, fade)[:, None]
        y[a + fade:b] = 0
    return y


def pre_echo(d, n=8192, seed=9):
    """Long-window random TF gains: the spread of a mask estimated too coarsely."""
    rng = np.random.default_rng(seed)
    Z = _stft(d, n)
    return _istft(Z * rng.uniform(0.2, 1.0, Z.shape), n, d)


def gate(x, thresh_db=-22.0, win_s=0.01):
    """Hard noise gate with instant open and close."""
    w = int(win_s * RATE)
    m = np.mean(x, axis=1) if x.ndim == 2 else x
    e = np.array([np.mean(m[i:i + w] ** 2) for i in range(0, len(m), w)])
    op = np.repeat(e > (np.percentile(e, 95) + 1e-20) * 10 ** (thresh_db / 10), w)[:len(m)]
    return x * (op[:, None] if x.ndim == 2 else op)


# --------------------------------------------------------------------------- score vs truth
def sdr(est, ref) -> float:
    """Plain SDR (no scaling allowed), as museval's global SDR with no distortion filter."""
    e, r = np.ravel(est).astype(np.float64), np.ravel(ref).astype(np.float64)
    return float(_db(np.sum(r ** 2)) - _db(np.sum((e - r) ** 2)))


def si_sdr(est, ref) -> float:
    e, r = np.ravel(est).astype(np.float64), np.ravel(ref).astype(np.float64)
    a = np.dot(e, r) / (np.dot(r, r) + 1e-20)
    return float(_db(np.sum((a * r) ** 2)) - _db(np.sum((e - a * r) ** 2)))


def score(truth: dict, est: dict) -> dict:
    out = {}
    for s in STEMS:
        n = min(len(truth[s]), len(est[s]))
        out[s] = {"sdr_db": round(sdr(est[s][:n], truth[s][:n]), 2),
                  "si_sdr_db": round(si_sdr(est[s][:n], truth[s][:n]), 2)}
    return out


def group_stems(d: Path) -> dict:
    """drums, vocals, melody from a separator dir: melody = everything else (bass, other, ...)."""
    out, rest = {}, []
    for f in sorted(Path(d).glob("*.wav")):
        x = sf.read(str(f), dtype="float32", always_2d=True)[0]
        if f.stem in STEMS:
            out[f.stem] = x
        else:
            rest.append(x)
    if rest and "melody" not in out:
        out["melody"] = sum(rest)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("out")
    b.add_argument("--songs", type=int, default=4)
    b.add_argument("--dur", type=float, default=60.0)
    b.add_argument("--seed", type=int, default=0)
    s = sub.add_parser("score")
    s.add_argument("truth")
    s.add_argument("est")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        lib = os.environ.get("DJAI_SOUND_LIB")
        for i in range(a.songs):
            song = build_song(i, a.dur, lib, a.seed)
            write_song(song, Path(a.out) / f"song{i}")
            rms = {k: round(float(_db(_pow(v))), 1) for k, v in song["stems"].items()}
            print(f"song{i} bpm {song['bpm']} words {len(song['words'])} rms dB {rms}", flush=True)
    else:
        print(json.dumps(score(load_song(Path(a.truth))["stems"], group_stems(Path(a.est))), indent=1))


if __name__ == "__main__":
    main()
